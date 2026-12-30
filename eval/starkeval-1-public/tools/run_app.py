#!/usr/bin/env python3
"""StarkEval-1 in-app runner: asks the kit's questions through a running StarkLLM engine (not the raw model).

    python -I tools/run_app.py --api http://127.0.0.1:18000 --secret-env STARKLLM_EVAL_SECRET --model qwen3:4b-instruct \
        --langs de,fa,en --split dev --config base --out runs/q4-base.jsonl

Per language it makes one workspace with every written public document of that language (doc_NN.txt), waits until
all are read, then asks each bank question in a new chat (a follow-up question goes into the chat of the question it
follows). Rows have the format of run_ollama.py answer, so tools/score.py scores them unchanged; extra fields:
config (the label of the engine's switches, given by the caller), warnings and sources of the answer.

Resumable: (lang, id) already in --out is skipped; the workspace ids are kept in <out>.ws.json and reused.
--part K/N asks only part K of N (tools/parts.py); every row records the part and the CPU model it ran on.
--cold unloads the chat model before every question (an empty prompt cache: the same question and seed then give the
same answer again); --seed is the label of the engine's seed (STARKLLM_EVAL_SEED), written into every row.
Only the standard library; the hidden split is never used here (public documents and dev/train questions only).
The engine's secret is read from an environment variable and never printed.
"""
import argparse
import datetime as dt
import hashlib
import hmac
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kitlib as K  # noqa: E402
import parts as P  # noqa: E402


class Api:
    """Signs in like the desktop app (same as backend/scenarios/run.py of the StarkLLM repository)."""

    def __init__(self, base, secret):
        self.base, self.token = base.rstrip("/"), None
        path = "/api/v1/auth/desktop-session"
        self.token = self.call("POST", path, headers=self._app_headers(secret, "POST", path))["access_token"]

    def _app_headers(self, secret, method, path):
        challenge = os.urandom(32).hex()
        nonce = self.call("POST", "/api/v1/engine/proof", {"challenge": challenge})["nonce"]
        text = "\n".join(("starkllm-app-request-v1", method, path, challenge, nonce, hashlib.sha256(b"").hexdigest()))
        return {"X-StarkLLM-App": "%s.%s.%s" % (challenge, nonce,
                                                 hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest())}

    def call(self, method, path, body=None, headers=None, raw=None, content_type=None, timeout=900):
        h = dict(headers or {})
        if self.token and "Authorization" not in h:
            h["Authorization"] = "Bearer " + self.token
        data = raw
        if body is not None:
            data = json.dumps(body).encode()
            h["Content-Type"] = "application/json"
        elif content_type:
            h["Content-Type"] = content_type
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=h)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                self.last_headers = dict(r.headers)
                t = r.read().decode()
                return json.loads(t) if t else None
        except urllib.error.HTTPError as e:
            raise RuntimeError("%s %s: %d %s" % (method, path, e.code, e.read().decode()[:300])) from None

    def upload(self, ws_id, name, text):
        b = uuid.uuid4().hex
        body = ("--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\n"
                "Content-Type: text/plain\r\n\r\n" % (b, name)).encode() + text.encode("utf-8") + ("\r\n--%s--\r\n" % b).encode()
        r = self.call("POST", "/api/v1/documents/%s/upload" % ws_id, raw=body,
                      content_type="multipart/form-data; boundary=" + b)
        return r.get("id") or r.get("document_id") or (r.get("document") or {}).get("id")


def make_workspace(api, kit, lang, files, label):
    ws = api.call("POST", "/api/v1/workspaces/", {"name": "StarkEval-1 %s %s" % (lang, label)})["id"]
    pending = {}
    for fn in files:
        pending[fn] = api.upload(ws, fn, K.doc_text(kit, "public", lang, fn))
    bad, deadline = [], time.time() + 3600
    while pending and time.time() < deadline:
        for fn, doc_id in list(pending.items()):
            st = str(api.call("GET", "/api/v1/documents/%s/documents/%s/status" % (ws, doc_id)).get("status", "")).lower()
            if "indexed" in st or "failed" in st or "error" in st:
                if "indexed" not in st:
                    bad.append(fn)
                del pending[fn]
        time.sleep(3)
    bad += list(pending)
    print("%s: workspace with %d documents, not read: %s" % (lang, len(files), bad or "none"), flush=True)
    return ws


def retrieved(api):
    """The passages the answer was given (eval build of the engine, header X-Eval-Retrieved), or None."""
    h = {k.lower(): v for k, v in (getattr(api, "last_headers", None) or {}).items()}
    if "x-eval-retrieved" not in h:
        return None
    try:
        return json.loads(urllib.parse.unquote(h["x-eval-retrieved"]))
    except ValueError:
        return None


def answer_meta(api, chat_id):
    msgs = api.call("GET", "/api/v1/chat/session/%s" % chat_id).get("messages", [])
    last = [m for m in msgs if m.get("role") == "assistant"][-1:]
    if not last or not last[0].get("sources"):
        return [], []
    src = last[0]["sources"]
    try:
        src = json.loads(src) if isinstance(src, str) else src
        return list(src.get("ws", [])) + list(src.get("kb", [])), list(src.get("warnings") or [])
    except (ValueError, AttributeError):
        return [], []


def loaded_models(ollama):
    """Chat models Ollama has loaded now (/api/ps), embedding models left out."""
    with urllib.request.urlopen(ollama.rstrip("/") + "/api/ps", timeout=10) as r:
        names = [m.get("name") or m.get("model") or "" for m in json.loads(r.read().decode()).get("models", [])]
    return sorted(n for n in names if "embed" not in n.lower() and "bge-" not in n.lower())


