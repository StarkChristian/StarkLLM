#!/bin/sh
# One framed screenshot: shot1.sh <page> <query> <w> <h> <dev> <out.png>   (run from design/mobile-chat)
CHROME="${CHROME:-/c/Program Files/Google/Chrome/Application/chrome.exe}"
DIR="$(pwd -W 2>/dev/null || pwd)"
W=$(( $3 + 80 )); H=$(( $4 + 80 )); [ $W -lt 520 ] && W=520
Q=$(printf '%s' "$2" | sed 's/&/%26/g; s/=/%3D/g')
BG=light; case "$2" in *theme=dark*) BG=dark;; esac
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=2 --allow-file-access-from-files \
  --window-size="$W,$H" --virtual-time-budget=2500 --screenshot="$DIR/$6" \
  "file:///$DIR/frame.html?p=$1&q=$Q&w=$3&h=$4&dev=$5&bg=$BG" >/dev/null 2>&1
