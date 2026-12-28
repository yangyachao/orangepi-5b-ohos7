"""Open regular launcher entries on an unlocked LCD2 and keep local evidence for inspection."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import time
import uuid

from suite import VERSION
from workspace import DESKTOP, DOCK


def check(target, output, apps):
    hdc = [os.environ.get('HDC', 'hdc'), '-t', target]

    def call(*args):
        result = subprocess.check_output([*hdc, *args], text=True, timeout=25).strip()
        if '[Fail]' in result:
            raise RuntimeError(result)
        return result

    def shell(command):
        return call('shell', command)

    if shell('param get const.product.incremental.version') != VERSION:
        raise RuntimeError('Unexpected target firmware')
    output.mkdir(exist_ok=False)
    remote = '/data/local/tmp/' + uuid.uuid4().hex + '.jpeg'
    failures = []
    for app, module, ability in apps:
        bundle = 'com.ohos.' + app
        result = shell(f'aa start -b {bundle} -a {ability} -m {module}')
        time.sleep(2)
        windows = shell('hidumper -s WindowManagerService -a "-a"')
        pids = shell('pidof ' + bundle).split()
        focus = re.search(r'Focus window: (\d+)', windows)
        active = next((row for row in map(str.split, windows.splitlines())
                       if focus and len(row) > 4 and row[3] == focus[1]), None)
        (output / (app + '.log')).write_text(result + '\n' + windows)
        try:
            capture = shell('snapshot_display -f ' + remote)
            dest = output / (app + '.jpeg')
            if 'success:' not in capture:
                raise RuntimeError(capture)
            call('file', 'recv', remote, str(dest))
            if not dest.is_file() or dest.stat().st_size == 0:
                raise RuntimeError('Screenshot missing')
        finally:
            shell('rm ' + remote)
            shell('uitest uiInput swipe 638 796 638 350 1200')
        if 'start ability successfully.' not in result or not active or active[2] not in pids:
            failures.append(app)
        print(app, 'inspect' if app in failures else 'focused', flush=True)
        time.sleep(0.6)
    if failures:
        raise SystemExit('Inspect logs and screenshots for ' + ', '.join(failures))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('output', type=Path)
    parser.add_argument('apps', nargs='*', help='optional subset of app names')
    args = parser.parse_args()
    candidates = [a for a in DOCK + DESKTOP if a[0] != 'emergencycommunication']
    if set(args.apps) - {a[0] for a in candidates}:
        parser.error('Unknown or excluded launcher entry')
    check(args.target, args.output, [a for a in candidates if not args.apps or a[0] in args.apps])
