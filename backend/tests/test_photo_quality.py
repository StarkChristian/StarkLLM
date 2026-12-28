"""The look at a photo of a letter before it is read (services/photo_quality.py), with rendered letters made worse.

The thresholds themselves come from the poor-scans bank (eval/poor-scans/results/photo-check-E12.md); these cases keep
them where they are: a hint where the reading suffers, none where it reads well."""
import io
import random

import pytest
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from app.services import photo_quality as Q

WORDS = ("Stadtwerke Musterstadt Rechnung Betrag Frist bitte zahlen Sie bis zum Kundennummer Zahlung Konto "
         "Sehr geehrte Damen und Herren hiermit erhalten Sie Ihre Abrechnung fuer den Zeitraum").split()


def letter(width=1240, height=1754, seed=1) -> Image.Image:
    """An A4 letter at 150 dpi: a head, an address, lines of text, an amount."""
    rnd = random.Random(seed)
    img = Image.new("RGB", (width, height), (250, 250, 247))
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=max(10, width // 50))
    big = ImageFont.load_default(size=max(14, width // 30))
    d.text((width * 0.08, height * 0.05), "Stadtwerke Musterstadt", fill=(20, 20, 20), font=big)
    y, step = height * 0.18, width // 34
    while y < height * 0.9:
        line, x = [], 0
        while x < 0.8 * width:
            w = rnd.choice(WORDS)
            line.append(w)
            x += font.getlength(w + " ")
        d.text((width * 0.08, y), " ".join(line[:-1]), fill=(25, 25, 30), font=font)
        y += step * (2 if rnd.random() < 0.15 else 1)
    d.text((width * 0.08, height * 0.92), "Betrag: 142,37 EUR bis 24.12.2026", fill=(10, 10, 10), font=big)
    return img


def photo(page: Image.Image, angle=3.0) -> Image.Image:
    """A hand-held phone photo: the page a bit turned on a grey-brown table, a little soft, light from one side."""
    table = Image.new("RGB", (int(page.width * 1.25), int(page.height * 1.2)), (110, 95, 80))
    turned = page.rotate(angle, expand=True, fillcolor=(110, 95, 80), resample=Image.BICUBIC)
    table.paste(turned, ((table.width - turned.width) // 2, (table.height - turned.height) // 2))
    shade = Image.linear_gradient("L").resize(table.size).point(lambda v: 255 - v // 4)
    table = Image.composite(table, ImageEnhance.Brightness(table).enhance(0.8), shade)
    return table.filter(ImageFilter.GaussianBlur(0.8))


def jpeg(img: Image.Image, quality=85) -> bytes:
    out = io.BytesIO()
    img.save(out, "JPEG", quality=quality)
    return out.getvalue()


def faded(img, amount):
    return Image.blend(img, Image.new("RGB", img.size, (255, 255, 255)), amount)


def shadowed(img, strength):
    """Light falling off towards one corner and a soft dark patch, like a hand or the phone over the page (as the
    poor-scans bank makes it)."""
    import numpy as np
    a = np.asarray(img, dtype=np.float64)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    f = 1.0 - strength * (xx / w * 0.7 + yy / h * 0.5) / 1.2
    f *= 1.0 - strength * 0.55 * np.exp(-(((xx - w * 0.72) / (w * 0.30)) ** 2 + ((yy - h * 0.62) / (h * 0.22)) ** 2))
    return Image.fromarray(np.clip(a * f[..., None], 0, 255).astype("uint8"))


def few_lines(width=1240, height=1754) -> Image.Image:
    """A short note: three lines of thin writing on a large page (little ink, as a handwritten note or a short letter)."""
    img = Image.new("RGB", (width, height), (250, 250, 247))
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=width // 45)
    for i, words in enumerate(("Liebe Frau Muster", "bitte rufen Sie mich an", "Danke, Anna")):
        d.text((width * 0.1, height * (0.15 + 0.05 * i)), words, fill=(90, 90, 100), font=font)
    return img


def cut_off(img, share=0.25):
    """The right side of the page is not in the picture: the lines run out of it."""
    return img.crop((0, 0, int(img.width * (1 - share)), img.height))


GOOD = letter()
CASES = {
    "clean scan": (GOOD, []),
    "phone photo": (photo(letter(2400, 3394, seed=2)), []),
    "a bit dim": (ImageEnhance.Brightness(GOOD).enhance(0.45), []),
    "dim, still read": (ImageEnhance.Brightness(GOOD).enhance(0.25), []),
    "a bit soft": (GOOD.filter(ImageFilter.GaussianBlur(0.8)), []),
    "a bit turned": (GOOD.rotate(7, expand=True, fillcolor=(250, 250, 247)), []),
    "a bit faded": (faded(GOOD, 0.5), []),
    "faded, still read": (faded(GOOD, 0.8), []),
    "a short note in thin writing": (few_lines(), []),
    "dark": (ImageEnhance.Brightness(GOOD).enhance(0.12), ["dark"]),
    "dark photo": (ImageEnhance.Brightness(photo(letter(2400, 3394, seed=3))).enhance(0.11), ["dark"]),
    "washed out": (faded(GOOD, 0.88), ["bright"]),
    "blurred": (GOOD.filter(ImageFilter.GaussianBlur(4)), ["blurry"]),
    "blurred photo": (photo(letter(2400, 3394, seed=4)).filter(ImageFilter.GaussianBlur(7)), ["blurry"]),
    "rather blurred": (GOOD.filter(ImageFilter.GaussianBlur(3)), ["blurry"]),
    "softer, still read": (GOOD.filter(ImageFilter.GaussianBlur(1.5)), []),
    "turned photo": (photo(letter(2400, 3394, seed=6), angle=20), ["tilted"]),
    "a light shadow": (shadowed(GOOD, 0.30), []),
    "a strong shadow": (shadowed(GOOD, 0.62), ["shadow"]),
    "light falling off on a photo of a page on a table": (shadowed(photo(letter(2400, 3394, seed=7)), 0.62), []),
    "a very strong shadow on a photo": (shadowed(photo(letter(2400, 3394, seed=7)), 1.2), ["shadow"]),
    "cut off": (cut_off(GOOD), ["cut"]),
    "cut off photo": (cut_off(photo(letter(2400, 3394, seed=8)), 0.2), ["cut"]),
    "only the margin is cut": (GOOD.crop((40, 40, GOOD.width - 40, GOOD.height - 40)), []),
    "an A4 page at 72 dpi, still read": (GOOD.resize((595, 842)), []),
    "small": (GOOD.resize((420, 594)), ["small"]),
    "tilted": (GOOD.rotate(22, expand=True, fillcolor=(250, 250, 247)), ["tilted"]),
    "tilted the other way": (GOOD.rotate(-18, expand=True, fillcolor=(250, 250, 247)), ["tilted"]),
}


@pytest.mark.parametrize("name", list(CASES))
def test_rendered_letters(name):
    img, expected = CASES[name]
    result = Q.check(jpeg(img))
    assert result["problems"] == expected, (name, result["measures"])


def test_the_phone_sends_a_small_copy_with_the_size_of_the_photo():
    big = photo(letter(2400, 3394, seed=5))
    copy = big.copy()
    copy.thumbnail((1280, 1280))
    assert Q.check(jpeg(copy), size=big.size)["problems"] == []
    assert Q.check(jpeg(copy))["problems"] == []        # 1280 px is enough by itself too
    blurred = copy.filter(ImageFilter.GaussianBlur(4))
    assert Q.check(jpeg(blurred), size=big.size)["problems"] == ["blurry"]


def test_a_blank_page_or_no_picture_says_nothing_wrong():
    blank = Image.new("RGB", (1240, 1754), (250, 250, 250))
    assert Q.check(jpeg(blank))["problems"] == []
    assert Q.check(b"%PDF-1.7 not a picture") == {"problems": [], "measures": None}
    assert Q.check(b"") == {"problems": [], "measures": None}


def test_a_turned_phone_photo_is_measured_upright():
    img = GOOD.rotate(90, expand=True)              # the pixels lie on their side, the EXIF note turns them back
    exif = Image.Exif()
    exif[0x0112] = 6
    out = io.BytesIO()
    img.save(out, "JPEG", quality=85, exif=exif.tobytes())
    result = Q.check(out.getvalue())
    assert result["problems"] == [] and (result["measures"]["width"], result["measures"]["height"]) == GOOD.size


def test_off_switch(monkeypatch):
    monkeypatch.setenv("STARKLLM_PHOTO_COACH", "off")
    assert Q.check(jpeg(ImageEnhance.Brightness(GOOD).enhance(0.2))) == {"problems": [], "measures": None}


def test_the_route(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from app.api import photo_quality as route
    from app.api.auth import get_current_user

    app = FastAPI()
    app.include_router(route.router, prefix="/api/v1/photo-quality")
    app.dependency_overrides[get_current_user] = lambda: object()
    c = TestClient(app)
    dark = jpeg(ImageEnhance.Brightness(GOOD).enhance(0.12))
    r = c.post("/api/v1/photo-quality/check", files={"file": ("brief.jpg", dark, "image/jpeg")})
    assert r.status_code == 200 and r.json()["problems"] == ["dark"]
    copy = GOOD.copy()
    copy.thumbnail((1280, 1280))
    r = c.post("/api/v1/photo-quality/check", files={"file": ("p.jpg", jpeg(copy), "image/jpeg")},
               data={"width": "400", "height": "560"})
    assert r.json()["problems"] == ["small"]
