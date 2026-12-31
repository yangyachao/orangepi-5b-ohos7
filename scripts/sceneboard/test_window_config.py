"""Check the fullscreen title policy without booting the tablet."""
import unittest

from readback import check_window_config


class WindowConfigTest(unittest.TestCase):
    def test_mode_scope(self):
        xml = ('<Configs><rotationMode>screenRotation</rotationMode>'
               '<decor enable="true"><supportedMode>floating split pip fb</supportedMode></decor>'
               '<windowEffect><appWindows><cornerRadius><float>defaultCornerRadiusL</float>'
               '</cornerRadius></appWindows></windowEffect></Configs>')
        check_window_config(xml)
        for bad in (xml.replace('floating ', 'fullscreen floating '),
                    xml.replace('split ', ''), xml.replace('pip', 'invalid'),
                    xml.replace('true', 'false'),
                    xml.replace('defaultCornerRadiusL', 'off'),
                    xml.replace('</Configs>', '<freeMultiWindow enable="true"/></Configs>'),
                    xml.replace('screenRotation', '')):
            with self.subTest(xml=bad), self.assertRaises(SystemExit):
                check_window_config(bad)

    def test_hdmi_pc_profile(self):
        xml = ('<Configs><rotationMode>screenRotation</rotationMode>'
               '<decor enable="true"><supportedMode>floating split pip fb</supportedMode></decor>'
               '<defaultWindowMode>1</defaultWindowMode>'
               '<windowEffect><appWindows><cornerRadius><float>defaultCornerRadiusL</float>'
               '</cornerRadius></appWindows></windowEffect></Configs>')
        check_window_config(xml, hdmi=True)
        for bad in (xml.replace('</Configs>', '<freeMultiWindow enable="true"/></Configs>'),
                    xml.replace('defaultCornerRadiusL', 'off')):
            with self.subTest(xml=bad), self.assertRaises(SystemExit):
                check_window_config(bad, hdmi=True)
