"""Builds the whole picture set: python make.py --out DIR [--langs de,en,fa,tr,ar,fr,es,it,zh,ja]

Writes DIR/<id>.png|jpg and DIR/manifest.json (what each picture shows and which facts a reader has to find).
Run it with Python 3.10+ that has Pillow and numpy (Windows fonts are needed: see README.md). Fixed seeds: the same
pictures come out each time.
"""
import argparse
import json
import os
import sys


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hand  # noqa: E402
import receipt  # noqa: E402
import render as R  # noqa: E402

FACT_KEYS = ("sender", "amount", "date", "deadline", "iban", "phone")


def save(img, kw, path_noext):
    ext = "jpg" if kw["format"] == "JPEG" else "png"
    kw2 = {k: v for k, v in kw.items() if k != "format"}
    path = f"{path_noext}.{ext}"
    img.save(path, **kw2)
    return os.path.basename(path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--langs", default="de,en,fa,tr,ar,fr,es,it,zh,ja")
    ap.add_argument("--handonly", action="store_true")
    ap.add_argument("--only", default="", help="comma list of states, for a quick look")
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    langs = args.langs.split(",")
    only = [s for s in args.only.split(",") if s]
    entries = []
    letters = sorted(f[:-5] for f in os.listdir(os.path.join(R.HERE, "letters")) if f.endswith(".json"))
    for lid in letters:
        L = R.load_letter(lid)
        if L["lang"] not in langs:
            continue
        page, boxes = R.render_letter(L)
        facts = {k: L[k] for k in FACT_KEYS if L.get(k)}     # no IBAN on a Chinese or Japanese letter
        for state in R.STATES:
            if args.handonly or (only and state not in only):
                continue
            img, kw, extra = R.degrade(state, page, boxes, L, lid)
            name = save(img, kw, os.path.join(args.out, f"{lid}__{state}"))
            strength = "control" if state == "control" else ("hard" if state.endswith(("hard", "8", "72")) else "mild")
            entries.append({"file": name, "letter": lid, "lang": L["lang"], "kind": "printed", "state": state,
                            "strength": strength, "facts": facts, "extra": extra})
        # handwritten note in the margin of the printed letter (de, en, tr)
        if L["lang"] in hand.NOTES and not only:
            which = 0 if lid.endswith("1") else 1
            for strength, key in (("mild", "segoeprint"), ("hard", "bradley" if L["lang"] != "tr" else "inkfree")):
                rng = R.rng_for(lid + "margin" + strength)
                pg = page.copy()
                note = hand.margin_note(pg, boxes, L, which, strength, key, rng)
                if strength == "hard":
                    pg = R.noise(R.blur(pg, 0.9), 12, rng)
                name = save(pg, {"format": "PNG"}, os.path.join(args.out, f"{lid}__margin_{strength}_{key}"))
                entries.append({"file": name, "letter": lid, "lang": L["lang"], "kind": "margin-note", "state": "margin_" + strength,
                                "strength": strength, "font": key, "facts": facts, "handwritten": note, "extra": {}})
    # shop receipts
    for rc in receipt.load():
        if rc["lang"] not in langs or args.handonly:
            continue
        page = receipt.render_receipt(rc)
        facts = {k: rc[k] for k in ("sender", "date", "amount", "phone")}
        for state in receipt.STATES:
            if only and state not in only:
                continue
            img, kw = receipt.degrade(state, page, rc["id"])
            name = save(img, kw, os.path.join(args.out, f"{rc['id']}__{state}"))
            strength = "control" if state == "control" else ("hard" if state.endswith("hard") else "mild")
            entries.append({"file": name, "letter": rc["id"], "lang": rc["lang"], "kind": "receipt", "state": "receipt_" + state,
                            "strength": strength, "facts": facts, "extra": {}})
    # forms and notes fully by hand (de, en, tr)
    if not only:
        for lang in hand.NOTES:
            if lang not in langs:
                continue
            for kind, builder in (("form", hand.form_page), ("note", hand.note_page)):
                keys = [k for k in hand.HW_FONTS if lang != "tr" or k not in hand.NOT_TURKISH]
                if kind == "form":
                    keys = [k for k in ("segoeprint", "inkfree", "bradley", "segoescript") if k in keys][:3]
                for key in keys:
                    for strength in ("mild", "hard"):
                        rng = R.rng_for(f"{lang}{kind}{key}{strength}")
                        img, facts = builder(lang, strength, key, rng)
                        if strength == "hard":
                            img = R.noise(R.blur(img, 0.9), 12, rng)
                        name = save(img, {"format": "PNG"}, os.path.join(args.out, f"hw-{kind}-{lang}__{key}_{strength}"))
                        entries.append({"file": name, "letter": f"hw-{kind}-{lang}", "lang": lang, "kind": kind, "state": f"{kind}_{strength}",
                                        "strength": strength, "font": key, "facts": facts, "extra": {}})
    with open(os.path.join(args.out, "manifest.json"), "w", encoding="ascii") as f:
        json.dump(entries, f, ensure_ascii=True, indent=0)
    print(len(entries), "pictures")


if __name__ == "__main__":
    main()
