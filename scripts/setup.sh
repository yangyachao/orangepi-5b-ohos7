#!/usr/bin/env bash
set -euo pipefail

# One-click setup script to assemble Orange Pi 5B OpenHarmony 7.0 repos, overlays,
# patches, and prebuilt HAP/bootanimation assets onto a fresh OpenHarmony-v7.0-Release tree.
#
# Usage:
#   bash scripts/setup.sh [/path/to/ohos7] [--display hdmi|lcd2] [--sceneboard]

OHOS_ROOT=""
DISPLAY_PROFILE="hdmi"
SCENEBOARD=false

while [ $# -gt 0 ]; do
  case "$1" in
    --sceneboard) SCENEBOARD=true; shift ;;
    --display)
      DISPLAY_PROFILE="${2:-}"
      shift 2
      ;;
    --display=*)
      DISPLAY_PROFILE="${1#*=}"
      shift
      ;;
    -h|--help)
      echo "Usage: bash $0 [/path/to/ohos7] [--display hdmi|lcd2] [--sceneboard]"
      exit 0
      ;;
    *)
      if [ -z "$OHOS_ROOT" ]; then
        OHOS_ROOT="$1"
        shift
      else
        echo "[ERROR] Unknown argument: $1"
        exit 1
      fi
      ;;
  esac
done

if $SCENEBOARD && { [ "$DISPLAY_PROFILE" != lcd2 ] || [ -z "$OHOS_ROOT" ]; }; then
  echo "SceneBoard requires an explicit isolated source directory and --display lcd2." >&2
  exit 1
fi
OHOS_ROOT="${OHOS_ROOT:-$HOME/ohos7}"
if ! $SCENEBOARD && grep -Eq 'window_manager_use_sceneboard[[:space:]]*=[[:space:]]*true' \
    "$OHOS_ROOT/vendor/orangepi/orangepi_5b/config.json" 2>/dev/null; then
  echo "SceneBoard tree detected. Use --sceneboard or a separate classic tree." >&2
  exit 1
fi
if [ "$DISPLAY_PROFILE" != "hdmi" ] && [ "$DISPLAY_PROFILE" != "lcd2" ]; then
  echo "[ERROR] Unsupported --display '$DISPLAY_PROFILE' (expected: hdmi or lcd2)."
  exit 1
fi
REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BRANCH="OpenHarmony-v7.0-Release"
GH_BASE="https://github.com/yangyachao"

if [ ! -d "$OHOS_ROOT/build" ]; then
  echo "[ERROR] '$OHOS_ROOT' does not look like an OpenHarmony root directory (missing build/)."
  echo "Usage: bash $0 [/path/to/ohos7] [--display hdmi|lcd2] [--sceneboard]"
  exit 1
fi

echo "============================================================"
echo "  Orange Pi 5B OpenHarmony 7.0 Setup"
echo "  OHOS_ROOT : $OHOS_ROOT"
echo "  REPO_ROOT : $REPO_ROOT"
echo "  DISPLAY   : $DISPLAY_PROFILE"
echo "============================================================"

clone_or_update() {
  local url="$1" dest="$2" branch="$3"
  if [ -d "$dest/.git" ]; then
    echo "[SKIP] $dest already exists as a git repo (leaving untouched)."
  else
    rm -rf "$dest"
    mkdir -p "$(dirname "$dest")"
    echo "[CLONE] $url ($branch) -> $dest"
    git clone --depth=1 -b "$branch" "$url" "$dest"
  fi
}

echo ""
echo "=== 1. Cloning board, vendor, and Linux 5.10 kernel sub-repos ==="
clone_or_update "${GH_BASE}/device_board_orangepi.git" "$OHOS_ROOT/device/board/orangepi" "$BRANCH"
clone_or_update "${GH_BASE}/vendor_orangepi.git"       "$OHOS_ROOT/vendor/orangepi"       "$BRANCH"
clone_or_update "${GH_BASE}/linux_5.10_opi.git"        "$OHOS_ROOT/kernel/linux/linux-5.10_rockchip" "$BRANCH"

