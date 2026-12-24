"""A search index above the size limit of the check at the start: after a restore, and after a backup found it damaged, the
next start checks all of it, repairs it, and the next backup works (index_repair.ask_for_check)."""
import asyncio
import io
import os
import shutil
import sqlite3
import sys
import zipfile

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from app.core import index_repair, index_space
from app.core.chroma_store import open_chroma
from app.services import backup_service as bk
from test_encrypted_backup import PASS, make, world  # noqa: F401  (fixture and helper)

N = 400


@pytest.fixture(autouse=True)
def big(monkeypatch):
    """Every store is above the limit."""
    monkeypatch.setattr(index_repair, "QUICK_CHECK_MAX", 0)


def fill(world):  # noqa: F811
    world.add_message("hello")
    world.client.create_collection("live").add(
        ids=[f"p{i}" for i in range(N)], embeddings=[[float(i), 1.0, 0.5] for i in range(N)],
        documents=[f"Brief {i}" for i in range(N)], metadatas=[{"source": f"doc-{i:04d}"} for i in range(N)])


def close(world):  # noqa: F811
    world.client = None
    bk.close_vector_stores(world.root)


def pages(database, kind, needle):
    raw = open(database, "rb").read()
    size = int.from_bytes(raw[16:18], "big")
    return raw, size, [at for at in range(size, len(raw), size) if raw[at] == kind and needle in raw[at:at + size]]


def break_index(database):
    """Entries of an index of SQLite that do not match their rows: quick_check does not see it."""
    raw, size, found = pages(database, 0x0A, b"doc-0")
    assert found
    raw = bytearray(raw)
    for at in found:
        raw[at:at + size] = raw[at:at + size].replace(b"doc-01", b"doc-91")
    open(database, "wb").write(raw)
    con = sqlite3.connect(database)
    assert con.execute("PRAGMA quick_check(1)").fetchone() == ("ok",)
    con.close()


