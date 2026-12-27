"""Read the active registration of every preinstalled LCD2 HAP over HDC."""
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


if __name__ == '__main__':
    rows = [s.split() for s in Path(__file__).with_name('installed_lcd2.txt').read_text().splitlines()]
    names = {r[0] for r in rows}
    if len(rows) != 69 or len(names) != 63 or len({r[2] for r in rows}) != len(rows):
        sys.exit('Unexpected LCD2 registry manifest')
    errors = verify(inspect(sys.argv[1], names), rows)
    for path, failed in errors:
        print(path, ', '.join(failed))
    print(f'{len(rows) - len(errors)}/{len(rows)} modules matched in {len(names)} bundles')
    sys.exit(bool(errors))
