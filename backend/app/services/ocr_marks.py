"""Lines that stand beside a solid logo, read once more with the logo made white.

A filled logo on the line of a letter's heading made Tesseract drop the whole line, so the sender was missing from the
text (measured 26 Dec 2026 with the poor-scans bank: the Arabic water company letter lost its sender on 23 of 26 read
pages). Making the logo white in the whole page brings the heading back but moves Tesseract's own threshold on shadowed
pages, and other lines lose a letter. So the page is read as it is, and only the band of rows beside each logo is read
once more without it; a line from there is added only where the page's own reading has no line at that height.

A mark is taken only when it is plainly not writing: about square, large (several heights of the writing and a share of
the page), densely and darkly filled, with few holes, and not at the edge of the picture. On the 694 pictures of the bank
these rules find the logos and nothing else; bold headings, dense kanji, struck-out words, shadows and banners with white
writing stay (eval/poor-scans/results/marks-E11.md)."""
from typing import Callable, List, Tuple

import numpy as np
from PIL import Image, ImageDraw

from app.services.ocr_numbers import Lines

STEP = 4                 # marks are found on the page made this many times smaller
DARK = 128
MIN_FILL = 0.70          # a mark covers at least this share of its box; a letter or a word covers less (bold ones up to 0.65)
MIN_HEIGHTS = 3.0        # and is at least this many heights of the writing high and wide (bold headings: about 2)
MAX_PAGE_SHARE = 0.02    # a larger dark area is a picture or the table under a photo, not a mark
MIN_PAGE_WIDTH = 0.03    # and at least this share of the page wide and high: a dense kanji or a speckled letter is smaller
MAX_SIDES = 3.0          # a logo is about square; a long bar is a struck-out word or a line, and stays
MAX_GREY = 90            # its ink is plainly dark (a logo after the contrast step: 0-50); a shadow is grey (110-127)
MAX_HOLES = 3            # a banner with white writing has many holes; a logo has one or two


def _components(mask: np.ndarray) -> List[Tuple[int, int, int, int, int]]:
    """(top, left, bottom, right, pixels) of each 4-connected group of True, by runs of rows and union-find."""
    parent: List[int] = []

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    runs, prev = [], []
    for y in range(mask.shape[0]):
        row = np.concatenate(([0], mask[y].astype(np.int8), [0]))
        edges = np.flatnonzero(np.diff(row))
        cur = []
        for x0, x1 in zip(edges[::2], edges[1::2]):
            label = len(parent)
            parent.append(label)
            for (px0, px1, plabel) in prev:
                if px0 < x1 and x0 < px1:
                    a, b = find(label), find(plabel)
                    if a != b:
                        parent[a] = b
            cur.append((x0, x1, label))
            runs.append((y, x0, x1, label))
        prev = cur
    boxes = {}
    for y, x0, x1, label in runs:
        r = find(label)
        t, l, b, rt, n = boxes.get(r, (y, x0, y, x1 - 1, 0))
        boxes[r] = (min(t, y), min(l, x0), max(b, y), max(rt, x1 - 1), n + x1 - x0)
    return list(boxes.values())


def solid_marks(img: Image.Image) -> List[Tuple[int, int, int, int]]:
    """Boxes (left, top, right, bottom) of the page, in its own pixels, of the solid marks that are not writing."""
    grey = np.asarray(img.convert("L").reduce(STEP))
    small = grey < DARK
    h, w = small.shape
    parts = _components(small)
    if not parts:
        return []
    heights = sorted(b - t + 1 for t, l, b, r, n in parts if n >= 3)
    writing = heights[len(heights) // 2] if heights else 1
    out = []
    for t, l, b, r, n in parts:
        bh, bw = b - t + 1, r - l + 1
        if (n < MIN_FILL * bh * bw or min(bh, bw) < max(4, MIN_HEIGHTS * writing, MIN_PAGE_WIDTH * w)
                or max(bh, bw) > MAX_SIDES * min(bh, bw) or bh * bw > MAX_PAGE_SHARE * h * w
                or t == 0 or l == 0 or b == h - 1 or r == w - 1):
            continue
        box = grey[t:b + 1, l:r + 1]
        if np.median(box[small[t:b + 1, l:r + 1]]) > MAX_GREY:
            continue
        inside = ~small[t:b + 1, l:r + 1]
        holes = [p for p in _components(inside) if p[0] > 0 and p[1] > 0 and p[2] < bh - 1 and p[3] < bw - 1]
        if len(holes) <= MAX_HOLES:
            out.append((int(l) * STEP, int(t) * STEP, (int(r) + 1) * STEP, (int(b) + 1) * STEP))
    return out


MIN_LINE_CONFIDENCE = 60   # a line from the band is added only when it was read this surely


def _span(words) -> Tuple[int, int]:
    return min(w.top for w in words), max(w.bottom for w in words)


def lines_beside_marks(img: Image.Image, lines: Lines, read: Callable[[Image.Image], Lines]) -> Lines:
    """The page's lines with those added that stand beside a solid mark and that the page's own reading left out.

    read reads a picture into lines (with places). Lines without places, or a page without marks, are returned as they
    are."""
    if not lines or any(w.left is None for _, words in lines for w in words):
        return lines
    marks = solid_marks(img)
    if not marks:
        return lines
    spans = [_span(words) for _, words in lines]
    added = []
    for n, (l, t, r, b) in enumerate(marks):
        pad = (b - t) // 2
        top, bottom = max(0, t - pad), min(img.height, b + pad)
        band = img.crop((0, top, img.width, bottom))
        ImageDraw.Draw(band).rectangle([l - STEP, t - top - STEP, r + STEP, b - top + STEP], fill=255)
        for key, words in read(band):
            for w in words:
                w.top += top
            first, last = _span(words)
            middle = (first + last) / 2
            sure = sum(w.conf for w in words) / len(words)
            beside = t <= middle <= b
            free = all(last <= s_top or first >= s_bottom for s_top, s_bottom in spans)
            if beside and free and sure >= MIN_LINE_CONFIDENCE and sum(ch.isalpha() for w in words for ch in w.text) >= 2:
                added.append((("mark", n) + tuple(key), words))
                spans.append((first, last))
    if not added:
        return lines
    return sorted(lines + added, key=lambda line: _span(line[1])[0])
