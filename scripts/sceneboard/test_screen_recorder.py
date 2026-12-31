"""Validate HDMI PC screen recording capsule patch and screencapture_config.para gating."""
from pathlib import Path
import unittest


class ScreenRecorderTest(unittest.TestCase):
    def test_hdmi_only_screencapture_bundle_and_dock_capsule(self):
        repo = Path(__file__).resolve().parents[2]
        compose_src = (repo / 'scripts/sceneboard/compose_lcd2.py').read_text()
        readback_src = (repo / 'scripts/sceneboard/readback.py').read_text()
        patch_src = (repo / 'patches/06_sceneboard/hdmi_pc.patch').read_text()

        self.assertIn("if name == 'screencapture_config.para':", compose_src)
        self.assertIn('com.ohos.screenrecorder.DialogAbility', compose_src)
        self.assertIn('com.ohos.screenrecorder', compose_src)
        self.assertIn('screenrecorderbundlename = "com.ohos.screenrecorder"', readback_src)
        self.assertIn('screenrecorderabilityname = "com.ohos.screenrecorder.DialogAbility"', readback_src)

        self.assertIn('DockStatusBarComponent.ets', patch_src)
        self.assertIn('screenRecorderCapsule', patch_src)
        self.assertIn('media.getScreenCaptureMonitor()', patch_src)
        self.assertIn("abilityName: 'com.ohos.screenrecorder.ServiceExtAbility'", patch_src)


if __name__ == '__main__':
    unittest.main()
