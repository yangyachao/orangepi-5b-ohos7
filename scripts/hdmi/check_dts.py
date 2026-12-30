"""Check the compiled DTB, resolving labels via dtc -@ symbols."""
import re
import sys
from pathlib import Path

text = Path(sys.argv[1]).read_text()
symbols = dict(re.findall(r'^\s*(\w+) = "(/[^"]+)";', text, re.M))
stack = []
status = {}
for line in text.splitlines():
    line = line.strip()
    if line.endswith(' {'):
        stack.append(line[:-2])
    elif line == '};':
        stack.pop()
    elif line.startswith('status = '):
        status['/' + '/'.join(stack[1:])] = line.split('"')[1]
for expected, names in [('okay', 'hdmi0 hdmi0_in_vp0 hdmi0_sound hdptxphy_hdmi0 route_hdmi0'),
                        ('disabled', 'dsi0 dsi1 route_dsi0 route_dsi1 gt9xx_0 gt9xx_1')]:
    for name in names.split():
        actual = status.get(symbols[name])
        if actual != expected:
            sys.exit(f'{name}: expected {expected}, got {actual}')
        print(name, actual)
