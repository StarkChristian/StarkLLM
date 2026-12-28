"""The photo check (backend/app/services/photo_quality.py) against the bank: which hint comes on which kind of picture.

    python photo_check.py make --pics DIR --out SETS          # in-between pictures from the bank's clean pages
    python photo_check.py look --out table.json DIR [DIR ...] [--scored scored.json ...]

make writes three folders of invented pictures, each with its manifest.json (the facts of the page it came from), so
measure.py and score.py can read and score them like the bank:
  dark/    the clean pages and the angled phone photos with less light (15, 22, 30, 40 %), a little noise, JPEG;
  ladder/  the bank's own blur (render.blur) at sigma 2.8, 3.4, 4.0 and its shadow (render.shadow) at 0.40, 0.50,
           between its mild and hard states;
  cut/     clean pages, mildly shadowed pages, phone photos and receipts cropped 8 % into the writing on one side
           ("cut"), and cropped in the margin only ("margin", which must give no hint).
look runs the check over folders and prints, per state, how many pictures get each hint and how much of the facts the
reading found (from score.py's output, when given). Results: results/photo-check-E12.md.
"""
import argparse
import collections
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "backend"))


def _items(folder):
    m = json.load(open(os.path.join(folder, "manifest.json"), encoding="utf-8"))
    return m if isinstance(m, list) else (m.get("pictures") or m.get("items"))


def _save(folder, rows):
    json.dump(rows, open(os.path.join(folder, "manifest.json"), "w", encoding="ascii"), indent=1)


def _text_box(a, threshold):
    ys, xs = np.nonzero(a < np.percentile(a, 90) - threshold)
    return np.percentile(xs, (0.5, 99.5)), np.percentile(ys, (0.5, 99.5))


def make(pics, out):
    import render as R
    rng = np.random.default_rng(7)
    items = _items(pics)
    sets = {name: [] for name in ("dark", "ladder", "cut")}
    for name in sets:
        os.makedirs(os.path.join(out, name), exist_ok=True)
    sides = ("right", "bottom", "left", "top")
    for k, e in enumerate(items):
        state, stem = e["state"], e["file"].rsplit(".", 1)[0]
        if state not in ("control", "persp_mild", "shadow_mild", "receipt_control"):
            continue
        img = Image.open(os.path.join(pics, e["file"])).convert("RGB")
        if state in ("control", "persp_mild"):
            a = np.asarray(img, dtype=np.float64)
            for light in (0.15, 0.22, 0.30, 0.40):
                f = f"{stem}__dark{int(light * 100)}.jpg"
                dark = np.clip(a * light + rng.normal(0, 3, a.shape), 0, 255).astype("uint8")
                Image.fromarray(dark).save(os.path.join(out, "dark", f), quality=88)
                sets["dark"].append(dict(e, file=f, state=f"{state}_dark{int(light * 100)}"))
        if state == "control":
            steps = [(f"blur{s}", R.blur(img, s)) for s in (2.8, 3.4, 4.0)]
            steps += [(f"shadow{int(s * 100)}", R.shadow(img, s, rng)) for s in (0.40, 0.50)]
            for name, pic in steps:
                f = f"{e['letter']}__{name}.png"
                pic.save(os.path.join(out, "ladder", f))
                sets["ladder"].append(dict(e, file=f, state=name))
        # where the writing is: the clean page's own box for a shadowed page (the shadow is not writing), the bright
        # page for a phone photo, fainter print for a receipt
        grey = np.asarray(img.convert("L"), dtype=np.float64)
        if state == "shadow_mild":
            grey = np.asarray(Image.open(os.path.join(pics, e["letter"] + "__control.png")).convert("L"), dtype=np.float64)
        if state == "persp_mild":
            ys, xs = np.nonzero(grey > np.percentile(grey, 60))
            (x0, x1), (y0, y1) = np.percentile(xs, (0.5, 99.5)), np.percentile(ys, (0.5, 99.5))
        else:
            (x0, x1), (y0, y1) = _text_box(grey, 30 if state == "receipt_control" else 60)
        w, h = img.size
        side = sides[k % 4]
        boxes = {
            "cut": {"right": (0, 0, int(x1 - 0.08 * (x1 - x0)), h), "left": (int(x0 + 0.08 * (x1 - x0)), 0, w, h),
                    "bottom": (0, 0, w, int(y1 - 0.08 * (y1 - y0))), "top": (0, int(y0 + 0.08 * (y1 - y0)), w, h)},
            "margin": {"right": (0, 0, int(x1 + 0.5 * (w - x1)), h), "left": (int(0.5 * x0), 0, w, h),
                       "bottom": (0, 0, w, int(y1 + 0.5 * (h - y1))), "top": (0, int(0.5 * y0), w, h)},
        }
        for kind, box in boxes.items():
            f = f"{stem}__{kind}_{side}.png"
            img.crop(box[side]).save(os.path.join(out, "cut", f))
            sets["cut"].append(dict(e, file=f, state=f"{state}_{kind}", side=side))
    for name, rows in sets.items():
        _save(os.path.join(out, name), rows)
        print(name, len(rows))


def look(folders, scored_files, out):
    from app.services import photo_quality as Q
    scored = {}
    for f in scored_files:
        scored.update({r["file"]: r for r in json.load(open(f, encoding="utf-8"))})
    rows = []
    for folder in folders:
        for e in _items(folder):
            with Image.open(os.path.join(folder, e["file"])) as img:
                full = Q._upright_size(img)
                img.draft("L", (Q.LOOK_SIDE, Q.LOOK_SIDE))
                m = Q.measure(img, full)
            s = scored.get(e["file"])
            right = sum(v == "right" for v in s["facts"].values()) if s and s["outcome"] == "accepted" else 0
            rows.append({"file": e["file"], "state": e["state"], "problems": Q.problems(m), "measures": m,
                         "right": right if s else None, "facts": len(s["facts"]) if s else None})
    json.dump(rows, open(out, "w", encoding="ascii"), indent=0)
    by = collections.defaultdict(list)
    for r in rows:
        by[r["state"]].append(r)
    for state, group in by.items():
        read = [r for r in group if r["right"] is not None]
        share = f"{100 * sum(r['right'] for r in read) / sum(r['facts'] for r in read):3.0f}%" if read else "   ?"
        hints = collections.Counter(p for r in group for p in r["problems"])
        print(f"{state:24s} {len(group):3d} pictures, read {share}, hints: "
              + (" ".join(f"{p} {n}" for p, n in hints.most_common()) or "none"))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    mk = sub.add_parser("make")
    mk.add_argument("--pics", required=True)
    mk.add_argument("--out", required=True)
    lk = sub.add_parser("look")
    lk.add_argument("folders", nargs="+")
    lk.add_argument("--scored", nargs="*", default=[])
    lk.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "make":
        make(args.pics, args.out)
    else:
        look(args.folders, args.scored, args.out)


if __name__ == "__main__":
    main()
