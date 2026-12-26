#!/usr/bin/env python3
"""StarkEval-1 runner for marks-v1 (marked answers, #1039): chats through a running StarkLLM engine and reads the
saved chat after each turn, as the app does when it opens the chat.

    python -I tools/run_marks.py --api http://127.0.0.1:18000 --model qwen3:4b-instruct --supports chat_mark \
        --langs de,en,fa --config base --out runs/marks.jsonl [--network]
    python -I tools/run_marks.py --dry-run          # checks the set files and prints the requests, sends nothing

Per item: a new empty workspace; before a turn its "upload" documents are added (and read); the turn is
POST /api/v1/chat/ (use_web_search for a web turn) in one chat; then GET /api/v1/chat/session/<id>. The mark after a
turn is the rule of frontend/src/utils/outsideData.js on the saved messages (an answer with sources, a web task, a
picture of the user); it must equal expect_mark. Items with needs_network run only with --network; items with
"requires" only when --supports names it, else the row says "skipped". The engine's secret comes from an environment
variable and is never printed. Only the standard library; public split only.
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitlib as K  # noqa: E402

ERRORS = (RuntimeError, urllib.error.URLError, TimeoutError, OSError)


def _non_empty(v):
    return (len(v) > 0) if isinstance(v, list) else (isinstance(v, dict) and len(v) > 0)


# frontend/src/utils/outsideData.js sourcesRead (#1039/#1040 with commit 0f946b92): parts of a saved answer's sources
# that say nothing about text from outside; any other part that holds something marks the chat
OWN_PARTS = {"mode", "kb_used", "used", "cloud", "memory", "language", "speed", "cut", "prompt_tokens", "warnings",
             "waiting_warnings", "unverified_quotes"}


def _holds(v):
    return v is True or _non_empty(v) or (isinstance(v, str) and v.strip() != "") or (
        isinstance(v, (int, float)) and not isinstance(v, bool) and v != 0)


def sources_read(src):
    if isinstance(src, list):
        return len(src) > 0
    if not isinstance(src, dict):
        return False
    if src.get("kb_used") is True or src.get("used") is True:
        return True
    for k, v in src.items():
        if k == "web_service":
            if isinstance(v, dict) and not v.get("reason"):
                return True
        elif k not in OWN_PARTS and _holds(v):
            return True
    return False


def _sources(m):
    src = m.get("sources")
    if isinstance(src, str):
        try:
            src = json.loads(src)
        except ValueError:
            src = None
    return src


def has_outside_data(m, old_rule=False):
    """messageHasOutsideData for a saved message (the shape GET session gives); old_rule: the rule before #1039/#1040
    (any non-empty sources object), kept to show what the fix changes."""
    if not isinstance(m, dict):
        return False
    src = _sources(m)
    if m.get("role") == "assistant" and (_non_empty(src) if old_rule else sources_read(src)):
        return True
    if m.get("webTask") or m.get("web_task"):
        return True
    return m.get("role") == "user" and bool(m.get("image") or m.get("imageName"))


def items(kit, lang):
    p = os.path.join(K.build_dir(kit), "public", lang, "marks-v1.json")
    return K.load_json(p)["items"] if os.path.exists(p) else []


def upload_all(api, ws, lang, kit, names):
    ids = {}
    for name in names:
        fn = name + ".txt"
        ids[name] = api.upload(ws, fn, K.doc_text(kit, "public", lang, fn))
    pending, deadline = dict(ids), time.time() + 1800
    while pending and time.time() < deadline:
        for name, doc_id in list(pending.items()):
            st = str(api.call("GET", "/api/v1/documents/%s/documents/%s/status" % (ws, doc_id)).get("status", "")).lower()
            if "indexed" in st or "failed" in st or "error" in st:
                del pending[name]
        time.sleep(3)
    if pending:
        raise RuntimeError("documents not read in 30 minutes: %s" % ", ".join(pending))


def run_item(api, a, lang, it):
    ws = api.call("POST", "/api/v1/workspaces/", {"name": "StarkEval-1 marks %s %s %s" % (lang, it["id"], a.config)})["id"]
    chat, turns = None, []
    for t in it["turns"]:
        if t.get("upload"):
            upload_all(api, ws, lang, a.kit, t["upload"])
        body = {"workspace_id": ws, "message": t["text"], "stream": False, "model": a.model, "language": lang,
                "use_web_search": bool(t.get("web"))}
        if chat:
            body["chat_id"] = chat
        r = api.call("POST", "/api/v1/chat/", body)
        chat = r.get("chat_id") or chat
        msgs = api.call("GET", "/api/v1/chat/session/%s" % chat).get("messages", [])
        answer = r.get("response", "")
        last = [m for m in msgs if m.get("role") == "assistant"][-1:]
        src = last[0].get("sources") if last else None
        if isinstance(src, str):
            try:
                src = json.loads(src)
            except ValueError:
                pass
        turns.append({"mark": any(has_outside_data(m) for m in msgs),
                      "mark_old_rule": any(has_outside_data(m, old_rule=True) for m in msgs), "answer": answer[:2000],
                      "source_keys": sorted(src) if isinstance(src, dict) else None,
                      "must_contain": [any(S_contains(answer, alt) for alt in g) for g in t.get("must_contain", [])]})
    want = it["expect_mark"]
    return {"turns": turns, "marks": [x["mark"] for x in turns], "expect_mark": want,
            "pass": [x["mark"] for x in turns] == want}


def S_contains(text, needle):
    try:
        import score_core as S
    except ImportError:   # the public copy of the kit in the repository has no scorer: plain case-free search
        return " ".join(needle.casefold().split()) in " ".join(text.casefold().split())
    return S.contains(S.norm(text), needle)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api")
    ap.add_argument("--secret-env", default="STARKLLM_EVAL_SECRET")
    ap.add_argument("--model")
    ap.add_argument("--kit", default=K.KIT_ROOT)
    ap.add_argument("--langs", default="de,en,fa")
    ap.add_argument("--config", default="base")
    ap.add_argument("--supports", default="")
    ap.add_argument("--network", action="store_true", help="the engine may search the web (k02)")
    ap.add_argument("--out")
    ap.add_argument("--budget-minutes", type=float, default=0,
                    help="start no new item after this many minutes (one lock piece); run again with the same --out to go on")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    supports = {x.strip() for x in a.supports.split(",") if x.strip()}
    todo = [(lang, it) for lang in a.langs.split(",") if lang for it in items(a.kit, lang)]

    def why_skip(it):
        if it.get("requires") and it["requires"] not in supports:
            return "requires " + it["requires"]
        if it.get("needs_network") and not a.network:
            return "needs the internet (--network)"
        return ""
    if a.dry_run:
        for lang, it in todo:
            print("%s %s%s" % (lang, it["id"], " skipped: " + why_skip(it) if why_skip(it) else ""))
            if why_skip(it):
                continue
            print("  POST /api/v1/workspaces/")
            for n, t in enumerate(it["turns"], 1):
                for d in t.get("upload", []):
                    print("  upload %s (%d chars)" % (d, len(K.doc_text(a.kit, "public", lang, d + ".txt") or "")))
                print("  turn %d: POST /api/v1/chat/ web=%s, then GET the session; mark wanted: %s" % (
                    n, bool(t.get("web")), it["expect_mark"][n - 1]))
        print("dry run: %d items, nothing sent" % len(todo))
        return 0
    if not (a.api and a.model and a.out):
        sys.exit("--api, --model and --out are needed (or --dry-run)")
    secret = os.environ.get(a.secret_env, "")
    if not secret:
        sys.exit("set the engine's secret in %s first" % a.secret_env)
    from run_app import Api  # noqa: E402
    api = Api(a.api, secret)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    if os.path.exists(a.out):   # go on where an earlier piece stopped: an item with a row (not an error) is done
        with open(a.out, encoding="utf-8") as f:
            done = {(r["lang"], r["id"]) for r in map(json.loads, filter(str.strip, f)) if not r.get("err")}
        todo = [(lang, it) for lang, it in todo if (lang, it["id"]) not in done]
    tot, started, left = {}, time.time(), 0
    with open(a.out, "a", encoding="utf-8") as out:
        for lang, it in todo:
            if a.budget_minutes and time.time() - started > a.budget_minutes * 60:
                left += 1
                continue
            row = {"lang": lang, "id": it["id"], "set": "marks-v1", "model": a.model, "config": a.config,
                   "run_date": dt.date.today().isoformat(), "err": ""}
            t0 = time.time()
            if why_skip(it):
                row["skipped"] = why_skip(it)
            else:
                try:
                    row.update(run_item(api, a, lang, it))
                except ERRORS as e:
                    row["err"] = str(e)[:200]
            row["total"] = round(time.time() - t0, 1)
            out.write(json.dumps(row, ensure_ascii=True) + "\n")
            out.flush()
            t = tot.setdefault(lang, {"items": 0, "pass": 0, "err": 0, "skipped": 0})
            t["items"] += 1
            t["pass"] += 1 if row.get("pass") else 0
            t["err"] += 1 if row["err"] else 0
            t["skipped"] += 1 if row.get("skipped") else 0
            print("%s %s %s" % (lang, it["id"], "skipped (%s)" % row["skipped"] if row.get("skipped") else
                  ("ERR " + row["err"] if row["err"] else "marks %s, wanted %s" % (row["marks"], row["expect_mark"]))),
                  flush=True)
    for lang, t in sorted(tot.items()):
        print("%s marks: %d items, %d pass, %d err, %d skipped" % (lang, t["items"], t["pass"], t["err"], t["skipped"]))
    if left:
        print("BUDGET: %d items left; run again with the same --out to go on" % left)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
