#!/bin/bash
set -eu
BUILD_HOST="${BUILD_HOST:-yyc-pc}"
OHOS_DIR="${OHOS_DIR:-ohos7}"
here=$(cd "$(dirname "$0")" && pwd)
base=$(mktemp -d)
dev=/Applications/DevEco-Studio.app/Contents
export JAVA_HOME=$dev/jbr/Contents/Home
export PATH="$dev/tools/node/bin:$dev/tools/ohpm/bin:$dev/tools/hvigor/bin:$PATH"
export OHOS_SDK_HOME=$base/sdk
mkdir -p "$base"/{sdk,ui,ime}
cp -Rc "$HOME/Library/OpenHarmony/Sdk/26.0.0" "$base/sdk/"
s="$base/sdk/26.0.0/ets"
ssh "$BUILD_HOST" "cd $OHOS_DIR/out/sdk/clang_x64/obj/interface && tar czf - api"|tar xzf - -C "$s"
ssh "$BUILD_HOST" "cd $OHOS_DIR/out/sdk/obj/interface/sdk-js/ets_component && tar czf - ."|tar xzf - -C "$s/component"
ssh "$BUILD_HOST" "cd $OHOS_DIR/out/sdk/clang_x64/obj/developtools/ace_ets2bundle/ets_loader_declaration && tar czf - ."|tar xzf - -C "$s/build-tools/ets-loader/declarations"
ssh "$BUILD_HOST" "cd $OHOS_DIR/applications/standard/systemui && tar czf - --exclude=.git ."|tar xzf - -C "$base/ui"
ssh "$BUILD_HOST" "cd $OHOS_DIR/applications/standard/app_samples/code/Solutions/InputMethod/KikaInput && tar czf - ."|tar xzf - -C "$base/ime"
cd "$base/ui"
cp "$here"/{build-profile,oh-package}.json5 .
cp "$here/hvigor-config.json5" hvigor/
for dir in ui ime;do
 cd "$base/$dir"
 echo "sdk.dir=$OHOS_SDK_HOME" > local.properties
 ohpm install
 mods=entry@default
 if [ "$dir" = ui ];then mods=phone_dropdownpanel@default,phone_statusbar@default;fi
 hvigorw --mode module -p module="$mods" -p buildMode=release assembleHap --no-daemon
 find "$PWD" -name '*unsigned.hap'
done
