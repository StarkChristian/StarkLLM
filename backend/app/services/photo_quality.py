"""A quick look at a photo of a letter BEFORE it is read: too dark, too pale, blurred, part of the page cut off, a strong
shadow on the page, too small or strongly tilted.

The app (PC upload, and the phone's "Photograph a letter") then says so in one friendly line, with "Use anyway" and
"Take again" / "Choose another". It never stops the upload. After reading, other checks still speak (garbled_ocr.py,
picture_text.py, photo_check.py); this one is earlier, so the user can take the photo again while the letter is in hand.

Rules on numbers only (Pillow and numpy, no model, no new library), on a copy of at most LOOK_SIDE pixels: about 0.1 s
for a 12-megapixel phone photo. The thresholds are set with the poor-scans bank (eval/poor-scans, 694 invented
pictures, and in-between strengths made with its own code), so that a hint comes where the reading really suffers and
not where it reads well (eval/poor-scans/results/photo-check-E12.md). STARKLLM_PHOTO_COACH=off turns the look off.
"""
import io
import os
from typing import Dict, List, Optional

from PIL import Image, ImageFilter, ImageOps

LOOK_SIDE = 1000            # the copy that is looked at; also makes the blur measure the same for every camera
# the size of the photo itself: below this Tesseract gets too few pixels per letter (the bank's A4 pages at 72 dpi,
# 595 x 842, still read as well as at 300 dpi)
MIN_LONG_SIDE = 800
MIN_SHORT_SIDE = 560
# light: the paper (the 90th percentile of the grey) and the writing: the 5th percentile of what is clearly darker than
# the paper (a fixed share of all pixels would be the paper itself on a page with little or thin writing, such as a
# short Arabic letter or a handwritten note)
WRITING = 20                # this much darker than the paper is writing (paper grain and JPEG noise stay above)
MIN_WRITING = 200           # fewer such pixels: no writing to judge
DARK_PAPER = 35             # the bank's pages made darker (eval/poor-scans/results/photo-check-E12.md) read as well as the
                            # bright ones down to a paper level of 38; at 31 (an angled photo at 15 % light) some facts were lost
BRIGHT_INK = 216            # pale: the writing is a light grey (the bank's toner-low letters, 204-208, read well)
BRIGHT_SPREAD = 45          # ... and paper and writing are this close
BLANK_SPREAD = 8            # closer still: an empty page (a back side), nothing to say
# sharpness of the copy after its contrast is stretched (a dim photo is not called blurred), see _sharpness: a sharp
# page 1.1-1.5; the bank's blur at 300 dpi, sigma 2.2: 0.66-0.79 (83 % of the facts read, as sharp), 2.8: 0.51-0.63
# (72 %), 3.4: 0.37-0.49 (65 %), 4.6: 0.20-0.32 (36 %); its angled phone photos 0.61-0.76 read well
BLURRED = 0.45
MIN_INK = 0.004             # share of dark pixels below which the page is (nearly) blank: no blur or tilt verdict
# tilt: the reader straightens up to ocr_service.MAX_SKEW (10 degrees) by itself; more than this is said
TILTED = 12
LOOK_TILT = 30
CLEAR_TILT = 1.3            # the best angle must give clearly sharper line steps than straight
# the paper of the page in cells of CELL pixels of the copy: its level is the 90th percentile of the cell
CELL = 25
SHADOW = 0.835              # the darkest paper of the page (5th percentile of the cells) below this share of the lightest:
                            # the bank's shadow at strength 0.40 (0.81-0.83) already loses phone numbers and IBANs, at 0.30
                            # (0.85-0.87) it reads nearly as well as without
# a photo of the page lying on a table (most of the picture's edge is darker than the paper): the light falls off towards
# the edges of such a photo anyway, and the bank's angled photos (0.61-0.65) read as well as a clean page, so only a
# much stronger shadow is said there
TABLE_EDGE = 0.6            # share of the edge cells that are table
SHADOW_ON_TABLE = 0.55
CUT = 0.004                 # share of one edge of the picture covered by letter strokes that run out of the picture
STROKE = 40                 # a longer dark run along an edge is a table or a border, not a letter cut off

PROBLEMS = ("dark", "bright", "blurry", "cut", "shadow", "small", "tilted")   # in this order of weight; the app names the first


def enabled() -> bool:
    return os.environ.get("STARKLLM_PHOTO_COACH", "").strip().lower() not in ("off", "0", "false", "no")


def _grey(img: Image.Image) -> Image.Image:
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, (255, 255, 255, 255)), img)
    img = img.convert("L")
    img.thumbnail((LOOK_SIDE, LOOK_SIDE), Image.BILINEAR)
    return img


