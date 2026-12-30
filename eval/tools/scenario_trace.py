"""The scenario questions with a trace, for the A/A of the scenario run (why two engine starts give other answers).

Run from the scenario kit's backend folder (it imports scenarios.run). Like scenarios/run.py it makes a workspace,
uploads the letters, waits until they are read and asks the questions of --only; on top it keeps
  - the order and time of every upload and of its "indexed";
  - every piece of the search index without its text (eval/tools/chunk_dump.py in the engine container), right after
    the letters are read, after a pause and after the questions;
  - the dates of the document home right after reading, after --pause seconds, after the questions, and after a
    restart of the engine (does a missing date come back by itself, or only after a restart?);
  - per answer the passages it was given (X-Eval-Retrieved of the eval build).
--sequential uploads one letter and waits until it is read before the next one (the scenario run uploads all first).
--quick (for the 3-seed gate) keeps only the answers and their passages: no pause, no index dumps, no restart.
--seed is the label of the engine's seed (STARKLLM_EVAL_SEED), written into the report.
--cold unloads the chat model from Ollama before every question (keep_alive 0, then waits until /api/ps no longer lists
it), so no answer starts from what an earlier request left in Ollama's prompt cache (A/A 3: warm against cold cache).

Output: --out (the report of scenarios/run.py with the trace added).
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, os.getcwd())
from scenarios.run import EXPECTED_DATES, QUESTIONS, Api, check  # noqa: E402

HERE = Path(__file__).resolve().parent


def home(api):
    h = api.call("GET", "/api/v1/dashboard/home")
    dates = sorted(f"{d.get('date')} {d.get('filename')} ({d.get('kind')}, {d.get('amount')})" for d in h.get("dates", []))
    shown = {(d.get("filename"), d.get("date")) for d in h.get("dates", [])}
    return {"at": time.strftime("%H:%M:%S"), "today": h.get("today"), "dates": dates,
            "missing": [f"{d} {f}" for f, d in EXPECTED_DATES if (f, d) not in shown]}


def dump(container="engine"):
    try:
        subprocess.run(["docker", "cp", str(HERE / "chunk_dump.py"), f"{container}:/tmp/chunk_dump.py"], check=True)
        r = subprocess.run(["docker", "exec", container, "python", "/tmp/chunk_dump.py"], check=True,
                           capture_output=True, text=True, timeout=600)
        return json.loads(r.stdout)
    except Exception as e:  # the trace may not cost the run
        return {"error": f"{type(e).__name__}: {e}"[:300]}


def wait_read(api, ws_id, pending, report, t_start):
    deadline = time.time() + 1800
    while pending and time.time() < deadline:
        for name, doc_id in list(pending.items()):
            s = api.call("GET", f"/api/v1/documents/{ws_id}/documents/{doc_id}/status")
            status = str(s.get("status", "")).lower()
            if "indexed" in status or "failed" in status or "error" in status:
                report["documents"].append({"file": name, "status": status, "done_s": round(time.time() - t_start, 1),
                                            "error": s.get("error_message") or s.get("error")})
                del pending[name]
        time.sleep(1)
    for name in pending:
        report["documents"].append({"file": name, "status": "timeout"})


def chat(api, body):
    """POST /api/v1/chat/ with the header of the eval build."""
    req = urllib.request.Request(api.base + "/api/v1/chat/", data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {api.token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        retrieved = r.headers.get("X-Eval-Retrieved")
        data = json.loads(r.read().decode() or "{}")
    return data, json.loads(urllib.parse.unquote(retrieved)) if retrieved else None


def unload(ollama, model, timeout=120):
    """Ollama drops the model and its prompt cache now; True once /api/ps no longer lists it."""
    req = urllib.request.Request(ollama + "/api/generate", data=json.dumps({"model": model, "keep_alive": 0}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    urllib.request.urlopen(req, timeout=60).read()
    end = time.time() + timeout
    while time.time() < end:
        ps = json.loads(urllib.request.urlopen(ollama + "/api/ps", timeout=10).read() or b"{}")
        if not any((m.get("name") or m.get("model") or "").split(":latest")[0] == model.split(":latest")[0]
                   for m in ps.get("models") or []):
            return True
        time.sleep(1)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", default="http://127.0.0.1:8000")
    ap.add_argument("--secret", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--docs", required=True)
    ap.add_argument("--only", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sequential", action="store_true")
    ap.add_argument("--pause", type=int, default=120)
    ap.add_argument("--no-fresh", action="store_true",
                    help="send fresh_document_ids: [] as the desktop page does (no upload shown in the chat)")
    ap.add_argument("--cold", action="store_true", help="unload the chat model before every question (cold cache)")
    ap.add_argument("--ollama", default="http://127.0.0.1:11434")
    ap.add_argument("--repeat", default="",
                    help="after the questions, these question ids again, each in a new chat, in this order")
    ap.add_argument("--quick", action="store_true", help="answers and passages only: no pause, dumps or restart")
    ap.add_argument("--seed", default="", help="label of the engine's seed, written into the report")
    a = ap.parse_args()
    if a.quick:
        a.pause = 0
    api = Api(a.api, a.secret)
    report = {"model": a.model, "seed": a.seed, "sequential": a.sequential, "cold": a.cold, "unload_failed": 0, "started": time.strftime("%Y-%m-%d %H:%M:%S"),
              "uploads": [], "documents": [], "home": {}, "chunks": {}, "answers": []}
    out = Path(a.out)

    def save():
        out.write_text(json.dumps(report, ensure_ascii=False, indent=1))

    ws_id = api.call("POST", "/api/v1/workspaces/", {"name": "Scenarios trace"})["id"]
    t0 = time.time()
    pending = {}
    for f in sorted(Path(a.docs).iterdir()):
        r = api.upload(ws_id, f)
        doc_id = r.get("id") or r.get("document_id") or (r.get("document") or {}).get("id")
        report["uploads"].append({"file": f.name, "id": doc_id, "at_s": round(time.time() - t0, 1)})
        pending[f.name] = doc_id
        if a.sequential:
            wait_read(api, ws_id, pending, report, t0)
    wait_read(api, ws_id, pending, report, t0)
    report["home"]["read"] = home(api)
    if not a.quick:
        report["chunks"]["read"] = dump()
        save()
        time.sleep(a.pause)
        report["home"]["pause"] = home(api)
        report["chunks"]["pause"] = dump()
    save()

    def ask(q, chat_id):
        body = {"workspace_id": ws_id, "message": q["q"], "stream": False, "model": a.model}
        if chat_id:
            body["chat_id"] = chat_id
        if a.no_fresh:
            body["fresh_document_ids"] = []
        if a.cold:
            try:
                ok = unload(a.ollama, a.model)
            except Exception as e:
                print(f"unload: {e}", flush=True)
                ok = False
            report["unload_failed"] += 0 if ok else 1
        t = time.time()
        try:
            r, retrieved = chat(api, body)
            answer, chat_id = r.get("response", ""), r.get("chat_id")
        except Exception as e:
            answer, chat_id, retrieved = f"ERROR {e}", None, None
        seconds = round(time.time() - t)
        sources, warnings = [], []
        if chat_id:
            msgs = api.call("GET", f"/api/v1/chat/session/{chat_id}").get("messages", [])
            last = [m for m in msgs if m.get("role") == "assistant"][-1:]
            if last and last[0].get("sources"):
                try:
                    src = json.loads(last[0]["sources"]) if isinstance(last[0]["sources"], str) else last[0]["sources"]
                    sources = list(src.get("ws", [])) + list(src.get("kb", []))
                    warnings = list(src.get("warnings") or [])
                except (ValueError, AttributeError):
                    pass
        failed, notes = check(q, answer, sources, warnings)
        print(f"{'PASS' if not failed else 'FAIL'} {seconds:4}s {q['id']}", flush=True)
        return ({"id": q["id"], "q": q["q"], "answer": answer, "sources": sources, "warnings": warnings,
                 "retrieved": retrieved, "seconds": seconds, "at": time.strftime("%H:%M:%S"), "ok": not failed,
                 "failed": failed, "notes": notes}, chat_id)

    only = set(a.only.split(","))
    chats = {}
    for q in QUESTIONS:
        if q["id"] not in only and q.get("after") not in only:
            continue
        row, chats[q["id"]] = ask(q, chats.get(q.get("after")))
        report["answers"].append(row)
        save()
    # the same questions again in new chats: equal answers with equal passages, or not (the model's own repeatability)
    by_id = {q["id"]: q for q in QUESTIONS}
    report["repeat"] = []
    for qid in [x for x in a.repeat.split(",") if x in by_id]:
        report["repeat"].append(ask(by_id[qid], None)[0])
        save()

    report["home"]["questions"] = home(api)
    save()
    if a.quick:
        return
    report["chunks"]["questions"] = dump()
    save()
    # the same engine started again (its data stays in the container): a date the home missed, back or not?
    subprocess.run(["docker", "restart", "engine"], check=True)
    for _ in range(120):
        try:
            urllib.request.urlopen(a.api + "/health", timeout=5)
            break
        except Exception:
            time.sleep(3)
    report["home"]["restart"] = home(Api(a.api, a.secret))
    save()
    for k, h in report["home"].items():
        print(f"home {k:9} {len(h['dates'])} dates, missing {h['missing']}", flush=True)


if __name__ == "__main__":
    main()
