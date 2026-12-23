"""Switching protection on, cut off at the worst moment (simulated), and the rollback when the database is damaged."""
import os
import sqlite3
import threading

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core import crypto
from app.core.chroma_store import open_chroma
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.db.session import Base
from app.services import protection_migration as mig
from app.services.protected_collection import wrap

NAME = "user_1_workspace_1"


class Power(BaseException):
    pass


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "tmp"))
    os.makedirs(settings.UPLOAD_DIR)
    protection.set_directory(str(tmp_path / "protection"))
    protection.clear_key()
    protection.set_key(crypto.new_key())
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    client = open_chroma(str(tmp_path / "chroma"))
    yield type("Env", (), {"tmp": tmp_path, "client": client, "engine": engine, "Session": sessionmaker(bind=engine),
                           "targets": mig.Targets(engine=engine, base=Base, upload_dir=settings.UPLOAD_DIR, chroma_client=client)})
    protection.set_directory(None)
    protection.clear_key()
    protection._state_cache = None


def fill(env, n=5):
    col = env.client.create_collection(NAME)
    col.add(ids=[f"i{i}" for i in range(n)], documents=[f"text {i}" for i in range(n)],
            metadatas=[{"source": "a"}] * n, embeddings=[[0.1 * i, 1.0] for i in range(n)])


def enable(env):
    protection.mark_enabled(True)
    mig._migrate_vectors_enable(env.targets, {"database": 0, "files": 0, "vectors": 0})


def passages(env, name=NAME):
    got = wrap(env.client.get_collection(name)).get(include=["documents"])
    return dict(zip(got["ids"], got["documents"]))


def names(env):
    return sorted(getattr(c, "name", c) for c in env.client.list_collections())


def cut_after_delete(env, monkeypatch):
    real = env.client.delete_collection

    def die(name):
        real(name)
        raise Power()
    with monkeypatch.context() as m:
        m.setattr(env.client, "delete_collection", die)
        with pytest.raises(Power):
            enable(env)


EXPECTED = {f"i{i}": f"text {i}" for i in range(5)}


def test_power_cut_between_delete_and_rename_the_app_is_used_then_continued(env, monkeypatch):
    fill(env)
    cut_after_delete(env, monkeypatch)
    env.client.get_or_create_collection(NAME)                       # any chat or the home page does this
    enable(env)
    assert names(env) == [NAME] and passages(env) == EXPECTED
    raw = env.client.get_collection(NAME).get(include=["documents"])["documents"]
    assert all(crypto.is_token(d) for d in raw)


def test_what_was_added_in_between_is_kept_too(env, monkeypatch):
    fill(env)
    cut_after_delete(env, monkeypatch)
    new = wrap(env.client.get_or_create_collection(NAME))
    ids = [f"n{i}" for i in range(9)] + ["i0"]                      # more than the copy has, and one passage written again
    new.add(ids=ids, documents=["new " + i for i in ids], metadatas=[{"source": "b"}] * 10, embeddings=[[0.5, 0.5]] * 10)
    enable(env)
    got = passages(env)
    assert names(env) == [NAME] and len(got) == 14 and got["i4"] == "text 4" and got["i0"] == "new i0" and got["n8"] == "new n8"


def test_the_next_start_puts_the_copy_in_its_place_before_the_app_uses_the_index(env, monkeypatch):
    fill(env)
    cut_after_delete(env, monkeypatch)
    protection.clear_key()                                          # still locked at the start
    assert mig.finish_interrupted_swaps(env.client) == 1
    assert names(env) == [NAME] and env.client.get_or_create_collection(NAME).count() == 5
    assert mig.finish_interrupted_swaps(env.client) == 0


def test_an_incomplete_copy_is_started_over_and_a_passage_deleted_meanwhile_stays_deleted(env, monkeypatch):
    fill(env)
    with monkeypatch.context() as m:
        m.setattr(env.client, "delete_collection", lambda name: (_ for _ in ()).throw(Power()))
        with pytest.raises(Power):
            enable(env)                                             # the copy is complete, the original still there
    env.client.get_collection(NAME).delete(ids=["i2"])              # the user deletes a document
    enable(env)
    assert names(env) == [NAME] and passages(env) == {k: v for k, v in EXPECTED.items() if k != "i2"}


