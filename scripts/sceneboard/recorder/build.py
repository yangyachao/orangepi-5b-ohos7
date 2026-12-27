"""Build a resource-only LCD2 overlay using this board's OpenHarmony test signing tools."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from zipfile import ZipFile

root = Path(sys.argv[1]).resolve()
dest = Path(__file__).with_name('TabletToggles.hap')
tools = root / 'developtools/hapsigner/dist'
sdk = root / 'out/sdk/clang_x64/developtools/global_resource_tool'
bundle = 'com.kaiquan.lcd2.toggles'
module = dict(app=dict(bundleName=bundle, versionName='1.0.0', versionCode=5, minAPIVersion=20,
                       icon='$media:lcd2_toggle_icon', label='$string:lcd2_toggle_label',
                       targetAPIVersion=23, apiReleaseType='Release', compileSdkType='OpenHarmony',
                       targetBundleName='com.ohos.sceneboard', targetPriority=10),
              module=dict(name='tablet_toggles', type='shared', deviceTypes=['default', 'tablet'],
                          deliveryWithInstall=True, installationFree=False,
                          targetModuleName='phone_sceneboard', targetPriority=10))
toggles = ('wifi_ui_extension,bluetooth_ui_extension,flashlight,ring_mode,auto_rotate,share,air_plane,'
           'mobile_data,hotspot,toggle_screenshot,toggle_screen_recorder,CastToggle,location,nfc,'
           'dark_mode,super_privacy,near_link,anti_peeping,multi_window,quick_note')
top = 'combined_slider,wifi_ui_extension,bluetooth_ui_extension'
with ZipFile(root / 'applications/standard/hap/sceneboard/SceneBoard.hap') as scb:
    index = scb.read('resources.index')
    if b'top_toggle_data_default' not in index or b'mediaCard,' + top.encode() not in index:
        raise ValueError('Recheck upstream top cards')
    if toggles.replace('toggle_screen_recorder,', '').encode() not in scb.read('resources.index'):
        raise ValueError('Recheck the upstream tablet toggles before rebuilding')
config = (root / 'build/ohos_var.gni').read_text()
pw = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
      ('default_hap_private_key_path', 'default_keystore_password')]
profile = json.loads((tools / 'UnsgnedReleasedProfileTemplate.json').read_text())
cert = re.findall('-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',
                  (tools / 'OpenHarmonyApplication.pem').read_text(), re.S)[-1]
profile['bundle-info'].update({'bundle-name': bundle, 'distribution-certificate': cert + '\n', 'apl': 'normal'})
profile['validity']['not-after'] = 1897884897
profile['acls']['allowed-acls'] = []
profile['permissions']['restricted-permissions'] = []
profile['uuid'] = '599e32d4-ecd2-4793-98f3-3ef388312cb8'


def sign(kind, alias, extra, src, out):
    result = subprocess.run(['java', '-jar', tools / 'hap-sign-tool.jar', 'sign-' + kind,
        '-keyAlias', alias, '-signAlg', 'SHA256withECDSA', '-mode', 'localSign', *extra,
        '-inFile', src, '-outFile', out, '-keystoreFile', tools / 'OpenHarmony.p12',
        '-keyPwd', pw[0], '-keystorePwd', pw[1]], capture_output=True)
    if result.returncode:
        raise RuntimeError('Failed to sign ' + kind)


with tempfile.TemporaryDirectory() as tmp:
    t = Path(tmp)
    res = t / 'resources/base/element'
    res.mkdir(parents=True)
    (res.parent / 'media').mkdir()
    with ZipFile(Path(__file__).parent.parent / 'ime/kikaInput.hap') as ime:
        (res.parent / 'media/lcd2_toggle_icon.png').write_bytes(ime.read('resources/rawfile/down.png'))
    (res / 'string.json').write_text(json.dumps({'string': [{'name': 'top_toggle_data_default', 'value': top}, {'name': 'toggle_data_all', 'value': toggles}, {'name': 'lcd2_toggle_label', 'value': 'LCD2 控制中心'}]}))
    # Localized target strings outrank a base-only overlay.
    for locale in ('ar', 'bo_CN', 'es', 'fr', 'ja', 'ko', 'ru', 'ug', 'vi', 'zh_CN', 'zh_HK', 'zh_TW', 'zz_XZ'):
        localized = t / 'resources' / locale / 'element'
        localized.mkdir(parents=True)
        (localized / 'string.json').write_bytes((res / 'string.json').read_bytes())
    (t / 'module.json').write_text(json.dumps(module))
    (t / 'out').mkdir()
    subprocess.run([sdk / 'restool', '-i', t, '-j', t / 'module.json', '-p', bundle,
                    '-o', t / 'out', '-r', t / 'ResourceTable.h', '-f'], check=True)
    index = (t / 'out/resources.index').read_bytes()
    if index.count(b'top_toggle_data_default') != 1 or top.encode() not in index:
        raise ValueError('Missing default top cards')
    if b'toggle_data_all' not in index or toggles.encode() not in index:
        raise ValueError('Missing recorder tile in resources.index')
    with ZipFile(t / 'unsigned.hap', 'w') as hap:
        for path in sorted((t / 'out').rglob('*')):
            if path.is_file():
                hap.write(path, str(path.relative_to(t / 'out')))
    (t / 'profile.json').write_text(json.dumps(profile))
    sign('profile', 'OpenHarmony Application Profile Release',
         ['-profileCertFile', tools / 'OpenHarmonyProfileRelease.pem'], t / 'profile.json', t / 'app.p7b')
    sign('app', 'OpenHarmony Application Release',
         ['-appCertFile', tools / 'OpenHarmonyApplication.pem', '-profileFile', t / 'app.p7b'],
         t / 'unsigned.hap', dest)
