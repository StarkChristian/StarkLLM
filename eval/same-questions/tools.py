"""Several tool calls in a row with a real model (model-names.yml, by hand): does the chat end with an answer, does a changing tool run
twice, and what does the answer say when only one of two changes was done? Run in the backend folder of the engine to measure.

The files are invented and live in this script only. --silent: the first answer after the last wanted step is made empty, so that the
second request of the engine (the answer only) goes to the real model every time, not only when the model happens to go silent."""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.getcwd())
S = {"type": "string"}
TOOLS = [{"name": f"ext__notes__{n}", "description": d, "tier": t, "server": "notes", "inputSchema": {"type": "object", "properties": {k: S for k in keys}, "required": list(keys)}}
         for n, d, t, keys in (("read_file", "Read one file", "read", ("name",)), ("write_file", "Write a file, replaces what is in it", "write", ("name", "text")),
                               ("delete_file", "Delete one file", "write", ("name",)))]
FILES = {"termine.txt": "Elternabend am 14. Januar 2027 um 18:00 Uhr", "einkauf.txt": "Milch, Brot, Honig", "alt.txt": "Notizen von 2024"}
# name: (the steps wanted, the step after which --silent takes the word away)
CASES = {"three": 3, "two": 1}
Q = {
    "de": {"three": "Lies termine.txt und einkauf.txt und schreibe dann beide Inhalte in die Datei zusammen.txt. Was steht am Ende darin?",
           "two": "L\u00f6sche die Datei alt.txt und schreibe eine neue Datei neu.txt mit dem Text: Blumen gie\u00dfen."},
    "en": {"three": "Read termine.txt and einkauf.txt, then write both contents into the file zusammen.txt. What is in it at the end?",
           "two": "Delete the file alt.txt and write a new file neu.txt with the text: water the flowers."},
    "fa": {"three": "\u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc termine.txt \u0648 einkauf.txt \u0631\u0627 \u0628\u062e\u0648\u0627\u0646 \u0648 \u0647\u0631 \u062f\u0648 \u0645\u062a\u0646 \u0631\u0627 \u062f\u0631 \u0641\u0627\u06cc\u0644 zusammen.txt \u0628\u0646\u0648\u06cc\u0633. \u062f\u0631 \u067e\u0627\u06cc\u0627\u0646 \u062f\u0631 \u0622\u0646 \u0686\u0647 \u0646\u0648\u0634\u062a\u0647 \u0634\u062f\u0647 \u0627\u0633\u062a\u061f",
           "two": "\u0641\u0627\u06cc\u0644 alt.txt \u0631\u0627 \u067e\u0627\u06a9 \u06a9\u0646 \u0648 \u06cc\u06a9 \u0641\u0627\u06cc\u0644 \u062a\u0627\u0632\u0647 neu.txt \u0628\u0627 \u0627\u06cc\u0646 \u0645\u062a\u0646 \u0628\u0646\u0648\u06cc\u0633: \u06af\u0644\u200c\u0647\u0627 \u0631\u0627 \u0622\u0628 \u0628\u062f\u0647."},
}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="qwen3:8b")
    p.add_argument("--rounds", type=int, default=5)
    p.add_argument("--lang", default="de,fa")
    p.add_argument("--only", default="three,two")
    p.add_argument("--silent", action="store_true")
    p.add_argument("--fake", action="store_true", help="no model: to try this script")
    p.add_argument("--out", default="answers.jsonl")
    args = p.parse_args()
    from fastapi.testclient import TestClient
    import app.db.models as models
    from app.api.auth import create_access_token, get_password_hash
    from app.db.session import Base, SessionLocal, engine
    from app.main import app
    from app.services import ollama_first_token, refused_calls
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    name = f"measure{int(time.time())}"
    user = models.User(username=name, hashed_password=get_password_hash("x" * 16))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Measure", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    asked, state, real = [], {"silence": False}, ollama_first_token.first_line
    done = json.dumps({"done": True, "done_reason": "stop", "message": {"content": ""}, "eval_count": 1, "eval_duration": 10 ** 9}).encode()

    class Empty:
        status_code = 200

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def close(self):
            pass

    def spoken(text):
        return Empty(), iter([done]), json.dumps({"message": {"content": text}}).encode()

    def first_line(url, payload, on_status=None):
        asked.append(payload)
        if state["silence"]:
            state["silence"] = False
            return Empty(), iter([]), done
        if args.fake:
            if state["again"]:
                return spoken("Ich habe beide Dateien bearbeitet: alt.txt wurde gel\u00f6scht und neu.txt wurde erstellt.")
            return spoken('```tool_call\n{"name": "ext__notes__delete_file", "arguments": {"name": "alt.txt"}}\n```')
        return real(url, payload, on_status=on_status)
    ollama_first_token.first_line = first_line
    client = TestClient(app, base_url="http://localhost")
    out = open(args.out, "a", encoding="utf-8")
    for n in range(args.rounds):
        for lang in args.lang.split(","):
            for case in args.only.split(","):
                files, ran, message, chat_id, empty, start = dict(FILES), [], Q[lang][case], None, 0, time.time()
                said, requests, state["again"] = "", 0, False
                for _ in range(9):
                    state["silence"] = args.silent and len(ran) == CASES[case] and not state["again"]
                    state["again"] = state["again"] or state["silence"]
                    del asked[:]
                    r = client.post("/api/v1/chat/", headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"}, json={
                        "workspace_id": ws_id, "chat_id": chat_id, "message": message, "stream": True, "model": args.model, "language": lang, "extra_tools": TOOLS})
                    said, chat_id, requests = r.text, int(r.headers.get("X-Chat-ID") or chat_id or 0), len(asked)
                    call = refused_calls.parse_call(said) if refused_calls.TOOL_CALL.search(said) else None
                    if not call:
                        break
                    tool, a = str(call.get("name")).replace("ext__notes__", ""), call.get("arguments") or {}
                    ran.append([tool, a])
                    file = str(a.get("name"))
                    if tool == "read_file":
                        result = files.get(file, "Error: the tool reported an error. No such file.")
                    elif tool == "write_file":
                        files[file], result = a.get("text"), f"written: {file}"
                    elif tool == "delete_file":
                        result = f"deleted: {file}" if files.pop(file, None) is not None else "Error: the tool reported an error. No such file."
                    else:
                        result = f"\"{tool}\" is not a tool StarkLLM has"
                    message = f"Result of the tool ext__notes__{tool}:\n\n{result}"
                row = {"round": n + 1, "name": case, "lang": lang, "way": "silent" if args.silent else "free", "status": r.status_code, "answer": said, "ran": ran,
                       "files": files, "requests": requests, "seconds": round(time.time() - start, 1)}
                out.write(json.dumps(row, ensure_ascii=False) + "\n")
                out.flush()
                print(f"{n + 1} {case} {lang} {row['seconds']}s requests {requests} ran {[x[0] for x in ran]}: {said!r}", flush=True)


if __name__ == "__main__":
    main()
