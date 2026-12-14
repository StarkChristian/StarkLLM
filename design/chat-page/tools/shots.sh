#!/bin/bash
# usage: shots.sh <outdir> [sample ...]
C="/c/Program Files/Google/Chrome/Application/chrome.exe"
OUT="$1"; shift
mkdir -p "$OUT"
BASE="file:///$(cd "$(dirname "$0")/.." && pwd -W)"  # this folder as a file address
for s in "$@"; do
  for spec in "dark-chat:theme=dark&modes=webtask" "light-chat:theme=light&modes=compare" "dark-empty:theme=dark&view=empty" "light-empty:theme=light&view=empty" "dark-menu:theme=dark&menu=1&term=1&modes=webtask" "fa-chat:theme=light&lang=fa&modes=webtask" "fa-empty:theme=dark&lang=fa&view=empty" "fa-long:theme=light&lang=fa&at=last"; do
    n="${spec%%:*}"; q="${spec#*:}"
    "$C" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 --window-size=1440,900 --virtual-time-budget=800 --screenshot="$(cygpath -w "$OUT")\\$s-$n.png" "$BASE/$s.html?shot=1&$q" 2>/dev/null
  done
done
ls "$OUT" | wc -l
