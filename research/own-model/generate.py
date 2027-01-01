"""Invented letters with a question and the ideal answer, for the pilot of our own small model (PLAN.md).

    python research/own-model/generate.py            # writes data/train.jsonl, data/eval.jsonl, data/stats.json
    python research/own-model/generate.py --check    # fails when the files in data/ are not what this script writes
    python research/own-model/generate.py --v2       # data/v2/: v1's questions and letters to write (writing.py)

Every row is a letter in one of the ten languages of the app, a question, and the answer a careful reader gives. The
answer is put together from what the generator itself wrote into the letter (its ground truth), never by a model:

  answer     the amount, date, sender or number asked for, copied as the letter writes it
  missing    the letter does not hold what is asked: "That is not in the document."
  scam       the letter shows scam signs: a warning that names them (never the word "safe")
  no_signs   a genuine letter asked "is this a scam?": no usual sign seen, which proves nothing, call a known number

Persian letters carry Solar Hijri dates (converted with the app's own converter, locale_rules), and some carry the
note the app writes behind such a date, "(= Thursday, 10 December 2026)", made by the app's own solar_hijri.annotate.
About one question in seven is asked in another language than the letter: the answer follows the question.

The training set and the held-out set share nothing but the rules: each has its own letter texts, greetings,
closings, questions, senders, places, people, amounts and dates (tests/test_generate.py). The words of each language
are data (words/<code>.json). All names, places, numbers, accounts and links are invented; accounts start with XX00
TEST, phone numbers with +00, links end in .example.
"""
import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from datetime import date, timedelta

from common import DATA, LANGS, compact_messages, words

from app.services import solar_hijri  # noqa: E402 - common puts backend/ on the path
from app.services.locale_rules import JALALI_MONTH_NAMES, gregorian_to_jalali  # noqa: E402

SEED = 20261222
SIZES = {"train": 3000, "eval": 400}
FIRST_DAY, LAST_DAY = date(2026, 1, 5), date(2027, 6, 30)
KINDS = (("invoice", 0.22), ("reminder", 0.20), ("appointment", 0.18), ("rent", 0.15), ("scam", 0.25))
OWN = {"invoice": ("invoice.amount", "invoice.due", "invoice.todo"),
       "reminder": ("reminder.total", "reminder.fee", "reminder.due"),
       "appointment": ("appointment.when", "appointment.bring"),
       "rent": ("rent.new", "rent.from")}
# questions that fit another kind of letter: this one does not hold the answer
OTHER = {"invoice": ("appointment.when", "appointment.bring", "rent.new"),
         "reminder": ("appointment.when", "appointment.bring", "rent.from"),
         "appointment": ("invoice.amount", "reminder.fee", "rent.new"),
         "rent": ("appointment.when", "appointment.bring", "reminder.fee")}
SIGNS = ("voucher", "new_account", "no_calls", "pin_link", "threat")
FEES = {"train": (3, 5, 8, 12), "eval": (7, 14)}  # times fee_unit; the held-out fees keep a total in the held-out numbers (units_of)
ANNOTATED = 0.6  # the share of Persian letters that carry the app's note behind each date
OTHER_LANGUAGE = 0.15  # the share of questions asked in another language than the letter
DIGITS = {"persian": str.maketrans("0123456789", "".join(chr(0x06F0 + i) for i in range(10))),
          "arabic": str.maketrans("0123456789", "".join(chr(0x0660 + i) for i in range(10)))}


def units_of(split: str, n: int) -> bool:
    """Whole amounts belong to one set only: every seventh number is the held-out set's."""
    return (n % 7 == 3) == (split == "eval")


def day_of(split: str, day: date) -> bool:
    """Days belong to one set only: every fifth day is the held-out set's."""
    return (day.toordinal() % 5 == 2) == (split == "eval")


def pick(rnd, items, split):
    """(index, text) of a list of three: the first two are the training set's, the third the held-out set's."""
    i = rnd.randrange(2) if split == "train" else 2
    return i, items[i]


def digits(text: str, kind: str) -> str:
    return text.translate(DIGITS[kind]) if kind in DIGITS else text


def amount_text(w: dict, minor: int, pattern: str, digit_kind: str) -> str:
    a = w["amount"]
    major, rest = divmod(minor, 10 ** a["decimals"])
    n = f"{major:,}".replace(",", a["group"])
    if a["decimals"]:
        n += a["decimal"] + f"{rest:0{a['decimals']}d}"
    return digits(pattern.replace("{n}", n), digit_kind)


