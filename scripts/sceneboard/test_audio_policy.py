"""Validate audio_policy_config.xml routes DEVICE_TYPE_HDMI to primary_output without breaking LCD2."""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET


class AudioPolicyTest(unittest.TestCase):
    def test_primary_output_supports_hdmi_and_speaker(self):
        repo = Path(__file__).resolve().parents[2]
        xml_path = repo / 'overlays/vendor/orangepi/orangepi_5b/hals/audio/config/audio_policy_config.xml'
        root = ET.fromstring(xml_path.read_text())
        primary = next(a for a in root.findall('./adapters/adapter') if a.get('name') == 'primary')
        output_pipe = next(p for p in primary.findall('./pipes/pipe') if p.get('name') == 'primary_output')
        prop = output_pipe.find('./streamProps/streamProp')
        self.assertIsNotNone(prop)
        supported = {d.strip() for d in prop.get('supportDevices', '').split(',') if d.strip()}
        self.assertIn('Speaker_Out', supported)
        self.assertIn('Hdmi_Out', supported)

        devices = {d.get('name'): d for d in primary.findall('./devices/device')}
        self.assertIn('Hdmi_Out', devices)
        hdmi = devices['Hdmi_Out']
        self.assertEqual(hdmi.get('type'), 'DEVICE_TYPE_HDMI')
        self.assertEqual(hdmi.get('pin'), 'PIN_OUT_HDMI')
        self.assertEqual(hdmi.get('role'), 'output')
        self.assertEqual(hdmi.get('supportPipes'), 'primary_output')
        self.assertIn('Speaker_Out', devices)


if __name__ == '__main__':
    unittest.main()
