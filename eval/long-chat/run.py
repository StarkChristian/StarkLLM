"""Long-chat evaluation: plays the scenarios of scenarios/<lang>.txt in a running StarkLLM, one connected chat each, scores
the answers and records what the app does when a chat gets long (README.md has the start commands for the test PCs).

Only for a separate test copy of the app with its own data folder and its own port, never for the app a person uses:

    python run.py --base http://127.0.0.1:PORT --user NAME     (the test copy's own test account; its password from the
                                                                STARK_PASSWORD environment variable)
    python run.py --base http://127.0.0.1:PORT --token TOKEN   (a session of the test copy you already have)
    python run.py --base http://127.0.0.1:PORT --desktop-key-file FILE   (the key in the test copy's own data folder)
  options: --lang en,de  --only L03 or L03,L07  --window 8192 (0: what the app chooses)  --model NAME  --out results
           --v1 (without the turns of v1.1, which are there so that a chat gets long with short answers too)
           --no-wait (a user who asks on at once, while the app still writes its summary)
           --ollama http://127.0.0.1:11434 (only read, for an app that does not say itself when the model was loaded)  --keep (leave the workspaces)

Every scenario gets a workspace of its own, so nothing learned in one chat helps another. Written as it runs:
  <out>/turns.jsonl      every question with the answer in full, the result, the time, the window and the tokens kept
  <out>/summaries.jsonl  every summary the app made: the text, the turn, and which facts of the user are in it
  <out>/summary.md       the tables
The context size set with --window is put back at the end, also after Ctrl+C. Needs only Python with requests, e.g. the
app's own: resources\\engine-native\\runtime\\python.exe
"""
import argparse
import datetime
import importlib.util
import json
import pathlib
import sys
import time

import requests

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import added  # noqa: E402
import bank  # noqa: E402

SUMMARY_LIMIT = 900        # seconds a summary may take
STARTS_WITHIN = 3          # it starts right after the answer
LOADED = 1.0               # seconds of loading before an answer: less is a model that was there already
EMBED_KINDS = ("embed", "embed_batch")
SIDE_KINDS = ("summary", "bridge", "suggest")


