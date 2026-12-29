"""Lines beside a solid logo are read once more without it; writing, bars, shadows and banners are no marks."""
from PIL import Image, ImageDraw

from app.services import ocr_marks as M
from app.services.ocr_numbers import Word

W, H = 2480, 3508


def page():
    """A white A4 page at 300 dpi with lines of writing (strokes 8 px high, like the letters of a body text)."""
    img = Image.new("L", (W, H), 252)
    d = ImageDraw.Draw(img)
    for y in range(900, 2600, 60):
        for x in range(300, 2100, 40):
            d.rectangle([x, y, x + 24, y + 30], outline=20, width=4)   # an open letter shape
    return img, d


def logo(d, x=2050, y=170, side=110):
    d.rectangle([x, y, x + side, y + side], fill=40)
    d.ellipse([x + 30, y + 30, x + side - 30, y + side - 30], fill=252)


def test_a_logo_beside_the_heading_is_found():
    img, d = page()
    logo(d)
    d.rectangle([1200, 190, 1990, 260], outline=15, width=14)                  # the heading's letters, bold
    marks = M.solid_marks(img)
    assert len(marks) == 1 and marks[0][0] - M.STEP <= 2050 and marks[0][2] + M.STEP >= 2160   # found on a page 4 times smaller
    assert marks[0][1] - M.STEP <= 170 and marks[0][3] + M.STEP >= 280


def line(text, top, conf=90.0, left=300):
    return [Word(word, conf, left + 200 * n, top, 180, 40) for n, word in enumerate(text.split())]


BODY = [((1, 1), line("Customer service, Nile Street", 340)), ((2, 1), line("Mr Ahmad Example", 700))]


class Reader:
    """Stands in for Tesseract: gives the lines of the band, with places in the band, and keeps what it was shown."""
    def __init__(self, *lines):
        self.lines, self.shown = lines, []

    def __call__(self, band):
        self.shown.append(band)
        return [(key, [Word(w.text, w.conf, w.left, w.top, w.width, w.height) for w in words]) for key, words in self.lines]


def logo_page():
    img, d = page()
    logo(d)
    return img


def test_the_heading_beside_a_logo_is_added_at_its_place():
    read = Reader(((1, 1), line("Green Palm Water Company", 75)))           # the band starts 54 px above the logo
    img = logo_page()
    (_, t, _, b), = M.solid_marks(img)
    lines = M.lines_beside_marks(img, BODY, read)
    assert [" ".join(w.text for w in words) for _, words in lines] == [
        "Green Palm Water Company", "Customer service, Nile Street", "Mr Ahmad Example"]
    band_top = t - (b - t) // 2
    assert lines[0][1][0].top == band_top + 75                                 # moved to the page's rows
    band = read.shown[0]
    assert band.size == (W, b + (b - t) // 2 - band_top)
    assert band.crop((2050, 172 - band_top, 2160, 280 - band_top)).getextrema() == (255, 255)   # the logo is white in it
    assert img.getpixel((2060, 180)) == 40                                     # the page itself is not changed


def test_a_line_the_page_already_has_is_not_added_twice():
    have = BODY + [((0, 1), line("Green Palm Water Company", 210))]
    read = Reader(((1, 1), line("Green Palm Water Company", 75)))
    assert M.lines_beside_marks(logo_page(), have, read) is have


def test_an_unsure_or_letterless_line_is_not_added():
    read = Reader(((1, 1), line("Green Palm", 75, conf=30.0)), ((1, 2), line("| 1", 80)))
    assert M.lines_beside_marks(logo_page(), BODY, read) is BODY


def test_a_page_without_a_mark_is_not_read_again():
    img, _ = page()
    read = Reader(((1, 1), line("anything", 75)))
    assert M.lines_beside_marks(img, BODY, read) is BODY and read.shown == []


def test_lines_without_places_are_left_as_they_are():
    lines = [((1, 1), [Word("text", 90.0)])]
    read = Reader(((1, 1), line("anything", 75)))
    assert M.lines_beside_marks(logo_page(), lines, read) is lines and read.shown == []


def test_bold_writing_stays():
    img, d = page()
    for x in range(400, 1600, 90):                                              # large bold letters, about 2 heights
        d.rectangle([x, 300, x + 60, 360], fill=20)
        d.rectangle([x + 20, 320, x + 40, 340], fill=252)
        d.rectangle([x + 20, 300, x + 40, 330], fill=252)                      # an opening: a letter is not a box
    assert M.solid_marks(img) == []


def test_a_struck_out_word_stays():
    img, d = page()
    d.rectangle([300, 1400, 1100, 1480], fill=10)                               # a black bar over an amount
    assert M.solid_marks(img) == []


def test_a_grey_shadow_stays():
    img, d = page()
    d.rectangle([1100, 2700, 1400, 2900], fill=115)
    assert M.solid_marks(img) == []


def test_a_banner_with_white_writing_stays():
    img, d = page()
    d.rectangle([300, 150, 700, 400], fill=20)
    for x in range(330, 680, 40):
        d.rectangle([x, 250, x + 20, 300], fill=252)                            # white letters in it
    assert M.solid_marks(img) == []


def test_a_dark_area_at_the_edge_stays():
    img, d = page()
    d.rectangle([0, 0, 150, 150], fill=10)                                      # the table under a photographed page
    assert M.solid_marks(img) == []


def test_a_small_dense_sign_stays():
    img, d = page()
    d.rectangle([600, 2700, 650, 2750], fill=10)                                # a dense kanji or a filled box, small
    assert M.solid_marks(img) == []