def break_page(database):
    """A page with passages on it that cannot be read any more."""
    raw, size, found = pages(database, 0x0D, b"doc-0")
    raw = bytearray(raw)
    raw[found[len(found) // 2]:found[len(found) // 2] + size] = b"\xff" * size
    open(database, "wb").write(raw)


DAMAGE = pytest.mark.parametrize("damage", [break_index, break_page])


def start(world):  # noqa: F811
    return index_repair.repair_at_start(world.paths.chroma, say=lambda *a, **k: None, pause=0)["state"]


def note(world):  # noqa: F811
    return world.paths.chroma + index_repair.CHECK


def backup_works(world, tmp_path, at_least):  # noqa: F811
    world.client = open_chroma(world.paths.chroma)
    assert bk.restore_test(make(world, out=str(tmp_path / "next.starkbackup")), PASS)["collections"] == 1
    assert world.client.get_collection("live").count() >= at_least


@DAMAGE
def test_a_backup_that_finds_damage_has_it_repaired_by_the_next_start(world, tmp_path, damage):  # noqa: F811
    fill(world)
    close(world)
    damage(os.path.join(world.paths.chroma, "chroma.sqlite3"))
    assert start(world) == "ok" and index_space.faults(os.path.join(world.paths.chroma, "chroma.sqlite3")), \
        "an ordinary start does not read a big database"
    world.client = open_chroma(world.paths.chroma)
    with pytest.raises(index_space.StoreNotWhole) as e:
        make(world)
    assert e.value.code == "index_not_whole" and "open it again" in e.value.message and os.path.exists(note(world))
    del e                                                     # its frames hold the engine, and Windows its files
    close(world)
    assert start(world) == "repaired" and not os.path.exists(note(world))
    backup_works(world, tmp_path, N if damage is break_index else N // 2)


@DAMAGE
def test_after_a_restore_the_next_start_checks_everything(world, tmp_path, monkeypatch, damage):  # noqa: F811
    """A backup of an earlier version with a damaged index."""
    fill(world)
    real = index_space.snapshot

    def damaged_copy(database, dst, **kw):
        damage(real(database, dst, **kw))
        return dst
    monkeypatch.setattr(index_space, "snapshot", damaged_copy)
    path = make(world)
    monkeypatch.setattr(index_space, "snapshot", real)
    bk.stage_restore(path, PASS, world.paths)
    world.client = None
    assert bk.apply_pending_restore(world.paths)["applied"] and os.path.exists(note(world))
    assert start(world) == "repaired" and not os.path.exists(note(world))
    backup_works(world, tmp_path, N if damage is break_index else N // 2)


def test_a_whole_index_is_checked_once_and_left_alone(world, tmp_path):  # noqa: F811
    fill(world)
    path = make(world)
    bk.stage_restore(path, PASS, world.paths)
    world.client = None
    bk.apply_pending_restore(world.paths)
    inode = os.stat(os.path.join(world.paths.chroma, "chroma.sqlite3")).st_ino
    assert start(world) == "ok" and not os.path.exists(note(world))
    assert os.stat(os.path.join(world.paths.chroma, "chroma.sqlite3")).st_ino == inode
    backup_works(world, tmp_path, N)


def test_a_repair_that_did_not_work_out_is_tried_again(world, monkeypatch):  # noqa: F811
    from types import SimpleNamespace
    fill(world)
    close(world)
    break_index(os.path.join(world.paths.chroma, "chroma.sqlite3"))
    index_repair.ask_for_check(world.paths.chroma, "test")
    run = index_repair.subprocess.run
    monkeypatch.setattr(index_repair.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout="", stderr="killed", returncode=9))
    assert start(world) == "failed" and os.path.exists(note(world))
    monkeypatch.setattr(index_repair.subprocess, "run", run)
    assert start(world) == "repaired" and not os.path.exists(note(world))


def test_a_database_in_use_keeps_the_note(world):  # noqa: F811
    fill(world)
    close(world)
    index_repair.ask_for_check(world.paths.chroma, "test")
    con = sqlite3.connect(os.path.join(world.paths.chroma, "chroma.sqlite3"), isolation_level=None)
    con.execute("BEGIN EXCLUSIVE")
    real = index_repair.sqlite3.connect
    index_repair.sqlite3.connect = lambda *a, **k: real(*a, **{**k, "timeout": 0.1})
    try:
        assert start(world) == "unknown" and os.path.exists(note(world))
    finally:
        index_repair.sqlite3.connect = real
        con.close()


def test_the_restore_of_a_plain_zip_asks_for_the_check_too(world, tmp_path, monkeypatch):  # noqa: F811
    from types import SimpleNamespace
    from app.api import system
    fill(world)
    close(world)
    data, at = io.BytesIO(), []
    with zipfile.ZipFile(data, "w") as z:
        z.write(world.paths.database, "starkllm.db")
        z.writestr("chroma" + index_repair.CHECK, '{"tries": 2, "found": true, "why": "of the other PC"}')     # an old archive
        z.writestr("uploads/chroma" + index_repair.CHECK, "a file of the user")
    data.seek(0)
    target = tmp_path / "restored"
    shutil.copytree(world.root, target)
    monkeypatch.setattr(system, "DATA_DIR", str(target))
    monkeypatch.setattr(system, "settings", SimpleNamespace(CHROMA_PERSIST_DIRECTORY=str(target / "chroma")))
    monkeypatch.setattr(system, "_validate_backup_db", lambda p: None)
    monkeypatch.setattr(system, "ensure_schema_of_file", lambda p: None)
    monkeypatch.setattr(system, "ensure_schema", at.append)
    answer = asyncio.run(system.restore_system(SimpleNamespace(filename="a.zip", file=data), current_user=None))
    assert answer["status"] == "success" and at
    fresh = index_repair._asked(str(target / "chroma"))
    assert fresh["why"] == "a backup was restored" and not fresh["found"] and not index_repair.given_up(str(target / "chroma"))
    assert (target / "uploads" / ("chroma" + index_repair.CHECK)).read_text() == "a file of the user"


def test_the_note_is_not_in_the_plain_zip(world, tmp_path, monkeypatch):  # noqa: F811
    from app.api import system
    fill(world)
    monkeypatch.setattr(system, "DATA_DIR", world.root)
    index_repair.ask_for_check(world.paths.chroma, "test")
    open(note(world) + ".tmp", "w").close()
    with zipfile.ZipFile(system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))) as z:
        assert "chroma/chroma.sqlite3" in z.namelist() and not [n for n in z.namelist() if index_repair.CHECK in n]
    assert os.path.exists(note(world)), "it stays here"


def test_an_error_of_chromadb_is_damage_only_when_the_file_is(world):  # noqa: F811
    fill(world)

    class Broken:
        def list_collections(self):
            raise RuntimeError("Failed to pull logs from the log store")
    with pytest.raises(RuntimeError, match="pull logs"):
        bk.create_backup(world.root + ".starkbackup", PASS, paths=world.paths, chroma_client=Broken())
    assert not os.path.exists(note(world))
