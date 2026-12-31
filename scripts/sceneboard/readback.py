"""Offline verification of the actual SceneBoard system ext4 image. Never mounts or writes it."""
import filecmp
import hdmi_pc_apps
import node_probe_policy as probe
import source_hap
import xml.etree.ElementTree as ET
from workspace import configs
from check_registry import verify_image
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from suite import HIDE_DESKTOP, LEGACY, LOCATION, VERSION, VPN, sources
from preinstall import POLICY, check_policy


LCD2_PARAMS = """
abilitymanagerservice.support.appgallery.selector=false
const.window.multiWindowUIType=TabletSmartWindow
const.window.support_window_pcmode_switch=true
persist.sceneboard.ispcmode=false
const.window.phyrotation.offset=90
const.window.device.default_screen_rotation=0
const.window.device.fixed_rotation=0
const.window.device.orientation_map=90,0,270,180
const.window.device.rotatable=0
const.window.device.rotation_optimization_switch=1
const.window.device.rotate_policy=1
const.window.screen.scan_type=1
""".strip().splitlines()


HDMI_VERSION = VERSION.replace('-lcd2-', '-hdmi-')
HDMI_PARAMS = [
    'abilitymanagerservice.support.appgallery.selector=false',
    'const.window.multiWindowUIType=TabletSmartWindow',
    'const.window.support_window_pcmode_switch=true',
    'persist.sceneboard.ispcmode=true',
    'const.window.phyrotation.offset=0',
    'const.window.device.default_screen_rotation=0',
    'const.window.device.fixed_rotation=0',
    'const.window.device.rotatable=0',
    'const.window.screen.scan_type=0',
]
HDMI_DAC_RULE = 'persist.sceneboard.=root:root:0777'
HDMI_DPI = '320'


def require(ok, detail):
    if not ok:
        raise SystemExit('SceneBoard image rejected: ' + detail)


def check_window_config(xml, *, hdmi=False):
    root = ET.fromstring(xml)
    require(root.findtext('rotationMode') == 'screenRotation', 'screen rotation')
    require(len(root.findall('decor')) == 1 and root.find('decor').get('enable') == 'true',
            'window title controls')
    # An unknown token resets the platform bitmask to ALL, including fullscreen.
    require(len(root.findall('decor/supportedMode')) == 1 and
            root.findtext('decor/supportedMode') == 'floating split pip fb', 'fullscreen title overlap')
    # Native PC_WINDOW mode (persist.sceneboard.ispcmode=true) draws full titlebars and live
    # RESIZE_EACH_FRAME resize only when freeMultiWindowSupport_ is false.
    require(not any(node.get('enable') == 'true' for node in root.findall('freeMultiWindow')),
            'free multi-window hides native PC titlebar decor')
    require(root.findtext('windowEffect/appWindows/cornerRadius/float') == 'defaultCornerRadiusL',
            'floating windows require defaultCornerRadiusL to clip square corners')


