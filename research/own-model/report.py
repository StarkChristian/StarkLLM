"""Score the answers of eval_job.py, base model against tuned, and write the side-by-side page. No model, no judge model.

    python research/own-model/report.py --repo StarkLLM/starkllm-letters-qwen-lora     # fetches eval/answers.jsonl (private)
    python research/own-model/report.py --answers out/eval/answers.jsonl --html report-qwen.html

It prints, for the base and the tuned model, the share of answers that pass each check, and the gate of PLAN.md
(eval_model.gate) for the held-out questions, and writes one HTML page with both answers next to each other. Exit 1
when the gate is not passed. The checks of every answer:

  format     an answer at all, no leftover chat markup, no sentence said three times; a written letter also has a
             greeting and a closing
  language   written in the language of the question
  facts      every amount, date, name and number it must keep (eval: eval_model.score; tasks: the task's facts);
             where the answer is "not in the document", that it says so
  invented   no number of three digits or more that is in neither the letter nor the question
  length     held-out questions: not longer than three times the ideal answer plus 200 characters; tasks: within the
             task's bounds
  ok         held-out questions: right as eval_model counts it (the gate's measure); tasks: all of the above
"""
import argparse
import html
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import eval_model
from common import DATA, HERE, LANGS, app_eval, read_rows, words

CHECKS = ("format", "language", "facts", "invented", "length", "ok")
MARKUP = re.compile(r"<\|[a-z_]+\|>|</?think>|<(?:start|end)_of_turn>|<bos>|<eos>")


def clean(answer: str) -> bool:
    return bool((answer or "").strip()) and not MARKUP.search(answer) and not app_eval().repeats(answer)


def score_eval(row: dict, answer: str) -> dict:
    s = eval_model.score(row, answer)
    known = eval_model.numbers(eval_model.plain(row["document"] + " " + row["question"]))
    facts = [s[k] for k in ("amounts", "dates", "strings", "refusal") if k in s]
    return {"format": clean(answer), "language": s["language"], "facts": all(facts) if facts else None,
            "invented": not {n for n in eval_model.numbers(eval_model.plain(answer)) if len(n) >= 3} - known,
            "length": s["short"], "ok": s["ok"], "why": s["why"]}


def has_fact(text: str, fact: str) -> bool:
    """Every number of the fact (digits alone) and every word of it (any case) stands in the text."""
    plain = eval_model.plain(text).replace("\u200c", " ")
    fact = eval_model.plain(fact).replace("\u200c", " ")
    found = set(re.findall(r"[^\W\d_]+", plain))
    return eval_model.numbers(fact) <= eval_model.numbers(plain) and set(re.findall(r"[^\W\d_]+", fact)) <= found


def score_task(task: dict, answer: str) -> dict:
    lang, text = task["lang"], (answer or "")
    low = eval_model.plain(text)  # lower case; not casefold, which makes "grüße" "grüsse"
    form = clean(text)
    if task["kind"] == "write":
        form = form and any(m in low for m in task["opening"]) and any(m in low for m in task["closing"])
    own = text
    for f in task["facts"]:
        own = own.replace(f, " ")
    said = app_eval().language_of(own, asked=lang) if sum(ch.isalpha() for ch in own) >= eval_model.SURE else ""
    facts = [has_fact(text, f) for f in task["facts"]]
    if task.get("expect") == "refusal":
        facts.append(any(m in low for m in words(lang)["marks"]["refusal"]))
    out = {"format": form, "language": not (said in LANGS and said != lang), "facts": all(facts),
           "invented": not app_eval().new_numbers(text, task["request"] + "\n" + task.get("document", "")),
           "length": task["min_chars"] <= len(text.strip()) <= task["max_chars"]}
    out["ok"] = all(out.values())
    out["why"] = [k for k in CHECKS[:-1] if out[k] is False]
    return out


def scored(answers: list, rows: dict, tasks: dict) -> dict:
    """{(set, mode, model): [(id, language, scores, answer)]}."""
    out = defaultdict(list)
    for a in answers:
        if a["set"] == "eval" and a["id"] in rows:
            row = rows[a["id"]]
            out[("eval", a["mode"], a["model"])].append((a["id"], row["qlang"], score_eval(row, a["answer"]), a["answer"]))
        elif a["set"] == "tasks" and a["id"] in tasks:
            t = tasks[a["id"]]
            out[("tasks", a["mode"], a["model"])].append((a["id"], t["lang"], score_task(t, a["answer"]), a["answer"]))
    return out


def shares(items: list) -> dict:
    line = {"n": len(items)}
    for key in CHECKS:
        have = [s[key] for _, _, s, _ in items if s.get(key) is not None]
        line[key] = round(100 * sum(have) / len(have), 1) if have else None
    return line


def gates(groups: dict, rows: dict) -> dict:
    """The gate of PLAN.md per format of the prompt: {mode: [why it fails]}."""
    out = {}
    for mode in ("compact", "app"):
        if ("eval", mode, "base") in groups and ("eval", mode, "tuned") in groups:
            two = [eval_model.summary([(rows[i], eval_model.score(rows[i], a), a) for i, _, _, a in groups[("eval", mode, who)]])
                   for who in ("base", "tuned")]
            out[mode] = eval_model.gate(*two)
    return out


def text_table(groups: dict) -> str:
    lines = [f"{'set':<14}{'model':<7}{'n':>5}" + "".join(f"{k:>10}" for k in CHECKS)]
    for (name, mode, who), items in sorted(groups.items()):
        s = shares(items)
        lines.append(f"{name + '/' + mode:<14}{who:<7}{s['n']:>5}" + "".join(f"{'-' if s[k] is None else s[k]:>10}" for k in CHECKS))
    return "\n".join(lines)


