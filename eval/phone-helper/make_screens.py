#!/usr/bin/env python3
"""Invented phone screens for the evaluation of "Look with me" (docs/phone-helper.md, stage 2).

Draws 30 settings pages (10 pages x English, German, Persian; light and dark) as 720 x 1280 JPEGs and writes
screens.json with, for each one, the user's goal and the box of the row that is the right next tap. Nothing here is a
real screenshot: no real names, accounts or messages. look_eval.js sends them through the PC's own code
(desktop/phone-helper.js) to a local vision model and counts how often the returned box is on the right row.

    python make_screens.py OUT_DIR [--font /path/to/font.ttf]

Needs Pillow; Persian needs Pillow with libraqm and a font with Arabic letters (DejaVu Sans, Noto Sans Arabic, Segoe UI).
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont, features

W, H = 720, 1280
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/noto/NotoSansArabic-Regular.ttf",
         "C:/Windows/Fonts/segoeui.ttf", "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"]

# page: title, rows (a row ending with " *" has a switch), then (goal, row) pairs; all in en, de, fa
PAGES = {
    "settings": {
        "title": ("Settings", "Einstellungen", "تنظیمات"),
        "rows": [("Network & internet", "Netzwerk & Internet", "شبکه و اینترنت"), ("Connected devices", "Verbundene Geräte", "دستگاه‌های متصل"),
                 ("Apps", "Apps", "برنامه‌ها"), ("Notifications", "Benachrichtigungen", "اعلان‌ها"), ("Battery", "Akku", "باتری"),
                 ("Storage", "Speicher", "فضای ذخیره‌سازی"), ("Sound & vibration", "Ton & Vibration", "صدا و لرزش"), ("Display", "Display", "نمایشگر")],
        "goals": [(("Make the writing bigger", "Die Schrift größer machen", "نوشته‌ها را بزرگ‌تر کن"), 7),
                  (("I have no internet", "Ich habe kein Internet", "اینترنت ندارم"), 0),
                  (("The storage is full", "Der Speicher ist voll", "حافظه پر است"), 5)],
    },
    "display": {
        "title": ("Display", "Display", "نمایشگر"),
        "rows": [("Brightness level", "Helligkeit", "میزان روشنایی"), ("Dark theme *", "Dunkles Design *", "طرح زمینه تیره *"), ("Night Light", "Nachtlicht", "نور شب"),
                 ("Screen timeout", "Bildschirm-Timeout", "مهلت زمانی صفحه"), ("Auto-rotate screen *", "Automatisch drehen *", "چرخش خودکار صفحه *"),
                 ("Font size", "Schriftgröße", "اندازه قلم"), ("Display size", "Anzeigegröße", "اندازه نمایش")],
        "goals": [(("Make the writing bigger", "Die Schrift größer machen", "نوشته‌ها را بزرگ‌تر کن"), 5),
                  (("The screen turns off too quickly", "Der Bildschirm geht zu schnell aus", "صفحه خیلی زود خاموش می‌شود"), 3)],
    },
    "network": {
        "title": ("Network & internet", "Netzwerk & Internet", "شبکه و اینترنت"),
        "rows": [("Internet", "Internet", "اینترنت"), ("Calls & SMS", "Anrufe & SMS", "تماس و پیامک"), ("SIMs", "SIM-Karten", "سیم‌کارت‌ها"),
                 ("Airplane mode *", "Flugmodus *", "حالت هواپیما *"), ("Hotspot & tethering", "Hotspot & Tethering", "نقطه اتصال و اشتراک‌گذاری"),
                 ("Data Saver", "Datensparmodus", "صرفه‌جویی داده")],
        "goals": [(("Turn off airplane mode", "Flugmodus ausschalten", "حالت هواپیما را خاموش کن"), 3)],
    },
    "sound": {
        "title": ("Sound & vibration", "Ton & Vibration", "صدا و لرزش"),
        "rows": [("Media volume", "Medienlautstärke", "میزان صدای رسانه"), ("Call volume", "Anruflautstärke", "میزان صدای تماس"),
                 ("Ring & notification volume", "Klingelton- & Benachrichtigungslautstärke", "میزان صدای زنگ و اعلان"), ("Alarm volume", "Weckerlautstärke", "میزان صدای هشدار"),
                 ("Do Not Disturb", "Bitte nicht stören", "مزاحم نشوید"), ("Phone ringtone", "Klingelton", "آهنگ زنگ تلفن"),
                 ("Vibration & haptics", "Vibration & haptisches Feedback", "لرزش و لمس")],
        "goals": [(("My phone does not ring", "Mein Telefon klingelt nicht", "گوشی من زنگ نمی‌زند"), 4),
                  (("Change the ringtone", "Klingelton ändern", "آهنگ زنگ را عوض کن"), 5)],
    },
    "battery": {
        "title": ("Battery", "Akku", "باتری"),
        "rows": [("Battery usage", "Akkunutzung", "مصرف باتری"), ("Battery Saver", "Energiesparmodus", "بهینه‌سازی باتری"), ("Adaptive Battery *", "Intelligenter Akku *", "باتری تطبیقی *"),
                 ("Battery percentage *", "Akkustand in Prozent *", "درصد شارژ باتری *")],
        "goals": [(("Make the battery last longer", "Der Akku soll länger halten", "باتری بیشتر دوام بیاورد"), 1)],
    },
    "apps": {
        "title": ("Apps", "Apps", "برنامه‌ها"),
        "rows": [("Recently opened apps", "Kürzlich geöffnete Apps", "برنامه‌های اخیر"), ("See all apps", "Alle Apps anzeigen", "دیدن همه برنامه‌ها"),
                 ("Default apps", "Standard-Apps", "برنامه‌های پیش‌فرض"), ("Screen time", "Bildschirmzeit", "مدت تماشای صفحه"), ("Unused apps", "Nicht verwendete Apps", "برنامه‌های استفاده‌نشده"),
                 ("Special app access", "Spezieller App-Zugriff", "دسترسی ویژه برنامه‌ها")],
        "goals": [(("Choose another browser as the default", "Einen anderen Browser als Standard wählen", "مرورگر پیش‌فرض دیگری انتخاب کن"), 2)],
    },
}
LANGS = ["en", "de", "fa"]


def load_font(path, size):
    for p in ([path] if path else []) + FONTS:
        if p and os.path.exists(p):
            return ImageFont.truetype(p, size)
    raise SystemExit("no font found: give one with --font")


def draw_screen(page, lang, dark, font_path):
    li = LANGS.index(lang)
    rtl = lang == "fa"
    bg, fg, sub, line, accent = ((18, 18, 20), (235, 235, 238), (160, 160, 168), (48, 48, 54), (120, 170, 255)) if dark else \
        ((250, 250, 252), (28, 28, 32), (96, 96, 104), (222, 222, 228), (32, 96, 220))
    img = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(img)
    small, body, title = load_font(font_path, 24), load_font(font_path, 34), load_font(font_path, 52)
    kw = {"direction": "rtl", "language": "fa"} if rtl else {}

    def text(x, y, s, font, fill):
        # x is the start edge: the left edge for English and German, the right edge for Persian
        if rtl:
            w = d.textlength(s, font=font, **kw)
            d.text((W - x - w, y), s, font=font, fill=fill, **kw)
        else:
            d.text((x, y), s, font=font, fill=fill)

    d.text((28, 16), "12:30", font=small, fill=fg)
    d.rectangle((W - 78, 20, W - 34, 40), outline=fg, width=2)
    d.rectangle((W - 74, 24, W - 50, 36), fill=fg)
    text(40, 110, PAGES[page]["title"][li], title, fg)
    boxes = []
    y = 230
    row_h = 118
    for row in PAGES[page]["rows"]:
        label = row[li]
        switch = label.endswith(" *")
        label = label[:-2] if switch else label
        # a round icon at the start edge, the label next to it, a switch at the end edge
        cx = (W - 76) if rtl else 76
        d.ellipse((cx - 26, y + 33, cx + 26, y + 85), fill=accent)
        text(130, y + 36, label, body, fg)
        if switch:
            sx = 40 if rtl else W - 130
            d.rounded_rectangle((sx, y + 40, sx + 90, y + 82), radius=21, fill=accent)
            d.ellipse((sx + 50, y + 44, sx + 86, y + 78), fill=bg)
        d.line((40, y + row_h, W - 40, y + row_h), fill=line, width=2)
        boxes.append([0.0, round(y / H, 4), 1.0, round(row_h / H, 4)])
        y += row_h
    d.rounded_rectangle((W // 2 - 110, H - 28, W // 2 + 110, H - 18), radius=5, fill=sub)
    return img, boxes


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    font = sys.argv[sys.argv.index("--font") + 1] if "--font" in sys.argv else None
    if not args:
        raise SystemExit(__doc__)
    if not features.check("raqm"):
        print("warning: this Pillow has no libraqm; the Persian screens will not be drawn correctly", file=sys.stderr)
    out = args[0]
    os.makedirs(out, exist_ok=True)
    screens = []
    n = 0
    for page, spec in PAGES.items():
        for goals, row in spec["goals"]:
            for lang in LANGS:
                n += 1
                img, boxes = draw_screen(page, lang, dark=n % 2 == 0, font_path=font)
                name = "screen-%02d-%s-%s.jpg" % (n, page, lang)
                img.save(os.path.join(out, name), "JPEG", quality=85)
                screens.append({"file": name, "page": page, "lang": lang, "goal": goals[LANGS.index(lang)], "target": boxes[row],
                                "target_label": spec["rows"][row][LANGS.index(lang)].replace(" *", "")})
    assert len(screens) == 30, len(screens)
    with open(os.path.join(out, "screens.json"), "w", encoding="utf-8") as f:
        json.dump(screens, f, ensure_ascii=False, indent=1)
    print("%d screens in %s" % (len(screens), out))


if __name__ == "__main__":
    main()