def verify(root, image, *, composed=False, hdmi=False, node_id=None):
    require(not node_id or (hdmi and composed), 'Node Probe requires composed HDMI')
    out = root / 'out/orangepi_5b'
    require(image.is_file() and 0 < image.stat().st_size <= 0x400000 * 512, 'system partition size')
    subprocess.run(['e2fsck', '-fn', image], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def extract(path):
            dest = work / path.rsplit('/', 1)[-1]
            # debugfs may return zero for a missing path. Never reuse a previous dump.
            dest.unlink(missing_ok=True)
            subprocess.run(['debugfs', '-R', f'dump /system/{path} {dest}', image], check=True)
            require(dest.is_file() and dest.stat().st_size, path)
            return dest

        require(extract('etc/sceneboard.config').read_text().splitlines()[0] == 'ENABLED', 'switch')
        params = extract('etc/param/ohos.para').read_text().splitlines()
        for expected in ('const.product.devicetype=tablet',
                         'const.product.incremental.version=' + ((HDMI_VERSION if hdmi else VERSION) if composed else 'opi5b.20261225.24-lcd2-scb-dev')):
            require([p for p in params if p.startswith(expected.split('=')[0] + '=')] == [expected], expected)
        services = json.loads(extract('profile/foundation.json').read_text())['systemability']
        require([s['libpath'] for s in services if s['name'] == 4607] ==
                ['libscreen_session_manager.z.so'], 'service 4607')
        for filename in POLICY:
            extract('etc/app/' + filename)
        check_policy(work)
        for name in ('SceneBoard', 'NotificationManagement', 'ThemeService', 'ThemeComponent'):
            path = name + '.hap'
            original = root / 'applications/standard/hap/sceneboard' / path
            actual = extract('app/SceneBoard/' + path)
            if composed and name == 'SceneBoard':
                require(filecmp.cmp(source_hap.artifact(root, hdmi=hdmi), actual, shallow=False), 'source SceneBoard.hap')
            else:
                require(filecmp.cmp(actual, original, shallow=False), path)
        for lib in ('wm', 'wm_lite', 'inputmethod_service', 'dataobsms', 'pasteboard_service',
                    'platformsdk/dm_lite', 'platformsdk/screen_session_manager',
                    'platformsdk/screen_session_manager_client',
                    'platformsdk/scene_session_manager', 'platformsdk/session_manager_service',
                    'module/sessionmanagerservice_napi', 'module/scenesessionmanager_napi',
                    'module/screensessionmanager_napi', 'module/inputmethodengine'):
            folder, _, name = lib.rpartition('/')
            path = str(Path('lib64') / folder / ('lib' + name + '.z.so'))
            expected_file = out / 'packages/phone/system' / path
            if composed and lib == 'wm':
                expected_file = out / 'window/window_manager' / Path(path).name
            if composed and lib in ('platformsdk/scene_session_manager',
                                    'platformsdk/screen_session_manager',
                                    'platformsdk/screen_session_manager_client'):
                expected_file = out / 'window/window_manager' / Path(path).name
            require(filecmp.cmp(extract(path), expected_file, shallow=False), path)
        if composed:
            mmi = 'libmmi-server.z.so'
            require(filecmp.cmp(extract('lib64/' + mmi), out / 'multimodalinput/input' / mmi, shallow=False), mmi)
            require(filecmp.cmp(extract('lib64/platformsdk/libEGL.so'),
                                out / 'graphic/graphic_2d/libEGL.so', shallow=False),
                    'libEGL.so')
            require(filecmp.cmp(extract('bin/hdmi_mode_transition'),
                                out / 'graphic/graphic_2d/hdmi_mode_transition', shallow=False),
                    'hdmi_mode_transition')
            require(filecmp.cmp(extract('etc/init/hdmi_mode_transition.cfg'),
                                Path(__file__).with_name('hdmi_mode_transition.cfg'), shallow=False),
                    'hdmi_mode_transition.cfg')
        if composed and hdmi:
            if node_id:
                probe.check(extract('etc/param/appfwk.para').read_text(),
                            extract('etc/ability_runtime/' + probe.ALLOW_FILE).read_text(), node_id)
            else:
                # Do not accept a diagnostic image as a standard HDMI release.
                require('const.max_native_child_process = 0' in
                        extract('etc/param/appfwk.para').read_text().splitlines(), 'unexpected child quota')
        if composed:
            cast = out / 'castplus/sharing_framework'
            cast_services = root / 'foundation/CastEngine/castengine_wifi_display/services'
            for path, src in {
                'lib64/libsharing_service.z.so': cast / 'libsharing_service.z.so',
                'lib64/libsharing_network.z.so': cast / 'libsharing_network.z.so',
                'lib64/libsharingwfd_client.z.so': cast / 'libsharingwfd_client.z.so',
                'lib64/module/multimedia/libsharingwfd.z.so': cast / 'libsharingwfd.z.so',
                'etc/init/sharing_service.cfg': cast_services / 'etc/sharing_service.cfg',
                'etc/sharing_config.json': cast_services / 'configuration/sharing_config.json',
                'lib64/libwifi_manager_service.z.so': out / 'communication/wifi/libwifi_manager_service.z.so',
            }.items():
                require(filecmp.cmp(extract(path), src, shallow=False), path)
            for name, content in configs(hdmi=hdmi).items():
                require(extract('etc/' + name).read_text() == content, name)
            require(filecmp.cmp(extract('bin/write_updater'), out / 'updater/updater/write_updater',
                                shallow=False), 'write_updater')
            for path in ('etc/init/lcd2-guide.cfg', 'etc/lcd2-guide.sh'):
                require(filecmp.cmp(extract(path), Path(__file__).with_name(Path(path).name),
                                    shallow=False), path)
            policy = json.loads((work / 'install_list_capability.json').read_text())
            rows = policy if isinstance(policy, list) else policy['install_list']
            for bundle, fp in HIDE_DESKTOP.items():
                row, = [r for r in rows if r.get('bundleName') == bundle]
                require(row.get('app_signature') == [fp] and row.get('allowAppDesktopIconHide') is True, bundle)
            capture = extract('etc/param/screencapture_config.para').read_text()
            require('com.ohos.systemui' not in capture and
                    'dialogconnectionbundlename = "com.ohos.sceneboard"' in capture and
                    'dialogconnectionabilityname = "com.ohos.sceneboard.systemdialog"' in capture,
                    'capture dialog')
            require('com.ohos.screenshot' not in capture and
                    'screenrecorderbundlename = "com.ohos.screenrecorder"' in capture and
                    'screenrecorderabilityname = "com.ohos.screenrecorder.DialogAbility"' in capture,
                    'screen recorder bundle')
            require(filecmp.cmp(extract('app/LocationDialog/LocationDialog.hap'), out / LOCATION, shallow=False),
                    'Location dialog')
            require(filecmp.cmp(extract('app/VpnDialog/VpnDialog.hap'), out / VPN, shallow=False), 'VPN dialog')
            expected_modules = dict(sources(root))
            expected_modules.update(hdmi_pc_apps.artifacts(root))
            for rel, src in expected_modules.items():
                if rel.startswith('SceneBoard/'):
                    continue
                require(filecmp.cmp(extract('app/' + rel), src, shallow=False), rel)
            with zipfile.ZipFile(extract('app/com.ohos.settingsdata/SettingsData.hap')) as sd_hap:
                defaults = json.loads(sd_hap.read('resources/rawfile/default_settings.json'))
            seeded = {row.get('name') for grp in defaults.values() if isinstance(grp, list) for row in grp}
            require(not (seeded & {'device_provisioned', 'user_setup_complete'}),
                    'SettingsData pre-seeds setup completion flags')
            appdirs = subprocess.check_output(['debugfs', '-R', 'ls -p /system/app', image], text=True)
            if hdmi:
                require('/com.ohos.gameperceptio/' not in appdirs, 'unexpected SmartPerf preload')
            for name in LEGACY:
                require('/' + name + '/' not in appdirs, 'legacy shell: ' + name)
            require(filecmp.cmp(extract('lib64/platformsdk/librender_service_base.z.so'),
                                out / 'graphic/graphic_2d/librender_service_base.z.so', shallow=False),
                    'render commit client')
            require([(s['libpath'], s['run-on-create']) for s in services if s['name'] == 4606] ==
                    [('libsms.z.so', False)], 'service 4606')
            require(extract('etc/unirender.config').read_text().strip() == 'ENABLED_FOR_ALL', 'UniRender')
            dac_lines = extract('etc/param/ohos.para.dac').read_text().splitlines()
            require(HDMI_DAC_RULE in dac_lines, 'missing persist.sceneboard DAC rule')
            if hdmi:
                require(not any(p.startswith('const.window.device.orientation_map=') for p in params),
                        'unexpected LCD2 orientation map')
                dmc = ET.fromstring(extract('etc/window/resources/display_manager_config.xml').read_text())
                require(dmc.findtext('dpi') == HDMI_DPI, f'expected HDMI dpi={HDMI_DPI}')
                for name, src_name in (('bootpic.zip', 'bootpic_hdmi.zip'), ('bootvideo.mp4', 'bootvideo.mp4')):
                    ref = Path(__file__).resolve().parents[2] / 'prebuilt/graphic' / src_name
                    require(filecmp.cmp(extract('etc/graphic/' + name), ref, shallow=False), name)
            else:
                ref = Path(__file__).resolve().parents[2] / 'overlays/lcd2/bootpic.zip'
                require(filecmp.cmp(extract('etc/graphic/bootpic.zip'), ref, shallow=False), 'bootpic.zip')
            for expected in (HDMI_PARAMS if hdmi else LCD2_PARAMS):
                prefix = expected.split('=')[0] + '='
                require([p for p in params if p.startswith(prefix)] == [expected], expected)
            verify_image(extract, hdmi=hdmi)
            check_window_config(extract('etc/window/resources/window_manager_config.xml').read_text(), hdmi=hdmi)
            require(filecmp.cmp(extract('lib64/librender_service.z.so'),
                                out / 'graphic/graphic_2d/librender_service.z.so', shallow=False), 'GL capture')
    subprocess.run(['sha256sum', image], check=True)
    print('SceneBoard system image readback passed. Runtime tests still required.')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('source', type=Path)
    parser.add_argument('image', type=Path, nargs='?')
    parser.add_argument('--composed', action='store_true', help='check the LCD2 compatibility image')
    parser.add_argument('--hdmi', action='store_true', help='verify a composed HDMI image')
    probe.add_options(parser)
    args = parser.parse_args()
    source = args.source.resolve()
    verify(source, args.image or source / 'out/orangepi_5b/packages/phone/images/system.img',
           composed=args.composed or args.hdmi, hdmi=args.hdmi, node_id=args.node_id)
