#!/bin/bash
# Build in an isolated directory. No changes to the system SDK or the board.
set -euo pipefail
[[ $# == 1 || ( $# == 2 && ( $2 == --upstream || $2 == --hdmi-pc || $2 == --lcd2-pc ) ) ]] || { echo "Usage: $0 NEW_DIRECTORY [--upstream|--hdmi-pc|--lcd2-pc]" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/../.." && pwd -P)
host=${BUILD_HOST:?Set BUILD_HOST to the SSH host of your OpenHarmony build machine}
[[ $host != -* && $host != *[[:space:]]* ]] || { echo "Invalid BUILD_HOST" >&2; exit 2; }
root=${OHOS_DIR:-ohos7}
[[ $root =~ ^[a-zA-Z0-9_./-]+$ ]] || exit 2
revision=$(python3 - "$repo/scripts/sceneboard/sceneboard_apps.xml" <<'PY'
import sys,xml.etree.ElementTree as ET
print(ET.parse(sys.argv[1]).find("project[@name='window_scene_board']").attrib['revision'])
PY
)
[[ $revision =~ ^[0-9a-f]{40}$ ]] || exit 2
mkdir "$1"
base=$(cd "$1" && pwd -P)
mkdir "$base/src" "$base/sdk"
dev=${DEVECO_HOME:-/Applications/DevEco-Studio.app/Contents}
export JAVA_HOME="$dev/jbr/Contents/Home" DEVECO_SDK_HOME="$dev/sdk"
export PATH="$dev/tools/node/bin:$dev/tools/ohpm/bin:$dev/tools/hvigor/bin:$JAVA_HOME/bin:$PATH"
sdk=${OHOS_SDK_HOME:-$HOME/Library/OpenHarmony/Sdk}
export OHOS_SDK_HOME="$base/sdk"
cp -cR "$sdk/26.0.0" "$base/sdk/"
cd "$base/src"
ssh "$host" "cd $root/applications/standard/window_scene_board && git archive $revision" | tar xf -
if [[ ${2:-} != --upstream ]]; then
    # Ignore a parent repository if the build directory is inside a checkout.
    patch="$repo/patches/06_sceneboard/window_scene_board.patch"
    GIT_CEILING_DIRECTORIES="$base" git apply "$patch"
    GIT_CEILING_DIRECTORIES="$base" git apply --reverse --check "$patch"
    if [[ ${2:-} == --hdmi-pc || ${2:-} == --lcd2-pc ]]; then
        GIT_CEILING_DIRECTORIES="$base" git apply "$repo/patches/06_sceneboard/hdmi_pc.patch"
    fi
    if [[ ${2:-} == --lcd2-pc ]]; then
        GIT_CEILING_DIRECTORIES="$base" git apply "$repo/patches/06_sceneboard/lcd2_pc_rotation.patch"
    fi
    grep -q 'defaultScreenOrientation: number = 1;' staticcommon/basecommon/windowscene/src/main/ets/screen/session/SCBScreenSession.ts
fi
# The public SDK lacks system-only APIs, kit exports and WindowScene interfaces,
# and its oh-uni-package.json releaseType must match the sibling SceneBoard HAPs
# (otherwise BMS rejects multi-HAP installation with RELEASETYPE_NOT_SAME).
ets="$base/sdk/26.0.0/ets"
ssh "$host" "cd $root/prebuilts/ohos-sdk/linux/26.0.0 && tar czf - {ets,js,native,previewer,toolchains}/oh-uni-package.json ets/api ets/kits ets/component ets/build-tools/ets-loader/{kit_configs,components,declarations,tsconfig.json,sysResource.js}" | tar xzf - -C "$base/sdk/26.0.0"
python3 - "$ets/build-tools/ets-loader/tsconfig.json" <<'PY'
from pathlib import Path
import json, re, sys
p = Path(sys.argv[1])
# The SDK includes trailing commas. The upstream updater uses Node's JSON parser.
clean = re.sub(r',(?=\s*[}\]])', '', p.read_text())
p.write_text(json.dumps(json.loads(clean)))
PY
node hvigor/update-sdk-interface.js "$base/sdk/26.0.0"
test -s "$ets/api/@ohos.sceneSessionManager.d.ts"
grep -q performanceMonitor "$ets/build-tools/ets-loader/kit_configs/@kit.ArkUI.json"
echo "sdk.dir=$OHOS_SDK_HOME" >local.properties
ohpm install
hvigorw --no-daemon --mode module -p product=default -p buildMode=release -p module=phone_sceneboard@default assembleHap
out_product=phone
if [[ ${2:-} == --hdmi-pc || ${2:-} == --lcd2-pc ]]; then
    out_product=pad
fi
cp "product/$out_product/build/default/outputs/default/phone_sceneboard-default-unsigned.hap" "$base/SceneBoard-unsigned.hap"
shasum -a 256 "$base/SceneBoard-unsigned.hap"
