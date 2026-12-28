"""Run with SCB_HAP pointing to the pinned upstream SceneBoard.hap."""
import hashlib
import os
import unittest
from zipfile import ZipFile

import panel_layout


class PanelLayoutTest(unittest.TestCase):
    def test_unknown_input_rejected(self):
        with self.assertRaises(ValueError):
            panel_layout.patch(b'not the verified release')

    @unittest.skipUnless(os.getenv('SCB_HAP'), 'needs original OH7 SceneBoard.hap')
    def test_verified_tablet_layout(self):
        with ZipFile(os.environ['SCB_HAP']) as hap:
            original = hap.read(panel_layout.ENTRY)
        fixed = panel_layout.patch(original)
        self.assertEqual(len(original), len(fixed))
        # Both grouping and the renderer choice are required. The first
        # grouping-only attempt clipped Bluetooth beyond the right edge.
        self.assertEqual(hashlib.sha256(fixed).hexdigest(),
                         'cdb2dfbcbc32800fda4832675874b32eee24e309422ca84b8a22f07cf72fa23d')
        self.assertEqual(original[panel_layout.PACK:0xbd5f83], fixed[panel_layout.PACK:0xbd5f83])
        self.assertEqual(original[0xbd5f95:], fixed[0xbd5f95:])
        with self.assertRaises(ValueError):
            panel_layout.patch(fixed)
