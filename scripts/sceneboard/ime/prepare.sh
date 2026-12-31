#!/bin/bash
# Run on a disposable KikaInput source copy after the base tablet patch.
set -eu
patch="$(cd "$(dirname "$0")" && pwd)/tablet.patch"
phrases="$(dirname "$patch")/phrases.patch"
cd "${1:?Path to KikaInput copy required}"
test -f entry/src/main/ets/model/KeyboardController.ets
if git apply --check "$patch" 2>/dev/null; then
  git apply "$patch"
else
  git apply --reverse --check "$patch"
fi
cd entry/src/main/resources
for name in down delete return shift 'shift light' 'shift light long'; do
  cp "rawfile/$name.png" "base/media/kb_${name// /_}.png"
done

cd "$OLDPWD"
pinyin="$(dirname "$patch")/pinyin.patch"
# The phrase patch changes version and controller hunks in pinyin.patch.
if ! git apply --reverse --check "$phrases" 2>/dev/null; then
  if git apply --check "$pinyin" 2>/dev/null; then
    git apply "$pinyin"
  else
    git apply --reverse --check "$pinyin"
  fi
  git apply --check "$phrases"
  git apply "$phrases"
fi

if [ "${2:-}" = "--hardkey" ]; then
  hardkey="$(dirname "$patch")/hardkey.patch"
  if git apply --check "$hardkey" 2>/dev/null; then
    git apply "$hardkey"
  else
    git apply --reverse --check "$hardkey"
  fi
fi
