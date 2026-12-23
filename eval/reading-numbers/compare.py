"""Facts before and after, and what the list of unsure numbers catches.

    python compare.py --bank DIR_OF_poor-scans --pics DIR --before a.jsonl --after b.jsonl

The files are those of poor-scans/measure.py; the rows of --after also need "unsure": the list of read_image(img).unsure.
A group of a number that was named because another group of it is wrong counts as neither right nor doubted ("beside").
Noise and "upside_hard" are left out of the facts (nothing is read there), pictures the app does not accept out of the marks.
"""
import argparse
import collections
import json
import os
import re
import sys


def near_facts(score, entry, row, letter):
    """The facts of which a wrong form that looks normal stands in the text, with these forms."""
    known = score.known_for(entry, letter)
    for key, verdict in score.score_entry(entry, row).items():
        if verdict == "plausible":
            kind = {"deadline": "date", "note_amount": "amount", "note_deadline": "date"}.get(key, key)
            value = entry["facts"].get(key) or entry["handwritten"]["value"]
            value = re.sub(r"\s", "", value).upper() if kind == "iban" else score.digits(value)
            yield verdict, [x for x in score.tokens(row["text"])[kind] if x not in known[kind] and score.lev(x, value) <= 3]


def main():
    ap = argparse.ArgumentParser()
    for name in ("bank", "pics", "before", "after"):
        ap.add_argument("--" + name, required=True)
    ap.add_argument("--show", action="store_true", help="each wrong number that was not named, each right one that was")
    args = ap.parse_args()
    sys.path.insert(0, os.path.abspath(args.bank))
    import score

    entries = {e["file"]: e for e in json.load(open(os.path.join(args.pics, "manifest.json"), encoding="ascii"))}
    before, after = ({r["file"]: r for r in map(json.loads, open(f, encoding="ascii"))} for f in (args.before, args.after))
    facts, marks = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)

    def plain(word):
        return re.sub(r"\D", "", score.norm(word))

    def code(text):
        return re.sub(r"\W", "", score.norm(text)).upper()
    for name, row in after.items():
        e = entries[name]
        if name in before and e["kind"] == "printed" and "noise" not in e["state"] and e["state"] != "upside_hard":
            was, now = score.score_entry(e, before[name]), score.score_entry(e, row)
            for key in was:
                if was[key] == "right" != now[key]:
                    print("right before, not now:", name, key)
            for when, r in (("before", before[name]), ("after", row)):
                for verdict in score.score_entry(e, r).values():
                    for group in [e["lang"]] + ([e["lang"] + " sharp"] if e["state"] == "control" else []):
                        facts[group, when][verdict] += 1
        if row["outcome"] != "accepted" or e["kind"] not in ("printed", "margin-note"):
            continue
        letter = score.truth_text(e)
        truth = {plain(w) for w in (" ".join(letter) + " 10:32 1/1").split()}
        truth |= {plain(m) for part in letter for m in re.findall(r"[A-Z]{2}\d\d(?: [A-Z0-9]{1,4})+", part)}
        lines = [code(line) for part in letter for line in part.split("\n")]
        named = row.get("unsure") or []
        doubted = {plain(w) for n in named for w in n.split()}
        alone = {plain(w) for n in named if len(n.split()) == 1 or any(code(n) in line for line in lines) for w in n.split()}
        flat = code("".join(named))
        for verdict, near in near_facts(score, e, row, letter):
            for group in (e["lang"], "all"):
                marks[group][verdict, any(n in flat for n in near)] += 1
        for key, verdict in score.score_entry(e, row).items():
            if verdict == "reordered":      # right groups in another order: named when one named number holds all its digits
                value = collections.Counter(plain(e["facts"][key]))
                hit = any(not value - collections.Counter(plain(n)) for n in named)
                for group in (e["lang"], "all"):
                    marks[group]["reordered", hit] += 1
                if args.show and not hit:
                    print("order not named:", name, key)
        for word in map(plain, row["text"].split()):
            if len(word) >= 3:
                right = word in truth or (len(word) >= 4 and any(word in t for t in truth))
                for group in (e["lang"], "all"):
                    marks[group]["wrong" if not right else "beside" if word in doubted - alone else "right", word in doubted] += 1
                if args.show and not right and word not in doubted:
                    print("not named:", name, ascii(word))
                if args.show and right and word in alone:
                    print("doubted:", name, ascii(word))
    for (group, when), c in sorted(facts.items()):
        print(f"{group:10} {when:7} {100 * c['right'] / sum(c.values()):5.1f}% right  {dict(c)}")
    for group, c in sorted(marks.items()):
        print(f"{group:4} wrong {c['wrong', True] + c['wrong', False]}, named {c['wrong', True]}; "
              f"right {c['right', True] + c['right', False]}, doubted {c['right', True]}; beside {c['beside', True]}; "
              f"facts that look normal but are wrong {c['plausible', True] + c['plausible', False]}, named {c['plausible', True]}; "
              f"facts in another order {c['reordered', True] + c['reordered', False]}, named {c['reordered', True]}")


if __name__ == "__main__":
    main()
