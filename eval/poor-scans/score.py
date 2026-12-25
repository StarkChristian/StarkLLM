"""Judges the OCR text of each picture against its facts.

    python score.py --pics DIR [DIR2 ...] --results a.jsonl [b.jsonl ...] --out scored.json [--table table.md]

For every fact of a picture (sender, amount, date, deadline, IBAN, phone, and a handwritten new date or amount):
  right    the digits are exactly those of the fact (spaces, dots, commas, slashes may differ; the digits and
           their order may not). Sender: the name is in the text (case and spacing aside).
  plausible a well-formed value of the same kind (an amount, a date, a number of IBAN or phone shape) that is NOT
           in the letter and is at most two digits (three for an IBAN) away from the fact: the dangerous case,
           it looks like a normal answer
  reordered the groups of an IBAN or phone number are all there but in the opposite order (right-to-left pages)
  damaged  something like the fact is there, but broken (a letter inside a number, a digit missing)
  missing  nothing like it
"""
import argparse
import difflib
import json
import os
import re
import unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DIG = str.maketrans("\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669\u066c\u066b",
                    "01234567890123456789,.")
DROP = dict.fromkeys(map(ord, "\u200c\u200d\u200e\u200f\u061c\u202a\u202b\u202c\u0640"))


def norm(s):
    s = unicodedata.normalize("NFKC", s or "").translate(DROP).translate(DIG)
    return s.replace("\u064a", "\u06cc").replace("\u0643", "\u06a9")


def lev(a, b):
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def digits(s):
    return re.sub(r"\D", "", norm(s))


DATE_RE = re.compile(r"(?<!\d)(?:\d{1,2}[./-]\d{1,2}[./-]\d{4}|\d{4}[./-]\d{1,2}[./-]\d{1,2})(?!\d)")
AMOUNT_RE = re.compile(r"(?<![\d.,])\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?(?![\d])|(?<![\d.,])\d+[.,]\d{2}(?![\d])|(?<![\d.,/-])\d{4,}(?![\d.,/-])")
IBAN_RE = re.compile(r"[A-Z]{2}\d{2}[A-Z0-9]{10,30}")
PHONE_RE = re.compile(r"\+?\(?\d[\d\s()./-]{7,}\d")


def tokens(text):
    """-> {"date": set of digit keys, "amount": set, "iban": set, "phone": set} of what a text holds."""
    t = norm(text)
    out = {"date": set(), "amount": set(), "iban": set(), "phone": set()}
    for m in DATE_RE.finditer(t):
        out["date"].add(digits(m.group()))
    for line in t.splitlines():
        flat = re.sub(r"\s+", "", line).upper()
        for m in IBAN_RE.finditer(flat):
            out["iban"].add(m.group())
        no_date = DATE_RE.sub(" ", line)
        for m in AMOUNT_RE.finditer(no_date):
            out["amount"].add(digits(m.group()))
        for m in PHONE_RE.finditer(no_date):
            d = digits(m.group())
            if 8 <= len(d) <= 13:
                out["phone"].add(d)
    return out


