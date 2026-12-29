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
                         '7c0e77637b5dd5885ef843251ac3b206ff7ab27dd36bd27c01f813c1263b3c19')
        self.assertEqual(original[panel_layout.PACK:0xbd5f83], fixed[panel_layout.PACK:0xbd5f83])
        self.assertEqual(original[0xbd5f95:0xf0a3d4], fixed[0xbd5f95:0xf0a3d4])
        self.assertEqual(original[0xf0a412:0x1460210], fixed[0xf0a412:0x1460210])
        self.assertEqual(original[0x1460258:0x186a916], fixed[0x1460258:0x186a916])
        self.assertEqual(original[0x186a920:0x186a944], fixed[0x186a920:0x186a944])
        self.assertEqual(original[0x186a946:0x18ae1fc], fixed[0x186a946:0x18ae1fc])
        self.assertEqual(original[0x18ae1fe:0x18ae9b2], fixed[0x18ae1fe:0x18ae9b2])
        self.assertEqual(original[0x18ae9b4:], fixed[0x18ae9b4:])
        with self.assertRaises(ValueError):
            panel_layout.patch(fixed)
