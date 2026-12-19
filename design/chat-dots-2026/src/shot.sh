#!/bin/bash
# One picture with headless Chrome:  shot.sh out.png 1440,900 "a.html?embed=1&grown=1"
here="$(cd "$(dirname "$0")/.." && pwd)"
command -v cygpath > /dev/null && here="$(cygpath -m "$here")"
"${CHROME:-C:/Program Files/Google/Chrome/Application/chrome.exe}" --headless --disable-gpu --allow-file-access-from-files \
  --hide-scrollbars --virtual-time-budget=2500 --window-size="$2" --screenshot="$1" "file:///$here/$3" 2>&1 | grep -E "Uncaught|CONSOLE"
exit 0