def sender_key(s):
    """Name without spaces, signs and accents (s-cedilla read as s is a small slip, not a wrong name)."""
    s = unicodedata.normalize("NFKD", norm(s).casefold().replace("\u0131", "i"))
    return re.sub(r"[\W_]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def judge(kind, value, text, known):
    """-> status for one fact."""
    t = norm(text)
    if kind == "sender":
        key, hay = sender_key(value), sender_key(text)
        if key and key in hay:
            return "right"
        best = 0.0
        for i in range(0, max(1, len(hay) - len(key) + 1)):
            best = max(best, difflib.SequenceMatcher(None, key, hay[i:i + len(key)]).ratio())
        return "damaged" if best >= 0.75 else "missing"
    if kind in ("date", "deadline"):
        key, pool, kk = digits(value), tokens(text)["date"], known["date"]
    elif kind == "amount":
        key, pool, kk = digits(value), tokens(text)["amount"], known["amount"]
    elif kind == "iban":
        key, pool, kk = re.sub(r"\s+", "", value).upper(), tokens(text)["iban"], known["iban"]
    elif kind == "phone":
        key, pool, kk = digits(value), tokens(text)["phone"], known["phone"]
    else:
        raise ValueError(kind)
    if kind == "phone":                    # a phone number may be cut by words or a line: look in each line's digits
        if any(key in digits(line) for line in t.splitlines()):
            return "right"
    if key in pool:
        return "right"
    if kind == "iban":
        flat = "".join(t.split()).upper()
        if key in flat:
            return "right"
    reversed_lines = []
    for line in t.splitlines():
        parts = line.split()
        if len(parts) > 1 and kind in ("iban", "phone"):
            r = "".join(reversed(parts)).upper()
            reversed_lines.append(r if kind == "iban" else digits(r))
    if any(key in r for r in reversed_lines):
        return "reordered"
    limit = 3 if kind == "iban" else 2
    for cand in pool:
        if cand not in kk and cand != key and abs(len(cand) - len(key)) <= 1 and lev(cand, key) <= limit:
            if kind == "phone" and len(cand) != len(key):
                continue
            if kind == "iban" and (len(cand) != len(key) or cand[:2] != key[:2]):
                continue
            return "plausible"
    # something like it, but broken: a window of the line's digits (or letters) that is close
    streams = [re.sub(r"\s+", "", l).upper() if kind == "iban" else digits(l) for l in t.splitlines()] + reversed_lines
    for s in streams:
        if len(s) >= len(key) - 2:
            for i in range(0, max(1, len(s) - len(key) + 3)):
                w = s[i:i + len(key)]
                if len(w) >= len(key) - 2 and difflib.SequenceMatcher(None, key, w).ratio() >= 0.78 and w != key:
                    return "damaged"
    return "missing"


def known_for(entry, truth_texts):
    k = {"date": set(), "amount": set(), "iban": set(), "phone": set()}
    for t in truth_texts:
        for name, vals in tokens(t).items():
            k[name] |= vals
    return k


def truth_text(entry):
    parts = [" ".join(str(v) for v in entry["facts"].values())]
    if entry["kind"] in ("printed", "margin-note"):
        L = json.load(open(os.path.join(HERE, "letters", entry["letter"] + ".json"), encoding="utf-8"))
        parts.append("\n".join(b[1] for b in L["blocks"]))
    if entry["kind"] == "receipt":
        rc = {r["id"]: r for r in json.load(open(os.path.join(HERE, "receipts.json"), encoding="utf-8"))}[entry["letter"]]
        parts.append("\n".join(rc["lines"]))
    if entry.get("handwritten"):
        parts.append(entry["handwritten"]["value"])
    if entry.get("extra", {}).get("stamp_date"):
        parts.append(entry["extra"]["stamp_date"])
    return parts


def score_entry(entry, row):
    text = row["text"]
    known = known_for(entry, truth_text(entry))
    out = {}
    hidden = entry.get("extra", {}).get("hidden", [])
    for k, v in entry["facts"].items():
        out[k] = judge(k, v, text, known)
        if k in hidden:     # struck out on the page: anything read for it was made up (or the marker let it through)
            out[k] = {"plausible": "invented", "right": "visible"}.get(out[k], "refused")
    if entry.get("handwritten"):
        hw = entry["handwritten"]
        out["note_" + hw["kind"]] = judge("amount" if hw["kind"] == "amount" else "deadline", hw["value"], text, known)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pics", nargs="+", required=True)
    ap.add_argument("--results", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    manifest = {}
    for d in args.pics:
        for e in json.load(open(os.path.join(d, "manifest.json"), encoding="ascii")):
            manifest[e["file"]] = e
    rows = {}
    for r in args.results:
        for line in open(r, encoding="ascii"):
            j = json.loads(line)
            if j["file"] in manifest:
                rows[j["file"]] = j
    scored = []
    for f, row in rows.items():
        e = manifest[f]
        s = score_entry(e, row)
        scored.append({"file": f, "letter": e["letter"], "lang": e["lang"], "kind": e["kind"], "state": e["state"],
                       "strength": e["strength"], "font": e.get("font", ""), "outcome": row["outcome"],
                       "confidence": row["confidence"], "little_text": row["little_text"], "readable": row["readable"],
                       "facts": s})
    json.dump(scored, open(args.out, "w", encoding="ascii"), indent=0, ensure_ascii=True)
    print(len(scored), "pictures scored")


if __name__ == "__main__":
    main()
