#!/usr/bin/env python3
"""Small-size app icon for StarkLLM: a flat, thick trefoil knot (the mark F).

Since 2.8 the Windows icon and the tray pictures are the gold mark, made by scripts/gold_icon.py: running this
script writes the violet files again. It is kept for logo-f-small.svg and favicon.ico.

The shaded 3D knot (desktop/assets/logo-f.svg) turns to mush below ~48 px.
This script draws a flat variant made for small sizes and rebuilds:

  desktop/assets/icon.ico        16 20 24 32 40 48 flat variant (#8c14fc),
                                 64 128 256 shaded art from logo-mark.png
  desktop/assets/tray-dark.ico   16 20 24 32 40 48 flat variant in #b78cff,
                                 for the Windows tray on a dark taskbar
  desktop/assets/tray.png        16 px  (fallback tray picture)
  desktop/assets/tray@2x.png     32 px
  frontend/public/favicon.ico    16 24 32 48 flat variant, 64 shaded
  desktop/assets/logo-f-small.svg  vector of the flat variant

The shaded sizes are box-filtered from the 512 px logo-mark.png with
premultiplied alpha, and their half-transparent edge pixels are pulled
towards the dark violet of the band: a light rim on those pixels showed as a
white fringe on dark taskbars.

Pure Python (zlib + struct), no image libraries: the knot centre line is the
logo's trefoil (see knot_model), every pixel is sampled 8x8 against the
distance to the band and box-filtered down.

  python3 scripts/small_icon.py                      # write the assets
  python3 scripts/small_icon.py --preview out.png    # also an old/new sheet
  python3 scripts/small_icon.py --preview out.png --dry --extra a.png:b.png ...
      --dry: sheet only; --extra old:new pairs of other renders to compare
"""
import math
import os
import re
import struct
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'desktop', 'assets')
GEOM = os.path.join(ROOT, 'frontend', 'src', 'components', 'knotGeometry.js')
ICO = os.path.join(ASSETS, 'icon.ico')
TRAY_DARK = os.path.join(ASSETS, 'tray-dark.ico')
FAVICON = os.path.join(ROOT, 'frontend', 'public', 'favicon.ico')
TRAY = os.path.join(ASSETS, 'tray.png')
TRAY2 = os.path.join(ASSETS, 'tray@2x.png')
SVG = os.path.join(ASSETS, 'logo-f-small.svg')
MARK = os.path.join(ASSETS, 'logo-mark.png')

VIOLET = (0x8c, 0x14, 0xfc)  # brand violet
LIGHT = (0xb7, 0x8c, 0xff)   # light violet: the tray on a dark taskbar
DEEP = (0x3d, 0x0c, 0x8c)    # dark violet of the shaded band: colour of the anti-aliased edge
OUTLINE = (0x24, 0x06, 0x5a)  # outline of the flat variant

LOBE = 2.4  # trefoil shape, see knot_model(): the logo is 2.0, 2.4 opens the holes for the thick band

# Per size: band width (px), gap around an over-crossing (px), fill = outer extent / canvas,
# line = dark outline (px, inside the gap) so the violet holds on light grounds and a red tile;
# none at 16-24 px, where it would close the holes.
SPECS = {
    16: dict(w=2.0, gap=1.0, fill=0.92, line=0.0),
    20: dict(w=2.5, gap=0.9, fill=0.92, line=0.0),
    24: dict(w=3.0, gap=1.0, fill=0.91, line=0.0),
    32: dict(w=4.0, gap=1.25, fill=0.91, line=0.6),
    40: dict(w=4.6, gap=1.5, fill=0.90, line=0.7),
    48: dict(w=5.2, gap=1.7, fill=0.90, line=0.8),
}
SHADED = (64, 128, 256)
SS = 8  # supersampling per axis


# ---------------------------------------------------------------- geometry
def _points(d):
    return [tuple(map(float, p.split())) for p in re.findall(r'[ML]([\d.\-]+ [\d.\-]+)', d)]


def arc(pts):
    s = [0.0]
    for i in range(len(pts)):
        s.append(s[-1] + math.dist(pts[i], pts[(i + 1) % len(pts)]))
    return s  # s[i] for point i, s[n] = total length


