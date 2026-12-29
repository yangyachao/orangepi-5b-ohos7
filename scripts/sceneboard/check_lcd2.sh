#!/usr/bin/env bash
# Read-only post-flash checks. Run on the build host with hdc and debugfs.
set -eu -o pipefail
if [[ $# != 2 || -z $1 || ! -f $2 ]]; then
  echo "Usage: $0 HDC_TARGET COMPOSED_SYSTEM_IMG" >&2
  exit 2
fi
target=$1
image=$2
manifest=$(dirname "$0")/lcd2_files.txt
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
board() {
  "${HDC:-hdc}" -t "$target" shell "$1" | tr -d '\r'
}
[[ $(board 'param get bootevent.boot.completed' | tr -d '[:space:]') == true ]]
for pair in abilitymanagerservice.support.appgallery.selector=false \
    const.multimedia.screencapture.dialogconnectionbundlename=com.ohos.sceneboard \
    const.multimedia.screencapture.dialogconnectionabilityname=com.ohos.sceneboard.systemdialog; do
  [[ $(board "param get ${pair%%=*}" | tr -d '[:space:]') == "${pair#*=}" ]] || {
    echo "Expected $pair" >&2
    exit 1
  }
done
board 'bm dump-target-overlay -b com.ohos.sceneboard -m phone_sceneboard -u 100' > "$tmp/overlay"
python3 - "$tmp/overlay" <<'PYOVERLAY'
import json, pathlib, sys
raw = pathlib.Path(sys.argv[1]).read_text()
items = json.loads(raw[raw.index("{"):])["overlayModuleInfos"]
if not any(item["bundleName"] == "com.kaiquan.lcd2.toggles" and
           item["targetModuleName"] == "phone_sceneboard" and
           item["state"] == 1 for item in items):
    sys.exit("Recorder overlay inactive")
PYOVERLAY
board 'cat /proc/mounts' | grep -E ' / ext4 ro,'
board 'ps -A' > "$tmp/processes"
grep -E 'ohos\.sceneboard$' "$tmp/processes"
if grep -Ei 'ohos\.(systemui|launcher)$' "$tmp/processes"; then
  echo "Unexpected classic shell" >&2
  exit 1
fi
board 'hidumper -s WindowManagerService -a "-a"' > "$tmp/windows"
grep -E '^SCBDesktop.*\[ *0 +0 +1280 +800 *\]' "$tmp/windows" | cut -c1-100
board 'hidumper -s 3101 -a "-w"' > "$tmp/input"
grep -E 'displayInfos: rsId:0 .*width:1280 .*height:800 .*direction:1\|' "$tmp/input" | cut -c1-230
# This compares the deployed bytes with an already verified local image.
# MD5 is available on the device. Use SHA-256 and cmp for the full flash readback.
paths=()
while read -r path; do
  [[ $path =~ ^/system/[A-Za-z0-9_./-]+$ ]]
  paths+=("$path")
  debugfs -R "cat $path" "$image" > "$tmp/file" 2>"$tmp/debugfs.log"
  test -s "$tmp/file"
  echo "$(md5sum "$tmp/file" | cut -d' ' -f1)  $path" >> "$tmp/expected"
done < <(cat "$manifest"
  echo /system/etc/hw_launcher_default_workspace.json
  echo /system/etc/desktop/grid_layout_config.json
  echo /system/etc/gesture_dock_info.json
  echo /system/etc/init/lcd2-guide.cfg
  echo /system/etc/lcd2-guide.sh
  echo /system/app/com.ohos.ohcast/OHCast.hap
  echo /system/app/com.kaiquan.lcd2.toggles/TabletToggles.hap
  echo /system/app/com.example.kikakeyboard/SCB-kikaInput.hap
  awk '$2 !~ /^SceneBoard\// {print "/system/app/" $2}' "$(dirname "$0")/suite.sha256")
[[ ${#paths[@]} == 84 ]]
board 'test -x /system/bin/write_updater && echo executable' | grep -qx executable
for ((i=0; i<${#paths[@]}; i+=20)); do
  board "md5sum ${paths[*]:i:20}" >> "$tmp/actual"
done
diff -b "$tmp/expected" "$tmp/actual"
board 'bm dump -a' > "$tmp/bundles"
if grep -Eq '^[[:space:]]*com\.ohos\.(launcher|systemui)[[:space:]]*$' "$tmp/bundles"; then
  echo 'Legacy UI registered' >&2
  exit 1
fi
awk '{print $1}' "$tmp/bundles" > "$tmp/names"
while read -r bundle; do
  grep -Fxq "$bundle" "$tmp/names" || {
    echo "Not registered: $bundle" >&2
    exit 1
  }
done < <(awk -F/ '{split($1,a," ");print a[2]}' "$(dirname "$0")/suite.sha256" |
  sed -e 's/^SceneBoard$/com.ohos.sceneboard/' -e 's/^PortalLogin$/com.wifiservice.portallogin/' | sort -u)
echo "Matched all ${#paths[@]} files. Verify interactive behavior separately."
