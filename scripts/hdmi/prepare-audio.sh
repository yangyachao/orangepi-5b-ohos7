#!/usr/bin/env bash
# Run after the standard SceneBoard setup, before building the HDMI audio targets.
set -euo pipefail
REPO_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OHOS_ROOT=${1:?Pass the OpenHarmony source root}
test -d "$OHOS_ROOT/device/board/orangepi/orangepi_5b/hardware/audio/src"
source "$REPO_ROOT/scripts/apply_patch.sh"
apply_patch device/board/orangepi "$REPO_ROOT/patches/03_drivers_hal/device_board_alsa_optional_mixer.patch"
