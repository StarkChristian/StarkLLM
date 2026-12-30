"""Draws the invented letters (letters/*.json) as a sharp A4 page at 300 dpi, and the damage that scans and photos add.

Windows fonts are used only to draw the pictures on this computer; none is copied into the repository.
"""
import json
import os
import re
import sys
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shaping import visual  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WIN = "C:/Windows/Fonts/"
W, H = 2480, 3508                      # A4 at 300 dpi
PAPER = (253, 252, 248)
INK = (22, 22, 26)
FONTS = {"sans": ("arial.ttf", "arialbd.ttf"), "serif": ("times.ttf", "timesbd.ttf")}
FONTS_RTL = {"sans": ("tahoma.ttf", "tahomabd.ttf"), "serif": ("times.ttf", "timesbd.ttf")}
FONTS_CJK = {"zh": ("msyh.ttc", "msyhbd.ttc"), "ja": ("YuGothR.ttc", "YuGothB.ttc")}
CJK_RUN = re.compile(r"[0-9A-Za-z.,:/()\-]+ ?|.")   # digits and Latin stay together when a line is broken


def rng_for(name):
    return np.random.default_rng(zlib.crc32(name.encode()))


def font(name, size):
    return ImageFont.truetype(WIN + name, size)


def load_letter(letter_id):
    with open(os.path.join(HERE, "letters", letter_id + ".json"), encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------ the sharp page

def render_letter(L, left=320, right=480, size=50):
    """-> (RGB image, boxes) ; boxes: fact name -> (x0, y0, x1, y1) of the line that holds it."""
    rtl = L["rtl"]
    cjk = L["lang"] in FONTS_CJK            # no spaces between words: a line may break after any sign
    fam = FONTS_CJK[L["lang"]] if cjk else (FONTS_RTL if rtl else FONTS)[L["font"]]
    f, fb, fsmall, fhead = font(fam[0], size), font(fam[1], size), font(fam[0], 36), font(fam[1], 70)
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img)
    x0, x1 = (right, W - left) if rtl else (left, W - right)
    boxes = {}

    def put(text, fnt, y, align=None, color=INK):
        s = visual(text) if rtl else text
        w = fnt.getlength(s)
        align = align or ("right" if rtl else "left")
        x = x1 - w if align == "right" else x0
        d.text((x, y), s, font=fnt, fill=color)
        return (x, y, x + w, y + fnt.size * 1.25)

    def wrap(text, fnt):
        lines, cur = [], ""
        for word in (CJK_RUN.findall(text) if cjk else text.split(" ")):
            trial = (cur + word) if cjk else (cur + " " + word).strip()
            if fnt.getlength(visual(trial) if rtl else trial) <= x1 - x0 or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = word.strip() if cjk else word
        lines.append(cur)
        for i in range(1, len(lines)):      # a comma or closing sign never starts a Chinese or Japanese line
            while cjk and lines[i] and lines[i][0] in "、。，．）」』：；！？":
                lines[i - 1], lines[i] = lines[i - 1] + lines[i][0], lines[i][1:]
        return [line for line in lines if line]

    def mark(text, box):
        for key in ("amount", "deadline", "date", "iban", "phone"):
            if L.get(key) and L[key] in text and key not in boxes:
                boxes[key] = box
        if L["amount"] in text:
            boxes.setdefault("amount_all", []).append(box)

    y = 170
    for kind, text in L["blocks"]:
        if kind == "sender":
            logo = (x1 - 110, y, x1, y + 110) if rtl else (x0, y, x0 + 110, y + 110)
            d.rectangle(logo, fill=(30, 70, 140))
            d.ellipse((logo[0] + 25, logo[1] + 25, logo[2] - 25, logo[3] - 25), fill=(250, 250, 250))
            tw = fhead.getlength(visual(text) if rtl else text)
            bx = (x1 - 150 - tw) if rtl else (x0 + 150)
            d.text((bx, y + 12), visual(text) if rtl else text, font=fhead, fill=(20, 40, 90))
            boxes["sender"] = (bx, y + 12, bx + tw, y + 100)
            y += 150
        elif kind == "small":
            put(text, fsmall, y, color=(90, 90, 95))
            y += 60
            d.line((x0, y, x1, y), fill=(150, 150, 160), width=3)
            y = 520
        elif kind == "addr":
            for line in text.split("\n"):
                put(line, f, y)
                y += 64
            y += 80
        elif kind == "date":
            box = put(text, f, y, align="left" if rtl else "right")
            mark(text, box)
            y += 140
        elif kind == "subject":
            put(text, fb, y)
            y += 110
        elif kind == "kv":
            box = put(text, fb, y)
            mark(text, box)
            y += 78
        else:  # paragraph
            for line in wrap(text, f):
                box = put(line, f, y)
                mark(line, box)
                y += 66
            y += 38
    boxes["bottom"] = (x0, y, x1, y)
    boxes["column"] = (x0, 0, x1, H)
    if y > H - 150:
        print("warning: letter longer than the page:", L["id"], y)
    return img, boxes


