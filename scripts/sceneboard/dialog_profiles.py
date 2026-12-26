"""Create development-board provisioning profiles for the two OS dialogs before Ninja."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

# Only permissions requested by the corresponding dialog on this branch.
DIALOGS = {
    'com.ohos.vpndialog': (
        'foundation/communication/netmanager_ext/frameworks/vpn_dialog/dialog_ui/signature/vpndialog.p7b',
        ['GET_BUNDLE_INFO_PRIVILEGED', 'MANAGE_SECURE_SETTINGS', 'GET_RUNNING_INFO', 'SYSTEM_FLOAT_WINDOW']),
    'com.ohos.locationdialog': (
        'base/location/location/services/location_ui/signature/locationdialog.p7b',
        ['SET_WIFI_CONFIG', 'PUBLISH_LOCATION_EVENT', 'INTERACT_ACROSS_LOCAL_ACCOUNTS']),
}


def prepare(root):
    tools = root / 'developtools/hapsigner/dist'
    config = (root / 'build/ohos_var.gni').read_text()
    passwords = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
                 ('default_hap_private_key_path', 'default_keystore_password')]
    chain = (tools / 'OpenHarmonyApplication.pem').read_text()
    cert = re.findall('-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', chain, re.S)[-1]
    for bundle, (relative, permissions) in DIALOGS.items():
        dest = root / relative
        profile = json.loads(subprocess.check_output(
            ['openssl', 'cms', '-verify', '-inform', 'DER', '-in', dest, '-noverify']))
        original = json.dumps(profile, sort_keys=True)
        if profile['bundle-info']['bundle-name'] != bundle or profile['bundle-info']['apl'] != 'normal':
            raise ValueError(relative)
        profile['bundle-info']['distribution-certificate'] = cert + '\n'
        profile['acls']['allowed-acls'] = ['ohos.permission.' + name for name in permissions]
        profile['validity']['not-after'] = 1897884897
        if original == json.dumps(profile, sort_keys=True):
            continue
        with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
            src, out = Path(tmp) / 'profile.json', Path(tmp) / 'profile.p7b'
            src.write_text(json.dumps(profile))
            result = subprocess.run(['java', '-jar', tools / 'hap-sign-tool.jar', 'sign-profile',
                '-keyAlias', 'OpenHarmony Application Profile Release', '-signAlg', 'SHA256withECDSA',
                '-mode', 'localSign', '-profileCertFile', tools / 'OpenHarmonyProfileRelease.pem',
                '-inFile', src, '-keystoreFile', tools / 'OpenHarmony.p12', '-outFile', out,
                '-keyPwd', passwords[0], '-keystorePwd', passwords[1]], capture_output=True)
            if result.returncode:
                raise RuntimeError('Development profile generation failed for ' + bundle)
            out.replace(dest)


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve())
