from pathlib import Path
import unittest

REPO = Path(__file__).resolve().parents[2]


class SystemSceneShadowTest(unittest.TestCase):
    def test_hdmi_pc_patch_disables_outward_system_scene_surface_shadow(self):
        patch = (REPO / 'patches/06_sceneboard/hdmi_pc.patch').read_text()
        self.assertIn(
            'diff --git a/staticcommon/basecommon/windowscene/src/main/ets/common/ets/SCBSystemScene.ets '
            'b/staticcommon/basecommon/windowscene/src/main/ets/common/ets/SCBSystemScene.ets',
            patch,
        )
        self.assertIn('-    .shadow({', patch)
        self.assertIn('+      this.sysSceneSession.radius = 0;', patch)
        # Keep LCD2 patch unaffected
        lcd2_patch = (REPO / 'patches/06_sceneboard/window_scene_board.patch').read_text()
        self.assertNotIn('SCBSystemScene.ets', lcd2_patch)


if __name__ == '__main__':
    unittest.main()