def point_at(pts, s, t):
    total = s[-1]
    t %= total
    lo, hi = 0, len(pts)
    while hi - lo > 1:
        m = (lo + hi) // 2
        if s[m] <= t:
            lo = m
        else:
            hi = m
    a, b = pts[lo], pts[(lo + 1) % len(pts)]
    f = (t - s[lo]) / (s[lo + 1] - s[lo])
    return (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))


def sub_line(pts, s, t0, t1, step=0.6):
    k = max(2, int((t1 - t0) / step) + 1)
    return [point_at(pts, s, t0 + (t1 - t0) * i / (k - 1)) for i in range(k)]


def crossings(pts, s):
    """Self-intersections of the closed polyline: list of (sa, sb, point)."""
    n = len(pts)
    out = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts[j], pts[(j + 1) % n]
            den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
            if abs(den) < 1e-12:
                continue
            u = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
            v = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den
            if 0 <= u < 1 and 0 <= v < 1:
                p = (a[0] + u * (b[0] - a[0]), a[1] + u * (b[1] - a[1]))
                out.append((s[i] + u * (s[i + 1] - s[i]), s[j] + v * (s[j + 1] - s[j]), p))
    return out


def _unit(v):
    n = math.hypot(*v) or 1.0
    return (v[0] / n, v[1] / n)


def knot_model(lobe=2.0, n=480):
    """Centre line, its arc length and the arc-length position of each over crossing.

    The mark is the trefoil x = sin t + a sin 2t, y = cos t - a cos 2t; the
    logo itself uses a = 2 (knotGeometry.js is that curve). A larger `a` opens
    the inner triangle, which the thick small-size band needs. Which strand is
    on top is taken from the logo: knotGeometry.js lists every over strand as a
    run of centre-line points, and at each crossing the branch whose direction
    matches that run is drawn on top.
    """
    src = open(GEOM, encoding='utf-8').read()
    ref = _points(re.search(r"full: '([^']+)'", src).group(1))
    rcx = (min(p[0] for p in ref) + max(p[0] for p in ref)) / 2
    rcy = sum(p[1] for p in ref) / len(ref)  # rotation centre of the logo curve
    ref_over = []
    for d in re.findall(r"\{ d: '([^']+)'", src):
        run = _points(d)
        m = len(run) // 2
        ref_over.append((math.atan2(run[m][1] - rcy, run[m][0] - rcx),
                         _unit((run[m + 1][0] - run[m - 1][0], run[m + 1][1] - run[m - 1][1]))))
    pts = [(math.sin(t) + lobe * math.sin(2 * t), math.cos(t) - lobe * math.cos(2 * t))
           for t in (2 * math.pi * i / n for i in range(n))]
    s = arc(pts)
    overs = []
    for sa, sb, p in crossings(pts, s):
        ang = math.atan2(p[1], p[0])
        _, tang = min(ref_over, key=lambda r: abs(math.remainder(r[0] - ang, 2 * math.pi)))
        best = None
        for t in (sa, sb):
            q, r = point_at(pts, s, t + 0.05), point_at(pts, s, t - 0.05)
            d = _unit((q[0] - r[0], q[1] - r[1]))
            al = abs(d[0] * tang[0] + d[1] * tang[1])
            if best is None or al > best[0]:
                best = (al, t)
        overs.append(best[1])
    return pts, s, overs


# ---------------------------------------------------------------- raster
def seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    l2 = dx * dx + dy * dy
    t = ((px - ax) * dx + (py - ay) * dy) / l2 if l2 else 0.0
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    ex, ey = ax + t * dx - px, ay + t * dy - py
    return ex * ex + ey * ey


class Lines:
    """Polyline segments bucketed per output pixel for fast distance queries."""

    def __init__(self, polylines, size, reach, closed=False):
        self.buckets = {}
        for pl in polylines:
            n = len(pl)
            rng = range(n) if closed else range(n - 1)
            for i in rng:
                a, b = pl[i], pl[(i + 1) % n]
                x0 = int(math.floor(min(a[0], b[0]) - reach))
                x1 = int(math.floor(max(a[0], b[0]) + reach))
                y0 = int(math.floor(min(a[1], b[1]) - reach))
                y1 = int(math.floor(max(a[1], b[1]) + reach))
                for y in range(max(0, y0), min(size - 1, y1) + 1):
                    for x in range(max(0, x0), min(size - 1, x1) + 1):
                        self.buckets.setdefault((x, y), []).append((a[0], a[1], b[0], b[1]))

    def segs(self, x, y):
        return self.buckets.get((x, y), ())