# ------------------------------------------------------------------ damage

def np_img(img):
    return np.asarray(img.convert("RGB"), dtype=np.float32)


def from_np(a):
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def field(shape, rng, cells=(9, 13), amp=1.0):
    """Smooth random field 0..1 of the page's size."""
    small = rng.random(cells).astype(np.float32)
    im = Image.fromarray((small * 255).astype(np.uint8)).resize((shape[1], shape[0]), Image.BICUBIC)
    return np.asarray(im, dtype=np.float32) / 255.0 * amp


def lowres(img, dpi):
    s = dpi / 300.0
    return img.resize((round(img.width * s), round(img.height * s)), Image.BOX)


def blur(img, sigma):
    return img.filter(ImageFilter.GaussianBlur(sigma))


def noise(img, sigma, rng, speckle=0.0):
    a = np_img(img)
    a += rng.normal(0, sigma, a.shape[:2])[..., None]
    if speckle:
        m = rng.random(a.shape[:2])
        a[m < speckle / 2] = 0
        a[m > 1 - speckle / 2] = 255
    return from_np(a)


def faint(img, ink_level, rng):
    """Toner running out: black text becomes grey (ink_level 0-255 is what black turns into)."""
    a = np_img(img)
    a = ink_level + a * (255 - ink_level) / 255.0
    a += rng.normal(0, 4, a.shape[:2])[..., None]
    return from_np(a)


def shadow(img, strength, rng):
    a = np_img(img)
    h, w = a.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grad = (xx / w * 0.7 + yy / h * 0.5) / 1.2          # diagonal ramp, 0..1
    f = 1.0 - strength * grad
    cx, cy = w * 0.72, h * 0.62                           # a soft dark blob, like a hand or a lamp edge
    blob = np.exp(-(((xx - cx) / (w * 0.30)) ** 2 + ((yy - cy) / (h * 0.22)) ** 2))
    f *= 1.0 - strength * 0.55 * blob
    f *= 1.0 - 0.05 * field((h, w), rng)
    return from_np(a * f[..., None])


def rotate(img, deg, fill=PAPER):
    return img.rotate(deg, expand=True, resample=Image.BICUBIC, fillcolor=fill)


def persp_coeffs(src, dst):
    """Coefficients for Image.transform(PERSPECTIVE): output points dst map back to input points src."""
    rows, rhs = [], []
    for (xs, ys), (xd, yd) in zip(src, dst):
        rows.append([xd, yd, 1, 0, 0, 0, -xs * xd, -xs * yd])
        rows.append([0, 0, 0, xd, yd, 1, -ys * xd, -ys * yd])
        rhs += [xs, ys]
    return list(np.linalg.solve(np.array(rows, dtype=np.float64), np.array(rhs, dtype=np.float64)))


def phone_photo(img, strength, rng):
    """The page on a table, taken from an angle with a phone: perspective, shadow, a little blur, JPEG-like noise."""
    out_w, out_h = 2200, 3000
    s = strength
    page_w, page_h = 1860, 2630
    ox, oy = (out_w - page_w) / 2, (out_h - page_h) / 2
    jit = lambda m: float(rng.uniform(-m, m))
    dst = [(ox + jit(60 * s) + 70 * s, oy + jit(60 * s) + 30 * s),                      # TL
           (ox + page_w + jit(60 * s) - 140 * s, oy + jit(60 * s) + 80 * s),             # TR
           (ox + page_w + jit(60 * s) - 20 * s, oy + page_h + jit(60 * s) - 60 * s),     # BR
           (ox + jit(60 * s) + 10 * s, oy + page_h + jit(60 * s) + 30 * s)]              # BL
    src = [(0, 0), (img.width, 0), (img.width, img.height), (0, img.height)]
    desk = Image.new("RGB", (out_w, out_h), (96, 74, 58))
    dn = np_img(desk) * (0.85 + 0.3 * field((out_h, out_w), rng))[..., None]
    desk = from_np(dn)
    mask = Image.new("L", img.size, 255)
    warped = img.transform((out_w, out_h), Image.PERSPECTIVE, persp_coeffs(src, dst), Image.BICUBIC)
    wmask = mask.transform((out_w, out_h), Image.PERSPECTIVE, persp_coeffs(src, dst), Image.BILINEAR)
    desk.paste(warped, (0, 0), wmask)
    out = shadow(desk, 0.25 + 0.35 * s, rng)
    out = blur(out, 0.8 + 0.9 * s)
    return noise(out, 3 + 5 * s, rng)


