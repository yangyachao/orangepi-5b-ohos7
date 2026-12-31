"""Validate Mali-G610 EGL SwapBuffers glFinish synchronization patch and HDMI-only gating."""
from pathlib import Path
import unittest


class EglSwapFinishTest(unittest.TestCase):
    def test_patch_synchronizes_all_swap_buffers_entry_points(self):
        repo = Path(__file__).resolve().parents[2]
        patch = (repo / 'patches/06_sceneboard/egl_swap_finish.patch').read_text()
        self.assertIn('frameworks/opengl_wrapper/src/EGL/egl_wrapper_display.cpp', patch)
        self.assertIn('static void FinishBeforeSwap(EglWrapperDispatchTablePtr table)', patch)
        self.assertIn('eglGetProcAddress("glFinish")', patch)
        # Must synchronize SwapBuffers, SwapBuffersWithDamageKHR, and SwapBuffersWithDamageEXT.
        self.assertEqual(patch.count('+        FinishBeforeSwap(table);'), 3)
        self.assertNotIn('debug.swap.buffer.with.damage', patch)

    def test_setup_applies_egl_swap_finish_patch(self):
        repo = Path(__file__).resolve().parents[2]
        setup = (repo / 'scripts/setup.sh').read_text()
        self.assertIn('apply_patch "foundation/graphic/graphic_2d" "$REPO_ROOT/patches/06_sceneboard/egl_swap_finish.patch"', setup)

    def test_compose_and_readback_gate_libegl_to_hdmi_only(self):
        here = Path(__file__).parent
        lcd2_files = (here / 'lcd2_files.txt').read_text().splitlines()
        self.assertNotIn('/system/lib64/platformsdk/libEGL.so', lcd2_files)
        compose = (here / 'compose_lcd2.py').read_text()
        readback = (here / 'readback.py').read_text()
        self.assertIn("'/system/lib64/platformsdk/libEGL.so'", compose)
        self.assertIn("rebuilt['libEGL.so'] = 'graphic/graphic_2d'", compose)
        self.assertIn("extract('lib64/platformsdk/libEGL.so')", readback)


if __name__ == '__main__':
    unittest.main()