def date_text(w: dict, day: date, style: str, digit_kind: str) -> str:
    """The day as a letter of that language writes it; a Persian letter in the Solar Hijri calendar."""
    if w.get("calendar") == "jalali":
        y, m, d = gregorian_to_jalali(day)
        months = JALALI_MONTH_NAMES
    else:
        y, m, d = day.year, day.month, day.day
        months = w["months"]
    return digits(style.format(d=d, dd=f"{d:02d}", m=m, mm=f"{m:02d}", M=months[m - 1], y=y), digit_kind)


def gregorian_text(w: dict, day: date) -> str:
    """The Gregorian day in the language of the answer, for the date the app's note gives."""
    style = "{d} {M} {y}" if w.get("calendar") == "jalali" else w["date_styles"][0]
    months = w.get("gregorian_months") or w["months"]
    text = style.format(d=day.day, dd=f"{day.day:02d}", m=day.month, mm=f"{day.month:02d}", M=months[day.month - 1], y=day.year)
    return digits(text, w["amount"]["digits"][0])


def some_day(rnd, split: str, first: date, span: int) -> date:
    while True:
        day = first + timedelta(days=rnd.randrange(span))
        if day_of(split, day):
            return day


def some_units(rnd, split: str, low: int, high: int) -> int:
    while True:
        n = rnd.randint(low, high)
        if units_of(split, n):
            return n


