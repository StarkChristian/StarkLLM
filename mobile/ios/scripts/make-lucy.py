"""Lucy for iOS: the still picture of frontend/src/assets/lucy/lucy-markup.html, the same shapes as the desktop app
and the Android app (Lucy.kt). Without the soft floor shadow (a blur filter) and without the names the page's CSS
needs, in a square around her, so it fits as an icon
(28 points: the size of a tab bar picture; elsewhere Brand.lucyIcon scales her). Run again when the markup changes:
    python3 mobile/ios/scripts/make-lucy.py
"""
import os
import re

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..")
src = open(os.path.join(root, "frontend", "src", "assets", "lucy", "lucy-markup.html"), encoding="utf-8").read()
svg = re.sub(r"\s*<title[^>]*>.*?</title>", "", src, flags=re.S)
svg = re.sub(r"\s*<filter .*?</filter>", "", svg, flags=re.S)
svg = re.sub(r"\s*<ellipse class=\"lucy-shadow\"[^>]*/>", "", svg)
svg = re.sub(r' (class|data-state|role|aria-labelledby)="[^"]*"', "", svg)
# her figure is x 108..1150, y 30..958: a square of 1060 around it
svg = re.sub(r'viewBox="[^"]*"', 'viewBox="99 -36 1060 1060" width="28" height="28"', svg, count=1)
assert "filter" not in svg and "class=" not in svg
out = os.path.normpath(os.path.join(root, "mobile", "ios", "StarkLLM", "Resources", "Assets.xcassets", "Lucy.imageset", "lucy.svg"))
open(out, "w", encoding="utf-8").write(re.sub(r"\n\s*\n", "\n", svg))
print(out)
