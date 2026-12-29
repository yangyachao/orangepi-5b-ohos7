# Sourced from setup.sh and the isolated upgrade tests.
apply_patch() {
  local target="$1" patch_file="$2"
  local upgrade="$REPO_ROOT/patches/upgrades/from46/${patch_file##*/}"
  if [ ! -s "$patch_file" ]; then
    echo "[SKIP] Empty patch: $patch_file"
    return
  fi
  if [ ! -d "$OHOS_ROOT/$target" ]; then
    echo "[WARN] Target repo missing, skipping: $target"
    return
  fi
  if git -C "$OHOS_ROOT/$target" apply --check "$patch_file" 2>/dev/null; then
    git -C "$OHOS_ROOT/$target" apply "$patch_file"
    echo "[APPLIED] $target <- $(basename "$patch_file")"
  elif git -C "$OHOS_ROOT/$target" apply --reverse --check "$patch_file" 2>/dev/null; then
    echo "[ALREADY] $target <- $(basename "$patch_file")"
  elif [ -s "$upgrade" ] && git -C "$OHOS_ROOT/$target" apply --check "$upgrade" 2>/dev/null; then
    # Apply the delta atomically. Keep unrelated working-tree edits intact.
    git -C "$OHOS_ROOT/$target" apply "$upgrade"
    if ! git -C "$OHOS_ROOT/$target" apply --reverse --check "$patch_file"; then
      git -C "$OHOS_ROOT/$target" apply --reverse "$upgrade"
      echo "[ERROR] Incomplete .46 baseline in $target" >&2
      exit 1
    fi
    echo "[UPGRADED] $target <- $(basename "$upgrade")"
  else
    echo "[ERROR] Patch conflict in $target <- $patch_file"
    exit 1
  fi
}
