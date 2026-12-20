"""How long does a user wait for the first word, and what do they see? The real chat of the engine, as the app asks.

    python run.py --models qwen3:4b,qwen3:4b-instruct [--api http://127.0.0.1:8000] [--out results.jsonl]

Needs a running engine whose OLLAMA_BASE_URL is http://127.0.0.1:11435. This program listens there, hands everything on
to Ollama (11434) and notes what the engine sends ("think", options) and what the model really writes, before the
engine's filter. Use a fresh engine, never the one of a user, with an account "measure" (python -m app.create_account);
its password is read from the variable MEASURE_PASSWORD. Three short questions (English, German, Persian). No packages.
The workflow "Model names" runs it by hand.
"""
import argparse
import http.server
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

OLLAMA = "http://127.0.0.1:11434"
ASK = {
    "en": "What is the capital of Japan? One sentence, please.",
    "de": "Schreibe zwei Sätze an meine Nachbarin: Danke fürs Blumengießen.",
    "fa": "\u067e\u0627\u06cc\u062a\u062e\u062a \u0698\u0627\u067e\u0646 \u06a9\u062c\u0627\u0633\u062a\u061f \u0644\u0637\u0641\u0627\u064b \u0628\u0627 \u06cc\u06a9 \u062c\u0645\u0644\u0647 \u062c\u0648\u0627\u0628 \u0628\u062f\u0647.",
}
calls = []  # what went to /api/chat since the question was asked


class Between(http.server.BaseHTTPRequestHandler):
    """Hands a request on to Ollama and keeps a copy of the chat requests and answers."""
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def _hand_on(self, body=None):
        note = None
        if self.path == "/api/chat" and body:
            sent = json.loads(body)
            note = {"think": sent.get("think"), "options": sent.get("options"), "messages": len(sent["messages"]),
                    "last": sent["messages"][-1]["role"], "_messages": sent["messages"], "raw": "", "thinking": ""}
            calls.append(note)
        req = urllib.request.Request(OLLAMA + self.path, data=body, method=self.command,
                                     headers={"Content-Type": self.headers.get("Content-Type", "application/json")})
        try:
            answer = urllib.request.urlopen(req, timeout=1800)
        except urllib.error.HTTPError as e:
            answer = e
        self.send_response(answer.status)
        self.send_header("Content-Type", answer.headers.get("Content-Type", "application/json"))
        self.end_headers()
        try:
            for line in answer:
                if note is not None:
                    try:
                        d = json.loads(line)
                        note["raw"] += (d.get("message") or {}).get("content") or ""
                        note["thinking"] += (d.get("message") or {}).get("thinking") or ""
                        if d.get("done"):
                            note.update(tokens=d.get("eval_count"), prompt=d.get("prompt_eval_count"), done=d.get("done_reason"))
                    except ValueError:
                        pass
                self.wfile.write(line)
                self.wfile.flush()
        except OSError:
            pass  # the engine ended the connection

    def do_GET(self):
        self._hand_on()

    do_HEAD = do_GET

    def do_POST(self):
        self._hand_on(self.rfile.read(int(self.headers.get("Content-Length") or 0)))


def call(api, path, body=None, token=None, form=False, stream=False):
    data = None if body is None else (urllib.parse.urlencode(body) if form else json.dumps(body)).encode()
    head = {"Content-Type": "application/x-www-form-urlencoded" if form else "application/json"}
    if token:
        head["Authorization"] = f"Bearer {token}"
    r = urllib.request.urlopen(urllib.request.Request(api + path, data=data, headers=head), timeout=1800)
    return r if stream else json.loads(r.read())


def ask(api, token, workspace, model, lang):
    calls.clear()
    body = {"workspace_id": workspace, "message": ASK[lang], "stream": True, "model": model, "language": lang,
            "today": time.strftime("%Y-%m-%d"), "stream_status": True}
    began, first, text, notes = time.time(), None, "", []
    row = {"model": model, "lang": lang}
    try:
        r = call(api, "/api/v1/chat/", body, token, stream=True)
        raw = b""
        while True:
            piece = r.read1(4096)
            if not piece:
                break
            raw += piece
            seen = raw.decode("utf-8", "ignore")
            notes = re.findall("\x1e(.*?)\x1e", seen)
            text = re.sub("\x1e.*?(\x1e|$)", "", seen)
            if first is None and text.strip():
                first = time.time() - began
    except urllib.error.HTTPError as e:
        row["error"] = f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:300]}"
    row.update(first_word_s=first and round(first, 1), total_s=round(time.time() - began, 1), seen=text, notes=notes,
               sent=[dict(c) for c in calls])
    return row


NOW = ("Considering the limited time by the user, I have to give the solution based on the thinking directly now.")  # Qwen


def early_ends(sent, model):
    """The engine's last request once more with a thought that is already over: how much does the model still think, and
    does the answer stay good? "fixed": a thought of one sentence; "start": the first 600 characters of its own."""
    out = {}
    for name, thought in (("fixed", "The question is clear."), ("start", (sent["thinking"] or sent["raw"])[:600])):
        body = {"model": model, "messages": sent["_messages"] + [{"role": "assistant", "content": "", "thinking": f"{thought}\n\n{NOW}\n"}],
                "stream": False, "think": True, "options": {**(sent["options"] or {}), "num_predict": 600}}
        began = time.time()
        try:
            d = call(OLLAMA, "/api/chat", body)
            out[name] = {"answer": d["message"].get("content"), "thinking": len(d["message"].get("thinking") or ""),
                         "tokens": d.get("eval_count"), "s": round(time.time() - began, 1)}
        except urllib.error.HTTPError as e:
            out[name] = {"error": e.read().decode("utf-8", "replace")[:200]}
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--models", required=True)
    a.add_argument("--api", default="http://127.0.0.1:8000")
    a.add_argument("--out", default="first-answer.jsonl")
    args = a.parse_args()
    threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 11435), Between).serve_forever, daemon=True).start()
    account = {"username": "measure", "password": os.environ["MEASURE_PASSWORD"]}
    token = call(args.api, "/api/v1/auth/login", account, form=True)["access_token"]
    spaces = call(args.api, "/api/v1/workspaces/", token=token)
    workspace = (spaces[0] if spaces else call(args.api, "/api/v1/workspaces/", {"name": "measure"}, token))["id"]
    with open(args.out, "a", encoding="utf-8", newline="\n") as f:
        for model in args.models.split(","):
            call(OLLAMA, "/api/generate", {"model": model, "stream": False})  # loads it: no load time in what follows
            for lang in ASK:
                row = ask(args.api, token, workspace, model, lang)
                if row["sent"] and (row["sent"][-1]["thinking"] or "</think>" in row["sent"][-1]["raw"]):
                    row["early"] = early_ends(row["sent"][-1], model)
                    print(json.dumps(row["early"], ensure_ascii=False, indent=1), flush=True)
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
                print(f"\n== {model} {lang}: first word after {row['first_word_s']} s, all after {row['total_s']} s "
                      f"{row.get('error', '')}\n   the user sees: {row['seen'][:600]!r}\n   notes: {row['notes']}", flush=True)
                for c in row["sent"]:
                    print(f"   sent think={c['think']} options={c['options']} messages={c['messages']} last={c['last']}; "
                          f"model wrote {c.get('tokens')} tokens, ended with {c.get('done')}: {c['raw'][:160]!r} ... {c['raw'][-160:]!r}", flush=True)


if __name__ == "__main__":
    main()
