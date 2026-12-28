#!/usr/bin/env bash
set -euo pipefail

# Official Rockchip single-file update.img packer & verifier for Orange Pi 5B OpenHarmony 7.0
#
# Usage:
#   bash scripts/pack_update_img.sh <IMAGES_DIR> <RELEASE_DIR> <RKTOOLS_DIR>

IMG_DIR="${1:-$HOME/ohos7/out/orangepi_5b/packages/phone/images}"
REL_DIR="${2:-$HOME/ohos7/out/orangepi_5b/packages/phone/release}"
RKTOOLS="${3:-$HOME/rktools}"

AFPTOOL="$RKTOOLS/bin/afptool"
RKIMAGEMAKER="$RKTOOLS/bin/rkImageMaker"

for bin in "$AFPTOOL" "$RKIMAGEMAKER"; do
  if [ ! -x "$bin" ]; then
    echo "[ERROR] Missing executable: $bin"
    echo "Clone https://gitcode.com/ohos-porting-communities/rktools.git first."
    exit 1
  fi
done

# Three multi-GB temporary copies can exhaust /tmp on tmpfs hosts.
# Keep them next to the output and publish only after reverse verification.
mkdir -p "$REL_DIR"
IMG_DIR=$(cd "$IMG_DIR" && pwd -P)
REL_DIR=$(cd "$REL_DIR" && pwd -P)
WORK_DIR=$(mktemp -d "$REL_DIR/.rkpack.XXXXXXXX")
trap 'rm -rf -- "$WORK_DIR"' EXIT
STAGE_DIR="$WORK_DIR/stage"
VERIFY_DIR="$WORK_DIR/verify"
mkdir "$STAGE_DIR" "$VERIFY_DIR"

cat > "$STAGE_DIR/package-file" << 'EOF'
# NAME		Relative path
package-file	package-file
bootloader	MiniLoaderAll.bin
parameter	parameter.txt
uboot	uboot.img
misc	misc.img
resource	resource.img
boot_linux	boot_linux.img
ramdisk	ramdisk.img
updater	updater.img
sys_prod	sys_prod.img
chip_prod	chip_prod.img
system	system.img
vendor	vendor.img
userdata	userdata.img
EOF

PARTS=(
  MiniLoaderAll.bin
  parameter.txt
  uboot.img
  misc.img
  resource.img
  boot_linux.img
  ramdisk.img
  updater.img
  sys_prod.img
  chip_prod.img
  system.img
  vendor.img
  userdata.img
)

echo "=== Staging partitions from $IMG_DIR ==="
for f in "${PARTS[@]}"; do
  if [ ! -f "$IMG_DIR/$f" ]; then
    echo "[ERROR] Missing partition file: $IMG_DIR/$f"
    exit 1
  fi
  ln -sf "$IMG_DIR/$f" "$STAGE_DIR/$f"
done

echo "=== Packing firmware.img with afptool ==="
"$AFPTOOL" -pack "$STAGE_DIR" "$STAGE_DIR/firmware.img"

echo "=== Wrapping update.img with rkImageMaker (-RK3588) ==="
"$RKIMAGEMAKER" -RK3588 "$IMG_DIR/MiniLoaderAll.bin" "$STAGE_DIR/firmware.img" "$WORK_DIR/update.img" -os_type:androidos

echo "=== Reverse-unpacking & verifying SHA256 of every partition ==="
"$RKIMAGEMAKER" -unpack "$WORK_DIR/update.img" "$VERIFY_DIR"
mkdir -p "$VERIFY_DIR/unpacked"
"$AFPTOOL" -unpack "$VERIFY_DIR/firmware.img" "$VERIFY_DIR/unpacked"

for f in "${PARTS[@]}"; do
  src_hash=$(sha256sum "$IMG_DIR/$f" | awk '{print $1}')
  dst_hash=$(sha256sum "$VERIFY_DIR/unpacked/$f" | awk '{print $1}')
  if [ "$src_hash" != "$dst_hash" ]; then
    echo "[FAIL] SHA256 mismatch on $f!"
    exit 1
  fi
  echo "[OK] $f ($src_hash)"
done

cmp "$IMG_DIR/MiniLoaderAll.bin" "$VERIFY_DIR/boot.bin"
echo "[OK] outer boot.bin"
mv -f "$WORK_DIR/update.img" "$REL_DIR/update.img"

echo "=== Done ==="
ls -lh "$REL_DIR/update.img"
sha256sum "$REL_DIR/update.img" | tee "$REL_DIR/SHA256SUMS"
