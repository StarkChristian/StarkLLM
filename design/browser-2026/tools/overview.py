"""One picture with the three drafts side by side, from shots/ (needs Pillow): python tools/overview.py"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SHOTS = Path(__file__).resolve().parent.parent / "shots"
ROWS = ["1-start-light", "2-work-light", "3-needs-you-dark", "4-panel-light", "5-button-in-app-light", "6-persian-start-light"]
NAMES = {"a": "A  Familiar", "b": "B  Side", "c": "C  With Lucy"}
W, H, GAP, TOP = 800, 500, 24, 70

sheet = Image.new("RGB", (3 * W + 4 * GAP, TOP + len(ROWS) * (H + GAP)), "#8a91a0")
draw = ImageDraw.Draw(sheet)
for col, (draft, name) in enumerate(NAMES.items()):
    x = GAP + col * (W + GAP)
    draw.text((x, 14), name, fill="#10131a", font=ImageFont.load_default(36))
    for row, shot in enumerate(ROWS):
        with Image.open(SHOTS / f"{draft}-{shot}.png") as im:
            sheet.paste(im.convert("RGB").resize((W, H), Image.LANCZOS), (x, TOP + row * (H + GAP)))
sheet.save(SHOTS / "0-overview.png", optimize=True)
