#!/bin/sh
# Screenshots of the warm colours (owner request 14 Dec): F-drawer, light + three dark browns, en and fa, phone and tablet.
# Run from design/mobile-chat. Output: shots/col-<pal>-<device>-<lang>-<screen>.png
S=tools/shot1.sh
for L in en fa; do
  for P in light d1 d2 d3; do
    if [ $P = light ]; then Q="theme=light"; else Q="theme=dark&pal=$P"; fi
    sh $S f-drawer.html "$Q&lang=$L&view=home" 390 844 phone shots/col-$P-phone-$L-home.png
    sh $S f-drawer.html "$Q&lang=$L&view=chat" 390 844 phone shots/col-$P-phone-$L-chat.png
    sh $S f-drawer.html "$Q&lang=$L&view=chat&sheet=drawer" 390 844 phone shots/col-$P-phone-$L-drawer.png
    sh $S f-drawer.html "$Q&lang=$L&view=home" 1194 834 tablet shots/col-$P-tablet-$L-home.png
    sh $S f-drawer.html "$Q&lang=$L&view=chat" 1194 834 tablet shots/col-$P-tablet-$L-chat.png
  done
done
