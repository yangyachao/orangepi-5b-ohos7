import json
import unittest

import node_probe_policy as probe


BASE = ('persist.sys.abilityms.multi_process_model = false\n'
        'const.sys.abilityms.allow_child_process_in_multi_process_feature_app = false\n'
        'const.max_native_child_process = 0\n')


class NodeProbePolicyTest(unittest.TestCase):
    def test_limited_policy(self):
        files = probe.policy(BASE, probe.PROBE_ID)
        params, allow = files['appfwk.para'], files[probe.ALLOW_FILE]
        self.assertEqual(params, BASE.replace(' = 0', ' = 1'))
        self.assertEqual(json.loads(allow), {'allowNativeChildProcessApps': [{'identifier': probe.PROBE_ID}]})
        probe.check(params, allow)
        for text, acl in [(BASE, allow), (params, allow.replace(probe.PROBE_ID, '')),
                          (params.replace('false', 'true'), allow)]:
            with self.assertRaises(ValueError):
                probe.check(text, acl)

    def test_main_only(self):
        files = probe.policy(BASE, probe.MAIN_ID)
        params, allow = files['appfwk.para'], files[probe.ALLOW_FILE]
        self.assertEqual(json.loads(allow)['allowNativeChildProcessApps'], [{'identifier': 'com.yangyachao.rscode'}])
        probe.check(params, allow, probe.MAIN_ID)
        with self.assertRaises(ValueError):
            probe.check(params, allow, probe.PROBE_ID)

    def test_reject_unknown_state(self):
        for original in ('', BASE * 2, BASE.replace('false', 'true'), BASE.replace('0', '5')):
            with self.assertRaises(ValueError):
                probe.policy(original, probe.PROBE_ID)
        for identifier in ('', 'com.example.rscode.nodeprobe', 'other'):
            with self.assertRaises(ValueError):
                probe.policy(BASE, identifier)
