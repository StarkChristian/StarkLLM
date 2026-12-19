#!/bin/bash
# All pictures of png/ (headless Chrome)
cd "$(dirname "$0")" || exit 1
out="$(cd .. && pwd)/png"; command -v cygpath > /dev/null && out="$(cygpath -m "$out")"
mkdir -p "$out"
bash shot.sh "$out/overview.png" 2160,1150 overview.html
bash shot.sh "$out/overview-fa-light.png" 2160,1150 "overview.html?lang=fa&theme=paper"
for v in a b c; do
  bash shot.sh "$out/$v-long-dark.png" 1440,900 "$v.html?embed=1"
  bash shot.sh "$out/$v-long-dark-grown.png" 1440,900 "$v.html?embed=1&grown=1"
  bash shot.sh "$out/$v-long-light-grown.png" 1440,900 "$v.html?embed=1&grown=1&theme=paper&cur=20"
  bash shot.sh "$out/$v-short-light-grown.png" 1440,900 "$v.html?embed=1&grown=1&chat=short&theme=paper&hover=2"
  bash shot.sh "$out/$v-long-persian-grown.png" 1440,900 "$v.html?embed=1&grown=1&lang=fa&cur=30"
  bash shot.sh "$out/$v-narrow.png" 1024,768 "$v.html?embed=1&width=narrow"
done
bash shot.sh "$out/c-list-open.png" 1440,900 "c.html?embed=1&panel=1"
bash shot.sh "$out/c-list-search-persian.png" 1440,900 "c.html?embed=1&panel=1&lang=fa&theme=paper&q=%D9%82%D8%B3%D8%B7"
bash shot.sh "$out/narrow-list-open.png" 1024,768 "a.html?embed=1&width=narrow&panel=1"
bash shot.sh "$out/phone-list-open.png" 500,800 "a.html?embed=1&width=phone&panel=1"
bash shot.sh "$out/b-day-window.png" 1440,900 "b.html?embed=1&grown=1&hover=1"
bash shot.sh "$out/a-touch.png" 1440,900 "a.html?embed=1&grown=1&touch=1&theme=paper"
