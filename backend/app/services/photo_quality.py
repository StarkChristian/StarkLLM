"""A quick look at a photo of a letter BEFORE it is read: too dark, too bright, blurred, too small or strongly tilted.

The app (PC upload, and the phone's "Photograph a letter") then says so in one friendly line, with "Use anyway" and
"Take again" / "Choose another". It never stops the upload. After reading, other checks still speak (garbled_ocr.py,
picture_text.py, photo_check.py); this one is earlier, so the user can take the photo again while the letter is in hand.

Rules on numbers only (Pillow and numpy, no model, no new library), on a copy of at most LOOK_SIDE pixels: about 50 ms
for a 12-megapixel phone photo. The thresholds were set with rendered letters made darker, brighter, blurred, smaller and
turned (tests/test_photo_quality.py makes them the same way); a normal phone photo of a page on a table passes.
STARKLLM_PHOTO_COACH=off turns the look off (nothing is ever said).
"""
import io
import os
from typing import Dict, List, Optional

from PIL import Image, ImageOps

LOOK_SIDE = 1000            # the copy that is looked at; also makes the blur measure the same for every camera
# the size of the photo itself: below this long side Tesseract gets too few pixels per letter (an A4 page at < ~85 dpi)
MIN_LONG_SIDE = 1000
MIN_SHORT_SIDE = 600
# light: the paper (the 90th percentile of the grey) and the ink (the 2nd percentile), 0..255
DARK_PAPER = 75             # rendered letter at 25 % light: 62, phone photo at 22 %: 54; at 45 %: 112 (read after autocontrast)
BRIGHT_INK = 175            # washed out: the darkest text is a light grey (letter faded by 80 %: 218, by 50 %: 163)
BRIGHT_SPREAD = 40          # ... and paper and ink are this close
BLANK_SPREAD = 8            # closer still: an empty page (a back side), nothing to say
# sharpness of the copy after its contrast is stretched (a dim photo is not called blurred), see _sharpness: a sharp
# scan or phone photo 1.4-1.5, slightly soft (blur radius 0.6 px of the copy) ~0.8, radius 1.2: 0.16-0.27, 1.5: 0.09-0.14
BLURRED = 0.15
MIN_INK = 0.004             # share of dark pixels below which the page is (nearly) blank: no blur or tilt verdict
# tilt: the reader straightens up to ocr_service.MAX_SKEW (10 degrees) by itself; more than this is said
TILTED = 12
LOOK_TILT = 30
CLEAR_TILT = 1.3            # the best angle must give clearly sharper line steps than straight

PROBLEMS = ("dark", "bright", "blurry", "small", "tilted")      # in this order of weight; the app names the first one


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
    page has or how much table is around it (measured: the same blur gives 0.27 on a scan and 0.16 on a photo; the plain
    variance gave 912 and 163)."""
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
    ink_level, paper = (float(v) for v in np.percentile(a, (2, 90)))
    spread = max(paper - ink_level, 1.0)
    stretched = np.clip((a - ink_level) * (255.0 / spread), 0, 255)
    ink = stretched < 128
    out = {"width": int(width), "height": int(height), "paper": round(paper, 1), "ink": round(ink_level, 1),
           "sharpness": None, "tilt": 0.0}
    if ink.mean() >= MIN_INK and spread >= 12:
        out["sharpness"] = round(_sharpness(stretched), 3)
        out["tilt"] = _tilt(ink)
    return out


def problems(m: Dict) -> List[str]:
    found = set()
    if m["paper"] < DARK_PAPER:
        found.add("dark")
    elif m["ink"] > BRIGHT_INK and BLANK_SPREAD <= m["paper"] - m["ink"] < BRIGHT_SPREAD:
        found.add("bright")
    if m["sharpness"] is not None and m["sharpness"] < BLURRED:
        found.add("blurry")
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
