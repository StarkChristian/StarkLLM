"""Letters to write for the user: the WRITING rows of the second data set (v2) of the own-model pilot.

    python research/own-model/writing.py --check            # every language file is sound (slots, length, no loops)
    python research/own-model/writing.py --show fa 3        # three filled rows of one language, to read

The first set held only short questions about letters, and the tuned model forgot how to write one (PLAN.md, v1
result). Here the user tells a situation, or pastes a letter, and asks for a letter, e-mail or reply; the answer is
the whole letter, polite, in the user's language, with only the facts the user gave. The texts are hand-written per
language in writing/<code>.json; the generator fills their gaps with invented values:

  {name}           the user ("[Your name]" of the language when the request does not say it)
  {street} {city}  the user's address (always given for a repair; else only when the letter has {sender})
  {sender}         the user's name and address at the head of the letter, or nothing when the request gives no address
  {me} {addr}      the sentence of the request that gives the name / the address, or nothing
  {org}            the firm or office written to             {ref}            its customer, order or file number
  {contact}        a named person written to (landlord, manager), {contact_dear} the greeting line for that person
  {amount} {count} {part}   money, a number of monthly instalments and one instalment (count * part = amount)
  {doc_date} {date} {date2} the day of a letter or order, the day that matters, a later day (end of leave, new deadline)

Every number and date is formatted by the code, in the digits and calendar of the language (Persian: Solar Hijri with
Persian digits, as words/fa.json; Portuguese has its own "format"), so a letter can never hold a number the user did
not give. The training set uses requests 0-1, letters 0-1 and document 0; the held-out set request 2, letter 2 and
document 1, with its own people, places, firms, days, amounts and numbers (tests/test_writing.py). No name, firm,
number or subject of letter_tasks.json appears in a training row.
"""
import argparse
import json
import random
import re
import string
import sys
from datetime import date, timedelta
from functools import lru_cache

from common import HERE, user_text, words

import generate

LANGS = ("en", "de", "fr", "es", "it", "pt", "tr", "ar", "fa", "ja", "zh")  # the eleven languages of the app
WEIGHT = {"fa": 2, "tr": 2, "ar": 2, "de": 2}  # the languages v1 broke in, or the app's main users: twice the rows
SIZES = {"train": 100, "eval": 10}  # rows per language of weight 1
NO_NAME = 0.15  # the share of requests that do not say the user's name: the letter leaves the gap "[Your name]"
WITH_ADDRESS = 0.5  # the share of requests that give the user's address, when the letter has a place for it

# The kinds of letter, the gaps the request (or the pasted letter) must fill and the gaps the letter must keep.
TYPES = {
    "cancel_contract": {"request": {"org", "ref", "date"}, "letter": {"org", "ref", "date", "name"}},
    "complaint_refund": {"request": {"org", "ref", "doc_date", "amount"}, "letter": {"org", "ref", "doc_date", "amount", "name"}},
    "landlord_repair": {"request": {"contact", "street", "city", "date"}, "letter": {"contact_dear", "street", "date", "name"}},
    "change_appointment": {"request": {"org", "ref", "date"}, "letter": {"org", "ref", "date", "name"}},
    "leave_request": {"request": {"contact", "date", "date2"}, "letter": {"contact_dear", "date", "date2", "name"}},
    "object_bill": {"document": {"org", "ref", "amount", "doc_date", "date", "name"}, "request": set(),
                    "letter": {"org", "ref", "amount", "doc_date", "name"}},
    "instalments": {"document": {"org", "ref", "amount", "date", "name"}, "request": {"count", "part"},
                    "letter": {"org", "ref", "amount", "count", "part", "name"}},
    "deadline_extension": {"document": {"org", "ref", "doc_date", "date", "name"}, "request": {"date2"},
                           "letter": {"org", "ref", "date", "date2", "name"}},
    "confirm_receipt": {"document": {"org", "ref", "doc_date", "name"}, "request": set(), "letter": {"org", "ref", "doc_date", "name"}},
    "reply_documents": {"document": {"org", "ref", "doc_date", "date", "name"}, "request": set(), "letter": {"org", "ref", "doc_date", "name"}},
}
SLOTS = {"name", "street", "city", "sender", "me", "addr", "org", "ref", "contact", "contact_dear", "amount", "count", "part",
         "doc_date", "date", "date2"}
