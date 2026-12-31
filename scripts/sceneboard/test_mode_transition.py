"""Validate HDMI mode-switch transition init config, patch safety, and HDMI-only gating."""
import json
from pathlib import Path
import unittest


class ModeTransitionTest(unittest.TestCase):
    def test_init_config_gates_cold_boot_and_triggers_on_mode_restart(self):
        here = Path(__file__).parent
        config = json.loads((here / 'hdmi_mode_transition.cfg').read_text())
        job, = config['jobs']
        service, = config['services']
        self.assertEqual(job['condition'], 'bootevent.boot.completed=true && persist.sceneboard.restart=1')
        self.assertEqual(job['cmds'], ['start ' + service['name']])
        self.assertEqual(service['name'], 'hdmi_mode_transition')
        self.assertEqual(service['path'], ['/system/bin/hdmi_mode_transition'])
        self.assertEqual(service['uid'], 'graphics')
        self.assertEqual(service['secon'], 'u:r:bootanimation:s0')
        self.assertEqual(service['start-mode'], 'condition')
        self.assertEqual(service['disabled'], 1)
        self.assertEqual(service['once'], 1)

    def test_patch_keeps_lcd2_uninstalled_and_has_timeout_and_pixel_ready_gate(self):
        repo = Path(__file__).resolve().parents[2]
        patch = (repo / 'patches/06_sceneboard/hdmi_mode_transition.patch').read_text()
        self.assertIn('ohos_executable("hdmi_mode_transition")', patch)
        self.assertIn('install_enable = false', patch)
        self.assertIn('alarm(13);', patch)
        self.assertIn('RegisterOcclusionChangeCallback', patch)
        self.assertIn('TakeSurfaceCapture', patch)
        self.assertIn('DetachToDisplay', patch)

    def test_compose_and_readback_gate_transition_to_hdmi_only(self):
        here = Path(__file__).parent
        lcd2_files = (here / 'lcd2_files.txt').read_text().splitlines()
        self.assertNotIn('/system/bin/hdmi_mode_transition', lcd2_files)
        self.assertNotIn('/system/etc/init/hdmi_mode_transition.cfg', lcd2_files)
        compose = (here / 'compose_lcd2.py').read_text()
        readback = (here / 'readback.py').read_text()
        self.assertIn("'/system/bin/hdmi_mode_transition'", compose)
        self.assertIn("'/system/etc/init/hdmi_mode_transition.cfg'", compose)
        self.assertIn("extract('bin/hdmi_mode_transition')", readback)
        self.assertIn("extract('etc/init/hdmi_mode_transition.cfg')", readback)


if __name__ == '__main__':
    unittest.main()
