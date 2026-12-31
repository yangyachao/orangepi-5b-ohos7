from pathlib import Path
import json
import unittest
import zipfile

REPO = Path(__file__).resolve().parents[2]


class HdmiBootAssetsTest(unittest.TestCase):
    def test_bootpic_hdmi_is_native_2560_lossless(self):
        zp = REPO / 'prebuilt/graphic/bootpic_hdmi.zip'
        self.assertTrue(zp.is_file())
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            self.assertIn('config.json', names)
            cfg = json.loads(zf.read('config.json').decode('utf-8'))
            self.assertEqual(cfg.get('FrameRate'), 30)
            frames = sorted(n for n in names if n != 'config.json' and not n.endswith('/'))
            self.assertGreaterEqual(len(frames), 300)
            # Every entry must be stored uncompressed for fast boot preload
            for info in zf.infolist():
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            # Verify first frame is 2560x2560 (WebP VP8L lossless or PNG)
            data = zf.read(frames[0])
            if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
                self.assertEqual(data[12:16], b'VP8L', 'HDMI boot frames must be lossless VP8L WebP')
                bits = int.from_bytes(data[21:25], 'little')
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
                self.assertEqual((w, h), (2560, 2560))
            elif data[:8] == b'\x89PNG\r\n\x1a\n':
                w = int.from_bytes(data[16:20], 'big')
                h = int.from_bytes(data[20:24], 'big')
                self.assertEqual((w, h), (2560, 2560))
            else:
                self.fail('bootpic_hdmi.zip must use lossless WebP (VP8L) or PNG frames')

    def test_bootpic_lcd2_is_native_800_lossless(self):
        zp = REPO / 'overlays/lcd2/bootpic.zip'
        self.assertTrue(zp.is_file())
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            self.assertIn('config.json', names)
            cfg = json.loads(zf.read('config.json').decode('utf-8'))
            self.assertEqual(cfg.get('FrameRate'), 30)
            frames = sorted(n for n in names if n != 'config.json' and not n.endswith('/'))
            self.assertGreaterEqual(len(frames), 300)
            for info in zf.infolist():
                self.assertEqual(info.compress_type, zipfile.ZIP_STORED)
            data = zf.read(frames[0])
            self.assertEqual(data[:4], b'RIFF')
            self.assertEqual(data[8:12], b'WEBP')
            self.assertEqual(data[12:16], b'VP8L', 'LCD2 boot frames must be lossless VP8L WebP')
            bits = int.from_bytes(data[21:25], 'little')
            w = (bits & 0x3FFF) + 1
            h = ((bits >> 14) & 0x3FFF) + 1
            self.assertEqual((w, h), (800, 800))

    def test_early_boot_ring_unifies_4k_logo_and_ring_for_landscape_and_portrait(self):
        src = (REPO / 'scripts/early_boot_ring/early_boot_ring.c').read_text()
        hdr4k = (REPO / 'scripts/early_boot_ring/early_boot_logo_4k.h').read_text()
        setup = (REPO / 'scripts/setup.sh').read_text()
        self.assertIn('#include "early_boot_logo_4k.h"', src)
        self.assertIn('LOGO4K_SQ_SIZE', src)
        self.assertIn('if (portrait)', src)
        self.assertIn('sample_area', src)
        self.assertIn('cap_cov', src)
        self.assertNotIn('if (!portrait)', src)
        self.assertIn('#define LOGO4K_SQ_SIZE 2560', hdr4k)
        self.assertIn('early_boot_logo_4k.h', setup)


if __name__ == '__main__':
    unittest.main()
