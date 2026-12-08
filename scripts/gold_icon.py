#!/usr/bin/env python3
"""Windows app icon for StarkLLM in gold: the mark of frontend/public/logo-gold.svg (the in-app mark, PR #253).

  desktop/assets/icon.ico       16 20 24 32 40 48 64 128 256: window title bar, taskbar, StarkLLM.exe and its
                                shortcuts, installer + uninstaller, tray on a light taskbar
  desktop/assets/tray-dark.ico  16 20 24 32 40 48: tray on a dark taskbar (gold holds there, the violet did not)
  desktop/assets/tray.png       16 px  (fallback tray picture)
  desktop/assets/tray@2x.png    32 px

Sizes 32 px and up are logo-gold.svg itself, only on a tighter square canvas. Below 32 px its band is under 2 px
wide and fades on a light title bar, so 16, 20 and 24 px take a bolder drawing of the same mark: the same centre
lines, crossings and shading, each band half 6 units wider and a thin dark gold edge under every strand layer.

Two steps, as the SVG needs a real renderer (masks, gradients, a blur); headless Chromium draws it as the app does:

  python3 scripts/gold_icon.py svg OUT_DIR    # OUT_DIR/gold-icon.svg (32 px and up), gold-icon-small.svg (16-24 px)
  # render each at its size to OUT_DIR/r<size>.png with a transparent background, for example with playwright:
  #   viewport 400x400, setContent(<svg width=size height=size ...>),
  #   screenshot({clip: {x: 0, y: 0, width: size, height: size}, omitBackground: true})
  python3 scripts/gold_icon.py pack OUT_DIR   # writes the four files above

The mobile icons and the website are not made here.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from small_icon import ico_write, png_decode  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GOLD = os.path.join(ROOT, 'frontend', 'public', 'logo-gold.svg')
ASSETS = os.path.join(ROOT, 'desktop', 'assets')

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
SMALL = (16, 20, 24)   # the bolder drawing
TRAY_SIZES = (16, 20, 24, 32, 40, 48)
GROW = 6.0             # extra width of each band half (units of the 312.64 wide art)
EDGE = 5.0             # dark gold edge on each side (units)
EDGE_COLOUR = '#6b4a0c'
BAND = re.compile(r'<path d="[^"]*" stroke="url\(#vl[ab]\d+[pq]\)"[^>]*/>')
PAINT = re.compile(r'stroke="url\(#[^)]*\)" stroke-width="[\d.]+"')


def variant(src, grow, edge):
    width = 17.7 + grow
    s = src.replace('stroke-width="17.7"', 'stroke-width="%.2f"' % width)
    s = s.replace('stroke-width="34"', 'stroke-width="%.2f"' % (34 + 2 * grow))
    if edge > 0:
        paint = 'stroke="%s" stroke-width="%.2f" stroke-linejoin="round"' % (EDGE_COLOUR, width + 2 * edge)
        for layer in ('url(#vla', 'url(#vlb'):  # under strands, then over strands: each on its own edge
            paths = [m.group(0) for m in BAND.finditer(s) if layer in m.group(0)]
            if not paths:
                raise SystemExit('logo-gold.svg changed: no %s band paths' % layer)
            i = s.find(paths[0])
            s = s[:i] + ''.join(PAINT.sub(paint, p) for p in paths) + s[i:]
    # a square canvas tight around the mark (x -148.7..148.7, y -161.4..116.4 with its shadow) plus the growth
    m = grow / 2 + edge + 3
    side = max(2 * (148.7 + m), 116.4 + 161.4 + 2 * m)
    cy = (116.4 - 161.4) / 2
    return re.sub(r'viewBox="[^"]*"', 'viewBox="%.2f %.2f %.2f %.2f"' % (-side / 2, cy - side / 2, side, side), s,
                  count=1)


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ('svg', 'pack'):
        raise SystemExit(__doc__)
    out = sys.argv[2]
    if sys.argv[1] == 'svg':
        os.makedirs(out, exist_ok=True)
        src = open(GOLD, encoding='utf-8').read()
        open(os.path.join(out, 'gold-icon.svg'), 'w', encoding='utf-8').write(variant(src, 0.0, 0.0))
        open(os.path.join(out, 'gold-icon-small.svg'), 'w', encoding='utf-8').write(variant(src, GROW, EDGE))
        print('render gold-icon-small.svg at', SMALL, 'and gold-icon.svg at',
              tuple(s for s in ICO_SIZES if s not in SMALL), 'to', out + '/r<size>.png')
        return
    blobs = {}
    for sz in ICO_SIZES:
        data = open(os.path.join(out, 'r%d.png' % sz), 'rb').read()
        _, w, h = png_decode(data)
        assert (w, h) == (sz, sz), ('r%d.png' % sz, w, h)
        blobs[sz] = data
    ico_write(os.path.join(ASSETS, 'icon.ico'), blobs)
    ico_write(os.path.join(ASSETS, 'tray-dark.ico'), {sz: blobs[sz] for sz in TRAY_SIZES})
    open(os.path.join(ASSETS, 'tray.png'), 'wb').write(blobs[16])
    open(os.path.join(ASSETS, 'tray@2x.png'), 'wb').write(blobs[32])
    print('wrote icon.ico, tray-dark.ico, tray.png, tray@2x.png in', ASSETS)


if __name__ == '__main__':
    main()
