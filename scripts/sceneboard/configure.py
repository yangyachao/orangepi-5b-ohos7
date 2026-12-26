"""Opt in only on a separate, prepared LCD2 tree. Never edit shared rich.json."""
import json
import sys
from preinstall import check_policy
from pathlib import Path

root = Path(sys.argv[1]).resolve()
vendor = root / "vendor/orangepi/orangepi_5b"
board = root / "device/board/orangepi/orangepi_5b"
config = vendor / "config.json"
product = json.loads(config.read_text())
if product.get("product_name") != "orangepi_5b":
    sys.exit("Expected orangepi_5b")
old = "const.product.incremental.version=opi5b.20261225.24-lcd2"
new = old + "-scb-dev"
params = [board / "cfg/etc/param" / cpu / "ohos.para" for cpu in ("arm", "arm64")]
for path in params:
    lines = path.read_text().splitlines()
    if not (old in lines or new in lines) or "const.product.devicetype=tablet" not in lines:
        sys.exit(f"Expected a .24 LCD2 tablet tree: {path}")
subsystems = product["subsystems"]
window = next((s for s in subsystems if s["subsystem"] == "window"), None)
if window is None:
    window = {"subsystem": "window", "components": []}
    subsystems.append(window)
wm = next((c for c in window["components"] if c["component"] == "window_manager"), None)
if wm is None:
    wm = {"component": "window_manager", "features": []}
    window["components"].append(wm)
features = wm.setdefault("features", [])
flag = "window_manager_use_sceneboard"
features[:] = [f for f in features if f.partition("=")[0].strip() != flag] + [flag + " = true"]
check_policy(vendor / "preinstall-config", apply=True)
config.write_text(json.dumps(product, indent=2, ensure_ascii=False) + "\n")
for path in params:
    path.write_text("\n".join(new if line == old else line for line in path.read_text().splitlines()) + "\n")
