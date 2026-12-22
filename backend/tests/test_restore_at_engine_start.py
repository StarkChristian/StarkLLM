"""An encrypted backup is put in place when the engine starts the way the desktop app starts it (serve_native.py): the
engine prepares the database first, and on Windows a file that is still open cannot be moved (WinError 32)."""
import os
import subprocess
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]

FIRST = """
import sqlite3, sys
import serve_native
serve_native.prepare_database()
from app.services import backup_service as bk
from app.core.chroma_store import open_chroma
paths = bk.default_paths()
open_chroma(paths.chroma).get_or_create_collection("user_1_workspace_1").add(ids=["a"], documents=["one"], embeddings=[[0.1, 0.2]])
def mark(name):
    con = sqlite3.connect(paths.database)
    con.execute("create table if not exists marker (name text)"); con.execute("delete from marker")
    con.execute("insert into marker values (?)", (name,)); con.commit(); con.close()
mark("from the backup")
bk.create_backup("copy.starkbackup", "correct horse battery staple",
                 kdf=dict(time_cost=1, memory_kib=64, parallelism=1))
mark("made later")
bk.stage_restore("copy.starkbackup", "correct horse battery staple")
assert bk.pending_restore()
"""

NEXT_START = """
import sqlite3
import serve_native
serve_native.prepare_database()
import app.main
from app.services import backup_service as bk
con = sqlite3.connect(bk.default_paths().database)
print("pending:", bk.pending_restore(), "data:", con.execute("select name from marker").fetchone()[0])
"""


def _run(code, folder):
    env = {k: v for k, v in os.environ.items() if k not in ("SQLITE_URL", "UPLOAD_DIR", "CHROMA_PERSIST_DIRECTORY")}
    env.update(PYTHONPATH=str(BACKEND_DIR), PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-c", code], cwd=folder, env=env, capture_output=True, text=True, encoding="utf-8",
                       timeout=300)
    assert r.returncode == 0, r.stderr[-3000:]
    return r.stdout + r.stderr


def test_a_waiting_restore_is_finished_by_the_next_start(tmp_path):
    (tmp_path / "data").mkdir()
    _run(FIRST, tmp_path)
    out = _run(NEXT_START, tmp_path)
    assert "pending: False data: from the backup" in out, out[-3000:]


def test_preparing_the_database_leaves_no_connection_open(tmp_path):
    (tmp_path / "data").mkdir()
    out = _run("import serve_native; serve_native.prepare_database()\n"
               "from app.db.session import engine; print('open:', engine.pool.checkedin() + engine.pool.checkedout())", tmp_path)
    assert "open: 0" in out, out[-3000:]
