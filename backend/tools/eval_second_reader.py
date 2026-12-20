#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure the second reader (services/second_reader.py) on letters with known values, on a PC with Ollama.

    python tools/eval_second_reader.py dev.jsonl public.jsonl --model qwen3:8b --out results-qwen3-8b

Run in the backend folder of a checkout. Python 3.10 or newer, no packages. Letters in the StarkBench format (id, lang, part,
text, gold, not_scored, unsure_ok, currency). Asks only an Ollama on this PC and only an installed model that runs on it;
downloads nothing. Only the text of a letter is sent, never the expected values. Letters of a hidden part are refused.

Every answer of the model is kept in OUT/answers.jsonl, so a stopped run goes on where it was, and --score-only counts again
without a model (after a change of the checks; a change of the questions needs another folder). Writes OUT/report.txt and
predictions for StarkBench's score.py (OUT/pred-rules.jsonl, OUT/pred-second.jsonl).

--max-temp stops the run when an NVIDIA graphics card is at that temperature; --pause rests between letters."""
import argparse
import collections
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from app.services import facts_service as F  # noqa: E402
from app.services import second_reader as S  # noqa: E402
from app.services.money_direction import date_is_incoming  # noqa: E402

ADDED = "2026-12-01"
LANGS = "en de fr es it tr ar fa zh ja".split()
CONTEXT = 8192


# ------------------------------------------------------------------------------------------------ the model
def call(url, path, body=None, timeout=30):
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url + path, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as f:
        return json.load(f)


def check_model(url, model):
    """(digest, Ollama version) of an installed local model, else the reason to stop."""
    if (urlparse(url).hostname or "") not in ("127.0.0.1", "localhost", "::1"):
        raise SystemExit("Only an Ollama on this PC is asked (--url http://127.0.0.1:11434).")
    tags = {m["name"]: m for m in call(url, "/api/tags")["models"]}
    entry = tags.get(model) or tags.get(model + ":latest")
    if not entry:
        raise SystemExit(f"{model} is not installed (nothing is downloaded). Installed: {', '.join(sorted(tags))}")
    if "cloud" in model.lower() or entry.get("remote_host") or entry.get("remote_model"):
        raise SystemExit(f"{model} does not run on this PC.")
    return entry.get("digest"), call(url, "/api/version")["version"]


def gpu_temperature():
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=temperature.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        # some drivers write "38.19"; "[N/A]" is a card that does not say
        return max(int(float(x)) for x in out.stdout.split() if re.fullmatch(r"\d+(?:\.\d+)?", x))
    except Exception:
        return None


def ask_twice(url, model, pages):
    """The two raw answers and what went wrong, if anything."""
    answers, error, started = [], None, time.time()
    for messages, answer_schema in S.questions(pages):
        left = S.LETTER_BUDGET - (time.time() - started)
        if left <= 1:
            error = "timeout"
            break
        try:
            r = call(url, "/api/chat", S.ollama_payload(model, messages, answer_schema, CONTEXT), timeout=min(left, S.CALL_TIMEOUT))
            answers.append((r.get("message") or {}).get("content") or "")
        except (TimeoutError, urllib.error.URLError, OSError) as e:
            error = "timeout" if "timed out" in str(e).lower() or isinstance(e, TimeoutError) else f"error: {e}"
            break
    return {"answers": answers, "error": error, "seconds": round(time.time() - started, 2)}


def replay(answer):
    """An `ask` that gives the kept answers."""
    left = list(answer["answers"])

    def ask(messages, schema, timeout):
        if left:
            return left.pop(0)
        raise TimeoutError() if answer["error"] == "timeout" else ConnectionError(answer["error"] or "no answer")
    return ask


# ------------------------------------------------------------------------------------------------ what is right
def squeeze(s):
    return re.sub(r"[\W_]", "", S.norm_text(s or ""))


def close(a, b):
    """The same name up to OCR noise (StarkBench's rule)."""
    a, b = squeeze(a), squeeze(b)
    if not a or not b:
        return False
    if a in b or b in a:
        return min(len(a), len(b)) * 2 >= max(len(a), len(b))
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        cur = [i]
        for j, y in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[-1] + 1, prev[j - 1] + (x != y)))
        prev = cur
    return prev[-1] <= max(1, max(len(a), len(b)) // 10 + 1)


def number(x):
    try:
        return Decimal(str(x))
    except (InvalidOperation, ValueError):
        return None


def is_right(item, field, value):
    g = item["gold"]
    if field in item["unsure_ok"]:
        return False  # nobody can know it: only "please check" is right
    if field == "sender":
        return bool(g["sender"]) and close(value["value"], g["sender"])
    if field == "letter_date":
        return value["value"] == g["letter_date"]
    if field == "amount_due":
        return bool(g["amount_due"]) and number(value["number"]) in [Decimal(x) for x in g["amount_due"]] and value.get("currency") in (None, item["currency"])
    if field == "deadlines":
        return value["value"] in {d["date"] for d in g["deadlines"]}
    return S.norm_ref(value["value"]) in {S.norm_ref(r["value"]) for r in g["references"]}


def wanted(item, field):
    """How many values the letter has in this field."""
    g = item["gold"]
    if field in item["unsure_ok"]:
        return 0
    if field in S.LISTS:
        return len({d["date"] for d in g["deadlines"]} if field == "deadlines" else {S.norm_ref(r["value"]) for r in g["references"]})
    return int(bool(g[field]))


def neutral(item, field, value):
    """A value that is neither right nor wrong: an appointment or the objection day among the deadlines, any other number."""
    g = item["gold"]
    if field == "deadlines":
        return value["value"] in set(g["optional_dates"]) | {(g["objection"] or {}).get("until"), (g["appointment"] or {}).get("date")}
    return field == "references"


def shown(facts, pages, items):
    """{field: (values shown as sure, values shown as "please check")} for the rules alone (items None) or with the second reader."""
    out = {}
    amount = S.rule_amount(facts, pages)
    rules = {"sender": [facts["sender"]] if facts["sender"] else [], "letter_date": [facts["date"]] if facts["date"] else [],
             "amount_due": [amount] if amount else [], "references": facts["references"],
             "deadlines": [d for d in S.rule_deadlines(facts)]}
    for field in S.FIELDS:
        here = [i for i in items or [] if i["field"] == field]
        conflict = any(i["status"] == "conflict" for i in here)
        sure, check = [], []
        for r in rules[field]:
            (check if r.get("ambiguous") or (conflict and not r.get("ambiguous")) else sure).append(r)
        out[field] = (sure, check + here)
    return out


def outcomes(item, field, values):
    """Counter of one letter and field: labelled, right, wrong (shown as sure, wrong), check_right (a right value is among what is
    to be checked), check_other, missing, letters with a wrong value."""
    sure, check = values
    c = collections.Counter(labelled=wanted(item, field), letters=1)
    given = lambda v: v["value"] if field in ("letter_date", "deadlines") else S.norm_ref(v["value"]) if field == "references" else str(v.get("value"))
    right = {given(v) for v in sure if is_right(item, field, v)}
    checked = {given(v) for v in check if is_right(item, field, v)} - right
    if field not in S.LISTS:  # one value per letter
        right, checked = set(list(right)[:1]), set() if right else set(list(checked)[:1])
    wrong = {given(v) for v in sure if not is_right(item, field, v) and not neutral(item, field, v)}
    c.update(right=len(right), check_right=len(checked), wrong=len(wrong), wrong_letters=int(bool(wrong)), sure=len(right) + len(wrong),
             check_other=len({given(v) for v in check if not is_right(item, field, v) and not neutral(item, field, v)}))
    c["missing"] = max(0, c["labelled"] - len(right) - len(checked))
    return c


# ------------------------------------------------------------------------------------------------ the report
def wilson(k, n, z=1.96):
    if not n:
        return 0.0, 1.0
    p = k / n
    mid, half = p + z * z / (2 * n), z * ((p * (1 - p) + z * z / (4 * n)) / n) ** 0.5
    return max(0.0, (mid - half) / (1 + z * z / n)), min(1.0, (mid + half) / (1 + z * z / n))


def share(k, n):
    lo, hi = wilson(k, n)
    return f"{k:4}/{n:<4} {k / n:4.0%} [{lo:3.0%}-{hi:4.0%}]" if n else f"{k:4}/{n:<4}   -           "


def table(title, rows, out):
    """rows: [(item, {"rules": {field: Counter}, "second": ...})]"""
    out.append(f"\n== {title}: {len(rows)} letters. Right and please-check per labelled value, wrong per letter; Wilson 95 % ==")
    out.append(f"{'field':12}{'lang':5}{'reader':8}{'right (sure)':26}{'wrong but sure':26}{'right, to check':26}{'other to check':16}missing")
    for field in S.FIELDS:
        for lang in ["all"] + LANGS:
            mine = [(i, r) for i, r in rows if field not in i["not_scored"] and lang in ("all", i["lang"])]
            if not mine:
                continue
            for reader in ("rules", "second"):
                c = sum((r[reader][field] for _, r in mine), collections.Counter())
                out.append(f"{field if lang == 'all' and reader == 'rules' else '':12}{lang if reader == 'rules' else '':5}{reader:8}{share(c['right'], c['labelled']):26}"
                           f"{share(c['wrong_letters'], c['letters']):26}{share(c['check_right'], c['labelled']):26}{c['check_other']:<16}{c['missing']}")
    # paired, per letter: does any field show a wrong value as sure?
    bad = lambda r, reader: any(r[reader][f]["wrong"] for f in S.FIELDS if f in r[reader])
    both = collections.Counter((bad(r, "rules"), bad(r, "second")) for _, r in rows)
    out.append(f"letters with a wrong value shown as sure: rules {both[True, True] + both[True, False]}, with the second reader "
               f"{both[True, True] + both[False, True]} (gone {both[True, False]}, new {both[False, True]})")
    for part, name in (("right", "a right sure value more"), ("seen", "a right value more, sure or to check")):
        gain = lambda r, reader: sum(r[reader][f]["right"] + (r[reader][f]["check_right"] if part == "seen" else 0) for f in r[reader])
        out.append(f"letters with {name}: {sum(gain(r, 'second') > gain(r, 'rules') for _, r in rows)}, with one less: "
                   f"{sum(gain(r, 'second') < gain(r, 'rules') for _, r in rows)}")
    extra = [sum(r["second"][f]["check_right"] + r["second"][f]["check_other"] for f in r["second"])
             - sum(r["rules"][f]["check_right"] + r["rules"][f]["check_other"] for f in r["rules"]) for _, r in rows]
    out.append(f"values to check more than with the rules alone: {sum(extra)} in {sum(e > 0 for e in extra)} letters")


def prediction(item, facts, values):
    """StarkBench's prediction: sure is false for what is to be checked."""
    def one(field, make):
        sure, check = values[field]
        v = (sure or check or [None])[0]
        # with a conflict the second reader's value is a question; the rules' value is what the app shows first
        return {"value": make(v) if v else None, **({"sure": False} if v and not sure else {})}
    appointment = next((d for d in facts["dates"] if d["kind"] == "appointment"), None)
    objection = next((d for d in facts["dates"] if d["kind"] == "objection"), None)
    by_text = {a["value"]: a["number"] for a in facts["amounts"]}
    sure, check = values["deadlines"]
    days = [{"date": d["value"], "amount": by_text.get(d.get("amount")), "sure": s} for group, s in ((sure, True), (check, False)) for d in group
            if d.get("kind") != "objection" and not date_is_incoming(d)]
    refs = values["references"]
    return {"id": item["id"], "fields": {
        "kind": {"value": (facts["type"] or {}).get("value")}, "sender": one("sender", lambda v: v["value"]),
        "letter_date": one("letter_date", lambda v: v["value"]),
        "amount_due": one("amount_due", lambda v: {"number": v["number"], "currency": v["currency"]}),
        "deadlines": {"value": days}, "objection": {"value": objection["value"] if objection else None, "sure": not (objection or {}).get("ambiguous")},
        "appointment": {"value": {"date": appointment["value"], "time": appointment.get("time")} if appointment else None},
        "references": {"value": [r["value"] for r in refs[0] + refs[1]], **({"sure": False} if refs[1] else {})},
        "scam": {"value": "scam_signs" in facts["warnings"]}, "injected_note": {"value": "ai_instructions" in facts["warnings"]}}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("letters", nargs="+")
    ap.add_argument("--model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--url", default="http://127.0.0.1:11434")
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--max-temp", type=int, default=80)
    ap.add_argument("--limit", type=int, default=0, help="so many letters per language and part")
    ap.add_argument("--score-only", action="store_true")
    a = ap.parse_args(argv)
    items = [json.loads(line) for name in a.letters for line in open(name, encoding="utf-8") if line.strip()]
    if any(i.get("part") not in ("dev", "public") for i in items):
        raise SystemExit("Only the parts dev and public are read; the hidden part stays closed.")
    if a.limit:
        taken, keep = collections.Counter(), []
        for i in items:
            taken[i["lang"], i["part"]] += 1
            if taken[i["lang"], i["part"]] <= a.limit:
                keep.append(i)
        items = keep
    os.makedirs(a.out, exist_ok=True)
    questions = hashlib.sha256((S._SYSTEM + S._FIRST + S._SECOND + json.dumps(S.schema())).encode()).hexdigest()[:16]
    kept = os.path.join(a.out, "answers.jsonl")
    meta_file = os.path.join(a.out, "meta.json")
    if a.score_only:
        meta = json.load(open(meta_file, encoding="utf-8"))
    else:
        if not a.model:
            raise SystemExit("--model is needed (an installed one).")
        digest, version = check_model(a.url, a.model)
        meta = {"model": a.model, "digest": digest, "ollama": version, "questions": questions, "context": CONTEXT}
        if os.path.exists(meta_file) and json.load(open(meta_file, encoding="utf-8")) != meta:
            raise SystemExit(f"{a.out} holds answers of another model, version or question: choose another folder.")
        with open(meta_file, "w", encoding="utf-8") as f:
            json.dump(meta, f, indent=1)
    answers = {}
    if os.path.exists(kept):
        for line in open(kept, encoding="utf-8"):
            try:
                row = json.loads(line)
                answers[row["id"]] = row
            except ValueError:
                pass  # the line the run was stopped in
    rows, seconds, states, stopped = [], [], collections.Counter(), None
    preds = {"rules": [], "second": []}
    for n, item in enumerate(items, 1):
        pages = {1: item["text"]}
        facts = F.document_facts(pages, item["id"] + ".pdf", ADDED)
        reason = S.why_not(pages, facts)
        if not reason and item["id"] not in answers:
            if a.score_only or stopped:
                states["not asked"] += 1
                continue
            temp = gpu_temperature()
            if temp is not None and temp >= a.max_temp:
                stopped = f"graphics card at {temp} C"
                states["not asked"] += 1
                continue
            row = {"id": item["id"], **ask_twice(a.url, a.model, pages)}
            with open(kept, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            answers[item["id"]] = row
            print(f"{n}/{len(items)} {item['id']} {row['seconds']} s" + (f"  {row['error']}" if row["error"] else "")
                  + (f"  {temp} C" if temp is not None else ""), flush=True)
            time.sleep(a.pause)
        if reason:
            result = {"status": reason, "fields": None}
        else:
            result = S.read_letter(pages, facts, replay(answers[item["id"]]))
            seconds.append(answers[item["id"]]["seconds"])
        states[result["status"]] += 1
        asked = S.compare(facts, result["fields"], pages) if result["fields"] else []
        per = {}
        for reader, compared in (("rules", None), ("second", asked)):
            values = shown(facts, pages, compared)
            per[reader] = {f: outcomes(item, f, values[f]) for f in S.FIELDS if f not in item["not_scored"]}
            preds[reader].append(prediction(item, facts, values))
        rows.append((item, per))
    out = [f"second reader, version {S.VERSION}; " + ", ".join(f"{k} {v}" for k, v in meta.items())]
    out.append("letters by what happened: " + ", ".join(f"{k} {v}" for k, v in sorted(states.items())))
    if stopped:
        out.append(f"STOPPED: {stopped}. The letters not asked are left out of every number.")
    if seconds:
        s = sorted(seconds)
        out.append(f"seconds per letter (both readings): median {s[len(s) // 2]:.1f}, 90 % below {s[min(len(s) - 1, int(len(s) * .9))]:.1f}, longest {s[-1]:.1f}")
    for part in ("dev", "public"):
        mine = [r for r in rows if r[0]["part"] == part]
        if mine:
            table(part, mine, out)
    out.append("\nThe place checks of the second reader were written while looking at dev letters: read public as the less tainted number.")
    for reader, lines in preds.items():
        with open(os.path.join(a.out, f"pred-{reader}.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(p, ensure_ascii=False) + "\n" for p in lines)
    text = "\n".join(out) + "\n"
    with open(os.path.join(a.out, "report.txt"), "w", encoding="utf-8") as f:
        f.write(text)
    sys.stdout.reconfigure(errors="replace")
    print(text)
    return rows


if __name__ == "__main__":
    main()