def unload(ollama, model, timeout=120):
    """Ollama drops the model and its prompt cache now; True once /api/ps no longer lists it."""
    req = urllib.request.Request(ollama.rstrip("/") + "/api/generate", method="POST",
                                 data=json.dumps({"model": model, "keep_alive": 0}).encode(),
                                 headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=60).read()
    want = model if ":" in model else model + ":latest"
    end = time.time() + timeout
    while time.time() < end:
        if want not in loaded_models(ollama):
            return True
        time.sleep(1)
    return False


def model_gate(ollama, model):
    """None when exactly the wanted model is loaded, else why not (the answer was made by another model)."""
    want = model if ":" in model else model + ":latest"
    got = loaded_models(ollama)
    return None if got == [want] else "wanted %s, Ollama has %s loaded" % (want, got or "nothing")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--api", required=True, help="engine base URL, e.g. http://127.0.0.1:18000")
    ap.add_argument("--secret-env", default="STARKLLM_EVAL_SECRET", help="environment variable holding the engine's SECRET_KEY")
    ap.add_argument("--model", required=True)
    ap.add_argument("--kit", default=K.KIT_ROOT)
    ap.add_argument("--langs", default="de,fa,en")
    ap.add_argument("--split", choices=["dev", "train", "public"], default="dev")
    ap.add_argument("--config", required=True, help="label of the engine switches of this run, e.g. base or B")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--part", default="", help="K/N: only part K of N of each language's questions (follow-ups stay with their question)")
    ap.add_argument("--pause", type=float, default=0.5)
    ap.add_argument("--settle", type=int, default=0, help="seconds to wait after the documents are read (background cards)")
    ap.add_argument("--ollama", default="http://127.0.0.1:11434",
                    help="the Ollama the engine uses; after every answer /api/ps must show exactly --model, else stop")
    ap.add_argument("--no-model-gate", action="store_true", help="only for a model server without /api/ps")
    ap.add_argument("--cold", action="store_true", help="unload the chat model before every question (cold cache)")
    ap.add_argument("--seed", default="", help="label of the engine's seed, written into every row")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    P.parse_part(a.part)
    cpu = P.cpu_model()
    secret = os.environ.get(a.secret_env, "")
    if not secret:
        sys.exit("set the engine's secret in %s first" % a.secret_env)
    api = Api(a.api, secret)
    done = set()
    if os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            done = {(r["lang"], r["id"]) for r in map(json.loads, filter(str.strip, f))}
    wsfile = a.out + ".ws.json"
    wsmap = K.load_json(wsfile) if os.path.exists(wsfile) else {}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    n, run_date = 0, dt.date.today().isoformat()
    with open(a.out, "a", encoding="utf-8") as out:
        for lang in [x for x in a.langs.split(",") if x]:
            files = sorted(fn for fn in K.blueprints(a.kit, lang, ("public",)) if K.doc_text(a.kit, "public", lang, fn))
            _, qs = K.questions(a.kit, lang, ("public",))
            qs = [q for q in qs if a.split == "public" or q.get("split") == a.split]
            qs = P.pick_part(qs, a.part)
            if not [q for q in qs if (lang, q["id"]) not in done]:
                continue
            if lang not in wsmap:
                wsmap[lang] = make_workspace(api, a.kit, lang, files, a.config)
                K.write_json(wsfile, wsmap)
                time.sleep(a.settle)
            chats = {}
            for q in qs:
                if (lang, q["id"]) in done or (a.limit and n >= a.limit):
                    continue
                body = {"workspace_id": wsmap[lang], "message": q["question"], "stream": False, "model": a.model}
                if q.get("followup_of") in chats:
                    body["chat_id"] = chats[q["followup_of"]]
                row = {"lang": lang, "id": q["id"], "set": "bank", "split": q["split"], "model": a.model,
                       "config": a.config, "question": q["question"], "run_date": run_date, "err": "",
                       "part": a.part or "1/1", "cpu": cpu, "seed": a.seed, "cold": a.cold}
                if a.cold:
                    try:
                        row["unload_ok"] = unload(a.ollama, a.model)
                    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                        row["unload_ok"] = False
                t0 = time.time()
                try:
                    r = api.call("POST", "/api/v1/chat/", body)
                    given = retrieved(api)  # before answer_meta makes its own call
                    chats[q["id"]] = r.get("chat_id")
                    sources, warnings = answer_meta(api, r["chat_id"]) if r.get("chat_id") else ([], [])
                    row.update(answer=r.get("response", ""), total=round(time.time() - t0, 1),
                               sources="|".join(map(str, sources)), warnings=warnings, retrieved=given)
                except (RuntimeError, urllib.error.URLError, TimeoutError, OSError) as e:
                    row.update(answer="", total=round(time.time() - t0, 1), err=str(e)[:200])
                if not row["err"] and not a.no_model_gate:
                    why = model_gate(a.ollama, a.model)
                    if why:
                        print("STOP %s %s: %s (answer not written)" % (lang, q["id"], why), flush=True)
                        sys.exit(3)
                    row["model_seen"] = a.model
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                n += 1
                print("%s %s %5.1fs %s" % (lang, q["id"], row["total"], "ERR " + row["err"] if row["err"] else "ok"), flush=True)
                time.sleep(a.pause)
    print("wrote %d answers to %s" % (n, a.out))


if __name__ == "__main__":
    main()
