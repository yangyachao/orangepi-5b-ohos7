"""Regression tests for packaged and active LCD2 registration."""
import io
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

import check_registry


class RegistryTest(unittest.TestCase):
    def test_cast_identity_and_permissions(self):
        rows = [row for row in check_registry.manifest() if row[0] == 'com.ohos.ohcast']
        self.assertEqual(len(rows), 1)
        hap = Path(__file__).parent / 'lcd2/OHCast.hap'
        with patch.object(check_registry, 'manifest', return_value=rows):
            check_registry.verify_image(lambda _: hap)
        with zipfile.ZipFile(hap) as archive:
            module = json.loads(archive.read('module.json'))['module']
        self.assertFalse(module['abilities'][0]['exported'])
        self.assertEqual({e['name']: e.get('permissions') for e in module['extensionAbilities']}, {
            'CastSearchUIAbility': ['ohos.permission.CAPTURE_SCREEN'],
            'CastSourceServiceAbility': ['ohos.permission.CAPTURE_SCREEN'],
        })

    def test_keyboard_pin(self):
        rows = [row for row in check_registry.manifest() if row[0] == 'com.example.kikakeyboard']
        self.assertEqual(len(rows), 1)
        with patch.object(check_registry, 'manifest', return_value=rows):
            check_registry.verify_image(lambda _: Path(__file__).parent / 'ime/kikaInput.hap')

    def test_detect_wrong_hap(self):
        row = ['com.example.test', '1001013', '/system/app/Test/Test.hap', 'abc']
        for legacy in (False, True):
            for bundle, code in [('com.example.test', 1001012), ('com.example.other', 1001013)]:
                with self.subTest(legacy=legacy, bundle=bundle, code=code):
                    buf = io.BytesIO()
                    app = {'bundleName': bundle}
                    if legacy:
                        app['version'] = {'code': code}
                    else:
                        app['versionCode'] = code
                    with zipfile.ZipFile(buf, 'w') as hap:
                        hap.writestr('config.json' if legacy else 'module.json', json.dumps({'app': app}))
                    with patch.object(check_registry, 'manifest', return_value=[row]):
                        with self.assertRaisesRegex(ValueError, 'Test.hap: expected'):
                            check_registry.verify_image(lambda _: buf)

    def test_active_app_mismatch(self):
        row = ['com.example.test', '123', '/system/app/Test/Test.hap', 'abc']
        data = ('BUNDLE com.example.test\n"versionCode": 1234,\n"isPreInstallApp": true,\n'
                '"fingerprint": "abc",\n"hapPath": "/system/app/Test/Test.hap"')
        self.assertEqual(check_registry.verify(data, [row]), [(row[2], ['version'])])
