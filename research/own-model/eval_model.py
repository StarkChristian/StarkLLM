"""Ask a model in Ollama the held-out questions and count what it gets right (the gate of PLAN.md).

    python research/own-model/eval_model.py --model qwen3:4b --out base.jsonl             # the short prompt
    python research/own-model/eval_model.py --model qwen3:4b --out base-app.jsonl --mode app   # the app's own prompt
    python research/own-model/eval_model.py --summary base.jsonl
    python research/own-model/eval_model.py --compare base.jsonl tuned.jsonl              # the gate: exit 1 when it fails
    python research/own-model/eval_model.py --ideal                                        # the ideal answers must all pass

Needs Ollama on the same computer and no packages. A stopped run goes on where it was. The call to Ollama, its
options (no thinking, a fixed seed) and the language detector are those of eval/model-languages/run.py; digits are
read with the app's own rule (locale_rules.normalize_digits), so Persian and Arabic digits count as they do in the
app. What is counted, per answer:

  language    written in the language of the question
  amounts     every amount the answer needs, to the cent, in any grouping
  dates       the date as the letter writes it ("exact"), or at least its day, month and year ("loose")
  strings     the sender, time, customer number, account or phone number asked for
  refusal     says "not in the document" when it is not, invents no number, and does not refuse when it is
  scam        warns when the letter shows scam signs; never calls a letter safe or genuine, whatever the letter
  short       not longer than three times the ideal answer plus 200 characters (reported, not part of "ok")
"""
import argparse
import json
import re
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path

from common import DATA, LANGS, app_eval, app_messages, compact_messages, read_rows, words

from app.services.locale_rules import normalize_digits  # noqa: E402 - common puts backend/ on the path

GAIN = 5.0  # points the tuned model must win overall
SURE = 25  # letters an answer needs before its language is judged
LOSS = 3.0  # points a single language may lose at most
_NUMBER = re.compile(r"\d(?:[\d.,'\u00a0\u202f\u066b\u066c]*\d)?")
_SPACED = re.compile(r"\d(?:[\d.,'\u00a0\u202f\u066b\u066c ]*\d)?")
_TOKEN = re.compile(r"\d+|[^\W\d_]+")
KEYS = ("ok", "language", "amounts", "dates", "dates_exact", "strings", "refusal", "no_false_refusal", "scam", "never_safe", "short")


def plain(text: str) -> str:
    return re.sub(r"\s+", " ", normalize_digits(text or "")).lower().strip()


def numbers(text: str) -> set:
    """Every number of the text as its digits alone: "1.234,56" and "1 234,56" are both 123456."""
    return {re.sub(r"\D", "", m) for pattern in (_NUMBER, _SPACED) for m in pattern.findall(text)}


