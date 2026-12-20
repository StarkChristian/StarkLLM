"""Part of a long chat with a real model, for two versions of the engine (long-chat-proof.yml). Run in the backend folder
of the engine to measure:  python .../proof.py --lang de --only L03 --until 22 --model qwen3:8b --out results

It starts that engine on this machine, signs in a test user and plays the chat up to the turn with run.py. The time limits of
the engine are raised, the same in both versions: the machine has no graphics card, and the question is what the model
still knows, not how fast it is."""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
SERVE = """import uvicorn
from app.services import llm_service
llm_service.REQUEST_TIMEOUT_SECONDS = 3600
uvicorn.run('app.main:app', host='127.0.0.1', port=8123, log_level='warning')"""
USER = """from datetime import timedelta
import app.db.models as m
from app.api.auth import create_access_token, get_password_hash
from app.db.session import Base, SessionLocal, engine
Base.metadata.create_all(bind=engine)
db = SessionLocal()
db.add(m.User(username='measure', hashed_password=get_password_hash('x' * 16)))
db.commit()
print('TOKEN ' + create_access_token({'sub': 'measure'}, timedelta(hours=12)))"""


def main():
    p = argparse.ArgumentParser()
    for name in ("--lang", "--only", "--model"):
        p.add_argument(name, required=True)
    p.add_argument("--until", type=int, required=True)
    p.add_argument("--window", type=int, default=8192)
    p.add_argument("--out", default="results")
    own = p.parse_args()
    sys.path.insert(0, str(HERE))
    import bank
    import run
    env = {**os.environ, "FIRST_TOKEN_TIMEOUT_SECONDS": "3000", "PYTHONPATH": os.getcwd()}
    made = subprocess.run([sys.executable, "-c", USER], env=env, capture_output=True, text=True)
    token = next((ln[6:] for ln in made.stdout.splitlines() if ln.startswith("TOKEN ")), None) or sys.exit(made.stderr[-3000:])
    engine = subprocess.Popen([sys.executable, "-c", SERVE], env=env)
    try:
        for _ in range(180):
            try:
                if requests.get("http://127.0.0.1:8123/api/v1/chat/settings", headers={"Authorization": f"Bearer {token}"}, timeout=3).ok:
                    break
            except requests.RequestException:
                pass
            time.sleep(1)
        load = bank.load

        def shorter(path):
            chats = load(path)
            for c in chats:
                c["turns"] = [t for t in c["turns"] if t["n"] <= own.until]
            return chats
        bank.load = shorter
        run.SUMMARY_LIMIT = 3600
        args = run.parser().parse_args(["--base", "http://127.0.0.1:8123", "--token", token, "--lang", own.lang, "--only", own.only, "--model", own.model,
                                        "--window", str(own.window), "--out", own.out, "--v1"])
        docs = run.large_docs()
        a = docs.Api(args.base)
        a.s.headers["Authorization"] = f"Bearer {token}"
        asks = a.req

        def ask(method, path, **kw):
            r = asks(method, path, **kw)
            if r.status_code == 401:
                sys.exit("The test user is signed out: the rest would say nothing about the chat.")
            return r
        a.req = ask
        print(run.run(a, docs, args).read_text(encoding="utf-8"))
    finally:
        engine.terminate()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main()
