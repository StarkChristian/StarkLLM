"""Handwriting made from handwriting FONTS of Windows (only on this computer, to draw the test pictures).

A font is much easier to read than a real hand: every letter is drawn the same each time and the strokes are clean.
The jitter here (tilt, baseline, size, ink strength of each letter) only softens that; it is no replacement for real
handwriting. Real photos can be added to real/ (see real/README.md).
No handwriting font for Persian or Arabic is installed in Windows, so there are no handwritten Persian or Arabic
pictures: this is a gap, not a pass.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import render as R

HW_FONTS = {
    "segoeprint": "segoepr.ttf", "segoescript": "segoesc.ttf", "inkfree": "Inkfree.ttf",
    "lucidahand": "LHANDW.TTF", "bradley": "BRADHITC.TTF", "mistral": "MISTRAL.TTF",
}
# letters these fonts lack (checked 20 Dec 2026): Lucida Handwriting and Bradley Hand have no Turkish g-breve, s-cedilla, I-dot
NOT_TURKISH = {"lucidahand", "bradley"}
BLUE = (28, 48, 140)
PENCIL = (62, 62, 78)


def style(strength):
    if strength == "mild":
        return {"color": BLUE, "jit": 2.0, "base": 3, "size": 1.0, "alpha": 0.95, "drift": 0.0}
    return {"color": PENCIL, "jit": 4.0, "base": 6, "size": 0.9, "alpha": 0.88, "drift": 0.008}


def write(img, xy, text, key, size, strength, rng, rot=0.0):
    """Draw one line of handwriting with its left end at xy; returns the box."""
    st = style(strength)
    px = int(size * st["size"])
    f = ImageFont.truetype(R.WIN + HW_FONTS[key], px)
    width = int(f.getlength(text)) + 160
    layer = Image.new("RGBA", (width, px * 3), (0, 0, 0, 0))
    x = 40.0
    for i, ch in enumerate(text):
        adv = f.getlength(ch)
        if ch == " ":
            x += adv
            continue
        tile = Image.new("RGBA", (int(adv) + px, px * 2), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        a = int(255 * st["alpha"] * rng.uniform(0.85, 1.0))
        td.text((px * 0.25, px * 0.3), ch, font=f, fill=st["color"] + (a,))
        tile = tile.rotate(rng.normal(0, st["jit"]), resample=Image.BICUBIC, center=(px * 0.5, px))
        yoff = rng.normal(0, st["base"]) + i * st["drift"] * px
        layer.alpha_composite(tile, (int(x - px * 0.25), int(px * 0.55 + yoff)))
        x += adv * rng.uniform(0.96, 1.04)
    if strength == "hard":
        layer = layer.filter(ImageFilter.GaussianBlur(0.9))
    if rot:
        layer = layer.rotate(rot, expand=True, resample=Image.BICUBIC)
    out = img.convert("RGBA")
    out.alpha_composite(layer, (int(xy[0] - 40), int(xy[1] - px * 0.55)))
    img.paste(out.convert("RGB"))
    return (xy[0], xy[1], xy[0] + width - 160, xy[1] + px)


NOTES = {  # lang -> (lines of the note for letter 1: new deadline, lines for letter 2: new amount)
    "de": (["Frist neu:", "12.03.2027"], ["Betrag jetzt", "290,00 EUR"]),
    "en": (["new date:", "12/03/2027"], ["now pay", "GBP 990.00"]),
    "tr": (["yeni tarih:", "12.03.2027"], ["yeni tutar:", "2.400,00 TL"]),
}
NOTE_KIND = ("deadline", "amount")


def margin_note(page, boxes, L, which, strength, font_key, rng):
    """A short note in the right margin (hard: written over the end of the lines, in pencil, slanted)."""
    lines = NOTES[L["lang"]][which]
    anchor = boxes["amount"] if which == 1 else boxes["deadline"]
    col_right = boxes["column"][2]
    x = col_right + 30 if strength == "mild" else col_right - 190
    y = anchor[1] - 20
    rot = 2 if strength == "mild" else 7
    d = ImageDraw.Draw(page)
    for i, line in enumerate(lines):
        write(page, (x, y + i * 80), line, font_key, 54 if strength == "mild" else 56, strength, rng, rot=rot)
    # a stroke under the note
    d.line((x, y + 215, x + 330, y + 207 - rot * 4), fill=style(strength)["color"], width=5)
    return {"kind": NOTE_KIND[which], "value": lines[1], "text": " ".join(lines)}


FORMS = {
    "de": ("Anmeldeformular Kurs", ["Name", "Betrag", "Datum", "F\u00e4llig bis", "IBAN", "Telefon"], "Unterschrift"),
    "en": ("Course registration form", ["Name", "Amount", "Date", "Due by", "IBAN", "Phone"], "Signature"),
    "tr": ("Kurs kay\u0131t formu", ["Ad Soyad", "Tutar", "Tarih", "Son tarih", "IBAN", "Telefon"], "\u0130mza"),
}
HAND_FACTS = {
    "de": {"sender": "Jonas Muster", "amount": "85,00 EUR", "date": "05.02.2027", "deadline": "12.02.2027",
           "iban": "DE35 1001 0010 0000 0987 65", "phone": "0171 5550 1234"},
    "en": {"sender": "Tom Example", "amount": "GBP 45.50", "date": "05/02/2027", "deadline": "12/02/2027",
           "iban": "GB14 BARC 2004 0134 9803 64", "phone": "07700 900 123"},
    "tr": {"sender": "Can \u00d6rnek", "amount": "350,00 TL", "date": "05.02.2027", "deadline": "12.02.2027",
           "iban": "TR40 0006 1000 0000 0123 4567 89", "phone": "0532 555 01 23"},
}
ORDER = ["sender", "amount", "date", "deadline", "iban", "phone"]


def form_page(lang, strength, font_key, rng):
    title, labels, sig = FORMS[lang]
    facts = HAND_FACTS[lang]
    img = Image.new("RGB", (R.W, R.H), R.PAPER)
    d = ImageDraw.Draw(img)
    d.text((300, 220), title, font=R.font("arialbd.ttf", 80), fill=R.INK)
    d.line((300, 330, R.W - 300, 330), fill=(60, 60, 70), width=5)
    lab = R.font("arial.ttf", 36)
    y = 520
    for key, label in zip(ORDER, labels):
        d.text((300, y), label, font=lab, fill=(70, 70, 80))
        d.rectangle((300, y + 50, R.W - 300, y + 190), outline=(110, 110, 120), width=3)
        write(img, (340, y + 78), facts[key], font_key, 68, strength, rng, rot=0)
        y += 260
    d.text((300, y + 60), sig, font=lab, fill=(70, 70, 80))
    d.line((300, y + 260, 1100, y + 260), fill=(60, 60, 70), width=3)
    return img, facts


NOTE_TEXT = {
    "de": "Hallo Anna, bitte \u00fcberweise {amount} f\u00fcr den Kurs bis zum {deadline} auf die IBAN {iban}. Meine Nummer: {phone}. Danke und Gru\u00df, {sender}",
    "en": "Hi Anna, please transfer {amount} for the course by {deadline} to IBAN {iban}. My number is {phone}. Thanks, {sender}",
    "tr": "Merhaba Anna, kurs i\u00e7in {amount} tutar\u0131n\u0131 {deadline} tarihine kadar {iban} IBAN numaras\u0131na yat\u0131r. Telefonum: {phone}. Te\u015fekk\u00fcrler, {sender}",
}


def note_page(lang, strength, font_key, rng):
    """A note fully by hand on ruled paper."""
    facts = HAND_FACTS[lang]
    img = Image.new("RGB", (R.W, R.H), (250, 247, 236))
    d = ImageDraw.Draw(img)
    step = 100
    for y in range(300, R.H - 150, step):
        d.line((0, y, R.W, y), fill=(165, 190, 225), width=3)
    d.line((240, 0, 240, R.H), fill=(225, 140, 140), width=4)
    f = ImageFont.truetype(R.WIN + HW_FONTS[font_key], 64)
    text = NOTE_TEXT[lang].format(**facts)
    lines, cur = [], ""
    for w in text.split(" "):
        trial = (cur + " " + w).strip()
        if f.getlength(trial) <= 1850 or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    write(img, (300, 300 - 140), facts["date"], font_key, 64, strength, rng)
    for i, line in enumerate(lines):
        write(img, (300, 300 + i * step - 70), line, font_key, 64, strength, rng)
    return img, facts
