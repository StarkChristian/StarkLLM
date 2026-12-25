"""Shop receipts (receipts.json, invented): a narrow thermal-paper slip laid on the scanner glass, drawn on an A4 page
so that the damage of render.py applies to it as to a letter."""
import json
import os

from PIL import Image, ImageDraw

import render as R

PAPER = (250, 250, 248)     # the scanner's white lid around the slip
SLIP = (246, 244, 236)
INK = (58, 58, 62)          # thermal print is grey, not black
FONTS = {"zh": "msyh.ttc", "ja": "YuGothR.ttc"}
STATES = ["control", "faint_mild", "faint_hard", "blur_mild", "jpeg_mild", "shadow_mild", "persp_mild", "fold_mild",
          "tilt3"]


def load():
    with open(os.path.join(R.HERE, "receipts.json"), encoding="utf-8") as f:
        return json.load(f)


def render_receipt(rc):
    """-> RGB A4 page with the slip on it."""
    size = 40
    fnt = R.font(FONTS.get(rc["lang"], "consola.ttf"), size)
    head = R.font(FONTS.get(rc["lang"], "consolab.ttf"), 50)
    width, step = 960, int(size * 1.45)
    height = 220 + step * len(rc["lines"])
    slip = Image.new("RGB", (width, height), SLIP)
    d = ImageDraw.Draw(slip)
    y = 90
    for i, line in enumerate(rc["lines"]):
        f = head if i == 0 else fnt
        left, _, right = line.partition("  ")      # two spaces part the item from its price, set flush right
        if i < 3 or i >= len(rc["lines"]) - 2:
            d.text(((width - f.getlength(line)) / 2, y), line, font=f, fill=INK)
        else:
            d.text((70, y), left, font=f, fill=INK)
            d.text((width - 70 - f.getlength(right.strip()), y), right.strip(), font=f, fill=INK)
        y += step + (20 if i == 0 else 0)
    page = Image.new("RGB", (R.W, R.H), PAPER)
    page.paste(slip, (420, 260))
    return page


def degrade(state, page, tag):
    """-> (image, save kwargs) for the states a receipt goes through (no stain or stamp: they need a letter's lines)."""
    if state == "faint_mild":
        return R.faint(page, 150, R.rng_for(tag + state)), {"format": "PNG"}
    if state == "faint_hard":
        return R.faint(page, 205, R.rng_for(tag + state)), {"format": "PNG"}
    img, kw, _ = R.degrade(state, page, {}, {"rtl": False}, tag)
    return img, kw
