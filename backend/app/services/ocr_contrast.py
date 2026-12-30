"""Stretched contrast before Tesseract reads a page.

The darkest and the lightest 1% of the pixels are cut off before the grey levels are stretched, so that a few specks do
not decide the range. On a page with very little print, such as a till receipt or a short note scanned alone on a flatbed
scanner, the print covers less than 1% of the picture: the darkest 1% is then the paper itself, and the cut turns the
whole slip black, print included, so that Tesseract finds no text at all. For such a page a gentler stretch exists: the
dark cut-off shrinks to half the share of the print, which always stays inside the print. Only where the 1% level lies
close to the paper (at least NEAR_PAPER of the way from the darkest print to the paper) can this happen: where it lies
halfway, the cut still falls on blurred or thin print and helps (hard blur, handwritten forms).

The gentle stretch is used only for a second reading, when the first one (stretched as always) gave no usable text
(ocr_service._text_of_frame): a page read today is read exactly as before (measured on 694 pictures, 30 Dec 2026).
"""
from PIL import Image, ImageOps

CUT = 1.0              # per cent of the pixels cut off at each end
SPECKS = 0.0005        # the darkest 0.05% may be specks: the darkest level counted is the one above them
NEAR_PAPER = 0.8       # how close to the paper the 1% level must lie before the cut is made smaller


def _level(hist, count: float) -> int:
    """The grey level below which `count` pixels lie."""
    seen = 0
    for level, n in enumerate(hist):
        seen += n
        if seen >= count:
            return level
    return len(hist) - 1


def _levels(img: Image.Image):
    hist = img.histogram()[:256]
    total = sum(hist) or 1
    return hist, total, _level(hist, total * SPECKS), _level(hist, total * 0.5)


def print_share(img: Image.Image) -> float:
    """Per cent of the picture that is print: darker than halfway between the darkest level and the paper (the median)."""
    hist, total, darkest, paper = _levels(img)
    return 100.0 * sum(hist[: (darkest + paper) // 2 + 1]) / total


def cut_on_paper(img: Image.Image) -> bool:
    """True when the darkest 1% would reach the paper itself: little print, and the 1% level close to the paper."""
    hist, total, darkest, paper = _levels(img)
    cut = _level(hist, total * CUT / 100)
    return print_share(img) < CUT and cut - darkest >= NEAR_PAPER * (paper - darkest) and paper > darkest


def stretch(img: Image.Image, gentle: bool = False) -> Image.Image:
    """The grey picture with stretched contrast; `gentle` keeps the paper light on a page where the cut would reach it."""
    if not (gentle and cut_on_paper(img)):
        return ImageOps.autocontrast(img, cutoff=CUT)
    return ImageOps.autocontrast(img, cutoff=(print_share(img) / 2, CUT))
