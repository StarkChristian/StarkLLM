"""Temporary: a tool of the user in the chat of the engine."""
import json, os, sys, threading, time, http.server
import run
API = "http://127.0.0.1:8000"
TOOL = {"name": "ext__c1ab2cd__list_directory", "description": 'Get a detailed listing of all files and directories in a specified path. (tool of "Files (chosen folders)")', "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", 11435), run.Between).serve_forever, daemon=True).start()
token = run.call(API, "/api/v1/auth/login", {"username": "measure", "password": os.environ["MEASURE_PASSWORD"]}, form=True)["access_token"]
spaces = run.call(API, "/api/v1/workspaces/", token=token)
ws = (spaces[0] if spaces else run.call(API, "/api/v1/workspaces/", {"name": "measure"}, token))["id"]
def chat(model, text, chat_id=None, lang="en"):
    run.calls.clear(); t = time.time()
    r = run.call(API, "/api/v1/chat/", {"workspace_id": ws, "message": text, "stream": False, "model": model, "language": lang, "chat_id": chat_id, "today": time.strftime("%Y-%m-%d"), "extra_tools": [TOOL]}, token)
    print("PROBE", model, "|", text[:60].replace("\n", " "), "|", round(time.time() - t, 1), "s | answer:", repr(r.get("response"))[:420], "| sent:", [(c["think"], c["last"], c.get("tokens"), len(c["thinking"])) for c in run.calls], flush=True)
    return r["chat_id"]
for model in sys.argv[1].split(","):
    run.call(run.OLLAMA, "/api/generate", {"model": model, "stream": False})
    for lang, q, res in (("en", "Which files are in the folder C:\\\\Papers?", "Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt"),
                    ("de", "Welche Dateien sind im Ordner C:\\\\Papiere?", "Result of the tool list_directory:\n\n[FILE] miete.pdf\n[FILE] strom.pdf")):
        try:
            cid = chat(model, q, lang=lang); chat(model, res, cid, lang)
            chat(model, "What is 17 plus 25?" if lang == "en" else "Was ist 17 plus 25?", lang=lang)
        except Exception as e:
            print("PROBE", model, lang, "ERROR", repr(e), getattr(e, "read", lambda: b"")()[:300], flush=True)
