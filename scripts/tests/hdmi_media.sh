#!/usr/bin/env bash
# Run on the Linux build host against the board and vendor baseline revisions.
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
source "$repo/scripts/lcd2/env.sh"
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
mkdir -p "$tmp/device/board/orangepi" "$tmp/vendor" "$tmp/image/"{lib64,etc/hdfconfig}
git -C "$OHOS_ROOT/device/board/orangepi" archive HEAD orangepi_5b/hardware/audio/src |
    tar xf - -C "$tmp/device/board/orangepi"
for pass in 1 2; do bash "$repo/scripts/hdmi/prepare-audio.sh" "$tmp"; done
src=orangepi_5b/hdf_config/uhdf
git -C "$OHOS_ROOT/vendor/orangepi" archive HEAD "$src/media_codec/media_codec_capabilities.hcs" |
    tar xf - -C "$tmp/vendor"
for patch in rgba 4k; do
    git -C "$tmp/vendor" apply "$repo/patches/03_drivers_hal/vendor_orangepi_media_codec_$patch.patch"
done
git -C "$tmp/vendor/$src" apply "$repo/patches/03_drivers_hal/hdmi_avc_level6.patch"
bash "$repo/scripts/hdmi/media.sh" stage "$tmp/image"
cp -a "$OHOS_ROOT/vendor/orangepi/$src" "$tmp/expected"
cp "$tmp/vendor/$src/media_codec/media_codec_capabilities.hcs" "$tmp/expected/media_codec/"
"$OPI_BUILD/obj/drivers/hdf_core/framework/tools/hc-gen/hc-gen" -b -o "$tmp/expected.hcb" "$tmp/expected/hdf.hcs"
cmp "$tmp/expected.hcb" "$tmp/image/etc/hdfconfig/hdf_default.hcb"
