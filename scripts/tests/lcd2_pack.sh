#!/usr/bin/env bash
# Verify selection independently of Podman, board access or a previous full image.
set -euo pipefail
cd "$(dirname "$0")/../.."
HOME=$(mktemp -d)
export HOME
trap 'rm -rf -- "$HOME"' EXIT
raw="$HOME/ohos7/out/orangepi_5b/packages/phone/images"
mkdir -p "$raw" "$HOME/scripts/sceneboard"
cp -R scripts/lcd2 "$HOME/scripts/"
for name in MiniLoaderAll.bin parameter.txt {uboot,misc,resource,boot_linux,ramdisk,updater,sys_prod,chip_prod,userdata,system}.img; do
    echo "$name-current" > "$raw/$name"
done
echo 'echo vendor-new > "$1"' > "$HOME/scripts/lcd2/vendor-lcd2"
echo 'import sys; open(sys.argv[2], "w").write("system-new")' > "$HOME/scripts/sceneboard/compose_lcd2.py"
echo 'cat "$1"/* > "$2/update.img"' > "$HOME/scripts/pack_update_img.sh"
pack="$HOME/scripts/lcd2/pack-lcd2"
"$pack" "$HOME/new"
grep -qx system-new "$HOME/new/imgs/system.img"
grep -qx vendor-new "$HOME/new/imgs/vendor.img"
for name in boot_linux resource; do cmp "$raw/$name.img" "$HOME/new/imgs/$name.img"; done
if "$pack" "$HOME/new" 2>"$HOME/existing.log"; then exit 1; fi
grep -q "new" "$HOME/existing.log"
source "$HOME/scripts/lcd2/env.sh"
mkdir -p "$OPI_RELEASE/imgs"
mv "$raw/boot_linux.img" "$OPI_RELEASE/imgs/"
if "$pack" "$HOME/missing" 2>"$HOME/missing.log"; then exit 1; fi
grep -Fxq "Missing build output: $raw/boot_linux.img" "$HOME/missing.log"
test ! -e "$HOME/missing"
