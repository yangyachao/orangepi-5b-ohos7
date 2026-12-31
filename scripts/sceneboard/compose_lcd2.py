"""Assemble the LCD2 or HDMI SceneBoard image offline. Does not access any device."""
from pathlib import Path
import hdmi_pc_apps
import node_probe_policy as probe
import source_hap
import filecmp
from check_registry import manifest
from workspace import configs
import shutil
import subprocess
import tempfile

from suite import LEGACY, LOCATION, VERSION, VPN, configure_suite, sources
from preinstall import POLICY, check_policy
from readback import HDMI_DAC_RULE, HDMI_DPI, HDMI_PARAMS, HDMI_VERSION, LCD2_PARAMS, require, verify


def extract(img, path, dest):
    subprocess.run(['debugfs', '-R', f'dump {path} {dest}', img], check=True, stderr=subprocess.PIPE)
    require(dest.is_file() and dest.stat().st_size > 0, path)


def app_changes(current, supplied, *, hdmi=False):
    expected = {path.removeprefix('/system/app/') for _, _, path, _ in manifest(hdmi=hdmi)}
    obsolete = LEGACY | {'com.example.distributedcalc', 'ohos.samples.clock',
                         'com.ohos.distributedmusicplayer', 'com.wifiservice.portallogin'}
    replaced = {p.replace('/SCB-', '/') for p in supplied}
    if hdmi:
        replaced.add('com.ohos.gameperceptio/SmartPerf.hap')
    unexpected = {p for p in current - expected - replaced if p.split('/')[0] not in obsolete}
    require(not unexpected, f'unexpected preinstalled modules: {unexpected}')
    require((current & expected) | supplied == expected, 'incomplete LCD2 app set')
    return (current - expected) | (current & supplied)