def test_a_leftover_of_an_older_version_is_not_deleted_when_it_is_fuller(env, monkeypatch):
    fill(env)
    cut_after_delete(env, monkeypatch)
    state = dict(protection.state()["migration"])
    state.pop("vector_swaps", None)
    protection.save_state(migration=state)
    env.client.get_or_create_collection(NAME)
    enable(env)
    assert names(env) == [NAME] and passages(env) == EXPECTED


def test_a_failed_enable_gives_the_copy_its_name_before_the_rollback(env, monkeypatch):
    fill(env)
    real = env.client.delete_collection
    calls = {"n": 0}

    def fail_after(name):
        real(name)
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("disk error")
    monkeypatch.setattr(env.client, "delete_collection", fail_after)
    with pytest.raises(mig.MigrationError):
        mig.run(env.targets, "enable")
    assert not protection.enabled and protection.state()["migration"]["state"] == "rolled_back"
    assert names(env) == [NAME] and passages(env) == EXPECTED
    assert env.client.get_collection(NAME).get(ids=["i1"])["documents"] == ["text 1"]



# --- someone opens the collection by name while it is exchanged (Windows end-to-end test, 12 Dec 2026) -------------
#
# The summaries worker read the note that had just been indexed while protection at rest was being turned on. Opening a
# collection by name makes it when it is not there, so between the delete of the original and the rename of the copy it
# made a new, empty one, the rename failed ("UNIQUE constraint failed: collections.name") and the rollback left the
# passages in the copy, under a name no search looks at.

def open_by_name_after_delete(env, monkeypatch, opener):
    real = env.client.delete_collection
    seen = []

    def delete(name):
        real(name)
        if name == NAME and not seen:                                # once: in the exchange, not in the rollback
            seen.append(name)
            opener()
    monkeypatch.setattr(env.client, "delete_collection", delete)


def test_a_collection_opened_while_it_is_exchanged_waits_for_the_exchange(env, monkeypatch):
    from app.core.collection_names import NAMES_LOCK
    from app.services.rag_service import RAGService
    assert RAGService._names_lock is NAMES_LOCK                    # what the engine opens collections with
    fill(env)
    opened, threads = [], []

    def open_like_the_engine():
        with NAMES_LOCK:
            opened.append(env.client.get_or_create_collection(NAME).id)

    def opener():
        t = threading.Thread(target=open_like_the_engine)
        t.start()
        t.join(0.5)
        threads.append(t)
    open_by_name_after_delete(env, monkeypatch, opener)
    mig.run(env.targets, "enable")
    for t in threads:
        t.join()
    assert protection.enabled and protection.state()["migration"]["state"] == "done"
    assert names(env) == [NAME] and passages(env) == EXPECTED
    assert opened == [env.client.get_collection(NAME).id]           # it got the protected copy, not a new, empty one


def test_a_rollback_after_the_name_was_taken_meanwhile_keeps_every_passage_findable(env, monkeypatch):
    fill(env)
    # an opener that does not take the lock (as every one did before): the rename fails and the migration rolls back
    open_by_name_after_delete(env, monkeypatch, lambda: env.client.get_or_create_collection(NAME))
    with pytest.raises(mig.MigrationError, match="UNIQUE constraint"):
        mig.run(env.targets, "enable")
    migration = protection.state()["migration"]
    assert not protection.enabled and migration["state"] == "rolled_back" and not migration.get("vector_swaps")
    assert names(env) == [NAME] and passages(env) == EXPECTED
    raw = env.client.get_collection(NAME).get(include=["documents"])["documents"]
    assert not any(crypto.is_token(d) for d in raw)                 # plain again, as before the attempt
    assert env.client.get_collection(NAME).query(query_embeddings=[[0.4, 1.0]], n_results=1)["ids"] == [["i4"]]


