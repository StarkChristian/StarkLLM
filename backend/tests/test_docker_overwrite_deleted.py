"""The Docker container prepares the database the way the engine without Docker does (app/db/prepare.py): a copy of an
older database first, in the backups folder the desktop app mounts at /app/backups, then the one-time rewrite of deleted
data. A container without that folder makes no copy that would be lost with it, and rewrites nothing."""
import os
import subprocess
import sys
from pathlib import Path

from test_backup_before_schema_upgrade import NEW_TABLE, _backups, _deleted_marker, _old_database, _tables

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent


def _container_start(folder: Path, mounted: bool):
    """What backend/Dockerfile runs before uvicorn, in a folder laid out like /app (data/, backups/)."""
    env = {k: v for k, v in os.environ.items() if k != "SQLITE_URL"}
    env["PYTHONPATH"] = str(BACKEND)
    code = ("import os; from app.db import prepare; os.makedirs('data', exist_ok=True); "
            f"prepare.prepare_database('2.10.1', mounted_backups_only=True, is_mount=lambda p: {mounted})")
    r = subprocess.run([sys.executable, "-c", code], cwd=folder, env=env, capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr[-3000:]
    return r


def test_with_the_backups_folder_the_container_copies_then_overwrites_deleted_data_once(tmp_path):
    from app.db import deleted_data
    db = _old_database(tmp_path)
    _deleted_marker(db, "zz-deleted-in-docker-31")
    r = _container_start(tmp_path, mounted=True)
    copies = _backups(tmp_path)
    assert len(copies) == 1 and b"zz-deleted-in-docker-31" in copies[0].read_bytes(), "the copy came first"
    assert b"zz-deleted-in-docker-31" not in db.read_bytes() and deleted_data.is_done(str(db))
    assert NEW_TABLE in _tables(db), "and the database is up to date"
    assert deleted_data.STEP in r.stdout
    assert deleted_data.STEP not in _container_start(tmp_path, mounted=True).stdout, "once"


def test_without_the_backups_folder_nothing_is_copied_or_rewritten_and_the_update_goes_on(tmp_path):
    from app.db import deleted_data
    db = _old_database(tmp_path)
    _deleted_marker(db, "zz-kept-without-copy-12")
    r = _container_start(tmp_path, mounted=False)
    assert "no backups folder from the computer" in r.stdout
    assert _backups(tmp_path) == [], "no copy inside the container, where it would be lost"
    assert b"zz-kept-without-copy-12" in db.read_bytes() and not deleted_data.is_done(str(db)), "left to a later start"
    assert NEW_TABLE in _tables(db), "the update itself goes on as before"


def test_the_container_runs_it_and_the_desktop_app_mounts_the_backups_folder():
    dockerfile = (BACKEND / "Dockerfile").read_text(encoding="utf-8")
    cmd = next(line for line in dockerfile.splitlines() if line.startswith("CMD "))
    assert "python -m app.db.prepare &&" in cmd and cmd.index("app.db.prepare") < cmd.index("uvicorn")
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "${STARKLLM_BACKUP_DIR:-./backups}:/app/backups" in compose
    engine = (ROOT / "desktop" / "engine.js").read_text(encoding="utf-8")
    assert "STARKLLM_BACKUP_DIR: path.join(path.dirname(paths.data), 'backups')" in engine
    from app.db import prepare
    assert prepare.backups_folder("/app/data/starkllm.db").replace("\\", "/") == "/app/backups"
