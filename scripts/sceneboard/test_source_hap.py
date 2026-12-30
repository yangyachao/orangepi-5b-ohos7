"""Exercise the LCD2 source package gates without a signing key."""
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from source_hap import artifact, check_contents


class SourceHapTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / 'original.hap'
        self.built = self.root / 'SceneBoard.hap'
        self.write(self.base)

    @staticmethod
    def write(path, *, devices=('default', 'tablet'), permission='TEST', abc=b'original', native=True,
              api_release_type='Beta'):
        module = dict(name='phone_sceneboard', type='entry', mainElement='Main',
                      deviceTypes=devices, requestPermissions=[dict(name=permission)])
        app = dict(bundleName='com.ohos.sceneboard', versionCode=20000048,
                   versionName="6.0.0.100", debug=False, minAPIVersion=23, targetAPIVersion=23,
                   apiReleaseType=api_release_type)
        with ZipFile(path, 'w') as z:
            z.writestr('module.json', json.dumps(dict(app=app, module=module)))
            z.writestr('ets/modules.abc', abc)
            z.writestr('resources.index', b'index')
            if native:
                z.writestr('libs/arm64-v8a/libeffectrender.so', b'lib')

    def test_recompiled_code_allowed(self):
        self.write(self.built, abc=b'recompiled')
        check_contents(self.base, self.built)

    def test_incompatible_packages(self):
        for options in (dict(devices=['default']), dict(permission='EXTRA'), dict(abc=b''), dict(native=False),
                        dict(api_release_type='Release')):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.write(self.built, **options)
                check_contents(self.base, self.built)

    def test_no_fallback(self):
        with self.assertRaises(FileNotFoundError):
            artifact(self.root)
        path = self.root / 'out/orangepi_5b/lcd2-sceneboard/SceneBoard.hap'
        path.parent.mkdir(parents=True)
        self.write(path)
        with self.assertRaises(ValueError):
            artifact(self.root)

    def test_separate_hdmi_artifact(self):
        import hashlib
        from unittest.mock import patch
        path = self.root / 'out/orangepi_5b/hdmi-sceneboard/SceneBoard.hap'
        path.parent.mkdir(parents=True)
        self.write(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        with patch.object(Path, 'read_text', autospec=True, return_value=digest) as read:
            self.assertEqual(artifact(self.root, hdmi=True), path)
            self.assertEqual(read.call_args[0][0].name, 'hdmi_hap.sha256')
            with self.assertRaises(FileNotFoundError):
                artifact(self.root)

    def test_hdmi_pad_metadata_gate(self):
        from source_hap import HDMI_PAD_DEFINE_DROP, HDMI_PAD_EXTS, HDMI_PAD_PERMS_ADD, HDMI_PAD_PERMS_DROP
        base_app = dict(bundleName='com.ohos.sceneboard', versionCode=20000048,
                        versionName="6.0.0.100", debug=False, minAPIVersion=23, targetAPIVersion=23,
                        apiReleaseType='Beta')
        base_mod = dict(name='phone_sceneboard', type='entry', mainElement='Main',
                        deviceTypes=('default', 'tablet'),
                        extensionAbilities=[dict(name='MainAbility')],
                        requestPermissions=[dict(name='TEST')] + [dict(name=p) for p in sorted(HDMI_PAD_PERMS_DROP)],
                        definePermissions=[dict(name=p) for p in sorted(HDMI_PAD_DEFINE_DROP)])
        pad_mod = dict(name='phone_sceneboard', type='entry', mainElement='Main',
                       deviceTypes=('default', 'tablet'),
                       extensionAbilities=[dict(name='MainAbility')] + [dict(name=e) for e in sorted(HDMI_PAD_EXTS)],
                       requestPermissions=[dict(name='TEST')] + [dict(name=p) for p in sorted(HDMI_PAD_PERMS_ADD)],
                       definePermissions=[])
        for p, mod in ((self.base, base_mod), (self.built, pad_mod)):
            with ZipFile(p, 'w') as z:
                z.writestr('module.json', json.dumps(dict(app=base_app, module=mod)))
                z.writestr('ets/modules.abc', b'abc')
                z.writestr('resources.index', b'idx')
                z.writestr('libs/arm64-v8a/libeffectrender.so', b'lib')
        check_contents(self.base, self.built, hdmi=True)
        with self.assertRaises(ValueError):
            check_contents(self.base, self.built, hdmi=False)
