#!/usr/bin/env bash
# Offline readback only. Requires the matching build tree and source-built HAP.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
source "$repo/scripts/lcd2/env.sh"
[[ $# == 1 || ( $# == 2 && ( ${2:-} == --node-probe || ${2:-} == --rscode-node ) ) ]] || { echo "Usage: $0 HDMI_PACKAGE_DIRECTORY [--node-probe|--rscode-node]" >&2; exit 2; }
out=$(realpath "$1")
(
    cd "$out"
    diff -u <(printf '%s\n' imgs/{MiniLoaderAll.bin,boot_linux.img,chip_prod.img,misc.img,parameter.txt,ramdisk.img,resource.img,sys_prod.img,system.img,uboot.img,updater.img,userdata.img,vendor.img} update.img | LC_ALL=C sort) \
        <(cut -c67- SHA256SUMS | LC_ALL=C sort)
    sha256sum -c SHA256SUMS
)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
img="$out/imgs"
tools="$OHOS_ROOT/out/kernel/OBJ/linux-5.10/scripts"
for part in boot_linux system vendor chip_prod; do
    e2fsck -fn "$img/$part.img"
done
"$tools/resource_tool" --unpack --image="$img/resource.img"
debugfs -R 'dump /extlinux/toybrick.dtb boot.dtb' "$img/boot_linux.img"
cmp boot.dtb out/rk-kernel.dtb
"$tools/dtc/dtc" -q -I dtb -O dts boot.dtb > decoded.dts
python3 "$repo/scripts/hdmi/check_dts.py" decoded.dts
for f in logo.bmp logo_kernel.bmp; do
    debugfs -R "dump /$f $f" "$img/boot_linux.img"
    cmp "$f" "out/$f"
    git -C "$OHOS_ROOT/device/board/orangepi" show "HEAD:orangepi_5b/kernel/$f" | cmp - "$f"
done
debugfs -R 'dump /etc/hdfconfig/alsa_adapter.json audio.json' "$img/vendor.img"
bash "$repo/scripts/hdmi/media.sh" verify "$img/vendor.img"
cmp audio.json "$repo/overlays/vendor/orangepi/orangepi_5b/hals/audio/alsa_adapter.json"
debugfs -R 'dump /etc/audio/audio_policy_config.xml audio_policy_config.xml' "$img/chip_prod.img"
cmp audio_policy_config.xml "$repo/overlays/vendor/orangepi/orangepi_5b/hals/audio/config/audio_policy_config.xml"
python3 -B "$repo/scripts/sceneboard/readback.py" "$OHOS_ROOT" "$img/system.img" --hdmi "${@:2}"
