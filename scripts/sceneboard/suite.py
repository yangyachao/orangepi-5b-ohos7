"""Pinned same-release HAPs and LCD2 preinstall configuration for SceneBoard."""
import hashlib
import json
import subprocess
from pathlib import Path

VERSION = 'opi5b.20261229.47-lcd2-scb-dev'
LEGACY = {'com.ohos.systemui', 'com.ohos.launcher'}
NEW = {'com.ohos.ohcast', 'com.kaiquan.lcd2.toggles', 'com.ohos.callrecorder', 'com.ohos.callsetting', 'com.ohos.communicationsetting',
       'com.ohos.emergencycommunication', 'com.ohos.intelligentscene', 'com.ohos.startup_guide',
       'com.hmos.mediacontroller', 'com.ohos.simcardmanagement'}
SETTINGS = 'EB5DBE52EE8DD7206DDE612E7484E88CE264E74958704D0712BFA774C87F4DA1'


# Bind extension eligibility to the verified release profiles, never to the name alone.
CALL = 'DE99136A8BD141179B51EA3D8CF8402BBA4D6646063D7E35CA8E90E117D3F2CD'
EXTENSIONS = {
    'com.ohos.ohcast': '8E93863FC32EE238060BF69A9B37E2608FFFB21F93C862DD511CBAC9F30024B5',
    'com.ohos.callrecorder': CALL,
    'com.ohos.callsetting': CALL,
    'com.ohos.communicationsetting': '2FFCA66E961BE8C13119C36FC26D21CA646A30E5BC4559ADF5308B5F4006E178',
    'com.ohos.emergencycommunication': '78A93E68860D11638AED3D795CA8D5C84F94116BBFB2AD1E27D58EAFC9A56565',
    'com.ohos.intelligentscene': SETTINGS,
    'com.ohos.bluetooth': 'BD0265C275DC5883742AAC22C5C8ED1DAF2CF084D55882F43211AD697DC65FA8',
    'com.ohos.locationdialog': '8E93863FC32EE238060BF69A9B37E2608FFFB21F93C862DD511CBAC9F30024B5',
    'com.ohos.dhardwareui': 'D8B95864BA867BE8299BEB45CEC85B6905D59FD726D43C3AE60E051E9E658738',
    'com.ohos.dlpmanager': 'D2E890E59AFB0135A8ACF02558988F37A51F43E099368883DB235C04619CC31C',
}
# Keep callable extensions but omit empty activities, share targets and pickers from Home.
HIDE_DESKTOP = {
    'com.ohos.ohcast': EXTENSIONS['com.ohos.ohcast'],
    'com.ohos.locationdialog': EXTENSIONS['com.ohos.locationdialog'],
    'com.ohos.bluetooth': EXTENSIONS['com.ohos.bluetooth'],
    'com.ohos.screenrecorder': '05BCE31A357F6E15E9BBD9B12F6EE40A4B9BFF3573B7ED5CBFA4D1AE3B904C93',
}
LOCATION = 'obj/base/location/location/services/location_ui/LocationDialog.hap'
VPN = 'obj/foundation/communication/netmanager_ext/frameworks/vpn_dialog/dialog_ui/vpn_dialog/VpnDialog.hap'


def manifest():
    rows = Path(__file__).with_name('suite.sha256').read_text().splitlines()
    items = {p: sha for sha, p in (r.split() for r in rows)}
    if len(items) != 30 or len(rows) != 30:
        raise ValueError('Expected 30 distinct SceneBoard artifacts')
    return items