def letter(lang: str, split: str, rnd: random.Random, kind: str) -> dict:
    """A letter and everything that is true of it."""
    w = words(lang)
    a = w["amount"]
    digit_kind = rnd.choice(a["digits"])
    pattern = rnd.choice(a["patterns"])
    style = rnd.choice(w["date_styles"])
    scale = a["round"] * 10 ** a["decimals"]
    place = rnd.choice(w["places"][split])
    org_i, org = pick(rnd, w["orgs"][kind], split)
    sender = org.format(place=place)
    person = rnd.choice(w["people"][split])
    body_i, body = pick(rnd, w["bodies"][kind], split)
    greeting_i, greeting = pick(rnd, w["greetings"], split)
    closing_i, closing = pick(rnd, w["closings"], split)
    written = some_day(rnd, split, FIRST_DAY, (LAST_DAY - FIRST_DAY).days)
    due = some_day(rnd, split, written + timedelta(days=10), 36)
    truth = {"sender": sender, "person": person, "place": place, "written": written.isoformat(), "due": due.isoformat(),
             "due_text": date_text(w, due, style, digit_kind), "written_text": date_text(w, written, style, digit_kind),
             "amounts": {}, "signs": [], "annotated": False, "decimals": a["decimals"]}
    fill = {"due": truth["due_text"]}

    def money(name: str, minor: int):
        truth["amounts"][name] = {"minor": minor, "text": amount_text(w, minor, pattern, digit_kind)}
        fill[name] = truth["amounts"][name]["text"]

    if kind in ("invoice", "reminder", "scam"):
        cents = rnd.choice((0, 0, 50, 90, 99, rnd.randrange(1, 100))) if a["decimals"] == 2 else 0
        amount = some_units(rnd, split, a["min"], a["max"]) * scale + cents
        money("amount", amount)
        if kind == "reminder":
            while True:
                fee = rnd.choice(FEES[split]) * a["fee_unit"]
                if units_of(split, (amount + fee) // scale):
                    break
                amount = some_units(rnd, split, a["min"], a["max"]) * scale + cents
                money("amount", amount)
            money("fee", fee)
            money("total", amount + fee)
    elif kind == "rent":
        while True:
            old = some_units(rnd, split, a["min"] * 4, a["max"])
            new = old + max(1, round(old * rnd.uniform(0.02, 0.12)))
            if units_of(split, new):
                break
        money("old", old * scale)
        money("new", new * scale)
    else:
        truth["time"] = fill["time"] = digits(f"{rnd.randint(8, 17)}:{rnd.choice((0, 15, 30, 45)):02d}", digit_kind)
        truth["bring"] = fill["bring"] = pick(rnd, w["bring"], split)[1]

    lines = [sender]
    if rnd.random() < 0.6:
        lines.append(f"{rnd.choice(w['streets'][split])}, {place}")
    lines += [w["labels"]["date_line"].format(place=place, date=truth["written_text"]), ""]
    if kind != "scam" and rnd.random() < 0.5:
        truth["ref"] = f"K-{rnd.randint(10000, 99999)}"
        lines += [f"{w['labels']['ref']}: {truth['ref']}", ""]
    lines += [greeting.format(person=person), "", body.format(**fill)]
    account = f"XX00 TEST 0000 {rnd.randint(1000, 9999)} {rnd.randint(1000, 9999)}"
    if kind == "scam":
        for sign in sorted(rnd.sample(SIGNS, rnd.randint(2, 3)), key=SIGNS.index):
            truth["signs"].append(sign)
            lines.append(pick(rnd, w["signs"][sign]["text"], split)[1].format(iban=account, link=f"pay-{rnd.randint(100, 999)}.example"))
    lines.append("")
    if kind in ("invoice", "reminder") and rnd.random() < 0.5:
        truth["iban"] = account
        lines.append(f"{w['labels']['iban']}: {account}")
    if rnd.random() < 0.5:
        truth["phone"] = f"+00 000 555 {rnd.randint(1000, 9999)}"
        lines.append(f"{w['labels']['phone']}: {truth['phone']}")
    if lines[-1]:
        lines.append("")
    lines += [closing, sender]
    text = "\n".join(lines)
    if w.get("calendar") == "jalali" and rnd.random() < ANNOTATED:
        noted = solar_hijri.annotate(text, written.isoformat())
        if f"{truth['due_text']} (= {solar_hijri.say(due)})" in noted:
            text, truth["annotated"] = noted, True
    return {"lang": lang, "kind": kind, "document": text, "truth": truth,
            "templates": {"body": body_i, "greeting": greeting_i, "closing": closing_i, "org": org_i}}


def question(doc: dict, qlang: str, split: str, rnd: random.Random) -> dict:
    """A question about the letter, its ideal answer and what an answer is measured by."""
    kind, truth, w = doc["kind"], doc["truth"], words(qlang)
    answers = w["answers"]
    due = truth["due_text"] + (f" ({gregorian_text(w, date.fromisoformat(truth['due']))})" if truth["annotated"] else "")
    fill = {"due": due, "sender": truth["sender"], "time": truth.get("time"), "bring": truth.get("bring"),
            "ref": truth.get("ref"), "iban": truth.get("iban"), "phone": truth.get("phone"),
            **{name: a["text"] for name, a in truth["amounts"].items()}}
    check = {"amounts": [], "dates": [], "strings": [], "refusal": False, "scam": None}

    def told(key: str) -> str:
        """The answer to a question the letter holds the answer to, and what must be in it."""
        text = answers[key]
        check["amounts"] += [truth["amounts"][n] for n in truth["amounts"] if "{" + n + "}" in text]
        check["dates"] += [truth["due_text"]] if "{due}" in text else []
        check["strings"] += [fill[n] for n in ("sender", "time", "bring", "ref", "iban", "phone") if "{" + n + "}" in text]
        return text.format(**fill)

    r = rnd.random()
    if kind == "scam":
        if r < 0.7:
            key, expect = "scam", "scam"
            answer = " ".join([answers["scam.intro"]] + [w["signs"][s]["why"] for s in truth["signs"]] + [answers["scam.advice"]])
        else:
            key, expect = ("invoice.amount" if r < 0.85 else "invoice.due"), "answer"
            answer = told(key) + " " + answers["scam.caution"]
        check["scam"] = "warn"
    elif r < 0.50:
        key, expect = rnd.choice(OWN[kind]), "answer"
        answer = told(key)
    elif r < 0.72:
        key = rnd.choice(("ref", "iban", "phone"))
        expect = "answer" if truth.get(key) else "missing"
        answer = told(key) if truth.get(key) else answers["missing"]
    elif r < 0.77:
        key, expect, answer = "sender", "answer", told("sender")
    elif r < 0.90:
        key, expect, answer = rnd.choice(OTHER[kind]), "missing", answers["missing"]
    else:
        key, expect, answer = "scam", "no_signs", answers["scam.none"].format(**fill)
        check["scam"] = "none"
    check["refusal"] = expect == "missing"
    question_i, text = pick(rnd, w["questions"][key], split)
    return {"qlang": qlang, "qtype": key, "expect": expect, "question": text, "answer": answer, "check": check,
            "question_template": question_i}


def rows(split: str, seed: int = SEED, size: int = None) -> list:
    size = SIZES[split] if size is None else size
    out, seen = [], set()  # no letter twice, whatever is asked about it
    for lang in LANGS:
        rnd = random.Random(f"{seed}-{split}-{lang}")
        n = 0
        while n < size // len(LANGS):
            kind = rnd.choices([k for k, _ in KINDS], [p for _, p in KINDS])[0]
            doc = letter(lang, split, rnd, kind)
            qlang = rnd.choice([c for c in LANGS if c != lang]) if rnd.random() < OTHER_LANGUAGE else lang
            q = question(doc, qlang, split, rnd)
            if doc["document"] in seen:
                continue
            seen.add(doc["document"])
            n += 1
            row = {"id": f"{split}-{lang}-{n:04d}", "split": split, **doc, **q}
            row["templates"]["question"] = row.pop("question_template")
            row["messages"] = compact_messages(row)
            out.append(row)
    return out


def dump(items: list) -> str:
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in items)


