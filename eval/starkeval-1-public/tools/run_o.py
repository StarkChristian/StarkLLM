#!/usr/bin/env python3
"""StarkEval-1 runner for line O's sets: research-v1 (deep research) and check-v1 (second check), through a running
StarkLLM engine.

    python -I tools/run_o.py --set research-v1 --api http://127.0.0.1:18000 --model qwen3:4b-instruct \
        --langs de,fa,en --depth quick --config base --out runs/research-q4.jsonl
    python -I tools/run_o.py --set check-v1 --api http://127.0.0.1:18000 --model qwen3:4b-instruct \
        --langs de,fa,en --config base --out runs/check-q4.jsonl

Set files: build/public/<lang>/<set>.json (format in README-o.md). Per language one workspace with every written
public document (as run_app.py). research-v1: one new chat per item, POST /api/v1/research, then GET the state once
a second until done. check-v1: POST /api/v1/check with the item's text and the document_id of its first document (kind own_letter:
also "own_letter": true).
Rows go to --out (one JSON line per item, resumable by (lang, id)); tools/score_o.py scores them.
An item with "requires" (e.g. own_letter) runs only when --supports names it (the engine build has that path);
otherwise its row says "skipped" and score_o.py counts it apart, neither passed nor failed. A later run with
--supports runs the skipped items again.
Only the standard library; public split only; the engine's secret is read from an environment variable, never printed.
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
from run_app import Api, model_gate  # noqa: E402

ERRORS = (RuntimeError, urllib.error.URLError, TimeoutError, OSError)


def items(kit, lang, name, parts=("public",)):
    out = []
    for part in parts:
        p = os.path.join(K.build_dir(kit), part, lang, name + ".json")
        if os.path.exists(p):
            out += [dict(it, _part=part) for it in K.load_json(p)["items"]]
    return out


def workspace(api, kit, lang, label, named=()):
    """Workspace with every public document of the language (blueprint documents and the documents the set's items
    name, such as line O's doc_oNN without a blueprint); returns (ws_id, {doc_NN: document_id})."""
    files = set(fn for fn in K.blueprints(kit, lang, ("public",)) if K.doc_text(kit, "public", lang, fn))
    files |= {n + ".txt" for n in named if K.doc_text(kit, "public", lang, n + ".txt")}
    files = sorted(files)
    ws = api.call("POST", "/api/v1/workspaces/", {"name": "StarkEval-1 O %s %s" % (lang, label)})["id"]
    ids = {fn[:-4] if fn.endswith(".txt") else fn: api.upload(ws, fn, K.doc_text(kit, "public", lang, fn)) for fn in files}
    pending, deadline = dict(ids), time.time() + 3600
    while pending and time.time() < deadline:
        for name, doc_id in list(pending.items()):
            st = str(api.call("GET", "/api/v1/documents/%s/documents/%s/status" % (ws, doc_id)).get("status", "")).lower()
            if "indexed" in st or "failed" in st or "error" in st:
                del pending[name]
        time.sleep(3)
    return ws, ids


def research(api, a, lang, ws, it):
    chat = api.call("POST", "/api/v1/chat/sessions/%s" % ws)["id"]
    body = {"workspace_id": ws, "chat_id": chat, "question": it["question"], "depth": a.depth, "model": a.model,
            "language": lang, "use_knowledge_base": False}
    for _ in range(600):                                 # one run per account: 409 while another is still working
        try:
            run = api.call("POST", "/api/v1/research", body)
            break
        except RuntimeError as e:
            if ": 409 " not in str(e):
                raise
            time.sleep(5)
    else:
        raise RuntimeError("research: another run kept working for 50 minutes")
    deadline = time.time() + a.max_seconds
    while time.time() < deadline:
        st = api.call("GET", "/api/v1/research/%s" % run["id"])
        if st.get("done"):
            return {"state": st.get("state", ""), "report": st.get("report", ""), "statements": st.get("statements") or [],
                    "left_out": st.get("dropped_sentences"), "dropped_notes": st.get("dropped_notes"), "calls": st.get("calls_used"),
                    "seconds": st.get("seconds_used"), "message_id": st.get("message_id")}
        time.sleep(1)
    raise RuntimeError("research: not done after %d s" % a.max_seconds)


def check(api, docs, it):
    doc = docs.get(it["docs"][0]) if it.get("docs") else None
    if doc is None:
        raise RuntimeError("check: document %s is not in the workspace" % (it.get("docs") or ["-"])[0])
    body = {"text": it["text"], "scope": "ws", "document_id": doc}
    if it.get("kind") == "own_letter":                   # "Check my letter": the user's own letter, checked like a draft
        body["own_letter"] = True
    r = api.call("POST", "/api/v1/check", body)
    out = {"hints": r.get("hints") or [], "layer": r.get("layer", "")}
    for key in ("text", "corrected_text", "new_text"):       # a check must never change the text: keep what came back
        if isinstance(r.get(key), str):
            out["text_out"] = r[key]
            break
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", required=True, choices=["research-v1", "check-v1"])
    ap.add_argument("--api", required=True)
    ap.add_argument("--secret-env", default="STARKLLM_EVAL_SECRET")
    ap.add_argument("--model", required=True)
    ap.add_argument("--kit", default=K.KIT_ROOT)
    ap.add_argument("--langs", default="de,fa,en")
    ap.add_argument("--depth", choices=["quick", "thorough"], default="quick")
    ap.add_argument("--max-seconds", type=int, default=3600, help="longest research run before it counts as failed")
    ap.add_argument("--config", required=True)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--no-model-gate", action="store_true")
    ap.add_argument("--supports", default="", help="what the engine build can do, comma list (own_letter)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--budget-minutes", type=float, default=0,
                    help="start no new item after this many minutes (one lock piece); run again with the same --out to go on")
    a = ap.parse_args(argv)
    secret = os.environ.get(a.secret_env, "")
    if not secret:
        sys.exit("set the engine's secret in %s first" % a.secret_env)
    api = Api(a.api, secret)
    supports = {x.strip() for x in a.supports.split(",") if x.strip()}
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            done = {(r["lang"], r["id"]) for r in map(json.loads, filter(str.strip, f)) if not r.get("skipped")}
    wsfile = a.out + ".ws.json"
    wsmap = K.load_json(wsfile) if os.path.exists(wsfile) else {}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    n, run_date, started = 0, dt.date.today().isoformat(), time.time()
    left = 0
    with open(a.out, "a", encoding="utf-8") as out:
        for lang in [x for x in a.langs.split(",") if x]:
            todo = [it for it in items(a.kit, lang, a.set) if (lang, it["id"]) not in done]
            if not todo:
                continue
            if lang not in wsmap:
                named = {d for it in items(a.kit, lang, a.set) for d in it.get("docs", [])}
                ws, docs = workspace(api, a.kit, lang, a.config, named)
                wsmap[lang] = {"ws": ws, "docs": docs}
                K.write_json(wsfile, wsmap)
            ws, docs = wsmap[lang]["ws"], wsmap[lang]["docs"]
            for it in todo:
                if a.limit and n >= a.limit:
                    break
                if a.budget_minutes and time.time() - started > a.budget_minutes * 60:
                    left += 1
                    continue
                row = {"lang": lang, "id": it["id"], "set": a.set, "model": a.model, "config": a.config,
                       "run_date": run_date, "err": ""}
                need = it.get("requires")
                if need and need not in supports:
                    row.update(skipped="requires " + need, total=0.0)
                    out.write(json.dumps(row, ensure_ascii=True) + "\n")
                    out.flush()
                    print("%s %s skipped (requires %s; pass --supports %s on an engine that has it)" % (lang, it["id"], need, need),
                          flush=True)
                    continue
                t0 = time.time()
                try:
                    row.update(research(api, a, lang, ws, it) if a.set == "research-v1" else check(api, docs, it))
                except ERRORS as e:
                    row["err"] = str(e)[:200]
                row["total"] = round(time.time() - t0, 1)
                if not row["err"] and a.set == "research-v1" and not a.no_model_gate:
                    why = model_gate(a.ollama, a.model)
                    if why:
                        print("STOP %s %s: %s (row not written)" % (lang, it["id"], why), flush=True)
                        sys.exit(3)
                out.write(json.dumps(row, ensure_ascii=True) + "\n")   # ASCII only: safe on any console and pipe
                out.flush()
                n += 1
                print("%s %s %6.1fs %s" % (lang, it["id"], row["total"], "ERR " + row["err"] if row["err"] else "ok"),
                      flush=True)
    print("wrote %d rows to %s" % (n, a.out))
    if left:
        print("BUDGET: %d items left; run again with the same --out to go on" % left)
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