echo ""
echo "=== 2. Preparing device/soc/rockchip/rk3588s (upstream SoC + OH 7.0 overlay) ==="
if [ ! -d "$OHOS_ROOT/device/soc/rockchip/rk3588s" ]; then
  TMP_SOC="$(mktemp -d)"
  trap 'rm -rf "$TMP_SOC"' EXIT
  echo "[CLONE] Fetching upstream rk3588s base from OpenHarmony-DG/device_soc_rockchip..."
  git clone --depth=1 -b OpenHarmony-6.0-Beta1 https://gitee.com/OpenHarmony-DG/device_soc_rockchip.git "$TMP_SOC/device_soc_rockchip"
  cp -a "$TMP_SOC/device_soc_rockchip/rk3588s" "$OHOS_ROOT/device/soc/rockchip/rk3588s"
fi
echo "[OVERLAY] Applying OH 7.0 rk3588s Display VDI & USB HAL overlays..."
cp -a "$REPO_ROOT/overlays/device/soc/rockchip/rk3588s/hardware/display/BUILD.gn" \
      "$OHOS_ROOT/device/soc/rockchip/rk3588s/hardware/display/BUILD.gn"
rm -rf "$OHOS_ROOT/device/soc/rockchip/rk3588s/hardware/display/src/display_device"
cp -a "$REPO_ROOT/overlays/device/soc/rockchip/rk3588s/hardware/display/src/display_device" \
      "$OHOS_ROOT/device/soc/rockchip/rk3588s/hardware/display/src/display_device"
mkdir -p "$OHOS_ROOT/device/soc/rockchip/common/hal/usb"
cp -a "$REPO_ROOT/overlays/device/soc/rockchip/common/hal/usb/rk3588s" \
      "$OHOS_ROOT/device/soc/rockchip/common/hal/usb/"
mkdir -p "$OHOS_ROOT/kernel/linux/patches/linux-5.10"
cp -a "$REPO_ROOT/overlays/kernel/linux/patches/linux-5.10/orangepi_5b_patch" \
      "$OHOS_ROOT/kernel/linux/patches/linux-5.10/"

echo ""
echo "=== 3. Applying OpenHarmony 7.0 upstream patches ==="
source "$REPO_ROOT/scripts/apply_patch.sh"

apply_patch "build"                                        "$REPO_ROOT/patches/01_build/build.patch"
apply_patch "arkcompiler/taihe_ffi_gen"                    "$REPO_ROOT/patches/01_build/arkcompiler_taihe_ffi_gen.patch"
apply_patch "developtools/hdc"                             "$REPO_ROOT/patches/01_build/developtools_hdc.patch"
apply_patch "developtools/integration_verification"        "$REPO_ROOT/patches/01_build/developtools_integration_verification.patch"
apply_patch "third_party/libjpeg-turbo"                    "$REPO_ROOT/patches/01_build/third_party_libjpeg_turbo.patch"
apply_patch "third_party/toybox"                           "$REPO_ROOT/patches/01_build/third_party_toybox.patch"

apply_patch "base/security/selinux_adapter"                "$REPO_ROOT/patches/02_system/base_security_selinux_adapter.patch"
apply_patch "third_party/selinux"                          "$REPO_ROOT/patches/02_system/third_party_selinux.patch"
apply_patch "base/startup/appspawn"                        "$REPO_ROOT/patches/02_system/base_startup_appspawn.patch"
apply_patch "base/powermgr/power_manager"                  "$REPO_ROOT/patches/02_system/base_powermgr_power_manager.patch"
apply_patch "base/time/time_service"                       "$REPO_ROOT/patches/02_system/base_time_time_service.patch"
apply_patch "foundation/filemanagement/storage_service"    "$REPO_ROOT/patches/02_system/foundation_filemanagement_storage_service.patch"
apply_patch "foundation/bundlemanager/bundle_framework"    "$REPO_ROOT/patches/02_system/foundation_bundlemanager_bundle_framework.patch"
apply_patch "foundation/multimodalinput/input"             "$REPO_ROOT/patches/02_system/foundation_multimodalinput_input.patch"
apply_patch "foundation/ability/ability_runtime" "$REPO_ROOT/patches/02_system/ability_selector.patch"
apply_patch "foundation/window/window_manager"             "$REPO_ROOT/patches/02_system/foundation_window_window_manager.patch"
apply_patch "drivers/peripheral" "$REPO_ROOT/patches/02_system/drivers_peripheral_battery.patch"
apply_patch "base/tee/tee_client" "$REPO_ROOT/patches/02_system/base_tee_tee_client.patch"

