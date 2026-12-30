"""Compare first-run and post-reboot launcher coordinates. No database writes."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess

from workspace import defaults

DB = '/data/app/el1/100/database/com.ohos.sceneboard/phone_sceneboard/rdb/Launcher.db'
QUERY = ('SELECT bundle_name,module_name,ability_name,container,coalesce(page_index,0),column,row,type_id,coalesce(shortcut_id,\'\') '
         'FROM gridlayout_info WHERE type_id IN (0,7) AND screen_id=0 ORDER BY container,page_index,row,column')


def capture(target):
    def shell(command):
        return subprocess.check_output([os.getenv('HDC', 'hdc'), '-t', target, 'shell', command],
                                       text=True, timeout=20).strip()
    boot = shell('cat /proc/sys/kernel/random/boot_id')
    version = shell('param get const.product.incremental.version')
    rows = []
    for line in shell(f'sqlite3 -readonly {DB} "{QUERY};"').splitlines():
        bundle, module, ability, *coords = line.split('|')
        if len(coords) != 6:
            raise ValueError(line)
        rows.append([bundle, module, ability, *map(int, coords[:5]), coords[5]])
    if not rows or len(boot) != 36 or not version.startswith('opi5b.'):
        raise ValueError('Cannot verify launcher or boot identity')
    return dict(boot=boot, version=version, rows=rows)


def check(data, previous=None):
    rows = data['rows']
    errors = []
    cells = Counter(tuple(r[3:7]) for r in rows)
    for cell, count in cells.items():
        if count > 1:
            errors.append(f'Overlap {cell}')
    hidden = {'com.ohos.locationdialog', 'com.ohos.bluetooth', 'com.ohos.screenrecorder'}
    hdmi = '-hdmi-' in data['version']
    if hdmi:
        hidden.add('com.ohos.smartperf')
    for row in rows:
        if row[0] in hidden:
            errors.append(f'Unexpected standalone dialog {row[0]}')
    expected = defaults(hdmi=hdmi)['hw_launcher_default_workspace.json']['layoutInfo']
    for item in expected:
        key = [item[k] for k in ('bundleName', 'moduleName', 'abilityName')]
        matches = [r for r in rows if r[:3] == key and r[7] == 0]
        if len(matches) != 1 or matches[0][3] != item['container']:
            errors.append(f'Unexpected entry {key}: {matches}')
        elif matches[0][4:7] != [item.get('page', 0), item['column'], item.get('row', 0)]:
            errors.append(f'Unexpected default coordinates for {key}')
    contacts = [r for r in rows if r[0] == 'com.ohos.contacts' and r[7:] == [7, 'shortcut_id_01']]
    if len(contacts) != 1:
        errors.append('Expected exactly one Contacts shortcut')
    if previous:
        if previous['boot'] == data['boot'] or previous['version'] != data['version']:
            errors.append('Expected different boots of the same firmware')
        if sorted(previous['rows']) != sorted(rows):
            errors.append('Launcher entries or coordinates changed')
    return errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('output', type=Path)
    parser.add_argument('--before', type=Path)
    args = parser.parse_args()
    data = capture(args.target)
    previous = json.loads(args.before.read_text()) if args.before else None
    with args.output.open('x') as out:
        json.dump(data, out, indent=2)
    errors = check(data, previous)
    print(len(data['rows']), 'launcher entries,', len(errors), 'errors')
    if errors:
        raise SystemExit('\n'.join(errors))