def assemble(root, target, fresh=None, *, hdmi=False, node_id=None):
    require(not node_id or hdmi, 'Node Probe requires HDMI')
    if fresh is None:
        fresh = root / 'out/orangepi_5b/packages/phone/images/system.img'
    require(not target.exists(), 'use a new output filename')
    verify(root, fresh)
    files = Path(__file__).with_name('lcd2_files.txt').read_text().splitlines()
    require(len(files) == len(set(files)) == 52, 'LCD2 manifest')
    graphics = {}
    if hdmi:
        graphic_dir = Path(__file__).resolve().parents[2] / 'prebuilt/graphic'
        graphics = {
            'bootpic.zip': graphic_dir / 'bootpic_hdmi.zip',
            'bootvideo.mp4': graphic_dir / 'bootvideo.mp4',
        }
        files.extend('/system/etc/graphic/' + name for name in graphics)
        files.extend(['/system/etc/param/ohos.para.dac',
                      '/system/lib64/libmmi-server.z.so',
                      '/system/lib64/platformsdk/libEGL.so',
                      '/system/bin/hdmi_mode_transition',
                      '/system/etc/init/hdmi_mode_transition.cfg',
                      '/system/etc/window/resources/display_manager_config.xml'])
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp).resolve()
        img = work / 'trial.img'
        shutil.copyfile(fresh, img)
        for filename in POLICY:
            shutil.copyfile(Path(__file__).parent / 'lcd2' / filename, work / filename)
        check_policy(work, apply=True)
        configure_suite(work)
        commands = []
        for path in ('etc/init/lcd2-guide.cfg', 'etc/lcd2-guide.sh'):
            src = Path(__file__).with_name(Path(path).name)
            shutil.copyfile(src, work / src.name)
            commands += [f'write {src.name} /system/{path}', f'set_inode_field /system/{path} mode 0100644']
        commands += ['mkdir /system/etc/desktop', 'set_inode_field /system/etc/desktop mode 040755']
        for name, content in configs(hdmi=hdmi).items():
            (work / name).parent.mkdir(exist_ok=True)
            path = '/system/etc/' + name
            (work / name).write_text(content)
            commands += [f'write {name} {path}', f'set_inode_field {path} mode 0100644']
        # Inspect the newly built filesystem instead of relying on a previous partition.
        def entries(directory):
            data = subprocess.check_output(['debugfs', '-R', 'ls -p ' + directory, fresh],
                                           text=True, stderr=subprocess.PIPE)
            return {r.split('/')[5] for r in data.splitlines()
                    if r.startswith('/') and r.split('/')[5] not in ('', '.', '..')}

        probe_files = {}
        if node_id:
            directory = '/system/etc/ability_runtime'
            require(probe.ALLOW_FILE not in entries(directory), 'existing child process allowlist')
            if 'ability_runtime' not in entries('/system/etc'):
                commands += ['mkdir ' + directory, f'set_inode_field {directory} mode 040755']
            params_path = '/system/etc/param/appfwk.para'
            extract(fresh, params_path, work / 'original.para')
            probe_files = probe.policy((work / 'original.para').read_text(), node_id)
            files.extend([params_path, directory + '/' + probe.ALLOW_FILE])

        app = '/system/app/'
        dirs = entries(app)
        current = {d + '/' + f for d in dirs for f in entries(app + d) if f.endswith('.hap')}
        modules = dict(sources(root))
        if hdmi:
            modules.update(hdmi_pc_apps.artifacts(root))
        remove = app_changes(current, set(modules), hdmi=hdmi)
        for rel in sorted(remove):
            commands.append('rm ' + app + rel)
        wanted = {p.split('/')[0] for p in ((current - remove) | set(modules))}
        for name in sorted({p.split('/')[0] for p in remove} - wanted):
            commands.append('rmdir ' + app + name)
        for name in sorted(wanted - dirs):
            commands += [f'mkdir {app}{name}', f'set_inode_field {app}{name} mode 040755']
        for rel, src in modules.items():
            if rel.startswith('SceneBoard/'):
                continue
            shutil.copyfile(src, work / src.name)
            commands += [f'write {src.name} {app}{rel}', f'set_inode_field {app}{rel} mode 0100644']
        out = root / 'out/orangepi_5b'
        sharing = root / 'foundation/CastEngine/castengine_wifi_display/services'
        rebuilt = {
            'libsharing_service.z.so': 'castplus/sharing_framework',
            'libsharing_network.z.so': 'castplus/sharing_framework',
            'libsharingwfd_client.z.so': 'castplus/sharing_framework',
            'libsharingwfd.z.so': 'castplus/sharing_framework',
            'sharing_service.cfg': sharing / 'etc',
            'sharing_config.json': sharing / 'configuration',
            'write_updater': 'updater/updater',
            'libace_compatible.z.so': 'arkui/ace_engine',
            'libwifi_manager_service.z.so': 'communication/wifi',
            'LocationDialog.hap': str(Path(LOCATION).parent),
            'VpnDialog.hap': str(Path(VPN).parent),
            'librender_service_base.z.so': 'graphic/graphic_2d',
            'librender_service.z.so': 'graphic/graphic_2d',
            'libscene_session_manager.z.so': 'window/window_manager',
            'libscreen_session_manager.z.so': 'window/window_manager',
            'libscreen_session_manager_client.z.so': 'window/window_manager',
        }
        if hdmi:
            rebuilt['libwm.z.so'] = 'window/window_manager'
            rebuilt['libmmi-server.z.so'] = 'multimodalinput/input'
            rebuilt['libEGL.so'] = 'graphic/graphic_2d'
            rebuilt['hdmi_mode_transition'] = 'graphic/graphic_2d'
        for path in files:
            name = Path(path).name
            dest = work / name
            if name in probe_files:
                dest.write_text(probe_files[name])
            elif name in graphics:
                shutil.copyfile(graphics[name], dest)
            elif name in rebuilt:
                shutil.copyfile(out / rebuilt[name] / name, dest)
            elif name == 'hdmi_mode_transition.cfg':
                shutil.copyfile(Path(__file__).with_name(name), dest)
            elif name == 'unirender.config':
                dest.write_text('ENABLED_FOR_ALL\n')
            elif name == 'window_manager_config.xml':
                extract(fresh, path, dest)
                xml = dest.read_text()
                require(xml.count('<Configs>') == 1 and '<rotationMode>' not in xml, name)
                # Fullscreen decor draws an extra title under the status bar.
                decor = '<decor enable="true"></decor>'
                require(xml.count(decor) == 1, 'unexpected classic decor configuration')
                xml = xml.replace(decor, '<decor enable="true"><supportedMode>floating split pip fb</supportedMode></decor>')
                if hdmi:
                    float_cr = '<float>off</float>'
                    require(xml.count(float_cr) == 1, 'unexpected floating cornerRadius configuration')
                    xml = xml.replace(float_cr, '<float>defaultCornerRadiusL</float>', 1)
                dest.write_text(xml.replace('<Configs>', '<Configs>\n    <rotationMode>screenRotation</rotationMode>'))
            elif name == 'SceneBoard.hap':
                shutil.copyfile(source_hap.artifact(root, hdmi=hdmi), dest)
            elif name not in POLICY:
                extract(fresh, path, dest)
            if name == 'ohos.para.dac' and hdmi:
                dac_lines = [l for l in dest.read_text().splitlines() if not l.startswith('persist.sceneboard.')]
                dest.write_text('\n'.join(dac_lines + [HDMI_DAC_RULE]) + '\n')
            if name == 'display_manager_config.xml' and hdmi:
                dmc = dest.read_text()
                require('<dpi>160</dpi>' in dmc, 'unexpected display dpi config')
                dest.write_text(dmc.replace('<dpi>160</dpi>', f'<dpi>{HDMI_DPI}</dpi>', 1))
            if name == 'screencapture_config.para':
                cfg = dest.read_text()
                require(cfg.count('com.ohos.systemui') == 2, 'unexpected screen capture dialog')
                cfg = (cfg.replace('com.ohos.systemui.dialog', 'com.ohos.sceneboard.systemdialog')
                          .replace('com.ohos.systemui', 'com.ohos.sceneboard'))
                if hdmi:
                    require(cfg.count('com.ohos.screenshot') == 2, 'unexpected screen recorder bundle')
                    cfg = (cfg.replace('com.ohos.screenshot.DialogAbility', 'com.ohos.screenrecorder.DialogAbility')
                              .replace('com.ohos.screenshot', 'com.ohos.screenrecorder'))
                dest.write_text(cfg)
            if name == 'foundation.json':
                # SceneBoard publishes SA 4606 when its client connects.
                profile = dest.read_text()
                legacy = '"libpath": "libwms.z.so",\n            "run-on-create": true'
                require(profile.count(legacy) == 1, 'unexpected window service profile')
                dest.write_text(profile.replace(legacy, '"libpath": "libsms.z.so",\n            "run-on-create": false'))
            if name == 'ohos.para':
                params = dest.read_text().replace('opi5b.20261225.24-lcd2-scb-dev', HDMI_VERSION if hdmi else VERSION)
                require('const.window.' not in params, 'unexpected window parameters')
                dest.write_text(params.rstrip() + '\n' + '\n'.join(HDMI_PARAMS if hdmi else LCD2_PARAMS) + '\n')
            if not path.startswith('/system/app/SceneBoard/') and name != 'unirender.config':
                if name in entries(str(Path(path).parent)):
                    commands.append('rm ' + path)
            mode = {'appfwk.para': '0100500', 'ohos.para': '0100500', 'write_updater': '0100755', 'hdmi_mode_transition': '0100755'}.get(name, '0100644')
            commands += [f'write {name} {path}', f'set_inode_field {path} mode {mode}']
        commands.append('set_inode_field /system/bin/write_updater gid 2000')
        if hdmi:
            commands.append('set_inode_field /system/bin/hdmi_mode_transition gid 2000')
        subprocess.run(['debugfs', '-w', '-f', '-', img], cwd=work, text=True,
                       input='\n'.join(commands) + '\n', check=True)
        for path in files:
            actual = work / 'actual'
            extract(img, path, actual)
            require(filecmp.cmp(actual, work / Path(path).name, shallow=False), path)
            actual.unlink()
        verify(root, img, composed=True, hdmi=hdmi, node_id=node_id)
        img.rename(target)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('target', type=Path)
    parser.add_argument('--hdmi', action='store_true')
    probe.add_options(parser)
    args = parser.parse_args()
    assemble(args.root.resolve(), args.target.resolve(), hdmi=args.hdmi, node_id=args.node_id)
