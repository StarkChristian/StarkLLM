"""The contrast step before Tesseract: a slip with little print on a white scanner lid must not turn black."""
from PIL import Image, ImageChops, ImageDraw, ImageOps

from app.services import ocr_contrast, ocr_service


def _receipt():
    """A grey thermal slip (paper 244) on a white lid (250) whose print covers about half a per cent of the picture."""
    page = Image.new("L", (1240, 1754), 250)
    d = ImageDraw.Draw(page)
    d.rectangle((210, 130, 690, 1500), fill=244)
    for row in range(20):
        y = 180 + row * 60
        d.rectangle((250, y, 250 + 300, y + 1), fill=58)
    return page


def _letter():
    """A white page whose print covers a few per cent."""
    page = Image.new("L", (1240, 1754), 252)
    d = ImageDraw.Draw(page)
    for row in range(50):
        y = 150 + row * 30
        d.rectangle((120, y, 1100, y + 3), fill=22)
    return page


def test_little_print_keeps_the_paper_light():
    slip = _receipt()
    assert ocr_contrast.print_share(slip) < ocr_contrast.CUT
    old = ImageOps.autocontrast(slip, cutoff=1)
    assert old.getpixel((400, 160)) < 60          # the old cut turned the slip's paper black, like its print
    new = ocr_contrast.stretch(slip)
    assert new.getpixel((400, 160)) > 200         # paper stays paper
    assert new.getpixel((300, 181)) < 40          # print stays print


def test_pages_with_more_print_are_stretched_as_before():
    letter = _letter()
    assert ocr_contrast.print_share(letter) >= ocr_contrast.CUT
    same = ImageChops.difference(ocr_contrast.stretch(letter), ImageOps.autocontrast(letter, cutoff=1))
    assert same.getbbox() is None


def test_prepare_uses_the_contrast_step():
    out = ocr_service.OcrService().prepare(_receipt().convert("RGB"))
    assert out.mode == "L"
    assert max(out.size) >= ocr_service.MIN_LONG_SIDE
    scale = out.height / 1754
    assert out.getpixel((round(450 * scale), round(400 * scale))) > 200   # the slip's paper between two lines


def test_blank_and_black_pictures_do_not_fail():
    for colour in (0, 128, 255):
        img = Image.new("L", (300, 400), colour)
        assert ocr_contrast.stretch(img).size == img.size


def test_blurred_print_is_stretched_as_before():
    """Little print with a grey edge (a blurred scan): the 1% level lies halfway, on the edge, and the cut stays."""
    page = Image.new("L", (1240, 1754), 252)
    d = ImageDraw.Draw(page)
    for row in range(20):
        y = 180 + row * 60
        d.rectangle((250, y - 2, 250 + 300, y + 3), fill=200)    # the grey edge of the line
        d.rectangle((250, y, 250 + 300, y + 1), fill=60)          # its core
    assert ocr_contrast.print_share(page) < ocr_contrast.CUT
    assert not ocr_contrast.cut_on_paper(page)
    same = ImageChops.difference(ocr_contrast.stretch(page), ImageOps.autocontrast(page, cutoff=1))
    assert same.getbbox() is None
