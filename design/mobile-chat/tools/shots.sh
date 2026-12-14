#!/bin/sh
# All screenshots of the comparison page and the PDF, into shots/ (run from design/mobile-chat; needs Chrome)
cd "$(dirname "$0")/.." || exit 1
mkdir -p shots
S=tools/shot1.sh
PH="390 844 phone"; CV="340 354 cover"; FL="412 1004 flip"; TB="1194 834 tablet"
for v in f-drawer f-tabs b-paper c-focus; do
  for t in dark light; do
    sh $S $v.html "theme=$t&lang=en&view=chat" $PH shots/$v-phone-$t-en-chat.png
    sh $S $v.html "theme=$t&lang=fa&view=empty" $PH shots/$v-phone-$t-fa-empty.png
  done
  sh $S $v.html "theme=dark&lang=fa&view=chat" $PH shots/$v-phone-dark-fa-chat.png
  sh $S $v.html "theme=light&lang=en&view=empty" $PH shots/$v-phone-light-en-empty.png
  sh $S $v.html "theme=dark&lang=en&view=chat&sheet=plus&modes=webtask&term=1" $PH shots/$v-phone-dark-en-plus.png
  sh $S $v.html "theme=light&lang=fa&view=chat&sheet=source" $PH shots/$v-phone-light-fa-source.png
  sh $S $v.html "theme=dark&lang=fa&view=chat&sheet=drawer" $PH shots/$v-phone-dark-fa-drawer.png
  sh $S $v.html "theme=light&lang=en&view=chat&modes=webtask" $PH shots/$v-phone-light-en-mode.png
  sh $S $v.html "theme=dark&lang=en&view=chat" $CV shots/$v-cover-dark-en-chat.png
  sh $S $v.html "theme=light&lang=fa&view=empty" $CV shots/$v-cover-light-fa-empty.png
  sh $S $v.html "theme=light&lang=en&view=chat&at=last" $FL shots/$v-flip-light-en-chat.png
  sh $S $v.html "theme=dark&lang=fa&view=chat&posture=flex" $FL shots/$v-flip-dark-fa-flex.png
  sh $S $v.html "theme=light&lang=en&view=chat&sheet=source" $TB shots/$v-tablet-light-en-source.png
  sh $S $v.html "theme=dark&lang=fa&view=chat" $TB shots/$v-tablet-dark-fa-chat.png
done
# the Persian file name and the long Persian answer
sh $S f-drawer.html "theme=light&lang=fa&view=chat&at=last" $PH shots/f-drawer-phone-light-fa-long.png
sh $S b-paper.html "theme=dark&lang=fa&view=chat&at=last" $PH shots/b-paper-phone-dark-fa-long.png
# the today dashboard F-drawer opens on (owner decision 14 Dec)
sh $S f-drawer.html "theme=dark&lang=en&view=home" $PH shots/f-drawer-phone-dark-en-home.png
sh $S f-drawer.html "theme=light&lang=fa&view=home" $PH shots/f-drawer-phone-light-fa-home.png
sh $S f-drawer.html "theme=dark&lang=fa&view=home&posture=flex" $FL shots/f-drawer-flip-dark-fa-home-flex.png
sh $S f-drawer.html "theme=light&lang=en&view=home" $TB shots/f-drawer-tablet-light-en-home.png
