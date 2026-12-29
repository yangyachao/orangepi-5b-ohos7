"""Sign the locally built OHCast release using the board's development identities."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

root, hap, dest = map(Path, sys.argv[1:])
tools = root / 'developtools/hapsigner/dist'
config = (root / 'build/ohos_var.gni').read_text()
pw = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
      ('default_hap_private_key_path', 'default_keystore_password')]


def run(action, *args):
    cmd = ['java', '-jar', tools / 'hap-sign-tool.jar', action, *args]
    if action.startswith('sign-'):
        cmd += ['-mode', 'localSign', '-signAlg', 'SHA256withECDSA', '-keystoreFile',
                tools / 'OpenHarmony.p12', '-keyPwd', pw[0], '-keystorePwd', pw[1]]
    if subprocess.run(cmd, capture_output=True).returncode:
        raise RuntimeError(action + ' failed')


with zipfile.ZipFile(hap) as archive:
    manifest = json.loads(archive.read('module.json'))
if manifest['app']['bundleName'] != 'com.ohos.ohcast':
    raise ValueError('Unexpected application')
profile = json.loads((tools / 'UnsgnedReleasedProfileTemplate.json').read_text())
profile['validity']['not-after'] = 1897884897
info = profile['bundle-info']
info.update({'bundle-name': 'com.ohos.ohcast', 'apl': 'system_core', 'app-feature': 'hos_system_app'})
chain = tools / 'OpenHarmonyApplication.pem'
info['distribution-certificate'] = re.findall('-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',
                                              chain.read_text(), re.S)[-1] + '\n'
profile['acls']['allowed-acls'] = ['ohos.permission.' + name for name in (
    'ACCESS_CAST_ENGINE_MIRROR', 'CAPTURE_SCREEN', 'GET_WIFI_INFO', 'SET_WIFI_INFO',
    'GET_WIFI_PEERS_MAC', 'GET_BUNDLE_INFO')]
with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
    folder = Path(tmp)
    src, signed, result = folder / 'profile.json', folder / 'profile.p7b', folder / 'signed.hap'
    src.write_text(json.dumps(profile))
    run('sign-profile', '-keyAlias', 'OpenHarmony Application Profile Release',
        '-profileCertFile', tools / 'OpenHarmonyProfileRelease.pem', '-inFile', src, '-outFile', signed)
    run('sign-app', '-keyAlias', 'OpenHarmony Application Release', '-appCertFile', chain,
        '-profileFile', signed, '-inFile', hap, '-outFile', result)
    run('verify-app', '-inFile', result, '-outCertChain', folder / 'cert.cer',
        '-outProfile', folder / 'verified.p7b')
    result.replace(dest)
