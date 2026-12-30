"""Held-out check of the E7 contrast rule: new invented pictures from the same generator, with another seed and other
paper, slip and ink shades. python make_holdout.py BANKDIR OUTDIR"""
import json, os, sys
bank, out = sys.argv[1], sys.argv[2]
sys.path.insert(0, bank)
import numpy as np
import render as R, receipt, hand, make

SALT = "|holdout-26dec"
seed_of = R.rng_for
R.rng_for = lambda name: seed_of(name + SALT)
pick = seed_of("shades" + SALT)
grey = lambda lo, hi: int(pick.integers(lo, hi + 1))
entries, shades = [], {}

def keep(img, kw, name, entry, shade):
    entry["file"] = make.save(img, kw, os.path.join(out, name)); entries.append(entry); shades[entry["file"]] = shade

# receipts: every receipt in every state, each with its own lid, slip and ink shade and print size
for rc in receipt.load():
    facts = {k: rc[k] for k in ("sender", "date", "amount", "phone")}
    for state in receipt.STATES:
        lid = grey(232, 255); slip = min(lid, grey(226, 252)); ink = grey(30, 125)
        receipt.PAPER, receipt.SLIP, receipt.INK = (lid,) * 3, (slip, slip, max(0, slip - grey(0, 10))), (ink,) * 3
        page = receipt.render_receipt(rc)
        img, kw = receipt.degrade(state, page, rc["id"])
        keep(img, kw, f"{rc['id']}__{state}", {"letter": rc["id"], "lang": rc["lang"], "kind": "receipt",
             "state": "receipt_" + state, "strength": "control" if state == "control" else ("hard" if state.endswith("hard") else "mild"),
             "facts": facts, "extra": {}}, (lid, slip, ink))

# letters: one per language, in the states nearest the rule (blur, faint, low resolution, tilt), on other paper
letters = sorted(f[:-5] for f in os.listdir(os.path.join(R.HERE, "letters")) if f.endswith(".json"))
by_lang = {}
for lid in letters:
    by_lang.setdefault(R.load_letter(lid)["lang"], []).append(lid)
for n, lang in enumerate(sorted(by_lang)):
    lid = by_lang[lang][n % len(by_lang[lang])]
    L = R.load_letter(lid)
    paper = grey(228, 255); ink = grey(10, 80)
    R.PAPER, R.INK = (paper, paper, max(0, paper - 4)), (ink,) * 3
    R.PAPER_NP = np.array(R.PAPER, dtype=np.float32)
    page, boxes = R.render_letter(L)
    facts = {k: L[k] for k in make.FACT_KEYS if L.get(k)}
    for state in ("blur_hard", "faint_hard", "dpi72"):
        img, kw, extra = R.degrade(state, page, boxes, L, lid)
        keep(img, kw, f"{lid}__{state}", {"letter": lid, "lang": lang, "kind": "printed", "state": state,
             "strength": "hard" if state.endswith(("hard", "72")) else "mild", "facts": facts, "extra": extra}, (paper, paper, ink))

# forms by hand, hard (the group the first rule hurt most)
for lang in hand.NOTES:
    for key in ("segoeprint", "inkfree", "bradley"):
        if lang == "tr" and key in hand.NOT_TURKISH:
            continue
        rng = R.rng_for(f"{lang}form{key}hard")
        img, facts = hand.form_page(lang, "hard", key, rng)
        img = R.noise(R.blur(img, 0.9), 12, rng)
        keep(img, {"format": "PNG"}, f"hw-form-{lang}__{key}_hard", {"letter": f"hw-form-{lang}", "lang": lang, "kind": "form",
             "state": "form_hard", "strength": "hard", "font": key, "facts": facts, "extra": {}}, None)

json.dump(entries, open(os.path.join(out, "manifest.json"), "w", encoding="ascii"), ensure_ascii=True, indent=0)
json.dump(shades, open(os.path.join(out, "..", "shades.json"), "w", encoding="ascii"))
print(len(entries), "pictures")