def large_docs():
    """The sign-in and the document calls of the large-document evaluation (eval/large-docs/run.py)."""
    spec = importlib.util.spec_from_file_location("large_docs_run", HERE.parent / "large-docs" / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def needed_turn(scenario: dict, turn: dict) -> int:
    """The turn after which everything the check of `turn` wants has been said."""
    said = ""
    for t in scenario["turns"]:
        said += "\n" + t["text"] + "\n".join(f["text"] for f in t["files"])
        if all(any(bank.contains(bank.norm(said), v) or bank._spelled(bank.norm(said), v) for v in g) for g in turn["must"]):
            return t["n"]
    return turn["n"]


def pasted_until(scenario: dict, turn: int) -> list:
    """The times, dates, amounts and long numbers in the texts the user pasted by `turn`, as they are written there, whether
    or not a question asks for them: nobody had asked about the check-in time, so no counter saw that it was lost."""
    out = []
    for t in scenario["turns"][:turn]:
        body = t["text"].split("\n")[1:]
        for value in bank.details("\n".join(body)) if sum(map(len, body)) >= 60 else []:
            if value not in out:
                out.append(value)
    return out


def facts_until(scenario: dict, turn: int) -> list:
    """[(value forms, replaced forms)] a later question asks for and the user has said by `turn` in their own words (a
    pasted letter and an uploaded document are found again in other ways and may be too long for a summary)."""
    said, out = "", []
    for t in scenario["turns"][:turn]:
        said += "\n" + t["text"].split("\n")[0]
    said = bank.norm(said)
    for t in scenario["turns"]:
        if t["kind"] in ("fact", "corrected", "reference", "after-compaction") and not t["computed"]:
            all_said = all(any(bank.contains(said, v) for v in g) for g in t["must"])
            for g in t["must"]:
                if any(bank.contains(said, v) for v in g) and g not in [o[0] for o in out]:
                    out.append((g, []))
            if t["kind"] == "corrected" and all_said:          # before the correction the old value is the right one
                out.append((t["must"][0], t["must_not"]))
    return out


def stands_in(scenario: dict, turn: dict) -> str:
    """Where the figures and names of a check were given: "own words" of the user, a "pasted text", an added "document", or ""
    when they were never said (worked out, or a question with another kind of check)."""
    if not turn["must"]:
        return ""
    own, pasted, files = "", "", ""
    for t in scenario["turns"][:turn["n"] - 1]:
        first, _, rest = t["text"].partition("\n")
        own, pasted, files = f"{own}\n{first}", f"{pasted}\n{rest}", files + "".join("\n" + f["text"] for f in t["files"])

    def given(text):
        text = bank.norm(text)
        return all(any(bank.contains(text, v) for v in g) for g in turn["must"])
    return next((name for name, text in (("own words", own), ("pasted text", own + pasted), ("document", own + pasted + files)) if given(text)), "")


def in_summary(scenario: dict, turn: int, summary: str) -> dict:
    text, found = bank.norm(summary), facts_until(scenario, turn)
    facts = [g for g, olds in found if not olds]
    lost = [g[0] for g in facts if not any(bank.contains(text, v) for v in g)]
    old = sorted({o for _, olds in found for o in olds if bank.contains(text, o) and not bank._as_the_old_one(text, o)})
    pasted = pasted_until(scenario, turn)
    return {"facts": len(facts), "lost": lost, "old_values": old, "pasted": len(pasted),
            "pasted_lost": [v for v in pasted if not bank.contains(text, v)]}


def loaded_window(ollama: str, model: str):
    """What Ollama has the model loaded with after an answer: all that can be seen with an older app."""
    try:
        for m in requests.get(f"{ollama}/api/ps", timeout=3).json().get("models") or []:
            if model in (m.get("name"), m.get("model")) or f"{model}:latest" == m.get("name"):
                return m.get("context_length")
    except (requests.RequestException, ValueError):
        pass
    return None


def context(a, chat_id: int, before, wait: bool, calls_after: int = 0) -> dict:
    """The state of the chat's memory after an answer; with wait, when the summary that may follow it is done."""
    t0, state = time.time(), a.req("GET", f"/chat/{chat_id}/context").json()
    started = t0 if state.get("running") else None
    while wait and time.time() - t0 < SUMMARY_LIMIT:
        if state.get("summary_at") != before and not state.get("running"):
            break
        started = started or (time.time() if state.get("running") else None)
        if not state.get("running") and (started or time.time() - t0 > STARTS_WITHIN):
            break
        time.sleep(0.5)
        state = a.req("GET", f"/chat/{chat_id}/context").json()
    if wait:         # with every request to the model since the last answer, the app's own after it included
        state = {**state, "model_calls": a.req("GET", f"/chat/{chat_id}/context?calls_after={calls_after}").json().get("model_calls")}
    state["summary_seconds"] = round(time.time() - t0, 1) if state.get("summary_at") != before else None
    return state


def play(a, docs, scenario: dict, lang: str, args, model: str, save) -> list:
    """One scenario from the first to the last turn; save(kind, record) is called for every answer and every summary."""
    name = f"Long chat {lang} {scenario['id']} {datetime.datetime.now():%m-%d %H:%M}"
    ws = a.req("POST", "/workspaces/", json={"name": name}).json()["id"]
    queue, records, done = list(scenario["turns"]), [], 0
    probe = next(t for t in queue if t["probe"])
    asked_from = needed_turn(scenario, probe)
    chat_id, summary_at, loaded, rounds, calls_seen = None, None, None, 0, args.calls_seen
    while queue:
        # the question for "right after the summary": as soon as one was made with its answer already said
        early = rounds and done >= asked_from and probe in queue and summary_at == records[-1].get("summary_at") and records[-1]["summarised"]
        t = queue.pop(queue.index(probe)) if early else queue.pop(0)
        for f in t["files"]:
            r = a.req("POST", f"/documents/{ws}/upload", files={"file": (f["name"], f["text"].encode("utf-8"), "text/plain")})
            r.raise_for_status()
            got = r.json()
            docs.wait_indexed(a, ws, got.get("document_id") or got.get("id"))
        body = {"workspace_id": ws, "chat_id": chat_id, "message": t["text"], "stream": False, "language": lang, "temperature": 0}
        if args.model:
            body["model"] = args.model
        t0 = time.time()
        r = a.req("POST", "/chat/", json=body)
        seconds = round(time.time() - t0, 1)
        ok = r.status_code == 200
        answer = r.json().get("response", "") if ok else ""
        chat_id = r.json()["chat_id"] if ok else chat_id
        result = bank.score(t, answer, lang)
        state = context(a, chat_id, summary_at, not args.no_wait, calls_seen or 0) if chat_id else {}
        calls = state.get("model_calls")
        if calls is None and chat_id:
            calls = a.req("GET", f"/chat/{chat_id}/context?calls_after={calls_seen or 0}").json().get("model_calls")
        if calls_seen is None:      # what the app asked before this run does not count
            calls, calls_seen = (calls or [])[-1:] if calls is not None else None, 0
        calls_seen = args.calls_seen = max([c["n"] for c in calls or []] + [calls_seen])
        new = bool(state.get("summary_at") and state["summary_at"] != summary_at)
        now = loaded_window(args.ollama, model) if args.ollama else None
        if not t["probe"]:
            done = t["n"]
        rec = {"lang": lang, "id": scenario["id"], "turn": t["n"], "v1": t.get("v1", t["n"]), "asked_as": len(records) + 1, "kind": t["kind"],
               "stands_in": stands_in(scenario, t), "question": t["text"],
               "answer": answer, "result": result["result"], "why": result["why"], "seconds": seconds,
               "after_summary": bool(summary_at), "summaries_before": rounds, "summarised": new, "summary_at": state.get("summary_at"),
               "summary_seconds": state.get("summary_seconds") if new else None, "window": state.get("window"),
               "prompt_tokens": state.get("used_tokens"), "percent": state.get("percent"), "parts": state.get("parts"),
               "left_out": state.get("left_out"), "loaded_window": now, "calls": calls,
               "reloaded": sum(c["load_seconds"] >= LOADED for c in calls if c.get("kind") not in EMBED_KINDS) if calls is not None
               else int(bool(now and loaded and now != loaded)), **speed(calls),
               "error": "" if ok else f"HTTP {r.status_code} {r.text[:200]}", "run_date": f"{datetime.date.today()}", "model": model}
        loaded = now or loaded
        records.append(rec)
        save("turns", rec)
        if new:
            rounds += 1
            summary_at = state["summary_at"]
            covers = (state.get("summarised_messages") or 0) // 2
            # the probe may have been asked early, so count the turns in the order they were asked
            upto = max([x["turn"] for x in records[:covers] if x["kind"] != "after-compaction"] or [0])
            save("summaries", {"lang": lang, "id": scenario["id"], "round": rounds, "after_turn": t["n"], "covers_turns": upto,
                               "tokens": (state.get("parts") or {}).get("summary"), "seconds": state.get("summary_seconds"),
                               "chars": len(state["summary"]), **in_summary(scenario, upto, state["summary"]), "text": state["summary"]})
        mark = {"pass": "ok  ", "half": "half", "fail": "FAIL"}.get(result["result"], "    ")
        print(f"  {lang} {scenario['id']} {t['n']:>2} {mark} {seconds:>6}s {state.get('percent') or 0:>3}%"
              f"{'  SUMMARY ' + str(rounds) if new else ''}{'  ' + result['why'] if result['why'] else ''}{'  ' + rec['error'] if rec['error'] else ''}", flush=True)
    if not args.keep:
        a.req("DELETE", f"/workspaces/{ws}")
    return records


def speed(calls) -> dict:
    """What the app's requests of one turn cost (2.10, model_window.note_call): the answer is the request to the chat model
    with the largest prompt; its first word came after loading and reading the uncached part of the prompt. A full
    re-read: less than half of that prompt came from Ollama's cache (None when this Ollama does not say)."""
    if calls is None:
        return {}
    chat = [c for c in calls if c.get("kind", "chat") == "chat"]
    answer = max(chat, key=lambda c: c.get("prompt_tokens") or 0, default=None)
    reread = None
    if answer and answer.get("cached_tokens") is not None and answer.get("prompt_tokens"):
        reread = answer["cached_tokens"] < answer["prompt_tokens"] / 2
    return {"first_word": round((answer.get("load_seconds") or 0) + (answer.get("prompt_seconds") or 0), 1) if answer else None,
            "reread": reread, "embeds": sum(c.get("kind") == "embed" for c in calls),
            "embed_loads": sum(c.get("kind") in EMBED_KINDS and c["load_seconds"] >= LOADED for c in calls),
            "side": sum(c.get("kind") in SIDE_KINDS for c in calls)}


def speed_rows(turns: list) -> list:
    """One line per chat: what it cost in time, loads and requests (docs/design/speed-and-routing-2.10.md, section 2)."""
    out = ["", "| chat | first word s, median | worst | full re-reads | chat model loads | embedding loads | question embeddings per turn | side requests |",
           "|---|---|---|---|---|---|---|---|"]
    for key in dict.fromkeys((t["lang"], t["id"]) for t in turns):
        mine = [t for t in turns if (t["lang"], t["id"]) == key]
        firsts = sorted(t["first_word"] for t in mine if t.get("first_word") is not None)
        known = [t["reread"] for t in mine if t.get("reread") is not None]
        if not firsts:
            out.append(f"| {key[0]} {key[1]} | not measured (an app before 2.10) | | | {sum(t['reloaded'] for t in mine)} | | | |")
            continue
        out.append(f"| {key[0]} {key[1]} | {firsts[len(firsts) // 2]} | {firsts[-1]} | "
                   f"{f'{sum(known)} of {len(known)}' if known else 'not reported by this Ollama'} | {sum(t['reloaded'] for t in mine)} | "
                   f"{sum(t.get('embed_loads') or 0 for t in mine)} | {sum(t.get('embeds') or 0 for t in mine) / len(mine):.1f} | "
                   f"{sum(t.get('side') or 0 for t in mine)} |")
    return out


def points(rows: list) -> str:
    rows = [r for r in rows if r["result"]]
    got = sum({"pass": 1, "half": 0.5}.get(r["result"], 0) for r in rows)
    return f"{got:g}/{len(rows)}" if rows else "-"


def loads(turns: list) -> str:
    """How often Ollama loaded the model during a chat, by its own loading times, and the windows it was asked for."""
    if any(t["calls"] is None for t in turns):
        return f"{sum(t['reloaded'] for t in turns)} seen, not measured"
    calls = [c for t in turns for c in t["calls"]]
    slow = [c["load_seconds"] for c in calls if c["load_seconds"] >= LOADED]
    return f"{len(slow)} ({sum(slow):.1f}), {', '.join(str(w) for w in sorted({c['window'] for c in calls if c['window']})) or '-'}"


def tables(turns: list, sums: list, model: str, window) -> str:
    """summary.md from the records of a run."""
    out = [f"# Long chats: {model}, window {window or 'chosen by the app'}", "",
           "| chat | points | of these the questions of v1 | before the first summary | after it | after two or more | summaries after turn | facts lost in the last | old values in it | model loaded (seconds), windows | median answer s |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for key in dict.fromkeys((t["lang"], t["id"]) for t in turns):
        mine = [t for t in turns if (t["lang"], t["id"]) == key]
        made = [s for s in sums if (s["lang"], s["id"]) == key]
        last = made[-1] if made else {}
        times = sorted(t["seconds"] for t in mine)
        out.append(f"| {key[0]} {key[1]} | {points(mine)} | {points([t for t in mine if t['v1']])} | {points([t for t in mine if not t['summaries_before']])} | "
                   f"{points([t for t in mine if t['summaries_before'] == 1])} | {points([t for t in mine if t['summaries_before'] >= 2])} | "
                   f"{', '.join(str(s['after_turn']) for s in made) or '-'} | {len(last.get('lost', []))} of {last.get('facts', 0)} | "
                   f"{', '.join(last.get('old_values', [])) or '-'} | {loads(mine)} | {times[len(times) // 2]} |")
    out += speed_rows(turns)
    out += ["", "| what is asked | points |", "|---|---|"]
    for kind in sorted({t["kind"] for t in turns if t["result"]}):
        out.append(f"| {kind} | {points([t for t in turns if t['kind'] == kind])} |")
    out += ["", "| where the answer was given | before the first summary | after one | after two or more |", "|---|---|---|---|"]
    for place in ("own words", "pasted text", "document", ""):
        mine = [t for t in turns if t["stands_in"] == place]
        out.append(f"| {place or 'nowhere (worked out, a warning, never said, a text to write)'} | " + " | ".join(
            points([t for t in mine if least <= t["summaries_before"] <= most]) for least, most in ((0, 0), (1, 1), (2, 999))) + " |")
    out += ["", "| summary round | facts of the user in it | times, dates, amounts and numbers of pasted texts in it |", "|---|---|---|"]
    for n in sorted({s["round"] for s in sums}):
        mine = [s for s in sums if s["round"] == n]
        facts = sum(s["facts"] for s in mine)
        pasted = sum(s.get("pasted", 0) for s in mine)
        out.append(f"| {n} | {facts - sum(len(s['lost']) for s in mine)} of {facts} | {pasted - sum(len(s.get('pasted_lost', [])) for s in mine)} of {pasted} |")
    wrong = [t for t in turns if t["result"] in ("fail", "half") or t["error"]]
    out += ["", f"## To read: {len(wrong)} answers that are not full", ""]
    for t in wrong:
        out.append(f"- **{t['lang']} {t['id']} turn {t['turn']}** ({t['kind']}, {t['result']}: {t['why'] or t['error']}) "
                   f"{' '.join(t['question'].split())[:120]} -> {' '.join(t['answer'].split())[:200]}")
    return "\n".join(out) + "\n"


def run(a, docs, args) -> pathlib.Path:
    folder = pathlib.Path(args.out)
    folder.mkdir(parents=True, exist_ok=True)
    args.calls_seen = None
    model = a.model(args.model)
    kept = {"turns": [], "summaries": []}

    def save(kind, record):
        kept[kind].append(record)
        with open(folder / f"{kind}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    for kind in kept:
        (folder / f"{kind}.jsonl").unlink(missing_ok=True)
    settings = a.req("GET", "/chat/settings").json()
    try:
        if args.window:
            a.req("PUT", "/chat/settings", json={**settings, "auto_summary": True, "context_sizes": {**settings.get("context_sizes", {}), model: args.window}}).raise_for_status()
        for lang in args.lang.split(","):
            chats = bank.load(HERE / "scenarios" / f"{lang}.txt")
            for s in chats if args.v1 else added.extend(chats, lang):
                if not args.only or s["id"] in args.only.upper().split(","):
                    play(a, docs, s, lang, args, model, save)
                    (folder / "summary.md").write_text(tables(kept["turns"], kept["summaries"], model, args.window), encoding="utf-8")
    finally:
        if args.window:
            a.req("PUT", "/chat/settings", json=settings)
    return folder / "summary.md"


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base", required=True, help="the address of the test copy")
    for name in ("--user", "--token", "--desktop-key-file", "--model", "--only"):
        p.add_argument(name)
    p.add_argument("--lang", default="en,de")
    p.add_argument("--window", type=int, default=0)
    p.add_argument("--out", default="results")
    p.add_argument("--ollama", default="http://127.0.0.1:11434")
    p.add_argument("--v1", action="store_true")
    p.add_argument("--no-wait", action="store_true")
    p.add_argument("--keep", action="store_true")
    return p


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = parser().parse_args()
    if not (args.user or args.token or args.desktop_key_file):
        sys.exit("How to sign in: --desktop-key-file, --user or --token (see --help).")
    docs = large_docs()
    # the check of the key file is in large-docs/run.py: never go on with an older copy of it that has none
    if args.desktop_key_file and not hasattr(docs, "personal_key"):
        sys.exit("The large-docs folder next to this one is from an older kit, without the check that protects the StarkLLM a person "
                 "uses on this PC. Unpack the whole kit into a new folder.")
    a = docs.Api(args.base)
    a.s.headers["Authorization"] = f"Bearer {docs.sign_in(a, args)}"
    print(f"Done: {run(a, docs, args)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
