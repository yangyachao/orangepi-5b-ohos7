#!/usr/bin/env bash
# Build only the board-specific DTB and boot resources in private staging.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
source "$repo/scripts/lcd2/env.sh"
out=$(realpath "$1")
obj="$OHOS_ROOT/out/kernel/OBJ/linux-5.10"
src="$OHOS_ROOT/out/kernel/src_tmp/linux-5.10"
d=arch/arm64/boot/dts/rockchip
tmp=$(mktemp -d "$out/.boot.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
mkdir -p "$d"
cp "$src/$d/"*.dts* "$d/"
GIT_CEILING_DIRECTORIES="$out" git apply -R "$repo/patches/05_lcd2/kernel_linux_5.10_lcd2_hdmi0_off.patch"
git -C "$OHOS_ROOT/kernel/linux/linux-5.10_rockchip" show "HEAD:$d/rk3588s-orangepi-5-lcd.dtsi" > "$d/rk3588s-orangepi-5-lcd.dtsi"
cat >> "$d/rk3588s-orangepi-5b.dts" <<'DTS'

&gt9xx_0 { status = "disabled"; };
&gt9xx_1 { status = "disabled"; };
DTS
inc="$src/scripts/dtc/include-prefixes"
"$OHOS_ROOT/prebuilts/clang/ohos/linux-x86_64/llvm/bin/clang" -E -nostdinc -I"$inc" -undef -D__DTS__ -x assembler-with-cpp "$d/rk3588s-orangepi-5b.dts" -o hdmi.dts
dtc="$obj/scripts/dtc/dtc"
"$dtc" -q -@ -b 0 -i "$d" -i "$inc" -O dtb -o hdmi.dtb hdmi.dts
"$dtc" -q -I dtb -O dts hdmi.dtb > decoded.dts
python3 "$repo/scripts/hdmi/check_dts.py" decoded.dts
mkdir -p boot_linux/extlinux check
cp "$src/boot_linux/extlinux/"{extlinux.conf,Image} boot_linux/extlinux/
cmp boot_linux/extlinux/Image "$obj/arch/arm64/boot/Image"
cp hdmi.dtb boot_linux/extlinux/toybrick.dtb
for f in logo.bmp logo_kernel.bmp; do
    git -C "$OHOS_ROOT/device/board/orangepi" show "HEAD:orangepi_5b/kernel/$f" > "$f"
    cp "$f" boot_linux/
done
"$obj/scripts/resource_tool" hdmi.dtb logo.bmp logo_kernel.bmp
(cd check && "$obj/scripts/resource_tool" --unpack --image=../resource.img)
cmp hdmi.dtb check/out/rk-kernel.dtb
for f in logo.bmp logo_kernel.bmp; do cmp "$f" "check/out/$f"; done
podman run --rm --pull=never --security-opt label=disable -v "$tmp:/stage" -w /stage localhost/ohos7-builder \
    genext2fs -B 4096 -b 16384 -d boot_linux -i 8192 -U boot_linux.img
e2fsck -fn boot_linux.img
for f in extlinux/toybrick.dtb extlinux/Image extlinux/extlinux.conf logo.bmp logo_kernel.bmp; do
    rm -f check/readback
    debugfs -R "dump /$f check/readback" boot_linux.img
    cmp "boot_linux/$f" check/readback
done
mv boot_linux.img resource.img "$out/"