apply_patch "drivers/peripheral"                           "$REPO_ROOT/patches/03_drivers_hal/drivers_peripheral_power.patch"
apply_patch "foundation/communication/wifi"                "$REPO_ROOT/patches/03_drivers_hal/foundation_communication_wifi.patch"
apply_patch "foundation/communication/bluetooth"           "$REPO_ROOT/patches/03_drivers_hal/foundation_communication_bluetooth.patch"
apply_patch "foundation/communication/bluetooth_service"           "$REPO_ROOT/patches/03_drivers_hal/foundation_communication_bluetooth_service.patch"
apply_patch "vendor/orangepi"                                      "$REPO_ROOT/patches/03_drivers_hal/vendor_orangepi_media_codec_rgba.patch"

apply_patch "device/board/orangepi" "$REPO_ROOT/patches/02_system/device_board_boot_ring.patch"
apply_patch "device/board/orangepi" "$REPO_ROOT/patches/04_apps_ui/device_board_tablet.patch"
apply_patch "vendor/orangepi" "$REPO_ROOT/patches/04_apps_ui/vendor_tablet.patch"
apply_patch "applications/standard/launcher" "$REPO_ROOT/patches/04_apps_ui/launcher_tablet.patch"
apply_patch "applications/standard/filepicker" "$REPO_ROOT/patches/04_apps_ui/filepicker_tablet.patch"
# Upgrade the previous board override only when the complete old patch matches.
hap_patch="$REPO_ROOT/patches/04_apps_ui/applications_standard_hap_build.patch"
hap_tree="$OHOS_ROOT/applications/standard/hap"
if [ -d "$hap_tree" ] && ! git -C "$hap_tree" apply --reverse --check "$hap_patch" 2>/dev/null; then
  old_hap_patch=$(mktemp)
  sed 's/ && !window_manager_use_sceneboard//g' "$hap_patch" > "$old_hap_patch"
  if git -C "$hap_tree" apply --reverse --check "$old_hap_patch" 2>/dev/null; then
    git -C "$hap_tree" apply --reverse "$old_hap_patch"
  fi
  rm -f "$old_hap_patch"
fi
apply_patch "applications/standard/hap" "$hap_patch"
apply_patch "applications/standard/systemui"               "$REPO_ROOT/patches/04_apps_ui/applications_standard_systemui.patch"
apply_patch "applications/standard/screenlock"             "$REPO_ROOT/patches/04_apps_ui/applications_standard_screenlock.patch"
apply_patch "applications/standard/photos"                 "$REPO_ROOT/patches/04_apps_ui/applications_standard_photos.patch"
apply_patch "applications/standard/settings"               "$REPO_ROOT/patches/04_apps_ui/applications_standard_settings.patch"
apply_patch "applications/standard/app_samples"            "$REPO_ROOT/patches/04_apps_ui/applications_standard_app_samples_kikainput.patch"

echo ""
echo "=== 3b. Applying vendor audio v2.0 & permissions overlays (and display profile: $DISPLAY_PROFILE) ==="
cp -f "$REPO_ROOT/overlays/vendor/orangepi/orangepi_5b/hals/audio/config/audio_policy_config.xml" \
      "$OHOS_ROOT/vendor/orangepi/orangepi_5b/hals/audio/config/audio_policy_config.xml"
cp -f "$REPO_ROOT/overlays/vendor/orangepi/orangepi_5b/hals/audio/alsa_adapter.json" \
      "$OHOS_ROOT/vendor/orangepi/orangepi_5b/hals/audio/alsa_adapter.json"
cp -f "$REPO_ROOT/overlays/vendor/orangepi/orangepi_5b/preinstall-config/install_list_permissions.json" \
      "$OHOS_ROOT/vendor/orangepi/orangepi_5b/preinstall-config/install_list_permissions.json"

