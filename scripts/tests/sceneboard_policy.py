"""Run with python3 scripts/tests/sceneboard_policy.py."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'sceneboard'))
from preinstall import POLICY, check_policy


class TestPolicy(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.base = Path(directory.name)
        for name in POLICY:
            existing = [{'bundleName': 'other', 'app_dir': '/system/app/other'}]
            data = existing if 'permissions' in name else {'install_list': existing}
            (self.base / name).write_text(json.dumps(data))

    def snapshot(self):
        return {p.name: p.read_bytes() for p in self.base.iterdir()}

    def test_repeat(self):
        with self.assertRaises(ValueError):
            check_policy(self.base)
        check_policy(self.base, apply=True)
        before = self.snapshot()
        check_policy(self.base, apply=True)
        check_policy(self.base)
        self.assertEqual(self.snapshot(), before)
        for data in before.values():
            self.assertIn(b'/system/app/other', data)

    def test_conflict_before_writes(self):
        path = self.base / 'install_list_permissions.json'
        policy = POLICY[path.name]
        for rows in ([dict(policy, app_signature=['wrong'])], [policy, policy]):
            path.write_text(json.dumps(rows))
            before = self.snapshot()
            with self.assertRaises(ValueError):
                check_policy(self.base, apply=True)
            self.assertEqual(self.snapshot(), before)


if __name__ == '__main__':
    unittest.main()
