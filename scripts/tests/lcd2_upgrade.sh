#!/usr/bin/env bash
# Compare a clean checkout and .46 -> current without writing to the live OH tree.
set -euo pipefail
REPO_ROOT=$(cd "$(dirname "$0")/../.." && pwd)
source_dir=${1:-$HOME/ohos7}
OHOS_ROOT=$(mktemp -d)
trap 'rm -rf -- "$OHOS_ROOT"' EXIT
source "$REPO_ROOT/scripts/apply_patch.sh"
check_upgrade() {
    local target=$1 relative=$2 checkout="$OHOS_ROOT/$1"
    local patch="$REPO_ROOT/$relative" files=()
    while IFS= read -r f; do files+=("$f"); done < <(sed -n 's|^+++ b/||p' "$patch")
    mkdir -p "$checkout"
    git -C "$source_dir/$target" archive HEAD "${files[@]}" | tar xf - -C "$checkout"
    git -C "$checkout" init -q
    apply_patch "$target" "$patch"
    apply_patch "$target" "$patch"
    git -C "$checkout" add .
    git -C "$checkout" apply -R "$patch"
    git -C "$REPO_ROOT" show "47b0980:$relative" | git -C "$checkout" apply
    apply_patch "$target" "$patch"
    apply_patch "$target" "$patch"
    git -C "$checkout" diff --exit-code
}
check_upgrade foundation/window/window_manager patches/06_sceneboard/lcd2_screen.patch
check_upgrade applications/standard/calculator patches/04_apps_ui/applications_calculator.patch
