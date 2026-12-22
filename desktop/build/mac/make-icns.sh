#!/bin/bash
# Makes assets/icon.icns (the Mac app icon) on a Mac, from the same source as the Windows icon.ico: the gold mark of
# frontend/public/logo-gold.svg as scripts/gold_icon.py prepares it (tighter square canvas; a bolder drawing for the
# smallest size), each size rendered on a clear ground by headless Chrome, as the Windows icon was
# (scripts/render_icon.sh), then packed by iconutil: every size up to 512@2x (1024 px); 16 px from the bolder
# drawing (Windows uses it for 16-24 px), 32 px and up from the mark itself.
#   bash build/mac/make-icns.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$(cd .. && pwd)
tmp=$(mktemp -d)
python3 "$root/scripts/gold_icon.py" svg "$tmp" >/dev/null
set_dir="$tmp/StarkLLM.iconset"
mkdir -p "$set_dir"
draw() { local svg="$tmp/gold-icon.svg"; [ "$2" -lt 32 ] && svg="$tmp/gold-icon-small.svg"; bash "$root/scripts/render_icon.sh" "$svg" "$set_dir/$1" "$2" 1 clear; }
for s in 16 32 128 256 512; do
  draw "icon_${s}x${s}.png" $s
  draw "icon_${s}x${s}@2x.png" $((s * 2))
done
iconutil -c icns "$set_dir" -o assets/icon.icns
ls -l assets/icon.icns