def min_d2(segs, px, py):
    m = 1e18
    for ax, ay, bx, by in segs:
        d = seg_dist2(px, py, ax, ay, bx, by)
        if d < m:
            m = d
    return m


def render(size, spec, dy=0.0, k_adj=1.0, colour=VIOLET, outline=True, ss=SS):
    """RGBA rows (list of bytearrays) of the flat knot at `size` px."""
    pts, s, overs = knot_model(LOBE)
    w, gap, fill = spec['w'], spec['gap'], spec['fill']
    line = spec['line'] if outline else 0.0
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys))
    k = (fill * size - w - 2 * line) / span * k_adj  # the outline stays inside the fill

    def tf(p):
        return ((p[0] - cx) * k + size / 2, (p[1] - cy) * k + size / 2 + dy)

    hw = w / 2
    cut = hw + gap  # the gap includes the outline
    # lengths along the centre line in px -> model units
    over_len = (cut + 2.5 * w) / k
    cut_len = (cut + 0.6 * w) / k
    over_lines = [[tf(p) for p in sub_line(pts, s, t - over_len, t + over_len)] for t in overs]
    cut_lines = [[tf(p) for p in sub_line(pts, s, t - cut_len, t + cut_len)] for t in overs]
    reach = cut + 1.5
    full = Lines([[tf(p) for p in pts]], size, reach, closed=True)
    ov = Lines(over_lines, size, reach)
    cu = Lines(cut_lines, size, reach)
    hw2, lw2, cut2 = hw * hw, (hw + line) ** 2, cut * cut
    rows = []
    for y in range(size):
        row = bytearray(size * 4)
        for x in range(size):
            fs, cs, os_ = full.segs(x, y), cu.segs(x, y), ov.segs(x, y)
            if not (fs or os_):
                continue
            band = edge = 0
            for sy in range(ss):
                py = y + (sy + 0.5) / ss
                for sx in range(ss):
                    px = x + (sx + 0.5) / ss
                    do = min_d2(os_, px, py) if os_ else 1e18
                    df = 1e18
                    if do > hw2 and fs and not (cs and min_d2(cs, px, py) <= cut2):
                        df = min_d2(fs, px, py)
                    d = min(do, df)
                    if d <= hw2:
                        band += 1  # the band wins over any outline, so the ends of an over strand leave no arc
                    elif d <= lw2:
                        edge += 1
            n = band + edge
            if n:
                col = [round((colour[c] * band + OUTLINE[c] * edge) / n) for c in range(3)]
                row[x * 4:x * 4 + 4] = bytes(col + [round(255 * n / (ss * ss))])
        rows.append(row)
    return rows


def fuzz(rows):
    """Share of half-covered pixels: low = crisp edges."""
    t = tot = 0.0
    for row in rows:
        for i in range(3, len(row), 4):
            a = row[i] / 255
            t += a * (1 - a)
            tot += a
    return t / (tot or 1)


def hinting(size):
    """Small hinting search (vertical shift, slight scale) scored at 4x4 sampling."""
    best = None
    for dy in (-0.5, -0.375, -0.25, -0.125, 0.0, 0.125, 0.25, 0.375):
        for ka in (0.95, 0.965, 0.98, 0.99, 1.0):
            f = fuzz(render(size, SPECS[size], dy, ka, ss=4))
            if best is None or f < best[0]:
                best = (f, dy, ka)
    return best[1], best[2]


def defringe(rows):
    """Half-transparent edge pixels take the dark violet of the band in proportion
    to their transparency, so no light rim shows on a dark background."""
    out = []
    for row in rows:
        r = bytearray(row)
        for i in range(0, len(r), 4):
            a = r[i + 3]
            if a <= 2:
                r[i:i + 4] = b'\0\0\0\0'
            elif a < 255:
                f = a / 255
                for c in range(3):
                    r[i + c] = round(r[i + c] * f + DEEP[c] * (1 - f))
        out.append(r)
    return out


