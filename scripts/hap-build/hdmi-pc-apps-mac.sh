#!/bin/bash
# Build HDMI PC-mode Browser and Calculator HAPs in an isolated directory on macOS.
set -euo pipefail
[[ $# == 1 ]] || { echo "Usage: $0 NEW_DIRECTORY" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd -P)
repo=$(cd "$here/../.." && pwd -P)
host=${BUILD_HOST:?Set BUILD_HOST to the SSH host of your OpenHarmony build machine}
[[ $host != -* && $host != *[[:space:]]* ]] || { echo "Invalid BUILD_HOST" >&2; exit 2; }
root=${OHOS_DIR:-ohos7}
[[ $root =~ ^[a-zA-Z0-9_./-]+$ ]] || exit 2

rev_of() {
    python3 - "$repo/scripts/sceneboard/sceneboard_apps.xml" "$1" <<'PY'
import sys, xml.etree.ElementTree as ET
print(ET.parse(sys.argv[1]).find(f"project[@name='{sys.argv[2]}']").attrib['revision'])
PY
}

browser_rev=$(rev_of applications_browser)
calc_rev=$(rev_of applications_calculator)
[[ $browser_rev =~ ^[0-9a-f]{40}$ && $calc_rev =~ ^[0-9a-f]{40}$ ]] || exit 2

mkdir "$1"
base=$(cd "$1" && pwd -P)
mkdir "$base/sdk" "$base/browser" "$base/calculator"

dev=${DEVECO_HOME:-/Applications/DevEco-Studio.app/Contents}
export JAVA_HOME="$dev/jbr/Contents/Home" DEVECO_SDK_HOME="$dev/sdk"
export PATH="$dev/tools/node/bin:$dev/tools/ohpm/bin:$dev/tools/hvigor/bin:$JAVA_HOME/bin:$PATH"
sdk=${OHOS_SDK_HOME:-$HOME/Library/OpenHarmony/Sdk}
export OHOS_SDK_HOME="$base/sdk"
cp -cR "$sdk/26.0.0" "$base/sdk/"
ssh "$host" "cd $root/prebuilts/ohos-sdk/linux/26.0.0 && tar czf - {ets,js,native,previewer,toolchains}/oh-uni-package.json ets/api ets/kits ets/component ets/build-tools/ets-loader/{kit_configs,components,declarations,tsconfig.json,sysResource.js}" | tar xzf - -C "$base/sdk/26.0.0"

# 1. PC Browser
cd "$base/browser"
ssh "$host" "cd $root/applications/standard/browser && git archive $browser_rev" | tar xf -
GIT_CEILING_DIRECTORIES="$base" git apply "$repo/patches/06_sceneboard/browser_hdmi_pc.patch"
GIT_CEILING_DIRECTORIES="$base" git apply --reverse --check "$repo/patches/06_sceneboard/browser_hdmi_pc.patch"
rm -f oh-package-lock.json5
echo "sdk.dir=$OHOS_SDK_HOME" > local.properties
ohpm install
hvigorw --no-daemon --mode module -p product=default -p buildMode=release -p module=entry@default assembleHap
cp product/pc/build/default/outputs/default/entry-default-unsigned.hap "$base/Browser-unsigned.hap"

# 2. PC Calculator
cd "$base/calculator"
ssh "$host" "cd $root/applications/standard/calculator && git archive $calc_rev" | tar xf -
GIT_CEILING_DIRECTORIES="$base" git apply "$repo/patches/06_sceneboard/calculator_hdmi_pc.patch"
GIT_CEILING_DIRECTORIES="$base" git apply --reverse --check "$repo/patches/06_sceneboard/calculator_hdmi_pc.patch"
echo "sdk.dir=$OHOS_SDK_HOME" > local.properties
ohpm install
hvigorw --no-daemon --mode module -p product=default -p buildMode=release -p module=phone@default assembleHap
cp product/pc/build/default/outputs/default/phone-default-unsigned.hap "$base/SCB-Calc_Demo-unsigned.hap"

shasum -a 256 "$base/Browser-unsigned.hap" "$base/SCB-Calc_Demo-unsigned.hap"
