#!/bin/bash
# Renders one icon PNG from an SVG with headless Chrome (the renderer the Windows icon was made with: the gold mark
# has masks, gradients and a blur), on a clear ground; with a colour, the result is flattened onto it and loses its
# alpha channel (mobile/ios/scripts/make-icon.swift).
#   bash scripts/render_icon.sh <logo.svg> <out.png> <size px> <share of the width> <#rrggbb | clear>
# CHROME= points at another Chrome or Chromium; a throwaway profile is used, nothing is loaded from the network.
set -euo pipefail
svg=$1 out=$2 size=$3 share=$4 bg=$5
chrome=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
here=$(cd "$(dirname "$0")/.." && pwd)
tmp=$(mktemp -d)
cp "$svg" "$tmp/logo.svg"
side=$(python3 -c "print($size * $share)")
pad=$(python3 -c "print(($size - $size * $share) / 2)")
printf '<!doctype html><html><body style="margin:0;background:transparent"><img src="logo.svg" style="display:block;position:absolute;left:%spx;top:%spx;width:%spx;height:%spx"></body></html>' \
  "$pad" "$pad" "$side" "$side" >"$tmp/r.html"
"$chrome" --headless --disable-gpu --no-first-run --no-default-browser-check --user-data-dir="$tmp/profile" \
  --hide-scrollbars --force-device-scale-factor=1 --default-background-color=00000000 --window-size="$size,$size" \
  --screenshot="$tmp/r.png" "file://$tmp/r.html" >/dev/null 2>&1
[ -s "$tmp/r.png" ] || { echo "Chrome did not render $svg" >&2; exit 1; }
if [ "$bg" = clear ]; then cp "$tmp/r.png" "$out"; else swift "$here/mobile/ios/scripts/make-icon.swift" "$tmp/r.png" "$out" "$size" 1 "$bg"; fi
rm -rf "$tmp"
