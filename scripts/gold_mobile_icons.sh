#!/bin/bash
# The iOS and Android app icons in gold, from the same source as the Windows and Mac icons: frontend/public/logo-gold.svg
# as scripts/gold_icon.py prepares it (gold-icon.svg, a square canvas tight around the mark), rendered by headless
# Chrome as the Windows icon was (scripts/render_icon.sh). On a Mac:  bash scripts/gold_mobile_icons.sh
#
#   iOS      AppIcon.png 1024 px, the one size Xcode makes every other from; the mark at 74 % of the width on the app
#            navy, no alpha channel (App Store rule). The smallest iOS icon is 40 px, so the bolder drawing that Windows
#            and macOS use below 32 px is never needed.
#   Android  adaptive launcher foreground (mipmap-*dpi, 108 dp: 108-432 px), the mark at 53 % of the width on a clear
#            ground, inside the 66 dp safe zone; the background stays the navy colour resource. The monochrome layer is
#            the shape of the knot only (the system tints it), so it has no colour and is not made here. Play store
#            icon 512 px as the iOS icon, no alpha.
#            minSdk is 29, so the adaptive icon is always used and there are no legacy launcher PNGs.
set -euo pipefail
cd "$(dirname "$0")/.."
NAVY='#0a0d14'
MARK=0.98   # the mark's share of the width of gold-icon.svg's canvas
tmp=$(mktemp -d)
python3 scripts/gold_icon.py svg "$tmp" >/dev/null
svg="$tmp/gold-icon.svg"
draw() { bash scripts/render_icon.sh "$svg" "$1" "$2" "$(python3 -c "print(round($3 / $MARK, 4))")" "$4"; }
draw mobile/ios/StarkLLM/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png 1024 0.742 "$NAVY"
draw mobile/android/play/icon-512.png 512 0.742 "$NAVY"
res=mobile/android/app/src/main/res
for d in mdpi:108 hdpi:162 xhdpi:216 xxhdpi:324 xxxhdpi:432; do
  draw "$res/mipmap-${d%%:*}/ic_launcher_foreground.png" "${d##*:}" 0.528 clear
done
echo "iOS AppIcon.png, Android launcher foregrounds and Play icon written"