if [ "$DISPLAY_PROFILE" = "lcd2" ]; then
  echo "[LCD2] Applying 10.1\" MIPI DSI (LCD2/dsi1) ILI9881C + GT9271 + ES8388 profile..."
  apply_patch "kernel/linux/linux-5.10_rockchip" "$REPO_ROOT/patches/05_lcd2/kernel_linux_5.10_lcd2.patch"
  apply_patch "kernel/linux/linux-5.10_rockchip" "$REPO_ROOT/patches/05_lcd2/kernel_linux_5.10_lcd2_hdmi0_off.patch"
  cp -f "$REPO_ROOT/overlays/lcd2/rk3588s-orangepi-5-lcd.dtsi" \
        "$OHOS_ROOT/device/board/orangepi/orangepi_5b/kernel/drivers/dts/rk3588s-orangepi-5-lcd.dtsi"
  # build_kernel.sh keeps the kernel tree DTS, so update linux-5.10_rockchip too.
  cp -f "$REPO_ROOT/overlays/lcd2/rk3588s-orangepi-5-lcd.dtsi" \
        "$OHOS_ROOT/kernel/linux/linux-5.10_rockchip/arch/arm64/boot/dts/rockchip/rk3588s-orangepi-5-lcd.dtsi"
  cp -f "$REPO_ROOT/overlays/lcd2/alsa_adapter.json" \
        "$OHOS_ROOT/vendor/orangepi/orangepi_5b/hals/audio/alsa_adapter.json"
  cp -f "$REPO_ROOT/overlays/lcd2/display_manager_config.xml" \
        "$OHOS_ROOT/vendor/orangepi/orangepi_5b/custom_config/window/display_manager_config.xml"
fi

echo ""
echo "=== 4. Installing prebuilt signed HAPs and custom boot animation ==="
tablet_dir="$OHOS_ROOT/device/board/orangepi/orangepi_5b/resources/hap/tablet"
mkdir -p "$tablet_dir"
(cd "$REPO_ROOT/prebuilt/hap" && sha256sum -c tablet.sha256)
while read -r digest file; do
  install -m 0644 "$REPO_ROOT/prebuilt/hap/$file" "$tablet_dir/$file"
done < "$REPO_ROOT/prebuilt/hap/tablet.sha256"
keyboard="$REPO_ROOT/prebuilt/hap/kikaInput.hap"
if $SCENEBOARD; then
  keyboard="$REPO_ROOT/scripts/sceneboard/ime/kikaInput.hap"
fi
install -m 0644 "$keyboard" "$OHOS_ROOT/applications/standard/hap/kikaInput.hap"
cp -a "$REPO_ROOT/prebuilt/graphic/bootpic.zip"        "$OHOS_ROOT/foundation/graphic/graphic_2d/frameworks/bootanimation/data/bootpic.zip"
cp -a "$REPO_ROOT/prebuilt/graphic/bootvideo.mp4"      "$OHOS_ROOT/foundation/graphic/graphic_2d/frameworks/bootanimation/data/bootvideo.mp4"
mkdir -p "$OHOS_ROOT/device/board/orangepi/orangepi_5b/startup/early_boot_ring"
cp -f "$REPO_ROOT/scripts/early_boot_ring/early_boot_ring.c" \
      "$REPO_ROOT/scripts/early_boot_ring/early_boot_logo.h" \
      "$REPO_ROOT/scripts/early_boot_ring/early_boot_logo_4k.h" \
      "$REPO_ROOT/scripts/early_boot_ring/BUILD.gn" \
      "$OHOS_ROOT/device/board/orangepi/orangepi_5b/startup/early_boot_ring/"

if [ "$DISPLAY_PROFILE" = "lcd2" ]; then
  echo "[LCD2] Installing 90° CCW upright landscape boot logos & bootanimation..."
  cp -f "$REPO_ROOT/overlays/lcd2/logo.bmp"        "$OHOS_ROOT/device/board/orangepi/orangepi_5b/kernel/logo.bmp"
  cp -f "$REPO_ROOT/overlays/lcd2/logo_kernel.bmp" "$OHOS_ROOT/device/board/orangepi/orangepi_5b/kernel/logo_kernel.bmp"
  cp -f "$REPO_ROOT/overlays/lcd2/bootpic.zip"     "$OHOS_ROOT/foundation/graphic/graphic_2d/frameworks/bootanimation/data/bootpic.zip"
  cp -f "$REPO_ROOT/overlays/lcd2/bootvideo.mp4"   "$OHOS_ROOT/foundation/graphic/graphic_2d/frameworks/bootanimation/data/bootvideo.mp4"
fi

