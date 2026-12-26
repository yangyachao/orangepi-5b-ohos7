"""Verify SceneBoard input packages and the generated graph, not a flashed device."""
import filecmp
import hashlib
import ssl
from preinstall import check_policy, FINGERPRINT, PERMISSIONS
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]) if len(sys.argv) > 2 else root / 'out/orangepi_5b'


def require(ok, detail):
    if not ok:
        raise SystemExit('SceneBoard verification failed: ' + detail)


require('window_manager_use_sceneboard = true' in (out / 'args.gn').read_text().splitlines(), 'args.gn')
require((root / 'foundation/window/window_manager/etc/sceneboard.config').read_text().strip() == 'ENABLED',
        'configuration source')
packages = {
    'SceneBoard': 'sceneboard_hap',
    'NotificationManagement': 'sceneboard_notificationManagement_hap',
    'ThemeComponent': 'themecomponent_hap',
    'ThemeService': 'themeservice_hap',
}
graph = {}
with (out / 'toolchain.ninja').open() as stream:
    for line in stream:
        if line.startswith('build obj/applications/standard/hap/hap.stamp:'):
            graph['apps'] = line
        if line.startswith('build obj/device/board/orangepi/orangepi_5b/resources/resources.stamp:'):
            graph['board'] = line
        if line.startswith('build obj/foundation/window/window_manager/etc/wms_etc.stamp:'):
            graph['wms'] = line
        if line.startswith('build obj/device/board/orangepi/orangepi_5b/orangepi_group.stamp:'):
            graph['products'] = line
        if 'gen_module_info.py ' in line:
            for name in (*packages.values(), 'sceneboard.config', 'early_boot_ring'):
                if ' --label-name ' + name + ' ' in line:
                    graph[name] = line
require('/sceneboard.config.stamp' in graph.get('wms', ''), 'WMS config dependency')
require('/rockchip_products/early_boot_ring ' in graph.get('products', '') + ' ', 'ring dependency')
for name in ('calendar_hap', 'soundRecorder_hap', 'Floatingnavigation_hap', 'filemanager_hap',
             'clock_demo_hap', 'calc_demo_hap', 'music_demo_hap'):
    require('/' + name + '.stamp' in graph.get('apps', ''), 'missing ' + name)
require(' --module-install-dir etc --install-images system ' in graph.get('sceneboard.config', ''), 'config install')
require(' --module-install-dir bin --install-images vendor ' in graph.get('early_boot_ring', ''), 'ring install')
require('tablet_browser_hap.stamp' in graph.get('board', ''), 'tablet browser')
for duplicate in ('tablet_calendar_hap', 'tablet_soundrecorder_hap', 'tablet_floatingnavigation_hap',
                  'filemanager_hap', 'tablet_clock_hap', 'tablet_calculator_hap', 'music_hap'):
    require('/' + duplicate + '.stamp' not in graph['board'], 'duplicate ' + duplicate)
generated = out / 'obj/foundation/window/window_manager/etc/sceneboard.config'
require(generated.read_text().strip() == 'ENABLED', 'built SceneBoard switch')
policy = root / 'vendor/orangepi/orangepi_5b/preinstall-config'
check_policy(policy)
staged = out / 'obj/vendor/orangepi/orangepi_5b/preinstall-config'
for name in ('install_list', 'install_list_capability', 'install_list_permissions'):
    info = json.loads((staged / (name + '_config_module_info.json')).read_text())
    require('system/etc/app/' + name + '.json' in info['dest'] and info['install_enable'], name)
    require(filecmp.cmp(policy / (name + '.json'), out / info['source'], shallow=False), name)
sa = out / 'obj/foundation/window/window_manager/sa_profile/profiles/4607.json'
require([(s['name'], s['libpath']) for s in json.loads(sa.read_text())['systemability']] ==
        [(4607, 'libscreen_session_manager.z.so')], 'screen session service')
requested = set()
versions, modules, chains = set(), set(), set()
with tempfile.TemporaryDirectory() as work:
    for name, label in packages.items():
        require('/' + label + '.stamp' in graph.get('apps', ''), label)
        rule = graph.get(label, '')
        require(' --module-install-dir app/SceneBoard --install-images system ' in rule and
                'sceneboard/' + name + '.hap' in rule, name + ' install')
        path = root / 'applications/standard/hap/sceneboard' / (name + '.hap')
        info = json.loads((out / 'obj/applications/standard/hap' / (label + '_module_info.json')).read_text())
        require(info['install_enable'] and 'system/app/SceneBoard/' + path.name in info['dest'], label)
        require(filecmp.cmp(path, out / info['source'], shallow=False), name + ' content')
        with zipfile.ZipFile(path) as archive:
            meta = json.loads(archive.read('module.json'))
        require(meta['app']['bundleName'] == 'com.ohos.sceneboard', name + ' bundle')
        require('tablet' in meta['module']['deviceTypes'], name + ' tablet')
        versions.add(meta['app']['versionCode'])
        modules.add(meta['module']['name'])
        cert = Path(work) / (name + '.cer')
        subprocess.run(['java', '-jar', root / 'developtools/hapsigner/dist/hap-sign-tool.jar',
                        'verify-app', '-inFile', path, '-outCertChain', cert,
                        '-outProfile', cert.with_suffix('.p7b')], check=True)
        chains.add(cert.read_bytes())
        # hap-sign-tool verified the signature above. Decode the embedded profile
        # to match the certificate used by BundleManager, not the outer chain.
        profile = subprocess.check_output(['openssl', 'cms', '-verify', '-inform', 'DER',
                                           '-in', cert.with_suffix('.p7b'), '-noverify'])
        pem = json.loads(profile)['bundle-info']['distribution-certificate']
        require(hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper() == FINGERPRINT,
                name + ' profile fingerprint')
        requested.update(p['name'] for p in meta['module'].get('requestPermissions', []))
require(set(PERMISSIONS) <= requested, 'unexpected permission grant')
require(len(versions) == len(chains) == 1 and len(modules) == 4, 'module identities')
print('SceneBoard graph and four tablet HAPs verified', versions, sorted(modules))
