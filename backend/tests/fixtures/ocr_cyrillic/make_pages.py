"""Draws the pages of this folder from their .txt files (the exact text, one printed line per line).

Every letter is made up: companies, people, addresses and numbers. Odd pages are clean scans (300 dpi PNG), even pages
look like phone photos (150 dpi, slightly turned, a shadow, some blur and noise, JPEG). The random parts are seeded
by the file name, so the pages come out the same each time. It needs Pillow and the DejaVu fonts (both are in the
engine image):

    python backend/tests/fixtures/ocr_cyrillic/make_pages.py
"""
import random
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
FONTS = Path("/usr/share/fonts/truetype/dejavu")
A4_MM = (210, 297)


def _page(lines, dpi, font_file, size_pt):
    w, h = (round(mm / 25.4 * dpi) for mm in A4_MM)
    img = Image.new("L", (w, h), 255)
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONTS / font_file), round(size_pt / 72 * dpi))
    x, y = round(dpi * 0.9), round(dpi * 1.0)
    step = round(size_pt / 72 * dpi * 1.6)
    for line in lines:
        draw.text((x, y), line, fill=0, font=font)
        y += step
    return img


def _photo(img, rnd):
    img = img.rotate(rnd.uniform(-1.2, 1.2), resample=Image.BICUBIC, expand=False, fillcolor=235)
    w, h = img.size
    dark = rnd.uniform(0.1, 0.25)
    down = Image.linear_gradient("L").resize((w, h), Image.BILINEAR)
    across = Image.linear_gradient("L").transpose(Image.ROTATE_90).resize((w, h), Image.BILINEAR)
    shade = Image.blend(down, across, rnd.uniform(0.3, 0.7))  # a smooth shadow from one corner
    shade = shade.point(lambda v: round(255 - v * dark))
    if rnd.random() < 0.5:
        shade = shade.transpose(Image.FLIP_LEFT_RIGHT)
    img = Image.composite(img, Image.new("L", (w, h), 0), shade.point(lambda v: v))
    img = img.filter(ImageFilter.GaussianBlur(rnd.uniform(0.5, 0.9)))
    noise = Image.effect_noise((w, h), rnd.uniform(10, 18))
    return Image.blend(img, noise, 0.1)


def main():
    for n, txt in enumerate(sorted(HERE.glob("*.txt")), start=1):
        lines = txt.read_text(encoding="utf-8").splitlines()
        rnd = random.Random(zlib.crc32(txt.stem.encode()))
        font = ("DejaVuSerif.ttf", "DejaVuSans.ttf")[n % 2]
        if n % 2:
            _page(lines, 300, font, 11).save(txt.with_suffix(".png"), optimize=True, dpi=(300, 300))
        else:
            _photo(_page(lines, 150, font, 11), rnd).save(txt.with_suffix(".jpg"), quality=62, dpi=(150, 150))


if __name__ == "__main__":
    main()
