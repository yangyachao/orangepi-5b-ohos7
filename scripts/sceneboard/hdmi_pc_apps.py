"""Sign and verify HDMI PC-mode source-built Browser and Calculator HAPs."""
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

APPS = {
    'browser': {
        'rel': 'com.ohos.browser/Browser.hap',
        'file': 'Browser.hap',
        'bundle': 'com.ohos.browser',
        'version_code': 10000002,
        'module': 'entry',
        'main_element': 'MainAbility',
        'abilities': {'MainAbility'},
        'base': lambda root: root / 'out/orangepi_5b/packages/phone/system/app/com.ohos.browser/Browser.hap',
    },
    'calculator': {
        'rel': 'com.ohos.calculator/SCB-Calc_Demo.hap',
        'file': 'SCB-Calc_Demo.hap',
        'bundle': 'com.ohos.calculator',
        'version_code': 180000118,
        'module': 'phone',
        'main_element': 'com.ohos.calculator.CalculatorAbility',
        'abilities': {'CalculatorAbility'},
        'base': lambda _root: Path(__file__).parent / 'lcd2/Calc_Demo.hap',
    },
    'keyboard': {
        'rel': 'com.example.kikakeyboard/SCB-kikaInput.hap',
        'file': 'SCB-kikaInput.hap',
        'bundle': 'com.example.kikakeyboard',
        'version_code': 1001014,
        'module': 'entry',
        'main_element': 'MainAbility',
        'abilities': set(),
        'extension_abilities': {'ServiceExtAbility'},
        'use_default_cert': True,
        'base': lambda _root: Path(__file__).parent / 'ime/kikaInput.hap',
    },
}

VERSION_OVERRIDES = {spec['bundle']: str(spec['version_code']) for spec in APPS.values()}


def manifest():
    rows = Path(__file__).with_name('hdmi_pc_apps.sha256').read_text().splitlines()
    digests = {name: sha for sha, name in (r.split() for r in rows if r.strip())}
    expected_names = {spec['file'] for spec in APPS.values()}
    if set(digests) != expected_names or len(rows) != len(expected_names):
        raise ValueError('Unexpected HDMI PC apps checksum manifest')
    return digests


def artifacts(root):
    """Return verified {system/app relpath: signed hap Path} for HDMI PC apps."""
    digests = manifest()
    out_dir = root / 'out/orangepi_5b/hdmi-sceneboard'
    result = {}
    for spec in APPS.values():
        hap = out_dir / spec['file']
        if hashlib.sha256(hap.read_bytes()).hexdigest() != digests[spec['file']]:
            raise ValueError(f'Unverified HDMI PC app build: {hap}')
        result[spec['rel']] = hap
    return result


def check_contents(app_key, candidate):
    spec = APPS[app_key]
    with ZipFile(candidate) as built:
        if len(set(built.namelist())) != len(built.namelist()) or built.testzip():
            raise ValueError(f'Invalid source-built HAP: {app_key}')
        for entry in ('ets/modules.abc', 'resources.index'):
            if not built.getinfo(entry).file_size:
                raise ValueError(f'Empty {app_key} entry: {entry}')
        meta = json.loads(built.read('module.json'))
        app, mod = meta['app'], meta['module']
        if app['bundleName'] != spec['bundle']:
            raise ValueError(f"Unexpected {app_key} bundleName: {app['bundleName']}")
        if app['versionCode'] != spec['version_code']:
            raise ValueError(f"Unexpected {app_key} versionCode: {app['versionCode']}")
        if mod['name'] != spec['module'] or mod['type'] != 'entry':
            raise ValueError(f"Unexpected {app_key} module metadata")
        if mod['mainElement'] != spec['main_element']:
            raise ValueError(f"Unexpected {app_key} mainElement: {mod['mainElement']}")
        if not {'default', 'tablet'}.issubset(set(mod.get('deviceTypes', []))):
            raise ValueError(f"Unexpected {app_key} deviceTypes: {mod.get('deviceTypes')}")
        abilities = {a['name'] for a in mod.get('abilities', [])}
        if abilities != spec['abilities']:
            raise ValueError(f'Unexpected {app_key} abilities: {abilities}')
        if 'extension_abilities' in spec:
            ext_abilities = {a['name'] for a in mod.get('extensionAbilities', [])}
            if ext_abilities != spec['extension_abilities']:
                raise ValueError(f'Unexpected {app_key} extensionAbilities: {ext_abilities}')


def sign(root, app_key, unsigned, dest):
    if dest.exists():
        raise FileExistsError(dest)
    check_contents(app_key, unsigned)
    base_hap = APPS[app_key]['base'](root)
    tools = root / 'developtools/hapsigner/dist'
    config = (root / 'build/ohos_var.gni').read_text()
    pw = [re.search(r'^' + key + r' = "([^"]+)"', config, re.M)[1] for key in
          ('default_hap_private_key_path', 'default_keystore_password')]

    def run(*args):
        proc = subprocess.run(['java', '-jar', tools / 'hap-sign-tool.jar', *args], capture_output=True)
        if proc.returncode:
            raise RuntimeError(f'{app_key} signing tool failed: {args[0]}')

    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        folder = Path(tmp)
        signed = folder / 'signed.hap'

        def verify(hap, label):
            cert, profile = folder / (label + '.cer'), folder / (label + '.p7b')
            run('verify-app', '-inFile', hap, '-outCertChain', cert, '-outProfile', profile)
            return cert.read_bytes(), profile.read_bytes()

        identity = verify(base_hap, 'base')
        if APPS[app_key].get('use_default_cert'):
            cert_file = tools / 'OpenHarmonyApplication.pem'
        else:
            chain = re.findall(rb'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----', identity[0], re.S)
            cert_file = folder / 'chain.pem'
            cert_file.write_bytes(b'\n'.join(reversed(chain)) + b'\n')
        run('sign-app', '-keyAlias', 'OpenHarmony Application Release', '-signAlg', 'SHA256withECDSA',
            '-mode', 'localSign', '-appCertFile', cert_file,
            '-profileFile', folder / 'base.p7b', '-inFile', unsigned, '-outFile', signed,
            '-keystoreFile', tools / 'OpenHarmony.p12', '-keyPwd', pw[0], '-keystorePwd', pw[1])
        if verify(signed, 'result') != identity:
            raise ValueError(f'{app_key} certificate chain or profile changed')
        with ZipFile(unsigned) as src, ZipFile(signed) as result:
            allowed = set(src.namelist()) | {'.pages.info'}
            if len(result.namelist()) != len(allowed) or set(result.namelist()) != allowed or any(
                    src.read(n) != result.read(n) for n in src.namelist()):
                raise ValueError(f'Signing changed {app_key} payload')
        signed.rename(dest)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('app', choices=sorted(APPS))
    parser.add_argument('unsigned', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    sign(args.root.resolve(), args.app, args.unsigned.resolve(), args.dest.resolve())
