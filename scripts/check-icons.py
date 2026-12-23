#!/usr/bin/env python3
"""The app icons are the gold mark on every platform (scripts/gold_icon.py, gold_mobile_icons.sh, make-icns.sh), at
the sizes each store and system wants, with an alpha channel only where one is allowed:

  iOS      AppIcon.png 1024 px, no alpha channel (App Store rule)
  Android  launcher foreground 108-432 px on a clear ground (the background is the navy colour resource),
           Play store icon 512 px without alpha
  macOS    icon.icns with every size up to 512@2x (1024 px), clear around the mark (no square behind it)
  Windows  icon.ico 16-256 px

    python3 scripts/check-icons.py
"""
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from small_icon import png_decode  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IOS = 'mobile/ios/StarkLLM/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon.png'
PLAY = 'mobile/android/play/icon-512.png'
FOREGROUND = 'mobile/android/app/src/main/res/mipmap-%s/ic_launcher_foreground.png'
DENSITIES = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
ICNS = 'desktop/assets/icon.icns'
ICO = 'desktop/assets/icon.ico'
# icns types of the PNG images: 16, 32, 64, 128, 256, 512, 1024 px; iconutil stores 16 (and 32) px also as ARGB
# (ic04, ic05: "ARGB", then the alpha channel first, packed in runs)
ICNS_TYPES = {b'icp4': 16, b'icp5': 32, b'ic11': 32, b'icp6': 64, b'ic12': 64, b'ic07': 128, b'ic08': 256,
              b'ic13': 256, b'ic09': 512, b'ic14': 512, b'ic10': 1024}

problems = []


def header(data):
    assert data[:8] == b'\x89PNG\r\n\x1a\n', 'not a PNG'
    w, h, depth, colour = struct.unpack('>IIBB', data[16:26])
    return w, h, colour  # colour 2 = RGB, 6 = RGBA


def first_pixel(data):
    """RGBA of the top-left pixel; the first pixel of the first row is stored as it is in every PNG filter."""
    pos, idat = 8, b''
    while pos < len(data):
        n, = struct.unpack('>I', data[pos:pos + 4])
        if data[pos + 4:pos + 8] == b'IDAT':
            idat += data[pos + 8:pos + 8 + n]
        pos += 12 + n
    raw = zlib.decompress(idat)
    return tuple(raw[1:5]) if header(data)[2] == 6 else tuple(raw[1:4]) + (255,)


def gold(rel, data):
    """The visible mark is gold (warm), not the former violet."""
    rows, w, h = png_decode(data)
    r = g = b = n = 0
    for row in rows[::4]:
        for x in range(0, w, 4):
            pr, pg, pb, pa = row[4 * x:4 * x + 4]
            if pa > 128 and pr + pg + pb > 180:  # the mark, not the navy ground
                r, g, b, n = r + pr, g + pg, b + pb, n + 1
    if not n or not (r > b * 1.6 and g > b * 1.2):
        problems.append('%s: the mark is not gold (mean RGB %s)' % (rel, n and tuple(v // n for v in (r, g, b))))


def png(rel, size, alpha):
    data = open(os.path.join(ROOT, rel), 'rb').read()
    w, h, colour = header(data)
    if (w, h) != (size, size):
        problems.append('%s: %dx%d, not %dx%d' % (rel, w, h, size, size))
    if alpha is False and colour != 2:
        problems.append('%s: has an alpha channel (not allowed here)' % rel)
    if alpha is True and (colour != 6 or first_pixel(data)[3] != 0):
        problems.append('%s: not clear around the mark' % rel)
    return data


gold(IOS, png(IOS, 1024, False))
gold(PLAY, png(PLAY, 512, False))
for d, size in DENSITIES.items():
    data = png(FOREGROUND % d, size, True)
gold(FOREGROUND % 'xxxhdpi', data)

icns = open(os.path.join(ROOT, ICNS), 'rb').read()
sizes, pos = {}, 8
while pos < len(icns):
    kind, n = icns[pos:pos + 4], struct.unpack('>I', icns[pos + 4:pos + 8])[0]
    if kind in ICNS_TYPES and icns[pos + 8:pos + 16] == b'\x89PNG\r\n\x1a\n':
        sizes[ICNS_TYPES[kind]] = icns[pos + 8:pos + n]
    elif kind in (b'ic04', b'ic05') and icns[pos + 8:pos + 12] == b'ARGB':
        # the first alpha value follows the first control byte, both for a literal and for a run
        sizes.setdefault({b'ic04': 16, b'ic05': 32}[kind], icns[pos + 13])
    pos += n
for size in (16, 32, 64, 128, 256, 512, 1024):
    if size not in sizes:
        problems.append('%s: no %d px image' % (ICNS, size))
    elif (sizes[size] if isinstance(sizes[size], int) else first_pixel(sizes[size])[3]) != 0:
        problems.append('%s: the %d px image is not clear around the mark' % (ICNS, size))
if 256 in sizes:
    gold(ICNS + ' (256 px)', sizes[256])

ico = open(os.path.join(ROOT, ICO), 'rb').read()
count, = struct.unpack('<H', ico[4:6])
ico_sizes = {(ico[6 + 16 * i] or 256) for i in range(count)}
if not {16, 32, 48, 256} <= ico_sizes:
    problems.append('%s: sizes %s' % (ICO, sorted(ico_sizes)))

if problems:
    print('%d problems with the app icons:\n  %s' % (len(problems), '\n  '.join(problems)))
    sys.exit(1)
print('app icons: gold on iOS, Android, macOS; sizes and alpha as each platform wants')
