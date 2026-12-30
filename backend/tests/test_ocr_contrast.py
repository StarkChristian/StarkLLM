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
    old = ocr_contrast.stretch(slip)              # the usual stretch is the 1% cut, as always
    assert old.getpixel((400, 160)) < 60          # it turns the slip's paper black, like its print
    assert ImageChops.difference(old, ImageOps.autocontrast(slip, cutoff=1)).getbbox() is None
    new = ocr_contrast.stretch(slip, gentle=True)
    assert new.getpixel((400, 160)) > 200         # paper stays paper
    assert new.getpixel((300, 181)) < 40          # print stays print


def test_pages_with_more_print_are_stretched_as_before():
    letter = _letter()
    assert ocr_contrast.print_share(letter) >= ocr_contrast.CUT
    same = ImageChops.difference(ocr_contrast.stretch(letter, gentle=True), ImageOps.autocontrast(letter, cutoff=1))
    assert same.getbbox() is None


def test_prepare_uses_the_contrast_step():
    out = ocr_service.OcrService().prepare(_receipt().convert("RGB"), gentle=True)
    assert out.mode == "L"
    assert max(out.size) >= ocr_service.MIN_LONG_SIDE
    scale = out.height / 1754
    assert out.getpixel((round(450 * scale), round(400 * scale))) > 200   # the slip's paper between two lines


def test_blank_and_black_pictures_do_not_fail():
    for colour in (0, 128, 255):
        img = Image.new("L", (300, 400), colour)
        assert ocr_contrast.stretch(img, gentle=True).size == img.size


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
    same = ImageChops.difference(ocr_contrast.stretch(page, gentle=True), ImageOps.autocontrast(page, cutoff=1))
    assert same.getbbox() is None


class _Reader(ocr_service.OcrService):
    """The service with Tesseract replaced: the first reading gives `first`, the gentle one `gentle`."""
    def __init__(self, first, gentle):
        super().__init__()
        self.texts, self.calls = {False: first, True: gentle}, []

    @property
    def available(self):
        return True

    def status(self):
        return {"available": True, "languages": ["eng"], "installed": ["eng"]}

    def read_image(self, img, gentle=False):
        self.calls.append(gentle)
        return ocr_service.OcrResult(text=self.texts[gentle], confidence=90.0, languages=["eng"])

    def _describe(self, img, prompt):
        return ""


WORDS = "Total amount due 12.40 EUR paid by card thank you for your visit " * 3


def test_a_page_read_today_is_read_once_and_as_before():
    reader = _Reader(first=WORDS, gentle="other words entirely")
    page = reader._text_of_frame(_receipt(), 1, "slip")
    assert reader.calls == [False] and page.text == WORDS


def test_the_gentle_stretch_reads_again_only_a_page_with_little_print_that_gave_nothing():
    reader = _Reader(first="", gentle=WORDS)
    page = reader._text_of_frame(_receipt(), 1, "slip")
    assert reader.calls == [False, True] and page.text == WORDS
    letter = _Reader(first="", gentle=WORDS)
    assert letter._text_of_frame(_letter(), 1, "letter") is None     # more print: the cut never reaches the paper
    assert letter.calls == [False]
    nothing = _Reader(first="", gentle="")
    assert nothing._text_of_frame(_receipt(), 1, "slip") is None     # neither reading helps: as before
    assert nothing.calls == [False, True]
