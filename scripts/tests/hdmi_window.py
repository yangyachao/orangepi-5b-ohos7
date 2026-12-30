"""Compare WMS and RenderService for one stationary, unobscured PC window."""
import argparse
import os
import re
import subprocess
import shlex


def verify(wms, tree, name, expected, maximized):
    rows = [line for line in wms.splitlines() if line.split()[:1] == [name]]
    surfaces = [line for line in tree.splitlines()
                if f'Name [{name}]' in line and 'hasRenderNode: 1' in line and 'Visible: 1,' in line]
    if len(rows) != 1 or len(surfaces) != 1:
        raise ValueError(f'{name}: expected one window, got {len(rows)} WMS and {len(surfaces)} RS')
    rect = re.search(r'\[\s*(-?\d+)\s+(-?\d+)\s+(\d+)\s+(\d+)\s*\]', rows[0])
    visible = re.search(r'VisibleRegion 1: \[(-?\d+), (-?\d+), (\d+), (\d+)\]', surfaces[0])
    radii = re.search(r'ContainerConfig: \[outR: (\d+) inR: (\d+)', surfaces[0])
    if not rect or not visible or not radii:
        raise ValueError(f'{name}: incomplete dump or overlapping window')
    wm, rs = [tuple(map(int, m.groups())) for m in (rect, visible)]
    outer, inner = map(int, radii.groups())
    result = f'{name}: WMS={wm} RS={rs} outer={outer} inner={inner}'
    if wm != tuple(expected) or rs != wm or inner != 0 or (outer == 0) != maximized:
        raise ValueError(result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target', help='HDC target identifier')
    parser.add_argument('name', help='exact surface name, e.g. browser0')
    parser.add_argument('rect', nargs=4, type=int, help='expected x y width height in pixels')
    parser.add_argument('--maximized', action='store_true')
    args = parser.parse_args()

    def dump(service, option):
        command = f'hidumper -s {service} -a "{option}"'
        if service == '10':
            command += ' | grep -F ' + shlex.quote(f'Name [{args.name}]') + ' | grep hasRenderNode'
        return subprocess.check_output([os.getenv('HDC', 'hdc'), '-t', args.target, 'shell',
                                        command],
                                       text=True, errors='replace', timeout=30)

    try:
        print(verify(dump('WindowManagerService', '-a'), dump('10', 'RSTree'),
                     args.name, args.rect, args.maximized))
    except ValueError as exc:
        parser.error(str(exc))
