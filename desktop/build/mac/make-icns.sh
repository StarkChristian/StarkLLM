#!/bin/bash
# Makes assets/icon.icns (the Mac app icon) on a Mac, from the same source as the Windows icon.ico: the gold mark of
# frontend/public/logo-gold.svg, as scripts/gold_icon.py prepares it (tighter square canvas; a bolder drawing for
# the smallest size). Quick Look renders both at 1024 px, sips scales them down, iconutil packs every size up to
# 512@2x: 16 px from the bolder drawing (Windows uses it for 16-24 px), 32 px and up from the mark itself.
#   bash build/mac/make-icns.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
python3 ../scripts/gold_icon.py svg "$tmp" >/dev/null
for f in gold-icon gold-icon-small; do
  qlmanage -t -s 1024 -o "$tmp" "$tmp/$f.svg" >/dev/null
  [ "$(sips -g pixelWidth "$tmp/$f.svg.png" | awk '/pixelWidth/ {print $2}')" = 1024 ] || { echo "$f did not render at 1024 px" >&2; exit 1; }
done
set_dir="$tmp/StarkLLM.iconset"
mkdir -p "$set_dir"
px() { if [ "$1" -lt 32 ]; then echo "$tmp/gold-icon-small.svg.png"; else echo "$tmp/gold-icon.svg.png"; fi; }
for s in 16 32 128 256 512; do
  sips -z $s $s "$(px $s)" --out "$set_dir/icon_${s}x${s}.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) "$(px $((s * 2)))" --out "$set_dir/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$set_dir" -o assets/icon.icns
ls -l assets/icon.icns
