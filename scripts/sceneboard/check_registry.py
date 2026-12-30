"""Read the active registration of every preinstalled LCD2 HAP over HDC."""
import json
import zipfile
import os
from pathlib import Path
import re
import subprocess
import sys


def inspect(target, names):
    if not all(re.fullmatch(r'[a-zA-Z0-9_.]+', name) for name in names):
        raise ValueError('Invalid name in the installation manifest')
    command = ('for b in ' + ' '.join(sorted(names)) + '; do echo "BUNDLE $b"; '
               'bm dump -n "$b" | grep -E \'^    "(versionCode|isPreInstallApp)"|"(fingerprint|hapPath)"\' | sort -u; done')
    result = subprocess.check_output([os.getenv('HDC', 'hdc'), '-t', target, 'shell', command],
                                     text=True, timeout=120)
    return result


def verify(data, manifest):
    bundles = {}
    for block in data.split('BUNDLE ')[1:]:
        bundle, _, body = block.partition('\n')
        bundles[bundle.strip()] = body
    failures = []
    for bundle, version, path, cert in manifest:
        body = bundles.get(bundle, '')
        checks = {'path': f'"{path}"' in body, 'fingerprint': f'"{cert}"' in body,
                  'version': re.search(r'"versionCode":\s*' + re.escape(version) + r'\b', body),
                  'preinstall': '"isPreInstallApp": true' in body}
        failed = [key for key, ok in checks.items() if not ok]
        if failed:
            failures.append((path, failed))
    return failures


def manifest(*, hdmi=False):
    rows = [s.split() for s in Path(__file__).with_name('installed_lcd2.txt').read_text().splitlines()]
    if len(rows) != 70 or len({r[0] for r in rows}) != 64 or len({r[2] for r in rows}) != len(rows):
        raise ValueError('Unexpected LCD2 registry manifest')
    if hdmi:
        from hdmi_pc_apps import VERSION_OVERRIDES
        rows = [[b, VERSION_OVERRIDES.get(b, v), p, c] for b, v, p, c in rows if b != "com.ohos.smartperf"]
    for bundle, version, path, cert in rows:
        if not re.fullmatch(r'/system/app/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+[.]hap', path) or '..' in path:
            raise ValueError('Unexpected HAP path: ' + path)
    return rows


def verify_image(extract, *, hdmi=False):
    """Check packaged identity before flash. Active registration still needs HDC."""
    rows = manifest(hdmi=hdmi)
    for bundle, version, path, _ in rows:
        with zipfile.ZipFile(extract(path.removeprefix('/system/'))) as hap:
            if 'module.json' in hap.namelist():
                app = json.loads(hap.read('module.json'))['app']
                code = app['versionCode']
            else:
                app = json.loads(hap.read('config.json'))['app']
                code = app['version']['code']
        if (app['bundleName'], str(code)) != (bundle, version):
            raise ValueError(f"{path}: expected {bundle} {version}, got {app['bundleName']} {code}")
    print(f'Image: {len(rows)} HAP paths, names and versions matched')


if __name__ == '__main__':
    rows = manifest(hdmi="--hdmi" in sys.argv[2:])
    names = {r[0] for r in rows}
    errors = verify(inspect(sys.argv[1], names), rows)
    for path, failed in errors:
        print(path, ', '.join(failed))
    print(f'{len(rows) - len(errors)}/{len(rows)} modules matched in {len(names)} bundles')
    sys.exit(bool(errors))
