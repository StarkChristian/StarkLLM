"""Photos of the pages of one letter (the phone's "letter with several pages", docs/design/eyes.md 3) as one PDF.

Each picture is checked (JPEG, PNG or WebP, not too many pixels), turned upright by its EXIF orientation, made at most
A4 at 300 dpi, and kept as a new JPEG without the camera's metadata (place, time, device). The PDF is written page by
page from those JPEGs, so a letter of many large photos never needs all its pictures in memory at once. Nothing here
goes to the network.
"""
import io
from dataclasses import dataclass
from typing import List

from PIL import Image, ImageOps

MAX_PAGES = 50
MAX_PAGE_BYTES = 25 * 1024 * 1024
MAX_TOTAL_BYTES = 60 * 1024 * 1024
MAX_PIXELS = 80_000_000          # a 50-megapixel camera is fine; a "picture bomb" is not
LONG_SIDE = 3508                  # A4 at 300 dpi
DPI = 300
JPEG_QUALITY = 85
BLANK_INK = 0.003                 # share of dark pixels below which a page counts as blank
FORMATS = ("JPEG", "PNG", "WEBP")


class PageError(Exception):
    """code: not_a_picture or too_large; page: its place in the letter, from 0."""

    def __init__(self, code: str, page: int):
        super().__init__(f"{code} (page {page + 1})")
        self.code, self.page = code, page


@dataclass
class Page:
    jpeg: bytes
    width: int
    height: int
    grey: bool
    blank: bool

    def public(self) -> dict:
        return {"width": self.width, "height": self.height, "blank": self.blank}


def blank(img: Image.Image) -> bool:
    small = img.convert("L")
    small.thumbnail((200, 200))
    dark = sum(small.histogram()[:160])
    return dark / max(1, small.width * small.height) < BLANK_INK


def prepare(data: bytes, index: int) -> Page:
    """One photo as a page of the letter, or PageError."""
    try:
        img = Image.open(io.BytesIO(data))
    except (OSError, ValueError, Image.DecompressionBombError):
        raise PageError("not_a_picture", index) from None
    if img.format not in FORMATS:
        raise PageError("not_a_picture", index)
    if img.width * img.height > MAX_PIXELS:
        raise PageError("too_large", index)
    if img.format == "JPEG":
        img.draft(None, (LONG_SIDE, LONG_SIDE))   # decode a large photo at a smaller scale right away
    try:
        img.load()
        img = ImageOps.exif_transpose(img)
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise PageError("not_a_picture", index) from None
    grey = img.mode in ("1", "L", "LA", "I", "I;16")
    img = img.convert("L" if grey else "RGB")
    img.thumbnail((LONG_SIDE, LONG_SIDE))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=JPEG_QUALITY)      # a new file: no EXIF, no location, no camera details
    return Page(out.getvalue(), img.width, img.height, grey, blank(img))


def to_pdf(pages: List[Page]) -> bytes:
    """A PDF with one page per picture, each as large as the picture at 300 dpi."""
    if not pages:
        raise ValueError("no pages")
    kids = [3 + 3 * i for i in range(len(pages))]
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>",
               b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(b"%d 0 R" % k for k in kids), len(pages))]
    for i, p in enumerate(pages):
        image, content = kids[i] + 1, kids[i] + 2
        w, h = p.width * 72 / DPI, p.height * 72 / DPI
        objects.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %.2f %.2f] /Resources << /XObject << /Im0 %d 0 R >> >>"
                       b" /Contents %d 0 R >>" % (w, h, image, content))
        objects.append(b"<< /Type /XObject /Subtype /Image /Width %d /Height %d /ColorSpace /%s /BitsPerComponent 8"
                       b" /Filter /DCTDecode /Length %d >>\nstream\n" % (p.width, p.height, b"DeviceGray" if p.grey else b"DeviceRGB",
                                                                       len(p.jpeg)) + p.jpeg + b"\nendstream")
        draw = b"q %.2f 0 0 %.2f 0 0 cm /Im0 Do Q" % (w, h)
        objects.append(b"<< /Length %d >>\nstream\n" % len(draw) + draw + b"\nendstream")
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(out.tell())
        out.write(b"%d 0 obj\n" % number + body + b"\nendobj\n")
    xref = out.tell()
    out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    out.write(b"".join(b"%010d 00000 n \n" % o for o in offsets))
    out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, xref))
    return out.getvalue()
