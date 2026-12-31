"""Unit tests for HDMI PC-mode Browser and Calculator packaging gates."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from check_registry import manifest
from hdmi_pc_apps import APPS, artifacts, check_contents


class HdmiPcAppsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    @staticmethod
    def write_hap(path, app_key, *, version_code=None, devices=('default', 'tablet'), module_name=None):
        spec = APPS[app_key]
        app = dict(bundleName=spec['bundle'], versionCode=version_code or spec['version_code'])
        mod = dict(name=module_name or spec['module'], type='entry',
                   mainElement=spec['main_element'], deviceTypes=list(devices),
                   abilities=[dict(name=a) for a in sorted(spec['abilities'])])
        if 'extension_abilities' in spec:
            mod['extensionAbilities'] = [dict(name=a) for a in sorted(spec['extension_abilities'])]
        with ZipFile(path, 'w') as z:
            z.writestr('module.json', json.dumps(dict(app=app, module=mod)))
            z.writestr('ets/modules.abc', b'abc')
            z.writestr('resources.index', b'idx')

    def test_valid_pc_apps_accepted(self):
        for key in APPS:
            hap = self.root / f'{key}.hap'
            self.write_hap(hap, key)
            check_contents(key, hap)

    def test_invalid_pc_apps_rejected(self):
        hap = self.root / 'bad.hap'
        for kwargs in (
            dict(version_code=1),
            dict(devices=['default']),
            dict(module_name='pc'),
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                self.write_hap(hap, 'browser', **kwargs)
                check_contents('browser', hap)

    def test_hdmi_artifacts_checksum_gate(self):
        out_dir = self.root / 'out/orangepi_5b/hdmi-sceneboard'
        out_dir.mkdir(parents=True)
        lines = []
        for key, spec in APPS.items():
            hap = out_dir / spec['file']
            self.write_hap(hap, key)
            digest = hashlib.sha256(hap.read_bytes()).hexdigest()
            lines.append(f'{digest}  {spec["file"]}')
        with patch.object(Path, 'read_text', autospec=True, return_value='\n'.join(lines) + '\n'):
            found = artifacts(self.root)
            self.assertEqual(set(found), {spec['rel'] for spec in APPS.values()})

    def test_smartperf_only_removed_from_hdmi(self):
        from compose_lcd2 import app_changes
        from workspace import defaults
        current = {p.removeprefix('/system/app/') for _, _, p, _ in manifest()}
        self.assertEqual(app_changes(current, set(), hdmi=True), {'com.ohos.gameperceptio/SmartPerf.hap'})
        self.assertFalse(app_changes(current, set()))
        for hdmi in [False, True]:
            items = defaults(hdmi=hdmi)['hw_launcher_default_workspace.json']['layoutInfo']
            bundles = {b for b, _, _, _ in manifest(hdmi=hdmi)}
            self.assertEqual('com.ohos.smartperf' in bundles, not hdmi)
            self.assertEqual(any(i['bundleName'] == 'com.ohos.smartperf' for i in items), not hdmi)

    def test_manifest_keeps_lcd2_unchanged_and_overrides_hdmi(self):
        lcd2 = {b: v for b, v, _, _ in manifest(hdmi=False)}
        hdmi = {b: v for b, v, _, _ in manifest(hdmi=True)}
        self.assertEqual(lcd2['com.ohos.browser'], '10000001')
        self.assertEqual(lcd2['com.ohos.calculator'], '180000117')
        self.assertEqual(lcd2['com.example.kikakeyboard'], '1001013')
        self.assertEqual(hdmi['com.ohos.browser'], '10000002')
        self.assertEqual(hdmi['com.ohos.calculator'], '180000118')
        self.assertEqual(hdmi['com.example.kikakeyboard'], '1001014')

    def test_hardkey_patch_avoids_duplicate_english_input(self):
        patch_text = (Path(__file__).parent / 'ime/hardkey.patch').read_text()
        self.assertIn('"versionCode": 1001014,', patch_text)
        self.assertIn("if (!AppStorage.get<boolean>('chinese'))", patch_text)
        self.assertNotIn('+    this.inputHandle.insertText(keyValue);', patch_text)