def test_a_rollback_keeps_what_was_written_into_the_new_collection_too(env, monkeypatch):
    fill(env)

    def opener():
        new = wrap(env.client.get_or_create_collection(NAME))
        new.add(ids=["n1"], documents=["written meanwhile"], metadatas=[{"source": "b"}], embeddings=[[0.5, 0.5]])
    open_by_name_after_delete(env, monkeypatch, opener)
    with pytest.raises(mig.MigrationError):
        mig.run(env.targets, "enable")
    assert names(env) == [NAME] and passages(env) == {**EXPECTED, "n1": "written meanwhile"}

# --- the database copy from before the migration ---------------------------------------------------------------

def add_message(env, content):
    s = env.Session()
    u = models.User(username="u" + os.urandom(4).hex(), hashed_password="x")
    s.add(u); s.flush()
    ws = models.Workspace(user_id=u.id, name="w"); s.add(ws); s.flush()
    chat = models.Chat(workspace_id=ws.id, title="t"); s.add(chat); s.flush()
    s.add(models.Message(chat_id=chat.id, role="user", content=content))
    s.commit(); s.close()


def raw_messages(env):
    with env.engine.connect() as c:
        return [r[0] for r in c.execute(text("select content from messages order by id"))]


def damage(env):
    """What a migration must never do: a value that no longer decrypts."""
    with env.engine.begin() as c:
        c.execute(text("update messages set content = :v where id = 1"),
                  {"v": crypto.encrypt_text(os.urandom(32), "x", "messages.content")})


def test_rollback_with_a_damaged_database_puts_the_safety_copy_back(env, monkeypatch):
    add_message(env, "first"); add_message(env, "second")

    def fail(targets, to_protected, counts):
        damage(env)
        raise RuntimeError("files failed")
    real = mig._migrate_files
    monkeypatch.setattr(mig, "_migrate_files", lambda t, p, c: fail(t, p, c) if p else real(t, p, c))
    with pytest.raises(mig.MigrationError):
        mig.run(env.targets, "enable")
    migration = protection.state()["migration"]
    assert migration["state"] == "rolled_back" and migration["database_from_safety_copy"] is True
    assert not protection.enabled and raw_messages(env) == ["first", "second"]
    kept = os.path.join(protection.directory, "damaged-database.db.enc")
    assert crypto.is_encrypted_file(kept)
    assert [f for f in os.listdir(protection.directory) if f.endswith(".db")] == []      # no readable copy stays behind


def test_rollback_without_damage_keeps_what_was_written_meanwhile(env, monkeypatch):
    add_message(env, "first")

    def fail(targets, to_protected, counts):
        add_message(env, "written while it ran")
        raise RuntimeError("files failed")
    real = mig._migrate_files
    monkeypatch.setattr(mig, "_migrate_files", lambda t, p, c: fail(t, p, c) if p else real(t, p, c))
    with pytest.raises(mig.MigrationError):
        mig.run(env.targets, "enable")
    assert raw_messages(env) == ["first", "written while it ran"]
    assert "database_from_safety_copy" not in protection.state()["migration"]


def test_a_failure_of_the_rollback_that_is_not_damage_does_not_touch_the_database(env, monkeypatch):
    add_message(env, "first")

    def database(targets, to_protected, counts):
        raise sqlite3.OperationalError("database is locked")
    monkeypatch.setattr(mig, "_migrate_database", database)
    with pytest.raises(mig.MigrationError):
        mig.run(env.targets, "enable")
    assert protection.state()["migration"]["state"] == "failed" and raw_messages(env) == ["first"]
    assert not os.path.exists(os.path.join(protection.directory, "damaged-database.db.enc"))


def test_a_damaged_safety_copy_is_not_put_back(env):
    add_message(env, "first")
    protection.mark_enabled(True)
    damage(env)
    mig._safety_copy_of_database(env.targets)
    assert mig.restore_database_from_safety_copy(env.targets) is False
    assert mig.database_problem(env.targets)
