"""Move the pointer around an unobscured, resizable HDMI window without clicking."""
import argparse
import os
import re
import subprocess

from hdmi_window import verify


def probe(target, name, x, y, w, h):
    def shell(cmd):
        return subprocess.check_output([os.getenv('HDC', 'hdc'), '-t', target, 'shell', cmd],
                                       text=True, errors='replace', timeout=45)

    if not re.fullmatch(r'[\w.]+', name) or min(x, y) < 0 or min(w, h) < 100:
        raise ValueError('invalid window name or rectangle')
    print(verify(shell('hidumper -s WindowManagerService -a "-a"'),
                 shell(f'hidumper -s 10 -a RSTree | grep -F "Name [{name}]" | grep hasRenderNode'),
                 name, [x, y, w, h], False))
    left, right, top, bottom = x + 2, x + w - 2, y + 2, y + h - 2
    cx, cy = x + w // 2, y + h // 2
    # OH_PointerStyle: horizontal, vertical, NE/SW, NW/SE, default.
    cases = [(left, top, 12), (cx, top, 6), (right, top, 11), (right, cy, 5),
             (right, bottom, 12), (cx, bottom, 6), (left, bottom, 11), (left, cy, 5),
             (cx, y + 35, 0)]
    commands = [f'uinput -M -m {px+2} {py} {px} {py} 110 --trace >/dev/null && sleep 0.15 && '
                'hidumper -s 3101 -a "-c" | grep currentMouseStyle' for px, py, _ in cases]
    observed = re.findall(r'currentMouseStyle\s*\|[^|]*\|[^|]*\|\s*(-?\d+)', shell('; '.join(commands)))
    expected = [str(style) for _, _, style in cases]
    if observed != expected:
        raise ValueError(f'expected {expected}, observed {observed}')
    print('Resize cursor IDs clockwise from top left, then title:', *observed)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('target')
    parser.add_argument('name')
    parser.add_argument('rect', nargs=4, type=int, help='x y width height in pixels')
    args = parser.parse_args()
    probe(args.target, args.name, *args.rect)