# Keep version stamping outside the reversible tablet patch.
for arch in arm arm64; do
  para="$OHOS_ROOT/device/board/orangepi/orangepi_5b/cfg/etc/param/$arch/ohos.para"
  version="opi5b.20261225.24-$DISPLAY_PROFILE"
  sed -i "s/^const\.product\.incremental\.version=.*/const.product.incremental.version=$version/" "$para"
  grep -Fxq "const.product.incremental.version=$version" "$para"
done

echo ""
echo "============================================================"
if $SCENEBOARD; then
  if [ -d "$OHOS_ROOT/.repo" ]; then
    mkdir -p "$OHOS_ROOT/.repo/local_manifests"
    for manifest in calculator.xml sceneboard_apps.xml; do
      dest="$OHOS_ROOT/.repo/local_manifests/$manifest"
      if [ -f "$dest" ] && ! cmp -s "$REPO_ROOT/scripts/sceneboard/$manifest" "$dest"; then
        echo "[ERROR] Custom manifest differs: $dest. Merge the local changes first." >&2
        exit 1
      fi
      install -m 0644 "$REPO_ROOT/scripts/sceneboard/$manifest" "$dest"
    done
  fi
  if [ -d "$OHOS_ROOT/applications/standard/calculator" ]; then
    apply_patch "applications/standard/calculator" "$REPO_ROOT/patches/04_apps_ui/applications_calculator.patch"
  fi
  apply_patch "foundation/communication/netmanager_ext" "$REPO_ROOT/patches/06_sceneboard/vpn.patch"
  apply_patch "base/update/updater" "$REPO_ROOT/patches/06_sceneboard/write_updater.patch"
  apply_patch "foundation/arkui/ace_engine" "$REPO_ROOT/patches/06_sceneboard/rawfile.patch"
  apply_patch "foundation/arkui/ace_engine" "$REPO_ROOT/patches/06_sceneboard/pc_corners.patch"
  apply_patch "foundation/multimodalinput/input" "$REPO_ROOT/patches/06_sceneboard/mmi_resize.patch"
  apply_patch "foundation/communication/wifi" "$REPO_ROOT/patches/06_sceneboard/wifi_roam.patch"
  apply_patch "foundation/communication/wifi" "$REPO_ROOT/patches/06_sceneboard/wifi_p2p.patch"
  apply_patch "foundation/CastEngine/castengine_wifi_display" "$REPO_ROOT/patches/06_sceneboard/wfd_source.patch"
  apply_patch "third_party/wpa_supplicant" "$REPO_ROOT/patches/06_sceneboard/wfd_channels.patch"
  apply_patch "device/board/orangepi" "$REPO_ROOT/patches/06_sceneboard/device_board_bcmdhd_modules.patch"
  apply_patch "foundation/window/window_manager" "$REPO_ROOT/patches/06_sceneboard/window_cfi.patch"
  apply_patch "foundation/window/window_manager" "$REPO_ROOT/patches/06_sceneboard/window_focus.patch"
  apply_patch "foundation/window/window_manager" "$REPO_ROOT/patches/06_sceneboard/pc_maximize.patch"
  apply_patch "foundation/graphic/graphic_2d" "$REPO_ROOT/patches/06_sceneboard/gl_capture.patch"
  apply_patch "foundation/graphic/graphic_2d" "$REPO_ROOT/patches/06_sceneboard/render_commit.patch"
  apply_patch "foundation/graphic/graphic_2d" "$REPO_ROOT/patches/06_sceneboard/hdmi_mode_transition.patch"
  apply_patch "foundation/graphic/graphic_2d" "$REPO_ROOT/patches/06_sceneboard/egl_swap_finish.patch"
  apply_patch "foundation/window/window_manager" "$REPO_ROOT/patches/06_sceneboard/lcd2_screen.patch"
  python3 "$REPO_ROOT/scripts/sceneboard/dialog_profiles.py" "$OHOS_ROOT"
  python3 "$REPO_ROOT/scripts/sceneboard/configure.py" "$OHOS_ROOT"
fi
echo "  Setup complete! Ready to build:"
echo "    cd $OHOS_ROOT"
echo "    ./build.sh --product-name ohos-sdk --ccache"
echo "    ./build.sh --product-name orangepi_5b --ccache"
echo "============================================================"
