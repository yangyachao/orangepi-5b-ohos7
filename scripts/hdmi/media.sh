#!/usr/bin/env bash
# The product staging area can still contain pre-rebuild audio and codec binaries.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
source "$here/../lcd2/env.sh"
case "${1:-}" in
    stage)
        dest=$2
        for name in libaudio_{render,capture}_adapter.z.so; do
            install -m 0644 "$OPI_BUILD/device_orangepi_5b/rockchip_products/$name" "$dest/lib64/$name"
        done
        # HDMI shares the LCD2 source tree. Never change the live HCS or kernel targets.
        tmp=$(mktemp -d)
        trap 'rm -rf -- "$tmp"' EXIT
        patches="$here/../../patches/03_drivers_hal"
        # Accept both the standard RGBA tree and the intermediate 65536-block tree.
        mkdir -p "$tmp/orangepi_5b/hdf_config"
        cp -a "$OHOS_ROOT/vendor/orangepi/orangepi_5b/hdf_config/uhdf" "$tmp/orangepi_5b/hdf_config/"
        if ! git -C "$tmp" apply -R --check "$patches/vendor_orangepi_media_codec_4k.patch" 2>/dev/null; then
            git -C "$tmp" apply "$patches/vendor_orangepi_media_codec_4k.patch"
        fi
        src="$tmp/orangepi_5b/hdf_config/uhdf"
        git -C "$src" apply "$patches/hdmi_avc_level6.patch"
        "$OPI_BUILD/obj/drivers/hdf_core/framework/tools/hc-gen/hc-gen" -b -o "$tmp/hdmi.hcb" "$src/hdf.hcs"
        install -m 0644 "$tmp/hdmi.hcb" "$dest/etc/hdfconfig/hdf_default.hcb"
        ;;
    verify)
        dest=$(mktemp -d)
        trap 'rm -rf -- "$dest"' EXIT
        for path in lib64/libaudio_{render,capture}_adapter.z.so etc/hdfconfig/hdf_default.hcb; do
            mkdir -p "$dest/${path%/*}"
            debugfs -R "dump /$path $dest/$path" "$2"
        done
        ;;
    *) exit 2 ;;
esac
(cd "$dest" && sha256sum -c "$here/media.sha256")
