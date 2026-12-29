#!/bin/bash
set -eu
cd "$(dirname "$0")/../../apps/ohcast"
dev=/Applications/DevEco-Studio.app/Contents
export JAVA_HOME="$dev/jbr/Contents/Home"
export PATH="$dev/tools/node/bin:$dev/tools/ohpm/bin:$dev/tools/hvigor/bin:$PATH"
export OHOS_SDK_HOME="${OHOS_SDK_HOME:-$HOME/Library/OpenHarmony/Sdk}"
hvigorw --mode module -p module=entry@default -p buildMode=release assembleHap --no-daemon