def page(groups: dict, rows: dict, tasks: dict, verdict: dict, title: str) -> str:
    """One page, no outside files: the scores, then the letter tasks and the held-out questions side by side."""
    e = html.escape
    head = "".join(f"<th>{k}</th>" for k in CHECKS)
    body = []
    for name, mode in sorted({(n, m) for n, m, _ in groups}):
        s = {who: shares(groups.get((name, mode, who), [])) for who in ("base", "tuned")}
        for who in ("base", "tuned"):
            cells = ""
            for k in CHECKS:
                v, b = s[who][k], s["base"][k]
                cls = "" if who == "base" or v is None or b is None or v == b else ("up" if v > b else "down")
                cells += f"<td class='{cls}'>{'-' if v is None else v}</td>"
            body.append(f"<tr><td>{e(name)} / {e(mode)}</td><td>{who}</td><td>{s[who]['n']}</td>{cells}</tr>")
    gate = "".join(f"<li><b>{e(m)}</b>: {'passed' if not f else 'not passed: ' + e('; '.join(f))}</li>" for m, f in verdict.items())

    def card(set_name, mode, item_id, question, document, ideal):
        both = {who: next((x for x in groups.get((set_name, mode, who), []) if x[0] == item_id), None) for who in ("base", "tuned")}
        cols = ""
        for who, x in both.items():
            if x:
                marks = " ".join(f"<span class='{'ok' if x[2][k] else 'no'}'>{k}</span>" for k in CHECKS if x[2].get(k) is not None)
                cols += f"<div class='ans'><h4>{who}</h4><div class='marks'>{marks}</div><pre dir='auto'>{e(x[3])}</pre></div>"
        doc = f"<details><summary>letter</summary><pre dir='auto'>{e(document)}</pre></details>" if document else ""
        best = f"<details><summary>ideal answer</summary><pre dir='auto'>{e(ideal)}</pre></details>" if ideal else ""
        return f"<section><h3>{e(item_id)} <small>{e(mode)}</small></h3><p dir='auto'>{e(question)}</p>{doc}{best}<div class='two'>{cols}</div></section>"

    cards = [card("tasks", "compact", t["id"], t["request"], t.get("document"), t.get("good")) for t in tasks.values()]
    differ = []
    for mode in ("compact", "app"):
        base = {x[0]: x for x in groups.get(("eval", mode, "base"), [])}
        for x in groups.get(("eval", mode, "tuned"), []):
            if x[0] in base and base[x[0]][2]["ok"] != x[2]["ok"]:
                differ.append(card("eval", mode, x[0], rows[x[0]]["question"], rows[x[0]]["document"], rows[x[0]]["answer"]))
    style = ("body{font:15px/1.45 system-ui,sans-serif;margin:2rem auto;max-width:1100px;padding:0 1rem;color:#222}"
             "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.25rem .5rem;text-align:right}"
             ".up{background:#d8f3dc}.down{background:#ffd6d6}.two{display:grid;grid-template-columns:1fr 1fr;gap:1rem}"
             "pre{white-space:pre-wrap;background:#f6f6f6;padding:.5rem;border-radius:4px}section{border-top:1px solid #ddd;margin-top:1.5rem}"
             ".marks span{font-size:12px;padding:1px 6px;border-radius:8px;margin-right:4px}.ok{background:#d8f3dc}.no{background:#ffd6d6}")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{e(title)}</title><style>{style}</style></head><body>"
            f"<h1>{e(title)}</h1><p>Share of answers that pass each check, in per cent. Green: the tuned model does better "
            f"than the base model, red: worse. No judge model: every check is a rule (report.py).</p>"
            f"<table><tr><th>set</th><th>model</th><th>n</th>{head}</tr>{''.join(body)}</table>"
            f"<h2>The gate (held-out questions)</h2><ul>{gate or '<li>no held-out answers</li>'}</ul>"
            f"<h2>Letter tasks</h2>{''.join(cards)}"
            f"<h2>Held-out questions where the two differ ({len(differ)})</h2>{''.join(differ[:120])}</body></html>")


def eval_rows() -> list:
    path = DATA / "eval.jsonl"
    if path.exists():
        return read_rows(path)
    import generate  # data/ is not in git: make the same rows again
    return generate.rows("eval")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--repo", help="the adapter's private repository; its eval/answers.jsonl is fetched")
    p.add_argument("--answers", help="or eval/answers.jsonl on this computer")
    p.add_argument("--html", help="the page to write (default: report-<name>.html here)")
    args = p.parse_args()
    if not args.repo and not args.answers:
        p.error("--repo or --answers is needed")
    path = args.answers
    if not path:
        from huggingface_hub import hf_hub_download
        path = hf_hub_download(args.repo, "eval/answers.jsonl")
    rows = {r["id"]: r for r in eval_rows()}
    tasks = {t["id"]: t for t in json.loads((HERE / "letter_tasks.json").read_text(encoding="utf-8"))["tasks"]}
    groups = scored(read_rows(path), rows, tasks)
    verdict = gates(groups, rows)
    print(text_table(groups))
    for mode, fails in verdict.items():
        print(f"\nGATE ({mode}): " + ("passed" if not fails else "NOT passed\n- " + "\n- ".join(fails)))
    name = (args.repo or Path(path).parent.name).split("/")[-1]
    out = Path(args.html or f"report-{name}.html")
    out.write_text(page(groups, rows, tasks, verdict, f"StarkLLM pilot: {name}, base and tuned"), encoding="utf-8")
    print(f"\nthe page: {out.resolve()}")
    sys.exit(1 if any(verdict.values()) else 0)


if __name__ == "__main__":
    main()