# ---------------------------------------------------------------- PNG / ICO
def png_bytes(rows, w, h):
    raw = b''.join(b'\x00' + bytes(r) for r in rows)

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def png_decode(data):
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    pos, idat = 8, b''
    while pos < len(data):
        ln, = struct.unpack('>I', data[pos:pos + 4])
        t = data[pos + 4:pos + 8]
        d = data[pos + 8:pos + 8 + ln]
        if t == b'IHDR':
            w, h, bd, ct = struct.unpack('>IIBB', d[:10])
            assert bd == 8 and ct in (2, 6), (bd, ct)
        elif t == b'IDAT':
            idat += d
        pos += 12 + ln
    bpp = 4 if ct == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    rows, prev, i = [], bytearray(stride), 0
    for _ in range(h):
        f = raw[i]
        cur = bytearray(raw[i + 1:i + 1 + stride])
        i += 1 + stride
        for x in range(stride):
            a = cur[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                cur[x] = (cur[x] + a) & 255
            elif f == 2:
                cur[x] = (cur[x] + b) & 255
            elif f == 3:
                cur[x] = (cur[x] + (a + b) // 2) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                cur[x] = (cur[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = cur
        if bpp == 3:
            cur = bytearray(b''.join(bytes(cur[j:j + 3]) + b'\xff' for j in range(0, stride, 3)))
        rows.append(cur)
    return rows, w, h


def ico_read(path):
    d = open(path, 'rb').read()
    n, = struct.unpack('<H', d[4:6])
    out = {}
    for i in range(n):
        w, h, _, _, _, _, sz, off = struct.unpack('<BBBBHHII', d[6 + 16 * i:22 + 16 * i])
        out[w or 256] = d[off:off + sz]
    return out


def ico_write(path, entries):
    sizes = sorted(entries)
    hdr = struct.pack('<HHH', 0, 1, len(sizes))
    off = 6 + 16 * len(sizes)
    dirs, blobs = b'', b''
    for sz in sizes:
        blob = entries[sz]
        dirs += struct.pack('<BBBBHHII', sz % 256, sz % 256, 0, 0, 1, 32, len(blob), off)
        blobs += blob
        off += len(blob)
    open(path, 'wb').write(hdr + dirs + blobs)


# ---------------------------------------------------------------- SVG
def svg_text():
    """Vector of the flat variant on a 32 px grid (the 32 px spec)."""
    size, spec = 32, SPECS[32]
    pts, s, overs = knot_model(LOBE)
    w, gap, fill, line = spec['w'], spec['gap'], spec['fill'], spec['line']
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    k = (fill * size - w - 2 * line) / max(max(xs) - min(xs), max(ys) - min(ys))

    def d(pl, close=False):
        q = ['%s%.2f %.2f' % ('M' if i == 0 else 'L', (p[0] - cx) * k + 16, (p[1] - cy) * k + 16)
             for i, p in enumerate(pl)]
        return ''.join(q) + ('Z' if close else '')
    hex_ = lambda c: '#%02x%02x%02x' % c
    cut = w / 2 + gap
    ol = (cut + 2.5 * w) / k
    cl = (cut + 0.6 * w) / k
    cuts = ''.join('<path d="%s"/>' % d(sub_line(pts, s, t - cl, t + cl)) for t in overs)

    def stroke(path_d, colour, width):
        return '<path d="%s" stroke="%s" stroke-width="%.2f"/>' % (path_d, hex_(colour), width)
    full, over = d(pts, True), [d(sub_line(pts, s, t - ol, t + ol)) for t in overs]
    # all outlines first, then all bands: the ends of an over strand leave no outline arc on the band
    layers = ''.join('<g mask="url(#cut)">%s</g>%s' % (stroke(full, c, wd), ''.join(stroke(o, c, wd) for o in over))
                     for c, wd in ((OUTLINE, w + 2 * line), (VIOLET, w)))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" role="img">'
            '<title>StarkLLM mark (trefoil band knot), flat variant for 16-48 px</title>'
            '<!-- Generated by scripts/small_icon.py -->'
            '<defs><mask id="cut" maskUnits="userSpaceOnUse" x="0" y="0" width="32" height="32">'
            '<rect width="32" height="32" fill="#fff"/>'
            '<g fill="none" stroke="#000" stroke-width="%.2f" stroke-linecap="round">%s</g></mask></defs>'
            '<g fill="none" stroke-linejoin="round" stroke-linecap="round">'
            '%s</g></svg>\n') % (2 * cut, cuts, layers)


# ---------------------------------------------------------------- preview
FONT = {
    '0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111',
    '4': '101101111001001', '5': '111100111001111', '6': '111100111101111', '7': '111001010010010',
    '8': '111101111101111', '9': '111101111001111', 'O': '111101101101111', 'L': '100100100100111',
    'D': '110101101101110', 'N': '101111111111101', 'E': '111100111100111', 'W': '101101111111101',
    'P': '111101111100100', 'X': '101101010101101', ' ': '000000000000000', '-': '000000111000000',
    'A': '010101111101101', 'C': '111100100100111', 'I': '111010010010111', 'T': '111010010010010',
    'R': '110101110101101', 'Y': '101101010010010', 'M': '101111111101101', 'S': '111100111001111',
    'H': '101101111101101', 'K': '101101110101101', 'G': '111100101101111', 'B': '110101110101110',
    'F': '111100110100100', 'U': '101101101101111', 'V': '101101101101010',
}


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = [list(bg) for _ in range(w * h)]

    def rect(self, x, y, w, h, col):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                if 0 <= xx < self.w and 0 <= yy < self.h:
                    self.px[yy * self.w + xx] = list(col)

    def blit(self, rows, x, y, scale):
        for ry, row in enumerate(rows):
            for rx in range(len(row) // 4):
                r, g, b, a = row[rx * 4:rx * 4 + 4]
                if not a:
                    continue
                for yy in range(y + ry * scale, y + (ry + 1) * scale):
                    for xx in range(x + rx * scale, x + (rx + 1) * scale):
                        p = self.px[yy * self.w + xx]
                        f = a / 255
                        self.px[yy * self.w + xx] = [round(p[i] * (1 - f) + (r, g, b)[i] * f) for i in range(3)]

    def text(self, s, x, y, col, scale=2):
        for ch in s:
            bits = FONT.get(ch, FONT[' '])
            for i, bit in enumerate(bits):
                if bit == '1':
                    self.rect(x + (i % 3) * scale, y + (i // 3) * scale, scale, scale, col)
            x += 4 * scale

    def png(self):
        rows = [bytearray(b''.join(bytes(self.px[y * self.w + x]) + b'\xff' for x in range(self.w)))
                for y in range(self.h)]
        return png_bytes(rows, self.w, self.h)


def scale_down(rows, w, size):
    """Box filter (premultiplied) of a large RGBA image to `size`."""
    out = []
    f = w / size
    for y in range(size):
        row = bytearray(size * 4)
        for x in range(size):
            y0, y1 = int(y * f), max(int(y * f) + 1, int((y + 1) * f))
            x0, x1 = int(x * f), max(int(x * f) + 1, int((x + 1) * f))
            r = g = b = a = n = 0
            for yy in range(y0, y1):
                src = rows[yy]
                for xx in range(x0, x1):
                    pa = src[xx * 4 + 3]
                    r += src[xx * 4] * pa
                    g += src[xx * 4 + 1] * pa
                    b += src[xx * 4 + 2] * pa
                    a += pa
                    n += 1
            if a:
                row[x * 4:x * 4 + 4] = bytes((r // a, g // a, b // a, a // n))
        out.append(row)
    return out


GROUNDS = [((0x0a, 0x0d, 0x14), 'dark app #0a0d14'), ((0x1f, 0x1f, 0x1f), 'dark taskbar #1f1f1f'),
           ((0xf3, 0xf3, 0xf3), 'light taskbar #f3f3f3'), ((0xd0, 0x00, 0x0c), 'red tile #d0000c')]


def zoom_for(size):
    return max(1, min(8, 384 // size // 2 * 2 or 1))


def preview(path, sets):
    """sets: list of (label, {size: rows} old, {size: rows} new). For every ground
    one band per set: old on top, new below; 1x copies at the left, zoomed
    (nearest neighbour) copies to the right."""
    pad = 10
    def row_w(imgs):
        return 200 + sum(sz + 6 for sz in imgs) + sum(sz * zoom_for(sz) + pad for sz in imgs)
    W = max(max(row_w(o), row_w(n)) for _, o, n in sets)
    def row_h(imgs):
        return max(max(sz * zoom_for(sz) for sz in imgs), 60) + 2 * pad
    H = sum(len(GROUNDS) * 2 * row_h({**o, **n}) + 24 for _, o, n in sets)
    c = Canvas(W, H, (0x80, 0x80, 0x80))
    y = 0
    for label, old, new in sets:
        c.text(label.upper(), 6, y + 6, (255, 255, 255))
        y += 24
        h = row_h({**old, **new})
        for bg, _name in GROUNDS:
            for tag, imgs in (('OLD', old), ('NEW', new)):
                c.rect(0, y, W, h - 2, bg)
                fg = (0, 0, 0) if bg == (0xf3, 0xf3, 0xf3) else (255, 255, 255)
                c.text(tag, 6, y + 6, fg)
                x = 60
                for sz in sorted(imgs):
                    c.blit(imgs[sz], x, y + pad, 1)
                    x += sz + 6
                x += 20
                for sz in sorted(imgs):
                    c.blit(imgs[sz], x, y + pad, zoom_for(sz))
                    x += sz * zoom_for(sz) + pad
                y += h
    open(path, 'wb').write(c.png())


def main():
    args = sys.argv[1:]
    old_ico = ico_read(ICO)
    old = {sz: png_decode(blob)[0] for sz, blob in old_ico.items()}
    big, bw, _ = png_decode(open(MARK, 'rb').read())
    new, dark = {}, {}
    for sz in sorted(SPECS):
        dy, ka = hinting(sz)
        new[sz] = render(sz, SPECS[sz], dy, ka)
        dark[sz] = render(sz, SPECS[sz], dy, ka, colour=LIGHT, outline=False)
        print('size %2d  shift %+.3f  scale %.3f' % (sz, dy, ka))
    for sz in SHADED:
        new[sz] = defringe(scale_down(big, bw, sz))
    if '--preview' in args:
        out = args[args.index('--preview') + 1]
        cmp_old = {sz: old.get(sz) or scale_down(big, bw, sz) for sz in new}
        tray_old = png_decode(open(TRAY, 'rb').read())[0], png_decode(open(TRAY2, 'rb').read())[0]
        sets = [('app icon 16-48', {k: cmp_old[k] for k in SPECS}, {k: new[k] for k in SPECS}),
                ('app icon 64-256', {k: cmp_old[k] for k in SHADED}, {k: new[k] for k in SHADED}),
                ('tray', {16: tray_old[0], 32: tray_old[1]}, {16: dark[16], 24: dark[24], 32: dark[32]})]
        extra = [a for a in args[args.index('--extra') + 1:]] if '--extra' in args else []
        for pair in extra:
            o, n = pair.split(':')
            orows, osz, _ = png_decode(open(o, 'rb').read())
            nrows, nsz, _ = png_decode(open(n, 'rb').read())
            sets.append(('in app %d px' % osz, {osz: orows}, {nsz: nrows}))
        preview(out, sets)
        if '--dry' in args:
            return
    blobs = {sz: png_bytes(new[sz], sz, sz) for sz in new}
    ico_write(ICO, blobs)
    ico_write(TRAY_DARK, {sz: png_bytes(dark[sz], sz, sz) for sz in dark})
    ico_write(FAVICON, {sz: blobs[sz] for sz in (16, 24, 32, 48, 64)})
    open(TRAY, 'wb').write(blobs[16])
    open(TRAY2, 'wb').write(blobs[32])
    open(SVG, 'w', encoding='utf-8', newline='\n').write(svg_text())
    print('wrote', ICO, TRAY_DARK, FAVICON, TRAY, TRAY2, SVG)


if __name__ == '__main__':
    main()
