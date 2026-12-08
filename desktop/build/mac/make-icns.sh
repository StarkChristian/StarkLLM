#!/bin/bash
# Makes assets/icon.icns (the Mac app icon) from assets/Logo.png, on a Mac: sips and iconutil.
# Logo.png is 512 px, so the largest image is 512 px (no 1024 px "512@2x").
#   bash build/mac/make-icns.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
set_dir=$(mktemp -d)/StarkLLM.iconset
mkdir -p "$set_dir"
for s in 16 32 128 256 512; do
  sips -z $s $s assets/Logo.png --out "$set_dir/icon_${s}x${s}.png" >/dev/null
  d=$((s * 2))
  [ $d -le 512 ] && sips -z $d $d assets/Logo.png --out "$set_dir/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$set_dir" -o assets/icon.icns
ls -l assets/icon.icns