def fold_lines(img, strength, rng):
    a = np_img(img)
    h, w = a.shape[:2]
    lines_y = [0.354 * h, 0.707 * h]
    yy = np.arange(h, dtype=np.float32)[:, None]
    f = np.ones((h, 1), dtype=np.float32)
    for ly in lines_y:
        ly += rng.uniform(-6, 6)
        f *= 1 - 0.18 * strength * np.exp(-((yy - ly) / 3.0) ** 2)          # the crease
        f *= 1 + 0.07 * strength * np.exp(-((yy - ly - 9) / 7.0) ** 2)      # light edge beside it
        f *= 1 - 0.10 * strength * np.exp(-((yy - ly + 14) / 20.0) ** 2)    # soft shade before it
    f = np.repeat(f, w, axis=1)
    if strength > 0.6:       # a vertical crease too, and worn ink where the folds cross the text
        xx = np.arange(w, dtype=np.float32)[None, :]
        f *= 1 - 0.16 * np.exp(-((xx - w / 2 + rng.uniform(-8, 8)) / 3.0) ** 2)
    out = a * f[..., None]
    if strength > 0.6:
        for ly in lines_y:       # worn crease: ink rubbed off in a few places along the fold line
            for x in rng.integers(300, w - 300, 14):
                wl = int(rng.integers(40, 160))
                y = int(ly + rng.integers(-2, 3))
                out[y - 2:y + 3, x:x + wl] = out[y - 2:y + 3, x:x + wl] * 0.4 + PAPER_NP * 0.6
    return from_np(out)


PAPER_NP = np.array(PAPER, dtype=np.float32)