CJK = {"ja", "zh"}
WORDS_RANGE = (30, 220)  # words of a filled letter (a confirmation of receipt is short); Chinese and Japanese count characters
CHARS_RANGE = (60, 600)
_DIGIT = re.compile(r"[0-9\u0660-\u0669\u06f0-\u06f9\uff10-\uff19]")


@lru_cache(maxsize=None)
def texts(lang: str) -> dict:
    return json.loads((HERE / "writing" / f"{lang}.json").read_text(encoding="utf-8"))


def fmt(lang: str) -> dict:
    """The digits, calendar, months and money of a language: words/<code>.json, or the file's own "format"."""
    return texts(lang).get("format") or words(lang)


def fields(text: str) -> set:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def length(lang: str, text: str) -> int:
    return len(re.sub(r"\s", "", text)) if lang in CJK else len(text.split())


def in_range(lang: str, text: str) -> bool:
    low, high = CHARS_RANGE if lang in CJK else WORDS_RANGE
    return low <= length(lang, text) <= high


def some_ref(rnd, split: str) -> int:
    while True:
        n = rnd.randint(10000, 999999)
        if (n % 7 == 3) == (split == "eval"):
            return n


def values(lang: str, split: str, kind: str, rnd: random.Random) -> dict:
    """Invented values for one letter, formatted as the language writes them."""
    t, f = texts(lang), fmt(lang)
    a = f["amount"]
    digit_kind = rnd.choice(a["digits"])
    pattern, style = rnd.choice(a["patterns"]), rnd.choice(f["date_styles"])
    scale = a["round"] * 10 ** a["decimals"]
    pools = t["pools"][split]
    day = generate.some_day(rnd, split, date(2027, 1, 11), 400)
    doc_day = generate.some_day(rnd, split, day - timedelta(days=40), 30)
    span = (3, 14) if kind == "leave_request" else (14, 35)
    day2 = generate.some_day(rnd, split, day + timedelta(days=span[0]), span[1] - span[0])
    cents = rnd.choice((0, 0, 50, 90, 99, rnd.randrange(1, 100))) if a["decimals"] == 2 else 0
    amount = generate.some_units(rnd, split, a["min"], a["max"]) * scale + cents
    while True:  # the whole debt is a number of its own set only
        count, part = rnd.randint(2, 6), rnd.randint(max(1, a["min"] // 2), max(2, a["max"] // 4))
        if generate.units_of(split, part * count) and (part % 11 == 5) == (split == "eval"):  # the debt and the instalment: one set only
            break
    contact = rnd.choice(pools["contacts"])
    v = {"name": rnd.choice(pools["people"]), "street": rnd.choice(pools["streets"]), "city": rnd.choice(pools["cities"]),
         "org": rnd.choice(t["scenarios"][kind].get("orgs", {split: [""]})[split]), "ref": generate.digits(str(some_ref(rnd, split)), digit_kind),
         "contact": contact[0], "contact_dear": contact[1],
         "amount": generate.amount_text(f, amount if kind != "instalments" else part * count * scale, pattern, digit_kind),
         "count": generate.digits(str(count), digit_kind), "part": generate.amount_text(f, part * scale, pattern, digit_kind),
         "date": generate.date_text(f, day, style, digit_kind), "date2": generate.date_text(f, day2, style, digit_kind),
         "doc_date": generate.date_text(f, doc_day, style, digit_kind)}
    v["_days"] = {"date": day.isoformat(), "date2": day2.isoformat(), "doc_date": doc_day.isoformat()}
    return v


def pick(rnd, items: list, split: str) -> int:
    return rnd.randrange(len(items) - 1) if split == "train" else len(items) - 1


def make(lang: str, split: str, kind: str, rnd: random.Random, name_given: bool = None) -> dict:
    """One writing row: the request (and the pasted letter), the ideal letter, and what it is measured by."""
    t = texts(lang)
    sc = t["scenarios"][kind]
    v = values(lang, split, kind, rnd)
    req_i = let_i = pick(rnd, sc["letters"], split)  # a request and its letter belong together (the same story)
    request, letter = sc["requests"][req_i], sc["letters"][let_i]
    has_doc = "documents" in sc
    doc_i = (0 if split == "train" else 1) if has_doc else None
    if name_given is None:
        name_given = has_doc or rnd.random() >= NO_NAME
    address = name_given and "{sender}" in letter and "{addr}" in request and rnd.random() < WITH_ADDRESS
    fill = dict(v)
    fill["me"] = rnd.choice(t["me"]).format(**v) if name_given and not has_doc else ""
    fill["addr"] = rnd.choice(t["addr"]).format(**v) if address else ""
    fill["sender"] = f"{v['name']}\n{v['street']}\n{v['city']}\n\n" if address else ""
    if not name_given:
        fill["name"] = t["missing_name"]
    document = sc["documents"][doc_i].format(**fill) if has_doc else ""
    question = request.format(**fill).strip()
    answer = letter.format(**fill).strip()
    need = TYPES[kind]["letter"] - ({"name"} if not name_given else set()) - {"contact_dear"}
    facts = [v[k] for k in sorted(need)] + ([v["street"], v["city"]] if address else [])
    marks = t["marks"]
    low, high = CHARS_RANGE if lang in CJK else WORDS_RANGE
    check = {"facts": facts, "opening": marks["opening"], "closing": marks["closing"], "gap": not name_given,
             "min_chars": min(len(answer), max(80, len(answer) // 3)), "max_chars": max(len(answer) * 3, 1200)}
    truth = {k: v[k] for k in sorted(SLOTS & set(v))} | {"days": v["_days"], "name_given": name_given, "address": address}
    return {"lang": lang, "qlang": lang, "kind": "write", "scenario": kind, "question": question, "document": document,
            "answer": answer, "check": check, "truth": truth, "templates": {"request": req_i, "letter": let_i, "document": doc_i},
            "words": length(lang, answer), "expect": "write", "qtype": "write." + kind, "range": [low, high]}


def messages(row: dict, answer: bool = True) -> list:
    """The short format of a writing row: the instructions of letter_tasks.json for writing, then the request (and the
    pasted letter under it, as a document)."""
    user = user_text(row["question"], row["document"]) if row["document"] else row["question"]
    out = [{"role": "system", "content": SYSTEM_WRITE}, {"role": "user", "content": user}]
    return out + [{"role": "assistant", "content": row["answer"]}] if answer else out


SYSTEM_WRITE = (
    "You are StarkLLM, a private assistant on this PC. Write the letter or e-mail the user asks for, ready to send, in the "
    "language of the request.\n- Use only the facts the user gives. Never invent numbers, dates, names, addresses or account "
    "details; where one is missing, leave a gap in square brackets.\n- Keep every number, date and name exactly as the user "
    "wrote it.\n- Plain text with a greeting and a closing, no notes about the letter."
)


def rows(split: str, seed: int = generate.SEED, size: int = None, forbidden=None) -> list:
    """The writing rows of one set: every kind of letter in turn, every language, weighted (WEIGHT)."""
    forbidden = forbidden if forbidden is not None else banned()
    out = []
    for lang in LANGS:
        rnd = random.Random(f"{seed}-write-{split}-{lang}")
        want = (size or SIZES[split]) * WEIGHT.get(lang, 1)
        kinds = list(TYPES)
        seen, n, tries = set(), 0, 0
        while n < want:
            tries += 1
            assert tries < want * 20, f"{lang}: cannot make {want} different rows"
            row = make(lang, split, kinds[n % len(kinds)], rnd)
            text = row["question"] + "\n" + row["document"] + "\n" + row["answer"]
            if row["answer"] in seen or clashes(text, forbidden):
                continue
            seen.add(row["answer"])
            n += 1
            row = {"id": f"{split}-w-{lang}-{n:04d}", "split": split, **row}
            row["messages"] = messages(row)
            out.append(row)
    return out


# ---- what the training rows must never hold: the letter tasks (and, in generate.py, the held-out set)

YEARS = {"2025", "2026", "2027", "2028", "1404", "1405", "1406", "1407"}
# The subjects of the letter tasks, in their language: no training letter is about the same thing.
SUBJECTS = {"de": ("Fitness", "Kaffeemaschine"), "en": ("heating", "Dr "), "fa": ("اینترنت", "شیر آب"),
            "ar": ("الكهرباء",), "tr": ("spor salonu", "Spor salonu", "ütü")}


def task_kit() -> dict:
    return json.loads((HERE / "letter_tasks.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=None)
def banned() -> dict:
    """{"strings": names, firms and places of the letter tasks, "numbers": their numbers of three digits or more}."""
    import eval_model
    strings, nums = set(), set()
    for task in task_kit()["tasks"]:
        text = task["request"] + "\n" + task.get("document", "") + "\n" + task.get("good", "")
        nums |= {n for n in eval_model.numbers(eval_model.plain(text)) if len(n) >= 3} - YEARS
        for fact in task["facts"]:
            if not _DIGIT.search(fact) and len(fact) >= 4:
                strings.add(fact)
        strings |= set(re.findall(r"(?:[A-ZÄÖÜÇŞİ][\w'-]+ ){1,2}[A-ZÄÖÜÇŞİ][\w'-]+", text))  # names and firms in Latin script
    strings |= {"Birkenstetten", "Auenfurt", "Lindenweg", "Kranichsee", "Kranewitter", "Wren Street", "Ashby Vale", "Pendle",
                "Nordlicht", "Okafor", "Reilly", "Mehta", "Hollis", "Kadıköy", "FitLife", "Mavi Kapı", "Yıldızkent", "Deniz Aksoy",
                "\u067e\u0627\u0631\u0633\u200c\u0646\u062a", "\u0645\u0631\u06cc\u0645 \u0631\u0636\u0627\u06cc\u06cc",
                "\u0639\u0644\u06cc \u06a9\u0631\u06cc\u0645\u06cc", "\u0627\u062d\u0645\u062f\u06cc",
                "\u062e\u0627\u0644\u062f \u0627\u0644\u0639\u062a\u064a\u0628\u064a", "\u0644\u064a\u0644\u0649 \u062d\u062f\u0627\u062f",
                "\u0633\u0627\u0645\u064a \u0646\u0635\u0631", "\u0639\u0645\u0631 \u0627\u0644\u062d\u0633\u0646",
                "\u0633\u0627\u0631\u0627 \u0646\u06cc\u06a9\u0648", "\u062e\u06cc\u0627\u0628\u0627\u0646 \u0628\u0647\u0627\u0631"}
    strings |= {s for subjects in SUBJECTS.values() for s in subjects}
    return {"strings": sorted(strings), "numbers": sorted(nums)}


def clashes(text: str, forbidden: dict) -> list:
    """What of the forbidden names, firms, subjects and numbers stands in the text."""
    import eval_model
    found = [s for s in forbidden["strings"] if s in text]
    have = eval_model.numbers(eval_model.plain(text))
    return found + sorted(set(forbidden["numbers"]) & have)


# ---- the checks of a language file (tests/test_writing.py runs them for every language)

def problems(lang: str) -> list:
    """Everything wrong with writing/<lang>.json: missing kinds, gaps, digits in the texts, length, loops."""
    import eval_model
    t, out = texts(lang), []
    for key in ("pools", "scenarios", "marks", "me", "addr", "missing_name"):
        if key not in t:
            out.append(f"missing {key}")
    if out:
        return out
    if "format" not in t and not (HERE / "words" / f"{lang}.json").exists():
        out.append("no format: words/<code>.json is missing, so the file needs its own")
    for split, least in (("train", 12), ("eval", 5)):
        for pool in ("people", "cities", "streets", "contacts"):
            if len(set(map(str, t["pools"][split][pool]))) < least:
                out.append(f"{split} {pool}: fewer than {least}")
    for pool in ("people", "cities", "streets"):
        if set(t["pools"]["train"][pool]) & set(t["pools"]["eval"][pool]):
            out.append(f"{pool}: train and eval share some")
    if {c[0] for c in t["pools"]["train"]["contacts"]} & {c[0] for c in t["pools"]["eval"]["contacts"]}:
        out.append("contacts: train and eval share some")
    for s in t["me"]:
        if fields(s) != {"name"}:
            out.append(f"me: {s}")
    for s in t["addr"]:
        if fields(s) != {"street", "city"}:
            out.append(f"addr: {s}")
    if set(t["scenarios"]) != set(TYPES):
        out.append(f"kinds: {sorted(set(TYPES) ^ set(t['scenarios']))}")
        return out
    for kind, need in TYPES.items():
        sc = t["scenarios"][kind]
        if len(sc["requests"]) != 3 or len(sc["letters"]) != 3 or len(set(sc["letters"])) != 3:
            out.append(f"{kind}: three requests and three different letters")
        uses_org = "org" in need["letter"]
        if uses_org != ("orgs" in sc):
            out.append(f"{kind}: orgs only where the letter names one")
        elif uses_org and (len(set(sc["orgs"]["train"])) < 6 or len(set(sc["orgs"]["eval"])) < 3 or set(sc["orgs"]["train"]) & set(sc["orgs"]["eval"])):
            out.append(f"{kind}: orgs (6 train, 3 eval, none shared)")
        if ("document" in need) != ("documents" in sc) or ("documents" in sc and len(sc["documents"]) != 2):
            out.append(f"{kind}: documents")
        given = set(need["request"]) | (fields(sc["documents"][0]) if "documents" in sc else set())
        for i, text in enumerate(sc["requests"]):
            have = fields(text)
            if not need["request"] <= have or have - SLOTS:
                out.append(f"{kind} request {i}: gaps {sorted(have)}")
            if "documents" not in sc and "me" not in have:
                out.append(f"{kind} request {i}: no {{me}}")
        for i, text in enumerate(sc.get("documents", [])):
            if not need["document"] <= fields(text) or fields(text) - SLOTS:
                out.append(f"{kind} document {i}: gaps {sorted(fields(text))}")
        for i, text in enumerate(sc["letters"]):
            have = fields(text)
            if not need["letter"] <= have or have - SLOTS - {"sender"}:
                out.append(f"{kind} letter {i}: gaps {sorted(have)}")
            if "{sender}" in text and not text.startswith("{sender}"):
                out.append(f"{kind} letter {i}: {{sender}} must open the letter")
            if have - given - {"sender", "name", "street", "city", "contact_dear"}:
                out.append(f"{kind} letter {i}: a gap the user never filled: {sorted(have - given)}")
        for text in sc["requests"] + sc["letters"] + sc.get("documents", []):
            if _DIGIT.search(re.sub(r"\{\w+\}", "", text)):
                out.append(f"{kind}: a digit in a text (numbers come from the code): {text[:40]}")
    for split in ("train", "eval"):
        rnd = random.Random(f"check-{lang}-{split}")
        for kind in TYPES:
            for _ in range(6):
                row = make(lang, split, kind, rnd)
                if not in_range(lang, row["answer"]):
                    out.append(f"{kind} {split} letter {row['templates']['letter']}: {row['words']} words/characters")
                low = row["answer"].lower()
                if not any(m in low for m in t["marks"]["opening"]) or not any(m in low for m in t["marks"]["closing"]):
                    out.append(f"{kind} {split} letter {row['templates']['letter']}: no greeting or closing of marks")
                if eval_model.loops(row["answer"]):
                    out.append(f"{kind} {split} letter {row['templates']['letter']}: loops")
                if "{" in row["answer"] or "}" in row["answer"] or "{" in row["question"]:
                    out.append(f"{kind}: a gap left open")
    return sorted(set(out))


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--check", action="store_true")
    p.add_argument("--show", nargs=2, metavar=("LANG", "N"))
    p.add_argument("--langs", default=",".join(LANGS))
    args = p.parse_args()
    if args.show:
        rnd = random.Random(1)
        for i in range(int(args.show[1])):
            row = make(args.show[0], "train", list(TYPES)[i % len(TYPES)], rnd)
            print(f"== {row['scenario']} ({row['words']})\n{row['question']}\n{row['document']}\n--\n{row['answer']}\n")
        return
    bad = 0
    for lang in args.langs.split(","):
        if not (HERE / "writing" / f"{lang}.json").exists():
            print(f"{lang}: no file")
            bad += 1
            continue
        found = problems(lang)
        print(f"{lang}: " + ("sound" if not found else f"{len(found)} problems\n  " + "\n  ".join(found)))
        bad += bool(found)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
