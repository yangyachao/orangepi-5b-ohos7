"""Opt-in policy for the HDMI development board's signed RSCode Node probe."""
import json
import re
from pathlib import Path

PROBE_ID = 'e9b464ba98044ad99a14335d887541b7'
MAIN_ID = 'com.yangyachao.rscode'
ALLOW_FILE = 'allow_native_child_process_apps.json'


def add_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--node-probe', dest='node_id', action='store_const', const=PROBE_ID,
                       help='HDMI development only: standalone Node Probe')
    group.add_argument('--rscode-node', dest='node_id', action='store_const', const=MAIN_ID,
                       help='HDMI development only: signed RSCode Workbench')


def policy(original, identifier):
    if identifier not in (PROBE_ID, MAIN_ID):
        raise ValueError('Unexpected Node Probe signature identifier')
    values = {
        'persist.sys.abilityms.multi_process_model': 'false',
        'const.sys.abilityms.allow_child_process_in_multi_process_feature_app': 'false',
        'const.max_native_child_process': '0',
    }
    for key, expected in values.items():
        if re.findall(r'(?m)^[ \t]*' + re.escape(key) + r'[ \t]*=[ \t]*([^\n]*)', original) != [expected]:
            raise ValueError('Unexpected or duplicate parameter: ' + key)
    params = re.sub(r'(?m)^([ \t]*const\.max_native_child_process[ \t]*=[ \t]*)0$', r'\g<1>1', original)
    allow = {'allowNativeChildProcessApps': [{'identifier': identifier}]}
    return {'appfwk.para': params, ALLOW_FILE: json.dumps(allow, indent=2) + '\n'}


def check(params, allow, identifier=PROBE_ID):
    original = re.sub(r'(?m)^([ \t]*const\.max_native_child_process[ \t]*=[ \t]*)1$', r'\g<1>0', params)
    expected = policy(original, identifier)
    if params != expected['appfwk.para'] or allow != expected[ALLOW_FILE]:
        raise ValueError('Node Probe policy readback mismatch')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original', type=Path)
    parser.add_argument('identifier')
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    files = policy(args.original.read_text(), args.identifier)
    args.dest.mkdir()
    for name, data in files.items():
        (args.dest / name).write_text(data)