def sources(root):
    folder = root / 'applications/standard/hap/sceneboard'
    items = manifest()
    if {f.name for f in folder.glob('*.hap')} != {Path(p).name.removeprefix('SCB-') for p in items}:
        raise ValueError('SceneBoard artifact list changed')
    for path, sha in items.items():
        src = folder / Path(path).name.removeprefix('SCB-')
        if hashlib.sha256(src.read_bytes()).hexdigest() != sha:
            raise ValueError(f'Unexpected SceneBoard artifact: {src}')
        # If a repo checkout is available, check the committed LFS OID too.
        if (folder.parent / '.git').exists():
            blob = subprocess.check_output(['git', '-C', folder.parent, 'cat-file', 'blob',
                                            'HEAD:sceneboard/' + src.name])
            if blob.startswith(b'version https://git-lfs.github.com/spec/v1'):
                if ('oid sha256:' + sha).encode() not in blob.splitlines():
                    raise ValueError(f'SceneBoard LFS mismatch: {src}')
            elif hashlib.sha256(blob).hexdigest() != sha:
                raise ValueError(f'SceneBoard Git mismatch: {src}')
        yield path, src
    # LCD2 media player, updater, calculator and release SettingsData (preserves first-run OOBE).
    for rel, expected in {
        'com.ohos.ohcast/OHCast.hap': 'b12137666c61d4a02acb2439ba7e76b555eaa7d063f1bae5e4cf255d5790df59',
        'com.ohos.players/Players.hap': '25cddab06c45e9de2ba5d023aff69c15ed289973ea5270f5af03300e2750253a',
        'com.ohos.updateapp/UpdateApp.hap': 'e312a99278e820e4dd647940a930b909f04e77a534cad6f4a398b28c7731a0b6',
        'com.ohos.calculator/SCB-Calc_Demo.hap': '1c7c6e90ca29f79534d93d067691a0213c9960eadcbbfb6ec8ddb614df63d5d5',
        'com.ohos.settingsdata/SettingsData.hap': '642f8c4e9b53187421bc5023446cc0e085c0e85a779947a0a9abc4bfbc72109f',
    }.items():
        hap = Path(__file__).parent / 'lcd2' / Path(rel).name.removeprefix('SCB-')
        if hashlib.sha256(hap.read_bytes()).hexdigest() != expected:
            raise ValueError(f'Unexpected LCD2 module: {rel}')
        yield rel, hap
    overlay = Path(__file__).parent / 'recorder/TabletToggles.hap'
    if hashlib.sha256(overlay.read_bytes()).hexdigest() != '0aecb0a00111d3a8a02eae21ea06d5f07c53447fe93968070de9e8e85ba67bc1':
        raise ValueError('Unexpected tablet resource overlay')
    yield 'com.kaiquan.lcd2.toggles/TabletToggles.hap', overlay
    # The upstream SceneBoard directory has no dedicated keyboard.
    ime = Path(__file__).parent / 'ime/kikaInput.hap'
    if hashlib.sha256(ime.read_bytes()).hexdigest() != '40ee9f5515195aec6c7f2470b56fd23405d7e468f1df9d97943a97c2f4cece78':
        raise ValueError('Unexpected tablet keyboard')
    yield 'com.example.kikakeyboard/SCB-kikaInput.hap', ime


def configure_suite(directory):
    for file in ['install_list.json', 'install_list_permissions.json', 'install_list_capability.json']:
        path = directory / file
        data = json.loads(path.read_text())
        rows = data if isinstance(data, list) else data['install_list']
        rows[:] = [r for r in rows if r.get('bundleName') not in LEGACY and
                   r.get('app_dir') not in {'/system/app/' + d for d in LEGACY}]
        if file == 'install_list.json':
            dirs = {r['app_dir'] for r in rows}
            for name in sorted({p.split('/')[0] for p in manifest()} | NEW | {'Bluetooth', 'DHardware_UI', 'LocationDialog'}):
                dest = '/system/app/' + name
                if dest not in dirs:
                    rows.append({'app_dir': dest, 'removable': False})
        else:
            # Bind existing LCD2 grants only to the verified upstream Settings identity.
            settings, = [r for r in rows if r.get('bundleName') == 'com.ohos.settings']
            settings['app_signature'] = [SETTINGS]
        if file == 'install_list_capability.json':
            for bundle, fp in EXTENSIONS.items():
                row = next((a for a in rows if a.get('bundleName') == bundle), None)
                if row is None:
                    row = {'bundleName': bundle}
                    rows.append(row)
                row.update(app_signature=[fp], allowAppUsePrivilegeExtension=True)
            for bundle, fp in HIDE_DESKTOP.items():
                matches = [r for r in rows if r.get('bundleName') == bundle]
                if not matches:
                    matches.append({'bundleName': bundle})
                    rows.extend(matches)
                row, = matches
                if row.get('app_signature') and row['app_signature'] != [fp]:
                    raise ValueError('Unexpected desktop policy identity: ' + bundle)
                row.update(app_signature=[fp], allowAppDesktopIconHide=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=4) + '\n')
