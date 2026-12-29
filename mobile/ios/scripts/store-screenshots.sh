#!/bin/bash
# The App Store pictures in every language, from the demo (StarkLLMUITests/StoreScreenshots.swift), on the simulators
# Apple asks for: 6.9" iPhone and 13" iPad (the 6.5" pictures are the 6.9" ones scaled to 1284 x 2778 at the end).
#
#   scripts/store-screenshots.sh <out-dir> "<iPhone simulator id> <iPad simulator id>" [languages...]
#
# Pictures go to <out-dir>/<language>/<device>/<n-name>.png. The status bar shows 9:41, full battery and Wi-Fi.
set -euo pipefail
cd "$(dirname "$0")/.."
out="$1"; devices="$2"; shift 2
[ $# -gt 0 ] && langs=("$@") || langs=(en de es fr it tr ar fa zh-Hans ja)
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

title() { python3 -I -c 'import json,sys; d=json.load(open("StarkLLM/Resources/Localizable.xcstrings")); print(d["strings"]["demo_chat_title"]["localizations"][sys.argv[1]]["stringUnit"]["value"].lstrip("‏"))' "$1"; }

for dev in $devices; do
  xcrun simctl boot "$dev" 2>/dev/null || true
  xcrun simctl bootstatus "$dev" -b >/dev/null
  xcrun simctl status_bar "$dev" override --time "9:41" --batteryState discharging --batteryLevel 100 --wifiBars 3 --cellularMode notSupported
  name=$(xcrun simctl list devices -j | python3 -I -c 'import json,sys; d=json.load(sys.stdin); print(next(x["name"] for v in d["devices"].values() for x in v if x["udid"]==sys.argv[1]))' "$dev")
  xcodebuild build-for-testing -project StarkLLM.xcodeproj -scheme StarkLLMAudit -destination "id=$dev" \
    -derivedDataPath build/StoreShots -quiet
  for lang in "${langs[@]}"; do
    # the iPad's status bar shows the date in the system language: the simulator speaks the language of the pictures
    xcrun simctl spawn "$dev" defaults write -g AppleLanguages -array "$lang"
    xcrun simctl spawn "$dev" defaults write -g AppleLocale -string "$lang"
    # an iPad shows the app over the whole screen ("Full Screen Apps"), without the corner that resizes a window
    xcrun simctl spawn "$dev" defaults write com.apple.springboard SBChamoisWindowingEnabled -bool NO
    xcrun simctl spawn "$dev" defaults write com.apple.springboard SBMedusaMultitaskingEnabled -bool NO
    xcrun simctl shutdown "$dev"; xcrun simctl boot "$dev"; xcrun simctl bootstatus "$dev" -b >/dev/null
    xcrun simctl status_bar "$dev" override --time "9:41" --batteryState discharging --batteryLevel 100 --wifiBars 3 --cellularMode notSupported
    rb="$work/$lang-$dev.xcresult"
    TEST_RUNNER_STORE_LANG="$lang" TEST_RUNNER_STORE_CHAT="$(title "$lang")" \
      xcodebuild test-without-building -project StarkLLM.xcodeproj -scheme StarkLLMAudit -destination "id=$dev" \
      -derivedDataPath build/StoreShots -only-testing:StarkLLMUITests/StoreScreenshots -resultBundlePath "$rb" -quiet || true
    dir="$out/$lang/$name"; mkdir -p "$dir" "$work/a"
    rm -rf "$work/a"/*
    xcrun xcresulttool export attachments --path "$rb" --output-path "$work/a" >/dev/null
    python3 -I - "$work/a" "$dir" <<'PY'
import json, os, shutil, sys
src, dst = sys.argv[1], sys.argv[2]
for test in json.load(open(os.path.join(src, "manifest.json"))):
    for a in test.get("attachments", []):
        name = a.get("suggestedHumanReadableName", "")
        base = name.split("_")[0]
        if base[:1].isdigit():
            shutil.copy(os.path.join(src, a["exportedFileName"]), os.path.join(dst, base + ".png"))
PY
    echo "$lang $name: $(ls "$dir" | wc -l | tr -d ' ') pictures"
  done
  xcrun simctl status_bar "$dev" clear
done

# 6.5" (1284 x 2778) from the 6.9" iPhone pictures (1320 x 2868): scaled to the width, the few rows left over cut evenly
find "$out" -path '*iPhone*' -not -path '*6.5*' -name '*.png' | while read -r f; do
  d="$(dirname "$(dirname "$f")")/iPhone 6.5"; mkdir -p "$d"
  sips --resampleWidth 1284 "$f" --out "$d/$(basename "$f")" >/dev/null
  sips --cropToHeightWidth 2778 1284 "$d/$(basename "$f")" >/dev/null
done