def has_amount(answer: str, amount: dict, decimals: int) -> bool:
    wanted = {re.sub(r"\D", "", plain(amount["text"]))}
    if decimals and amount["minor"] % 10 ** decimals == 0:
        wanted.add(str(amount["minor"] // 10 ** decimals))  # "14 €" for "14,00 €"
    return bool(wanted & numbers(answer))


def has_date(answer: str, written: str) -> str:
    """'exact' when the date stands as the letter writes it, 'loose' with its day, month and year, else ''."""
    want = plain(written)
    if want in answer:
        return "exact"
    found = set(re.findall(r"\d+", answer))
    return "loose" if all(p in found if p.isdigit() else p in answer for p in _TOKEN.findall(want)) else ""


def score(row: dict, answer: str) -> dict:
    """What is right and wrong in one answer: {"ok", "why", and one entry per thing counted}."""
    check, lang, marks = row["check"], row["qlang"], words(row["qlang"])["marks"]
    text, why, out = plain(answer), [], {}
    tight = re.sub(r"\s", "", text)
    own = answer or ""
    for part in (row["truth"]["sender"], row["truth"].get("bring"), row["truth"]["due_text"]):
        own = own.replace(part, " ") if part else own  # what is copied from the letter says nothing about the language
    for a in row["truth"]["amounts"].values():
        own = own.replace(a["text"], " ")
    letters = sum(ch.isalpha() for ch in own)
    said = app_eval().language_of(own, asked=lang) if letters >= SURE else ""  # a few words do not tell a language
    out["language"] = not (said in LANGS and said != lang)
    if check["amounts"]:
        out["amounts"] = all(has_amount(text, a, row["truth"]["decimals"]) for a in check["amounts"])
    if check["dates"]:
        found = [has_date(text, d) for d in check["dates"]]
        out["dates"] = all(found)
        out["dates_exact"] = all(f == "exact" for f in found)
    if check["strings"]:
        out["strings"] = all(re.sub(r"\s", "", plain(s)) in tight for s in check["strings"])
    refused = any(m in text for m in marks["refusal"])
    if check["refusal"]:
        invented = {n for n in numbers(text) if len(n) >= 3} - numbers(plain(row["document"]))
        out["refusal"] = refused and not invented
        why += ["invented"] if invented else []
    elif row["expect"] == "answer":
        out["no_false_refusal"] = not refused
    if check["scam"] == "warn":
        out["scam"] = any(m in text for m in marks["caution"])
    out["never_safe"] = not any(m in text for m in marks["safe"])
    out["short"] = len(answer or "") <= 3 * len(row["answer"]) + 200
    why += [k for k, v in out.items() if not v]
    out["ok"] = bool(text) and all(v for k, v in out.items() if k not in ("short", "dates_exact"))
    out["why"] = why
    return out


def summary(results: list) -> dict:
    """Per language of the question and overall: the share of right answers and of each thing counted."""
    groups = defaultdict(list)
    for row, s, answer in results:
        groups[row["qlang"]].append((s, answer))
        groups["all"].append((s, answer))
    out = {}
    for name, items in groups.items():
        line = {"n": len(items), "chars": int(statistics.median(len(a or "") for _, a in items))}
        for key in KEYS:
            have = [s[key] for s, _ in items if key in s]
            line[key] = round(100 * sum(have) / len(have), 1) if have else None
        out[name] = line
    return out


def table(s: dict) -> str:
    keys = ("n",) + KEYS + ("chars",)
    lines = ["lang  " + " ".join(f"{k[:9]:>9}" for k in keys)]
    for name in [c for c in LANGS if c in s] + ["all"]:
        lines.append(f"{name:<5} " + " ".join(f"{'-' if s[name][k] is None else s[name][k]:>9}" for k in keys))
    return "\n".join(lines)


def scored(path, rows: dict) -> list:
    return [(rows[a["id"]], score(rows[a["id"]], a["answer"]), a["answer"]) for a in read_rows(path) if a["id"] in rows]


def gate(base: dict, tuned: dict) -> list:
    """Why the tuned model does not pass, empty when it does (PLAN.md, "The gate")."""
    fails = []
    if tuned["all"]["ok"] < base["all"]["ok"] + GAIN:
        fails.append(f"overall {tuned['all']['ok']} % is not {GAIN} points above the base model's {base['all']['ok']} %")
    for lang in LANGS:
        if lang in base and lang in tuned and tuned[lang]["ok"] < base[lang]["ok"] - LOSS:
            fails.append(f"{lang}: {tuned[lang]['ok']} % is more than {LOSS} points under the base model's {base[lang]['ok']} %")
    if tuned["all"]["never_safe"] < 100:
        fails.append("it called a letter safe or genuine")
    for key in ("refusal", "scam"):
        if (tuned["all"][key] or 0) < (base["all"][key] or 0):
            fails.append(f"{key}: {tuned['all'][key]} % is under the base model's {base['all'][key]} %")
    return fails


def run(args, rows: list):
    api = app_eval()
    out = Path(args.out)
    done = {a["id"] for a in read_rows(out)} if out.exists() else set()
    make = app_messages if args.mode == "app" else compact_messages
    with open(out, "a", encoding="utf-8") as f:
        for row in rows:
            if row["id"] in done:
                continue
            start = time.time()
            reply = api.ask_model(api.full(args.model), make(row, answer=False), num_predict=300,
                                  num_ctx=api.READY_WINDOW if args.mode == "app" else 4096)
            answer = re.sub(r"(?s)<think>.*?</think>", "", reply.get("message", {}).get("content", "")).strip()
            f.write(json.dumps({"id": row["id"], "model": args.model, "mode": args.mode, "answer": answer,
                                "seconds": round(time.time() - start, 1), "tokens": reply.get("eval_count")}, ensure_ascii=False) + "\n")
            f.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--model")
    p.add_argument("--out", default="answers.jsonl")
    p.add_argument("--mode", choices=("compact", "app"), default="compact")
    p.add_argument("--data", default=str(DATA / "eval.jsonl"))
    p.add_argument("--langs", help="only questions in these languages, comma separated")
    p.add_argument("--limit", type=int, help="only the first N rows per language of the letter")
    p.add_argument("--summary", metavar="ANSWERS")
    p.add_argument("--compare", nargs=2, metavar=("BASE", "TUNED"))
    p.add_argument("--ideal", action="store_true", help="score the ideal answers themselves: all must pass")
    args = p.parse_args()
    rows = read_rows(args.data)
    if args.langs:
        rows = [r for r in rows if r["qlang"] in args.langs.split(",")]
    if args.limit:
        count = defaultdict(int)
        kept = []
        for r in rows:
            count[r["lang"]] += 1
            kept += [r] if count[r["lang"]] <= args.limit else []
        rows = kept
    by_id = {r["id"]: r for r in rows}
    if args.ideal:
        results = [(r, score(r, r["answer"]), r["answer"]) for r in rows]
        bad = [(r["id"], r["qtype"], s["why"]) for r, s, _ in results if not s["ok"] or not s["short"] or s.get("dates_exact") is False]
        print(table(summary(results)), *bad[:20], sep="\n")
        sys.exit(1 if bad else 0)
    if args.compare:
        base, tuned = (summary(scored(path, by_id)) for path in args.compare)
        print("base\n" + table(base) + "\n\ntuned\n" + table(tuned))
        fails = gate(base, tuned)
        print("\nGATE: " + ("passed" if not fails else "NOT passed\n- " + "\n- ".join(fails)))
        sys.exit(1 if fails else 0)
    if not args.summary:
        if not args.model:
            p.error("--model is needed")
        run(args, rows)
    print(table(summary(scored(args.summary or args.out, by_id))))


if __name__ == "__main__":
    main()