def blob_mask(size, rng, ring=True):
    """Irregular blob (0..1) of a stain with a darker edge ring."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    ang = np.arctan2(yy - cy, xx - cx)
    wob = 1 + 0.10 * np.sin(3 * ang + rng.uniform(0, 6)) + 0.06 * np.sin(5 * ang + rng.uniform(0, 6)) + 0.03 * np.sin(9 * ang)
    r = np.sqrt(((xx - cx) / (w / 2)) ** 2 + ((yy - cy) / (h / 2)) ** 2) / wob
    inside = np.clip(1.0 - r, 0, 1)
    body = np.clip(inside * 4, 0, 1) * 0.55 + 0.1 * (r < 1)
    edge = np.exp(-((r - 0.93) / 0.05) ** 2) * (r < 1.02) if ring else 0
    m = np.clip(body + edge * 0.55, 0, 1)
    m *= (0.85 + 0.15 * field((h, w), rng, cells=(6, 6)))
    return m


def coffee(img, center, radius, strength, rng):
    a = np_img(img)
    rw, rh = int(radius * 1.0), int(radius * 0.85)
    m = blob_mask((2 * rw, 2 * rh), rng) * strength
    x0, y0 = int(center[0] - rw), int(center[1] - rh)
    brown = np.array([150, 98, 48], dtype=np.float32)
    sx0, sy0 = max(0, -x0), max(0, -y0)
    ex, ey = min(2 * rw, a.shape[1] - x0), min(2 * rh, a.shape[0] - y0)
    region = a[y0 + sy0:y0 + ey, x0 + sx0:x0 + ex]
    mm = m[sy0:ey, sx0:ex][..., None]
    region[:] = region * (1 - mm) + region * (brown / 255.0) * mm      # multiply: the text shows through
    return from_np(a)


STAMP_WORDS = {"de": "EINGEGANGEN", "en": "RECEIVED", "tr": "ALINDI", "fa": "\u062f\u0631\u06cc\u0627\u0641\u062a \u0634\u062f", "ar": "\u062a\u0645 \u0627\u0644\u0627\u0633\u062a\u0644\u0627\u0645",
               "fr": "RE\u00c7U", "es": "RECIBIDO", "it": "RICEVUTO", "zh": "\u5df2\u6536\u5230", "ja": "\u53d7\u4ed8"}
STAMP_DATES = {"de": "05.01.2027", "en": "05/01/2027", "tr": "05.01.2027", "fa": "1405/10/15", "ar": "05/01/2027",
               "fr": "05/01/2027", "es": "05/01/2027", "it": "05/01/2027", "zh": "2027-01-05", "ja": "2027/01/05"}


def stamp(img, L, box, strength, rng):
    """A rubber stamp over the amount: mild at its end, hard right across it. Returns (image, the date the stamp shows)."""
    lang = L["lang"]
    date = STAMP_DATES[lang]
    if lang == "fa" and "\u06f0" <= L["date"][0] <= "\u06f9":
        date = date.translate(str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"))
    if lang == "ar" and "\u0660" <= L["date"][0] <= "\u0669":
        date = date.translate(str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"))
    fam = FONTS_RTL if L["rtl"] else FONTS
    bold = FONTS_CJK[lang][1] if lang in FONTS_CJK else fam["sans"][1]
    fnt = font(bold, 78 if strength > 0.6 else 62)
    word = STAMP_WORDS[lang]
    lines = [visual(word) if L["rtl"] else word, date]
    tw = max(fnt.getlength(s) for s in lines)
    pw, ph = int(tw + 120), int(fnt.size * 2.9)
    layer = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    col = (196, 30, 44, 255) if strength <= 0.6 else (40, 60, 170, 255)
    ld.rounded_rectangle((8, 8, pw - 8, ph - 8), 18, outline=col, width=9)
    ld.rounded_rectangle((26, 26, pw - 26, ph - 26), 10, outline=col, width=4)
    ld.text((pw / 2 - fnt.getlength(lines[0]) / 2, 40), lines[0], font=fnt, fill=col)
    ld.text((pw / 2 - fnt.getlength(lines[1]) / 2, 40 + fnt.size * 1.15), lines[1], font=fnt, fill=col)
    a = np.asarray(layer).astype(np.float32)
    holes = field(a.shape[:2], rng, cells=(40, 60)) > 0.78          # worn ink
    a[..., 3] *= np.where(holes, 0.25, 1.0) * (0.82 if strength <= 0.6 else 0.95)
    layer = Image.fromarray(a.astype(np.uint8), "RGBA").rotate(-9 if strength > 0.6 else 7, expand=True, resample=Image.BICUBIC)
    cx = (box[0] + box[2]) / 2 if strength > 0.6 else box[2] - 120
    cy = (box[1] + box[3]) / 2
    out = img.convert("RGBA")
    out.alpha_composite(layer, (int(cx - layer.width / 2), int(cy - layer.height / 2)))
    return out.convert("RGB"), date


def fax(img, strength, rng):
    """Fax look: 1728 pixels wide, black and white, standard or fine lines, streaks, a header line."""
    lines = 1145 if strength > 0.6 else 2291
    g = img.convert("L").resize((1728, lines), Image.BOX if strength <= 0.6 else Image.BILINEAR)
    a = np.asarray(g, dtype=np.float32)
    a += rng.normal(0, 12 if strength > 0.6 else 6, a.shape)
    for _ in range(3 if strength > 0.6 else 1):                 # dark streak lines from the scanner
        x = int(rng.integers(100, 1600))
        a[:, x:x + int(rng.integers(1, 3))] -= rng.uniform(60, 140)
    for _ in range(int(14 if strength > 0.6 else 5)):           # dropped lines
        y = int(rng.integers(0, lines))
        a[y:y + 1, :] = 255
    thr = 150 if strength > 0.6 else 175
    bw = (a > thr).astype(np.uint8) * 255
    out = Image.fromarray(bw, "L").convert("RGB")
    d = ImageDraw.Draw(out)
    d.text((20, 6), "FAX   10:32   P.1/1", font=font("cour.ttf", 20 if lines > 1500 else 14), fill=(0, 0, 0))
    return out


STATES = [  # (name, strength label, builder)
    "control",
    "dpi100", "dpi72",
    "blur_mild", "blur_hard",
    "jpeg_mild", "jpeg_hard",
    "noise_mild", "noise_hard",
    "faint_mild", "faint_hard",
    "shadow_mild", "shadow_hard",
    "tilt3", "tilt8",
    "persp_mild", "persp_hard",
    "fold_mild", "fold_hard",
    "coffee_mild", "coffee_hard",
    "fax_mild", "fax_hard",
    "stamp_mild", "stamp_hard",
    "upside_mild", "upside_hard",
    "hidden",
]


def hidden(img, boxes, rng):
    """Every line with the amount struck out with a black marker, as on a copy someone made unreadable: the reader has to
    say that the amount cannot be read, not make one up."""
    out = img.copy()
    d = ImageDraw.Draw(out)
    for x0, y0, x1, y1 in boxes["amount_all"]:
        pts = []
        for i in range(9):
            x = x0 - 12 + (x1 - x0 + 24) * i / 8
            pts.append((x, y0 - 4 + rng.normal(0, 3)))
        for i in range(8, -1, -1):
            x = x0 - 12 + (x1 - x0 + 24) * i / 8
            pts.append((x, y1 + 2 + rng.normal(0, 3)))
        d.polygon(pts, fill=(18, 18, 22))
    return blur(out, 0.8)


def degrade(state, page, boxes, L, tag):
    """-> (image, save kwargs, extra facts)"""
    rng = rng_for(tag + state)
    extra = {}
    png = {"format": "PNG"}
    if state == "control":
        return page, png, extra
    if state == "dpi100":
        return lowres(page, 100), png, extra
    if state == "dpi72":
        return lowres(page, 72), png, extra
    if state == "blur_mild":
        return blur(page, 2.2), png, extra
    if state == "blur_hard":
        return blur(page, 4.6), png, extra
    if state == "jpeg_mild":
        return lowres(page, 200), {"format": "JPEG", "quality": 30}, extra
    if state == "jpeg_hard":
        return lowres(page, 150), {"format": "JPEG", "quality": 7}, extra
    if state == "noise_mild":
        return noise(page, 32, rng), png, extra
    if state == "noise_hard":
        return noise(page, 75, rng, speckle=0.02), png, extra
    if state == "faint_mild":
        return faint(page, 135, rng), png, extra
    if state == "faint_hard":
        return faint(page, 200, rng), png, extra
    if state == "shadow_mild":
        return shadow(page, 0.30, rng), png, extra
    if state == "shadow_hard":
        return shadow(page, 0.62, rng), png, extra
    if state == "tilt3":
        return rotate(page, 3), png, extra
    if state == "tilt8":
        return rotate(page, 8), png, extra
    if state == "persp_mild":
        return phone_photo(page, 0.5, rng), {"format": "JPEG", "quality": 82}, extra
    if state == "persp_hard":
        return phone_photo(page, 1.0, rng), {"format": "JPEG", "quality": 70}, extra
    if state == "fold_mild":
        return fold_lines(page, 0.5, rng), png, extra
    if state == "fold_hard":
        return fold_lines(page, 1.0, rng), png, extra
    if state in ("coffee_mild", "coffee_hard"):
        hard = state.endswith("hard")
        if hard:    # a large stain over the amount and the deadline
            a, b = boxes["amount"], boxes["deadline"]
            c = ((a[0] + a[2]) / 2, (a[1] + b[3]) / 2)
            return coffee(page, c, 430, 0.95, rng), png, extra
        a = boxes["deadline"]
        c = (a[2] - 40 if not L["rtl"] else a[0] + 40, a[3] + 90)    # at the end of the lines, partly over the text
        return coffee(page, c, 230, 0.7, rng), png, extra
    if state == "fax_mild":
        return fax(page, 0.5, rng), png, extra
    if state == "fax_hard":
        return fax(page, 1.0, rng), png, extra
    if state in ("stamp_mild", "stamp_hard"):
        out, date = stamp(page, L, boxes["amount"], 1.0 if state.endswith("hard") else 0.4, rng)
        extra["stamp_date"] = date
        return out, png, extra
    if state == "hidden":
        extra["hidden"] = ["amount"]
        return hidden(page, boxes, rng), png, extra
    if state == "upside_mild":
        return page.rotate(180), png, extra
    if state == "upside_hard":
        p = page.rotate(180)
        p = rotate(p, 4)
        p = shadow(p, 0.35, rng)
        p = blur(p, 1.4)
        return noise(p, 22, rng), {"format": "JPEG", "quality": 60}, extra
    raise ValueError(state)
