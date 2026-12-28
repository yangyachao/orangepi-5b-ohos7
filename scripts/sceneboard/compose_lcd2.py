"""Assemble the LCD2 compatibility image offline. Does not access any device."""
from pathlib import Path
import panel_layout
import hashlib
from workspace import configs
import shutil
import subprocess
import sys
import tempfile

from suite import LEGACY, LOCATION, NEW, VERSION, VPN, configure_suite, sources
from preinstall import POLICY, check_policy
from readback import LCD2_PARAMS, require, verify


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for data in iter(lambda: f.read(1 << 20), b''):
            h.update(data)
    return h.hexdigest()


def extract(img, path, dest):
    subprocess.run(['debugfs', '-R', f'dump {path} {dest}', img], check=True, stderr=subprocess.PIPE)
    require(dest.is_file() and dest.stat().st_size > 0, path)


def assemble(root, classic, target):
    fresh = root / 'out/orangepi_5b/packages/phone/images/system.img'
    require(digest(classic) == '3665c0122764a3122700fbc665c06ff0e6aaf29e2435f4f86a490755fe58ba2f',
            'expected the unmodified .25 LCD2 system image')
    require(not target.exists(), 'use a new output filename')
    verify(root, fresh)
    files = Path(__file__).with_name('lcd2_files.txt').read_text().splitlines()
    require(len(files) == len(set(files)) == 44, 'LCD2 manifest')
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        work = Path(tmp).resolve()
        img = work / 'trial.img'
        shutil.copyfile(classic, img)
        for filename in POLICY:
            extract(classic, '/system/etc/app/' + filename, work / filename)
        check_policy(work, apply=True)
        configure_suite(work)
        commands = ['mkdir /system/app/SceneBoard', 'set_inode_field /system/app/SceneBoard mode 040755',
                    'rm /system/lib64/libwms.z.so']
        for path in ('etc/init/lcd2-guide.cfg', 'etc/lcd2-guide.sh'):
            src = Path(__file__).with_name(Path(path).name)
            shutil.copyfile(src, work / src.name)
            commands += [f'write {src.name} /system/{path}', f'set_inode_field /system/{path} mode 0100644']
        commands += ['mkdir /system/etc/desktop', 'set_inode_field /system/etc/desktop mode 040755']
        for name, content in configs().items():
            (work / name).parent.mkdir(exist_ok=True)
            path = '/system/etc/' + name
            (work / name).write_text(content)
            commands += [f'write {name} {path}', f'set_inode_field {path} mode 0100644']
        for name in sorted(LEGACY):
            directory = '/system/app/' + name
            entries = subprocess.check_output(['debugfs', '-R', 'ls -p ' + directory, classic],
                                              text=True, stderr=subprocess.PIPE)
            haps = [r.split('/')[5] for r in entries.splitlines() if '.hap/' in r]
            require(len(haps) == (2 if name.endswith('launcher') else 8), name)
            commands.extend('rm ' + directory + '/' + f for f in haps)
            commands.append('rmdir ' + directory)
        for name in sorted(NEW):
            commands += [f'mkdir /system/app/{name}', f'set_inode_field /system/app/{name} mode 040755']
        for rel, src in sources(root):
            if rel.startswith('SceneBoard/'):
                continue
            path = '/system/app/' + rel
            shutil.copyfile(src, work / src.name)
            if rel.split('/')[0] not in NEW:
                commands.append('rm ' + path.replace('/SCB-', '/'))
            commands += [f'write {src.name} {path}', f'set_inode_field {path} mode 0100644']
        out = root / 'out/orangepi_5b'
        rebuilt = {
            'write_updater': 'updater/updater',
            'libace_compatible.z.so': 'arkui/ace_engine',
            'libwifi_manager_service.z.so': 'communication/wifi',
            'LocationDialog.hap': str(Path(LOCATION).parent),
            'VpnDialog.hap': str(Path(VPN).parent),
            'librender_service_base.z.so': 'graphic/graphic_2d',
            'librender_service.z.so': 'graphic/graphic_2d',
            'libscreen_session_manager.z.so': 'window/window_manager',
        }
        for path in files:
            name = Path(path).name
            dest = work / name
            if name in rebuilt:
                extract(classic, path, work / ('old-' + name))
                shutil.copyfile(out / rebuilt[name] / name, dest)
                require(digest(dest) != digest(work / ('old-' + name)), 'rebuild ' + name)
            elif name == 'unirender.config':
                dest.write_text('ENABLED_FOR_ALL\n')
            elif name == 'window_manager_config.xml':
                extract(classic, path, dest)
                xml = dest.read_text()
                require(xml.count('<Configs>') == 1 and '<rotationMode>' not in xml, name)
                # Fullscreen decor draws an extra title under the status bar.
                decor = '<decor enable="true"></decor>'
                require(xml.count(decor) == 1, 'unexpected classic decor configuration')
                xml = xml.replace(decor, '<decor enable="true"><supportedMode>floating split pip fb</supportedMode></decor>')
                dest.write_text(xml.replace('<Configs>', '<Configs>\n    <rotationMode>screenRotation</rotationMode>'))
            elif name == 'SceneBoard.hap':
                panel_layout.build(root, dest)
            elif name not in POLICY:
                extract(fresh, path, dest)
            if name == 'screencapture_config.para':
                cfg = dest.read_text()
                require(cfg.count('com.ohos.systemui') == 2, 'unexpected screen capture dialog')
                dest.write_text(cfg.replace('com.ohos.systemui.dialog', 'com.ohos.sceneboard.systemdialog')
                                .replace('com.ohos.systemui', 'com.ohos.sceneboard'))
            if name == 'foundation.json':
                # SceneBoard publishes SA 4606 when its client connects.
                profile = dest.read_text()
                legacy = '"libpath": "libwms.z.so",\n            "run-on-create": true'
                require(profile.count(legacy) == 1, 'unexpected window service profile')
                dest.write_text(profile.replace(legacy, '"libpath": "libsms.z.so",\n            "run-on-create": false'))
            if name == 'ohos.para':
                params = dest.read_text().replace('opi5b.20261225.24-lcd2-scb-dev', VERSION)
                require('const.window.' not in params, 'unexpected window parameters')
                dest.write_text(params.rstrip() + '\n' + '\n'.join(LCD2_PARAMS) + '\n')
            if not (path.startswith('/system/app/SceneBoard/') or name in
                    ('unirender.config', 'sceneboard.config', 'libsessionmanagerservice_napi.z.so', 'libsession_manager_service.z.so')):
                commands.append('rm ' + path)
            mode = {'ohos.para': '0100500', 'write_updater': '0100755'}.get(name, '0100644')
            commands += [f'write {name} {path}', f'set_inode_field {path} mode {mode}']
        commands.append('set_inode_field /system/bin/write_updater gid 2000')
        subprocess.run(['debugfs', '-w', '-f', '-', img], cwd=work, text=True,
                       input='\n'.join(commands) + '\n', check=True)
        for path in files:
            actual = work / 'actual'
            extract(img, path, actual)
            require(digest(actual) == digest(work / Path(path).name), path)
            actual.unlink()
        verify(root, img, composed=True)
        img.rename(target)


if __name__ == '__main__':
    if len(sys.argv) != 4:
        sys.exit('Usage: compose_lcd2.py OHOS_ROOT CLASSIC_SYSTEM_IMG NEW_OUTPUT_IMG')
    assemble(*(Path(p).resolve() for p in sys.argv[1:]))