def _sharpness(a) -> float:
    """Energy of the second differences (the Laplacian) over that of the first: high where the edges of the letters are
    steep, low where they are smeared. Unlike the variance of the Laplacian alone it hardly depends on how much text the
    page has or how much table is around it."""
    import numpy as np
    inner = a[1:-1, 1:-1]
    lap = (a[1:-1, :-2] + a[1:-1, 2:] + a[:-2, 1:-1] + a[2:, 1:-1]) - 4 * inner
    grad = (a[1:-1, 2:] - a[1:-1, :-2]) ** 2 + (a[2:, 1:-1] - a[:-2, 1:-1]) ** 2
    return float(np.mean(lap ** 2) / max(float(np.mean(grad)), 1e-6))


def _tilt(ink) -> float:
    """The angle of the text lines in degrees (0 when they run level or there are none to see)."""
    import numpy as np
    small = Image.fromarray((ink * 255).astype("uint8"))
    small.thumbnail((500, 500), Image.NEAREST)

    def sharpness(angle):
        rows = np.asarray(small.rotate(angle, resample=Image.NEAREST, expand=True)).sum(axis=1, dtype=np.float64)
        return float(np.sum(np.diff(rows) ** 2))

    scores = {a: sharpness(a) for a in range(-LOOK_TILT, LOOK_TILT + 1, 2)}
    best = max(scores, key=scores.get)
    straight = max(scores[a] for a in (-2, 0, 2))
    return float(best) if scores[best] > CLEAR_TILT * straight else 0.0


