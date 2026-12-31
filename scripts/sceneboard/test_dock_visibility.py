"""Validate HDMI PC dock auto-hide fix and unlock recovery in hdmi_pc.patch."""
from pathlib import Path
import unittest


class DockVisibilityTest(unittest.TestCase):
    def test_hdmi_pc_patch_disables_hardcoded_auto_hide_and_recovers_on_unlock(self):
        repo = Path(__file__).resolve().parents[2]
        patch_src = (repo / 'patches/06_sceneboard/hdmi_pc.patch').read_text()

        self.assertIn('feature/smartdock/pcsmartdock/src/main/ets/default/manager/PcDockVisibilityMgr.ets', patch_src)
        self.assertEqual(patch_src.count('-      this.isAutoHide = true;'), 1)
        self.assertEqual(patch_src.count('+      this.isAutoHide = false;'), 1)
        self.assertEqual(patch_src.count('-    this.isAutoHide = true;'), 1)
        self.assertEqual(patch_src.count('+    this.isAutoHide = false;'), 1)

        self.assertIn('product/pcbase/src/main/ets/SceneBoard/systemscene/SCBSmartDock.ets', patch_src)
        self.assertIn('onLock recover hidden dock', patch_src)
        self.assertIn('this.dockVisibleState && !viewMgrPolicy.isViewShowing(ViewType.SMART_DOCK)', patch_src)


if __name__ == '__main__':
    unittest.main()
