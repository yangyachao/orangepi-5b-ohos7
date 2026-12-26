"""Orange Pi policy for the four matching OpenHarmony SceneBoard modules."""
import json

BUNDLE = 'com.ohos.sceneboard'
FINGERPRINT = '8E93863FC32EE238060BF69A9B37E2608FFFB21F93C862DD511CBAC9F30024B5'
PERMISSIONS = ['ohos.permission.' + p for p in (
    'SYSTEM_FLOAT_WINDOW', 'INPUT_MONITORING', 'READ_IMAGEVIDEO',
    'ACCESS_BLUETOOTH', 'GET_INSTALLED_BUNDLE_LIST')]
POLICY = {
    'install_list.json': {'app_dir': '/system/app/SceneBoard', 'removable': False},
    'install_list_capability.json': {
        'bundleName': BUNDLE, 'app_signature': [FINGERPRINT],
        'allowAppUsePrivilegeExtension': True, 'allowAppRunWhenDeviceFirstLocked': True},
    'install_list_permissions.json': {
        'bundleName': BUNDLE, 'app_signature': [FINGERPRINT],
        'permissions': [{'name': p, 'userCancellable': False} for p in PERMISSIONS]},
}


def check_policy(directory, apply=False):
    pending = {}
    for filename, expected in POLICY.items():
        path = directory / filename
        data = json.loads(path.read_text())
        rows = data if isinstance(data, list) else data['install_list']
        key = 'app_dir' if 'app_dir' in expected else 'bundleName'
        matches = [r for r in rows if r.get(key) == expected[key]]
        if not matches and apply:
            rows.append(expected)
            pending[path] = json.dumps(data, ensure_ascii=False, indent=4) + '\n'
        elif matches != [expected]:
            raise ValueError(f'Missing, conflicting or duplicate SceneBoard policy in {path}')
    for path, content in pending.items():
        path.write_text(content)
