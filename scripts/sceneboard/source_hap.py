"""Sign source-built LCD2 SceneBoard without modifying its executable or resources."""
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

HAP_SHA = 'cffcc5ebc3ee4d587d5566c875900b2598c1486a690d24cbe05a2f04387db786'


def artifact(root, *, hdmi=False):
    """Use the locally signed release, never a stale fallback from the HAP tree."""
    profile = 'hdmi' if hdmi else 'lcd2'
    hap = root / f'out/orangepi_5b/{profile}-sceneboard/SceneBoard.hap'
    expected = Path(__file__).with_name('hdmi_hap.sha256' if hdmi else 'source_hap.sha256').read_text().split()[0]
    if hashlib.sha256(hap.read_bytes()).hexdigest() != expected:
        raise ValueError(f'Unverified SceneBoard build: {hap}')
    return hap


HDMI_PAD_EXTS = {
    'ExtendedScreenDialogAbility',
    'IntentServiceExtAbility',
    'SoundPermissionAbility',
    'WallpaperComponentExtAbility',
}
HDMI_PAD_PERMS_ADD = {
    'ohos.permission.CLEAR_RECYCLEBIN',
    'ohos.permission.CLOUDFILE_SYNC',
    'ohos.permission.FILE_ACCESS_MANAGER',
    'ohos.permission.GET_DEFAULT_APPLICATION',
    'ohos.permission.MANAGE_ACCESSORY',
    'ohos.permission.MANAGE_SYSTEM_AUDIO_EFFECTS',
    'ohos.permission.MOUNT_UNMOUNT_MANAGER',
    'ohos.permission.PRINT',
    'ohos.permission.PROCESS_FILE_COPY_PASTE',
    'ohos.permission.READ_IMAGEVIDEO',
    'ohos.permission.SECURE_PASTE',
    'ohos.permission.SET_SUPER_PRIVACY',
}
HDMI_PAD_PERMS_DROP = {
    'ohos.permission.DETECT_GESTURE',
    'ohos.permission.GET_BLUETOOTH_LOCAL_MAC',
    'ohos.permission.GET_BLUETOOTH_PEERS_MAC',
}
HDMI_PAD_DEFINE_DROP = {'ohos.permission.DETECT_GESTURE'}


def check_contents(original, candidate, *, hdmi=False):
    with ZipFile(original) as base, ZipFile(candidate) as built:
        if len(set(built.namelist())) != len(built.namelist()) or built.testzip():
            raise ValueError('Invalid source-built HAP')
        for entry in ('ets/modules.abc', 'resources.index'):
            if not built.getinfo(entry).file_size:
                raise ValueError('Empty SceneBoard entry: ' + entry)
        before, after = [json.loads(z.read('module.json')) for z in (base, built)]
        for section, keys in (
            ('app', ('bundleName', 'versionCode', 'versionName', 'minAPIVersion', 'targetAPIVersion', 'apiReleaseType', 'debug')),
            ('module', ('name', 'type', 'mainElement', 'deviceTypes')),
        ):
            for key in keys:
                if before[section][key] != after[section][key]:
                    raise ValueError('Unexpected SceneBoard ' + key)
        for key in ('abilities', 'extensionAbilities'):
            names = [{item['name'] for item in m['module'].get(key, [])} for m in (before, after)]
            expected = names[0] | (HDMI_PAD_EXTS if (hdmi and key == 'extensionAbilities') else set())
            if names[1] != expected:
                raise ValueError(f'Unexpected {key}: {names[1] ^ expected}')
        if hdmi:
            req = [{item['name'] for item in m['module'].get('requestPermissions', [])} for m in (before, after)]
            if req[1] != (req[0] - HDMI_PAD_PERMS_DROP) | HDMI_PAD_PERMS_ADD:
                raise ValueError('SceneBoard permission metadata changed: requestPermissions')
            defs = [{item['name'] for item in m['module'].get('definePermissions', [])} for m in (before, after)]
            if defs[1] != defs[0] - HDMI_PAD_DEFINE_DROP:
                raise ValueError('SceneBoard permission metadata changed: definePermissions')
        else:
            for key in ('requestPermissions', 'definePermissions'):
                if before['module'].get(key) != after['module'].get(key):
                    raise ValueError('SceneBoard permission metadata changed: ' + key)
        for lib in base.namelist():
            if lib.endswith('.so') and (lib not in built.namelist() or not built.getinfo(lib).file_size):
                raise ValueError('Missing native library: ' + lib)


def build(root, unsigned, dest, *, hdmi=False):
    if dest.exists():
        raise FileExistsError(dest)
    original = root / 'applications/standard/hap/sceneboard/SceneBoard.hap'
    if hashlib.sha256(original.read_bytes()).hexdigest() != HAP_SHA:
        raise ValueError('Not the pinned upstream SceneBoard package')
    check_contents(original, unsigned, hdmi=hdmi)
    tools = root / 'developtools/hapsigner/dist'
    config = (root / 'build/ohos_var.gni').read_text()
    pw = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
          ('default_hap_private_key_path', 'default_keystore_password')]

    def run(*args):
        proc = subprocess.run(['java', '-jar', tools / 'hap-sign-tool.jar', *args], capture_output=True)
        if proc.returncode:
            raise RuntimeError('SceneBoard signing tool failed: ' + args[0])

    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        signed = folder / 'signed.hap'
        def verify(hap, label):
            cert, profile = folder / (label + '.cer'), folder / (label + '.p7b')
            run('verify-app', '-inFile', hap, '-outCertChain', cert, '-outProfile', profile)
            return cert.read_bytes(), profile.read_bytes()

        identity = verify(original, 'base')
        # The board kit supplies the matching key, but its default certificate
        # is a different issuance. The signer expects CA first, leaf last.
        chain = re.findall(rb'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', identity[0], re.S)
        (folder / 'chain.pem').write_bytes(b'\n'.join(reversed(chain)) + b'\n')
        run('sign-app', '-keyAlias', 'OpenHarmony Application Release', '-signAlg', 'SHA256withECDSA',
            '-mode', 'localSign', '-appCertFile', folder / 'chain.pem',
            '-profileFile', folder / 'base.p7b', '-inFile', unsigned, '-outFile', signed,
            '-keystoreFile', tools / 'OpenHarmony.p12', '-keyPwd', pw[0], '-keystorePwd', pw[1])
        if verify(signed, 'result') != identity:
            raise ValueError('SceneBoard certificate chain or profile changed')
        with ZipFile(unsigned) as src, ZipFile(signed) as result:
            # hap-sign-tool adds the page alignment index, never changes input files.
            allowed = set(src.namelist()) | {'.pages.info'}
            if len(result.namelist()) != len(allowed) or set(result.namelist()) != allowed or any(
                    src.read(n) != result.read(n) for n in src.namelist()):
                raise ValueError('Signing changed SceneBoard payload')
        signed.rename(dest)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('unsigned', type=Path)
    parser.add_argument('dest', type=Path)
    parser.add_argument('--hdmi', action='store_true', help='validate product/pad dual-mode HDMI PC SceneBoard')
    args = parser.parse_args()
    build(args.root.resolve(), args.unsigned.resolve(), args.dest.resolve(), hdmi=args.hdmi)
