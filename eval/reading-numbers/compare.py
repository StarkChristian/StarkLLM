"""Facts before and after, and what the list of unsure numbers catches.

    python compare.py --bank DIR_OF_poor-scans --pics DIR --before a.jsonl --after b.jsonl

The files are those of poor-scans/measure.py; the rows of --after also need "unsure": the list of read_image(img).unsure.
Noise and "upside_hard" are left out of the facts (nothing is read there), pictures the app does not accept out of the marks.
"""
import argparse
import collections
import json
import os
import re
import sys


def main():
    ap = argparse.ArgumentParser()
    for name in ("bank", "pics", "before", "after"):
        ap.add_argument("--" + name, required=True)
    args = ap.parse_args()
    sys.path.insert(0, os.path.abspath(args.bank))
    import score

    entries = {e["file"]: e for e in json.load(open(os.path.join(args.pics, "manifest.json"), encoding="ascii"))}
    before, after = ({r["file"]: r for r in map(json.loads, open(f, encoding="ascii"))} for f in (args.before, args.after))
    facts, marks = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)

    def plain(word):
        return re.sub(r"\D", "", score.norm(word))
    for name, row in after.items():
        e = entries[name]
        if name in before and e["kind"] == "printed" and "noise" not in e["state"] and e["state"] != "upside_hard":
            for when, r in (("before", before[name]), ("after", row)):
                for verdict in score.score_entry(e, r).values():
                    for group in [e["lang"]] + ([e["lang"] + " sharp"] if e["state"] == "control" else []):
                        facts[group, when][verdict] += 1
        if row["outcome"] != "accepted" or e["kind"] not in ("printed", "margin-note"):
            continue
        letter = score.truth_text(e)
        truth = {plain(w) for w in (" ".join(letter) + " 10:32 1/1").split()}
        truth |= {plain(m) for part in letter for m in re.findall(r"[A-Z]{2}\d\d(?: [A-Z0-9]{1,4})+", part)}
        doubted = {plain(w) for n in row.get("unsure") or [] for w in n.split()}
        for word in map(plain, row["text"].split()):
            if len(word) >= 3:
                right = word in truth or (len(word) >= 4 and any(word in t for t in truth))
                for group in (e["lang"], "all"):
                    marks[group]["right" if right else "wrong", word in doubted] += 1
    for (group, when), c in sorted(facts.items()):
        print(f"{group:10} {when:7} {100 * c['right'] / sum(c.values()):5.1f}% right  {dict(c)}")
    for group, c in sorted(marks.items()):
        print(f"{group:4} wrong {c['wrong', True] + c['wrong', False]}, named {c['wrong', True]}; "
              f"right {c['right', True] + c['right', False]}, doubted {c['right', True]}")


if __name__ == "__main__":
    main()
