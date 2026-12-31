"""A request waits for the database while another connection writes to it, as long as one write may take on a slow disk:
it does not fail with "database is locked" after SQLite's own 5 seconds (app/db/session.py). Seen in CI, in the test of
backup and restore in the app: the background reading of the documents wrote while a request looked up its user."""
import os
import subprocess
import sys

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

APP = r'''
import sqlite3, threading, time
from sqlalchemy import text
from app.db.session import engine, side_session, SessionLocal

with engine.begin() as c:
    c.execute(text("create table t (x)"))
    c.execute(text("insert into t values (1)"))
engine.dispose()
writer = sqlite3.connect(engine.url.database, isolation_level=None, check_same_thread=False)
writer.execute("BEGIN EXCLUSIVE")                      # a write that takes longer than 5 seconds
threading.Timer(6.5, lambda: writer.execute("COMMIT")).start()
got = {}

def read(name, make):
    try:
        with make() as db:
            got[name] = db.execute(text("select x from t")).scalar()
    except Exception as e:
        got[name] = repr(e)

start = time.time()
readers = [threading.Thread(target=read, args=(n, m)) for n, m in (("pooled", SessionLocal), ("side", side_session))]
for r in readers:
    r.start()
for r in readers:
    r.join()
print("GOT", got, "AFTER", round(time.time() - start, 1))
'''


def test_a_request_waits_for_a_long_write_instead_of_failing(tmp_path):
    env = {**os.environ, "PYTHONPATH": BACKEND, "SQLITE_URL": f"sqlite:///{tmp_path / 'db.sqlite'}"}
    r = subprocess.run([sys.executable, "-c", APP], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120)
    assert "GOT {" in r.stdout, r.stdout + r.stderr[-3000:]
    got = r.stdout.split("GOT ", 1)[1]
    assert "'pooled': 1" in got and "'side': 1" in got, got
    assert float(got.rsplit("AFTER ", 1)[1]) >= 6, "both waited for the write to end"