def stats(sets: dict) -> dict:
    out = {"seed": SEED}
    for split, items in sets.items():
        out[split] = {"rows": len(items),
                      "by_language": dict(sorted(Counter(r["lang"] for r in items).items())),
                      "by_question_language": dict(sorted(Counter(r["qlang"] for r in items).items())),
                      "by_kind": dict(sorted(Counter(r["kind"] for r in items).items())),
                      "by_expect": dict(sorted(Counter(r["expect"] for r in items).items())),
                      "other_language": sum(r["lang"] != r["qlang"] for r in items),
                      "persian_with_note": sum(r["truth"]["annotated"] for r in items)}
    return out


# ---- v2: the questions of v1 and letters to write (writing.py), about half and half

V2 = DATA / "v2"
QA_PER_LANGUAGE_V2 = {"train": 150, "eval": 40}  # v1 had 300 per language in training: half of them stay


def rows_v2(split: str) -> list:
    """The v2 set: v1's questions (training: the first 150 per language that hold nothing of the letter tasks; held-out:
    all 400, so the gate compares with v1) and the writing rows, mixed in a fixed order."""
    import writing
    forbidden = writing.banned()
    keep, count = [], Counter()
    for row in rows(split):
        text = row["document"] + "\n" + row["question"] + "\n" + row["answer"]
        if count[row["lang"]] < QA_PER_LANGUAGE_V2[split] and not (split == "train" and writing.clashes(text, forbidden)):
            count[row["lang"]] += 1
            keep.append(row)
    mixed = keep + writing.rows(split, forbidden=forbidden)
    return sorted(mixed, key=lambda r: hashlib.sha256(r["id"].encode()).hexdigest())


def stats_v2(sets: dict) -> dict:
    out = {"seed": SEED}
    for split, items in sets.items():
        part = lambda r: "write" if r["kind"] == "write" else "qa"  # noqa: E731
        out[split] = {"rows": len(items), "by_part": dict(sorted(Counter(map(part, items)).items())),
                      "write_share": round(sum(r["kind"] == "write" for r in items) / len(items), 3),
                      "by_language": {lang: dict(sorted(Counter(part(r) for r in items if r["lang"] == lang).items()))
                                      for lang in sorted({r["lang"] for r in items})},
                      "by_scenario": dict(sorted(Counter(r["scenario"] for r in items if r["kind"] == "write").items())),
                      "name_missing": sum(r["kind"] == "write" and not r["truth"]["name_given"] for r in items)}
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--check", action="store_true", help="compare with the files in data/ instead of writing them")
    p.add_argument("--sample", type=int, help="write only this many rows per set (a look at the data)")
    p.add_argument("--v2", action="store_true", help="the second set: v1's questions and letters to write, in data/v2/")
    args = p.parse_args()
    if args.v2:
        folder, sets = V2, {split: rows_v2(split) for split in SIZES}
        info = stats_v2(sets)
    else:
        folder, sets = DATA, {split: rows(split, size=args.sample) for split in SIZES}
        info = stats(sets)
    files = {f"{split}.jsonl": dump(items) for split, items in sets.items()}
    files["stats.json"] = json.dumps(info, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        stale = [name for name, text in files.items() if not (folder / name).exists() or (folder / name).read_text(encoding="utf-8") != text]
        print(f"{folder.name}/ is up to date" if not stale else f"{folder.name}/ differs from the generator: {', '.join(stale)}")
        sys.exit(1 if stale else 0)
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name}: {len(text.encode('utf-8')) / 1e6:.2f} MB")
    print(json.dumps({s: v.get("by_expect", v.get("by_part")) for s, v in info.items() if s != "seed"}))


if __name__ == "__main__":
    main()
