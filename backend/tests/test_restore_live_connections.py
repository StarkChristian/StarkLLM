"""A restore replaces the database while StarkLLM runs. Whoever opened the old file in that moment must not keep using it."""
import io
import os
import platform
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi import UploadFile
from sqlalchemy import create_engine, text

from app.api import backup as api
from app.db import schema as db_schema
from app.db import session as db_session
from app.services import secure_index


def _database(path, word):
    with sqlite3.connect(path) as c:
        c.execute("create table t (word text)")
        c.execute("insert into t values (?)", (word,))
    c.close()


@pytest.mark.skipif(platform.system() == "Windows", reason="Windows refuses to replace an open file (the restore waits for the next start)")
@pytest.mark.parametrize("somebody", [False, True])
def test_after_a_restore_nobody_reads_or_writes_the_replaced_file(tmp_path, monkeypatch, somebody):
    live, new = str(tmp_path / "live.db"), str(tmp_path / "new.db")
    _database(live, "old")
    _database(new, "restored")
    engine = create_engine(f"sqlite:///{live}", connect_args={"check_same_thread": False})
    monkeypatch.setattr(db_session, "engine", engine)
    monkeypatch.setattr(db_schema, "ensure_schema", lambda e: None)
    closed = []
    monkeypatch.setattr(secure_index, "release", lambda: closed.append("index"))
    monkeypatch.setattr(api.backups, "default_paths", lambda: SimpleNamespace(root=str(tmp_path), database=str(tmp_path / "none.db")))
    monkeypatch.setattr(api.backups, "stage_restore", lambda path, passphrase: {})
    monkeypatch.setattr(api.backups, "staged_data_key", lambda: None)
    monkeypatch.setattr(api.backups, "close_vector_stores", lambda under=None: 0)
    monkeypatch.setattr("app.core.chroma_store.open_chroma", lambda path: None)
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    for o, names in ((memory_service, ("chroma_client", "_memory_collection")), (rag_service, ("chroma_client",))):
        for n in names:
            monkeypatch.setattr(o, n, None, raising=False)
    monkeypatch.setattr(memory_service, "refresh", lambda: None)
    monkeypatch.setattr(api, "protection", SimpleNamespace(_state_cache=None, clear_key=lambda: None, set_key=lambda k: None, enabled=False))

    def replace():
        if somebody:                                    # e.g. the folder watcher asks the database in this moment
            with engine.connect() as c:
                assert c.execute(text("select word from t")).scalar() == "old"
        os.replace(new, live)
        return {"applied": True}

    monkeypatch.setattr(api.backups, "apply_pending_restore", replace)
    with engine.connect() as c:
        c.execute(text("select 1"))
    answer = api.restore(file=UploadFile(io.BytesIO(b"x"), filename="x.backup"), passphrase="p", current_user=None)
    assert answer["restored"]
    with engine.begin() as c:
        assert c.execute(text("select word from t")).scalar() == "restored"
        c.execute(text("insert into t values ('later')"))
    with sqlite3.connect(live) as c:
        assert [r[0] for r in c.execute("select word from t")] == ["restored", "later"]
    c.close()
    assert closed == ["index", "index"]                # before and after the replacement
    engine.dispose()