def _paper(a):
    """The paper level of each CELL x CELL cell (its 90th percentile: the writing in it does not count)."""
    import numpy as np
    gh, gw = max(a.shape[0] // CELL, 1), max(a.shape[1] // CELL, 1)
    cells = a[:gh * CELL, :gw * CELL].reshape(gh, CELL, gw, CELL).transpose(0, 2, 1, 3).reshape(gh, gw, -1)
    return np.percentile(cells, 90, axis=2)


def _page(paper):
    """The cells of the page: the bright part when the photo shows a darker table around it, else all. The table and
    the page are told apart by Otsu's threshold, used only when it separates two clear groups."""
    import numpy as np
    v = paper.ravel()
    hist = np.bincount(np.clip(v, 0, 255).astype(int), minlength=256) / v.size
    w = np.cumsum(hist)
    mu = np.cumsum(hist * np.arange(256))
    between = (mu[-1] * w - mu) ** 2 / np.maximum(w * (1 - w), 1e-9)
    t = int(np.argmax(between))
    page = paper > t
    if between[t] < 0.6 * max(float(np.var(v)), 1e-9) or page.mean() > 0.97 or page.mean() < 0.2:
        return np.ones_like(paper, dtype=bool)
    return page


def _shadow(paper) -> float:
    """The darkest paper of the page against its lightest (5th and 95th percentile of the cells, one cell in from the
    page's edge): 1.0 for even light."""
    import numpy as np
    page = _page(paper)
    inner = page.copy()
    inner[1:] &= page[:-1]
    inner[:-1] &= page[1:]
    inner[:, 1:] &= page[:, :-1]
    inner[:, :-1] &= page[:, 1:]
    values = paper[inner] if inner.sum() >= 6 else paper[page]
    low, high = np.percentile(values, (5, 95))
    return float(low / max(high, 1.0))


def _on_table(paper) -> bool:
    """The page lies on a darker table: most cells along the picture's edge are well below the paper's level (a shadow
    on a flat page darkens at most a corner of the edge: the bank's hardest, 0.3 of it)."""
    import numpy as np
    if paper.shape[0] < 3 or paper.shape[1] < 3:
        return False
    edge = np.concatenate([paper[0], paper[-1], paper[1:-1, 0], paper[1:-1, -1]])
    return float((edge < 0.6 * float(np.percentile(paper, 95))).mean()) >= TABLE_EDGE


def _cut(a, paper) -> float:
    """The largest share of one edge of the picture covered by letter strokes that run out of it: writing that goes on
    past the edge, so part of the page is not in the photo. Only an edge that lies on the paper counts (a table or a
    dark border around the page is fine), and only short dark runs (letters, not a long border)."""
    import numpy as np
    h, w = a.shape
    rows = np.minimum(np.arange(h) // CELL, paper.shape[0] - 1)
    cols = np.minimum(np.arange(w) // CELL, paper.shape[1] - 1)
    local = paper[rows][:, cols]
    rel = a / np.maximum(local, 1.0)
    ink = np.asarray(Image.fromarray(((rel < 0.6) * 255).astype("uint8")).filter(ImageFilter.MedianFilter(3))) > 0
    on_paper = (rel > 0.85) & (local > 0.6 * float(np.percentile(paper, 95)))
    band = 3
    edges = ((ink[:band].any(axis=0), on_paper[:band]), (ink[h - band:].any(axis=0), on_paper[h - band:]),
             (ink[:, :band].any(axis=1), on_paper[:, :band]), (ink[:, w - band:].any(axis=1), on_paper[:, w - band:]))
    worst = 0.0
    for line, paper_band in edges:
        if paper_band.mean() < 0.5:
            continue
        starts = np.flatnonzero(np.diff(np.concatenate(([0], line.astype(np.int8), [0]))) == 1)
        ends = np.flatnonzero(np.diff(np.concatenate(([0], line.astype(np.int8), [0]))) == -1)
        runs = ends - starts
        worst = max(worst, float(runs[runs <= STROKE].sum()) / line.size)
    return worst


def _upright_size(img: Image.Image) -> tuple:
    """The size as the photo is seen: a phone writes a turned photo with an EXIF note instead of turning its pixels."""
    w, h = img.size
    return (h, w) if img.getexif().get(0x0112) in (5, 6, 7, 8) else (w, h)


def measure(img: Image.Image, size: Optional[tuple] = None) -> Dict:
    """The numbers of a picture. size: (width, height) of the photo itself when img is a smaller copy of it (the phone
    sends one)."""
    import numpy as np
    width, height = size or _upright_size(img)
    grey = _grey(img)
    a = np.asarray(grey, dtype=np.float64)
    ink_level, paper_level = (float(v) for v in np.percentile(a, (2, 90)))
    writing = a[a < paper_level - WRITING]
    darkest = float(np.percentile(writing, 5)) if writing.size >= MIN_WRITING else paper_level
    spread = max(paper_level - ink_level, 1.0)
    stretched = np.clip((a - ink_level) * (255.0 / spread), 0, 255)
    ink = stretched < 128
    out = {"width": int(width), "height": int(height), "paper": round(paper_level, 1), "ink": round(darkest, 1),
           "sharpness": None, "tilt": 0.0, "shadow": 1.0, "cut": 0.0, "table": False}
    if ink.mean() >= MIN_INK and spread >= 12:
        out["sharpness"] = round(_sharpness(stretched), 3)
        out["tilt"] = _tilt(ink)
    if a.shape[0] >= 4 * CELL and a.shape[1] >= 4 * CELL and paper_level - darkest >= BLANK_SPREAD:
        paper = _paper(a)
        out["shadow"] = round(_shadow(paper), 3)
        out["table"] = _on_table(paper)
        out["cut"] = round(_cut(a, paper), 4)
    return out


def problems(m: Dict) -> List[str]:
    found = set()
    if m["paper"] < DARK_PAPER:
        found.add("dark")
    elif m["ink"] > BRIGHT_INK and BLANK_SPREAD <= m["paper"] - m["ink"] < BRIGHT_SPREAD:
        found.add("bright")
    if m["sharpness"] is not None and m["sharpness"] < BLURRED:
        found.add("blurry")
    if m.get("cut", 0.0) >= CUT:
        found.add("cut")
    if m.get("shadow", 1.0) < (SHADOW_ON_TABLE if m.get("table") else SHADOW) and "dark" not in found:
        found.add("shadow")
    if max(m["width"], m["height"]) < MIN_LONG_SIDE or min(m["width"], m["height"]) < MIN_SHORT_SIDE:
        found.add("small")
    if abs(m["tilt"]) >= TILTED:
        found.add("tilted")
    return [p for p in PROBLEMS if p in found]


def check(data: bytes, size: Optional[tuple] = None) -> Dict:
    """{"problems": [...], "measures": {...}} of a picture file; no problems for what is no picture or cannot be read
    here (HEIC, a broken file): the look never stops an upload."""
    if not enabled():
        return {"problems": [], "measures": None}
    from app.services.ocr_service import MAX_PIXELS, READ_FORMATS
    try:
        with Image.open(io.BytesIO(data), formats=READ_FORMATS) as img:
            if img.width * img.height > MAX_PIXELS:
                return {"problems": [], "measures": None}
            full = size or _upright_size(img)
            img.draft("L", (LOOK_SIDE, LOOK_SIDE))       # a JPEG is decoded at a fraction of its size: fast
            m = measure(img, full)
    except Exception:
        return {"problems": [], "measures": None}
    return {"problems": problems(m), "measures": m}
