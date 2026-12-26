"""Offline verification of the actual LCD2 system ext4 image. Never mounts or writes it."""
import filecmp
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from preinstall import POLICY, check_policy


def require(ok, detail):
    if not ok:
        raise SystemExit('SceneBoard image rejected: ' + detail)


def verify(root, image):
    out = root / 'out/orangepi_5b'
    require(image.is_file() and 0 < image.stat().st_size <= 0x400000 * 512, 'system partition size')
    subprocess.run(['e2fsck', '-fn', image], check=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)

        def extract(path):
            dest = work / path.rsplit('/', 1)[-1]
            subprocess.run(['debugfs', '-R', f'dump /system/{path} {dest}', image], check=True)
            require(dest.is_file() and dest.stat().st_size, path)
            return dest

        require(extract('etc/sceneboard.config').read_text().splitlines()[0] == 'ENABLED', 'switch')
        params = extract('etc/param/ohos.para').read_text().splitlines()
        for expected in ('const.product.devicetype=tablet',
                         'const.product.incremental.version=opi5b.20261225.24-lcd2-scb-dev'):
            require([p for p in params if p.startswith(expected.split('=')[0] + '=')] == [expected], expected)
        services = json.loads(extract('profile/foundation.json').read_text())['systemability']
        require([s['libpath'] for s in services if s['name'] == 4607] ==
                ['libscreen_session_manager.z.so'], 'service 4607')
        for filename in POLICY:
            extract('etc/app/' + filename)
        check_policy(work)
        for name in ('SceneBoard', 'NotificationManagement', 'ThemeService', 'ThemeComponent'):
            path = name + '.hap'
            require(filecmp.cmp(extract('app/SceneBoard/' + path),
                                root / 'applications/standard/hap/sceneboard' / path, shallow=False), path)
        for lib in ('wm', 'wm_lite', 'inputmethod_service', 'dataobsms', 'pasteboard_service',
                    'platformsdk/dm_lite', 'platformsdk/screen_session_manager',
                    'platformsdk/scene_session_manager', 'platformsdk/session_manager_service',
                    'module/sessionmanagerservice_napi', 'module/scenesessionmanager_napi',
                    'module/screensessionmanager_napi', 'module/inputmethodengine'):
            folder, _, name = lib.rpartition('/')
            path = str(Path('lib64') / folder / ('lib' + name + '.z.so'))
            require(filecmp.cmp(extract(path), out / 'packages/phone/system' / path, shallow=False), path)
    subprocess.run(['sha256sum', image], check=True)
    print('SceneBoard system image readback passed. Runtime tests still required.')


if __name__ == '__main__':
    source = Path(sys.argv[1]).resolve()
    verify(source, Path(sys.argv[2]) if len(sys.argv) > 2 else
           source / 'out/orangepi_5b/packages/phone/images/system.img')
