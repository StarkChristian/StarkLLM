#!/bin/bash
# Makes assets/icon.icns (the Mac app icon) on a Mac, from the vector logo assets/logo-f.svg (the same mark as
# assets/Logo.png): Quick Look renders it at 1024 px, sips scales it down, iconutil packs every size up to 512@2x.
#   bash build/mac/make-icns.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
qlmanage -t -s 1024 -o "$tmp" assets/logo-f.svg >/dev/null
big="$tmp/logo-f.svg.png"
[ "$(sips -g pixelWidth "$big" | awk '/pixelWidth/ {print $2}')" = 1024 ] || { echo "the logo did not render at 1024 px" >&2; exit 1; }
set_dir="$tmp/StarkLLM.iconset"
mkdir -p "$set_dir"
for s in 16 32 128 256 512; do
  sips -z $s $s "$big" --out "$set_dir/icon_${s}x${s}.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) "$big" --out "$set_dir/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$set_dir" -o assets/icon.icns
ls -l assets/icon.icns
