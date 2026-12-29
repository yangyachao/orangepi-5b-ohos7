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
