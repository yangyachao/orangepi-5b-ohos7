"""Exercise the real SceneBoard patch selector without an SDK or device."""
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[2]


class PcRotationTest(unittest.TestCase):
    def test_panel_compensation_is_lcd2_only(self):
        script = (ROOT / 'scripts/hap-build/sceneboard-mac.sh').read_text()
        selector = script[script.index('if [[ ${2:-} != --upstream'):script.index('# The public SDK')]
        stub = 'base=/tmp; repo=.; git() { [[ $1 == apply && $2 != --reverse ]] && basename "$2"; }; grep() { :; }\n'
        common = ['window_scene_board.patch', 'hdmi_pc.patch']
        for mode, expected in [('--hdmi-pc', common), ('--lcd2-pc', common + ['lcd2_pc_rotation.patch']),
                               ('--upstream', []), ('', common[:1])]:
            with self.subTest(mode=mode):
                names = subprocess.check_output(['bash', '-c', stub + selector, 'test', 'out', mode], text=True)
                self.assertEqual(names.splitlines(), expected)
        patch = (ROOT / 'patches/06_sceneboard/lcd2_pc_rotation.patch').read_text()
        self.assertIn('+    return this.physicalScreenProperty.displayRotation;', patch)
        self.assertNotIn('product/phonebase/', patch)
