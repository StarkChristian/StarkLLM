"""Tables from scored.json: python report.py scored.json > table.md"""
import json
import sys
from collections import Counter, defaultdict

ORDER = ["control", "dpi100", "dpi72", "blur_mild", "blur_hard", "jpeg_mild", "jpeg_hard", "noise_mild", "noise_hard",
         "faint_mild", "faint_hard", "shadow_mild", "shadow_hard", "tilt3", "tilt8", "persp_mild", "persp_hard",
         "fold_mild", "fold_hard", "coffee_mild", "coffee_hard", "fax_mild", "fax_hard", "stamp_mild", "stamp_hard",
         "upside_mild", "upside_hard"]


def warned(r):
    """The app warns only when it does not take the OCR text (it asks the picture model or cannot read the picture). The
    "little text" note is about length, not about wrong figures, and is not counted."""
    return r["outcome"] != "accepted"


def agg(rows):
    c = Counter()
    kept = 0
    pics = len(rows)
    for r in rows:
        for k, v in r["facts"].items():
            c[v] += 1
            if v == "right" and r["outcome"] == "accepted":
                kept += 1
    total = sum(c.values()) or 1
    conf = [r["confidence"] for r in rows if r["confidence"] is not None]
    outc = Counter(r["outcome"] for r in rows)
    # plausible-wrong facts in pictures the app accepted without any warning
    silent = sum(v == "plausible" for r in rows if not warned(r) for v in r["facts"].values())
    return {"pics": pics, "facts": total, "right": c["right"], "plausible": c["plausible"], "damaged": c["damaged"], "reordered": c["reordered"],
            "missing": c["missing"], "kept": kept, "silent_plausible": silent,
            "conf": round(sum(conf) / len(conf), 1) if conf else None,
            "accepted": outc["accepted"], "vision": outc["vision"] + outc["none"], "unread": outc["unread"] + outc["error"]}


def line(label, a):
    p = lambda n: f"{100 * n / a['facts']:.0f}%"
    return (f"| {label} | {a['pics']} | {p(a['right'])} | {p(a['kept'])} | {a['plausible']} ({a['silent_plausible']} silent) | "
            f"{p(a['damaged'])} | {p(a['missing'])} | {a['conf']} | {a['accepted']}/{a['vision']}/{a['unread']} |")


HEAD = ("| {} | pictures | facts right | right and kept by the app | plausible-but-wrong (without any warning) | damaged or reordered | missing "
        "| mean confidence | accepted / asks model / unread |\n|---|---|---|---|---|---|---|---|---|")


def main():
    rows = json.load(open(sys.argv[1]))
    printed = [r for r in rows if r["kind"] == "printed"]
    hw = [r for r in rows if r["kind"] != "printed"]
    print("## Printed letters, by state (all languages)\n")
    print(HEAD.format("state"))
    for s in ORDER:
        sub = [r for r in printed if r["state"] == s]
        if sub:
            print(line(s, agg(sub)))
    print(line("**all printed**", agg(printed)))
    for title, key in (("language", "lang"), ("letter", "letter")):
        print(f"\n## Printed letters, by {title}, control only and all damaged states\n")
        print(HEAD.format(title))
        for v in sorted({r[key] for r in printed}):
            print(line(f"{v} control", agg([r for r in printed if r[key] == v and r["state"] == "control"])))
            print(line(f"{v} damaged (26 states)", agg([r for r in printed if r[key] == v and r["state"] != "control"])))
    print("\n## Per language and state group (damaged states only)\n")
    print(HEAD.format("lang / group"))
    groups = defaultdict(list)
    for r in printed:
        if r["state"] != "control":
            groups[(r["lang"], r["state"].split("_")[0].rstrip("0123456789"))].append(r)
    for k in sorted(groups):
        print(line(f"{k[0]} {k[1]}", agg(groups[k])))
    print("\n## Handwriting\n")
    print(HEAD.format("kind / strength"))
    for kind in ("margin-note", "form", "note"):
        for st in ("mild", "hard"):
            sub = [r for r in hw if r["kind"] == kind and r["strength"] == st]
            if sub:
                print(line(f"{kind} {st}", agg(sub)))
    print("\n### Handwriting by font\n")
    print(HEAD.format("font / strength"))
    for font in sorted({r["font"] for r in hw}):
        for st in ("mild", "hard"):
            sub = [r for r in hw if r["font"] == font and r["strength"] == st and r["kind"] in ("form", "note")]
            if sub:
                print(line(f"{font} {st}", agg(sub)))
    print("\n### The handwritten new value in a margin note (date or amount)\n")
    for r in hw:
        if r["kind"] == "margin-note":
            n = [v for k, v in r["facts"].items() if k.startswith("note_")]
            print(f"- {r['file']}: new value {n[0]}; printed amount {r['facts']['amount']}, deadline {r['facts']['deadline']}; app {r['outcome']}")
    print("\n## Plausible-but-wrong facts (the dangerous ones)\n")
    print("| picture | fact | app outcome | confidence | warned |\n|---|---|---|---|---|")
    for r in rows:
        for k, v in r["facts"].items():
            if v == "plausible":
                print(f"| {r['file']} | {k} | {r['outcome']} | {r['confidence']} | {'yes' if warned(r) else 'NO'} |")
    print("\n## Pictures the app does not simply accept\n")
    for o in ("vision", "none", "unread", "error"):
        names = [r["file"] for r in rows if r["outcome"] == o]
        print(f"- {o}: {len(names)}" + (" (" + ", ".join(names[:40]) + (" ..." if len(names) > 40 else "") + ")" if names else ""))


if __name__ == "__main__":
    main()
