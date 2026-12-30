"""Unused space in the index files: cleared in use and in the copies of a backup (app/core/index_space.py)."""
import io
import os
import shutil
import sqlite3
import sys
import threading
import zipfile

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from app.api import system
from app.core import chroma_store, index_space
from app.services import backup_service as bk
from test_encrypted_backup import PASS, make, world  # noqa: F401  (fixture and helper)

LEFT = b"MARK in the unused space"


def index_files(chroma):
    return [os.path.join(chroma, f, n) for f in index_space.index_folders(chroma) for n in ("data_level0.bin", "length.bin")]


def plant(path, at=0):
    with open(path, "r+b") as f:
        f.seek(at)
        f.write(LEFT)


def holders(folder):
    return [os.path.relpath(os.path.join(b, n), folder) for b, _d, files in os.walk(folder) for n in files
            if LEFT in open(os.path.join(b, n), "rb").read()]


def unpacked(world, tmp_path):
    dest = tmp_path / "unpacked"
    dest.mkdir()
    path = make(world)
    bk.extract_backup(path, PASS, str(dest))
    bk._forget_key(str(dest))
    return path, str(dest)


def test_a_new_index_goes_into_the_backup_without_its_unused_space(world, tmp_path):  # noqa: F811
    world.fill()
    files = index_files(world.paths.chroma)
    assert len(files) == 2
    for f in files:
        plant(f, 40)
    path, dest = unpacked(world, tmp_path)
    assert holders(dest) == []
    assert [os.path.getsize(f) for f in index_files(os.path.join(dest, "chroma"))] == [os.path.getsize(f) for f in files]
    assert len(holders(world.paths.chroma)) == 2, "the files in use are not touched"
    assert bk.restore_test(path, PASS)["ok"]


def test_a_saved_index_keeps_its_vectors_and_loses_the_rest(world, tmp_path):  # noqa: F811
    coll = world.client.get_or_create_collection("big")
    for start in range(0, 2400, 1200):
        coll.add(ids=[str(i) for i in range(start, start + 1200)],
                 embeddings=[[float(i), 1.0, 0.5] for i in range(start, start + 1200)])
    (folder,) = index_space.index_folders(world.paths.chroma)
    with open(os.path.join(world.paths.chroma, folder, "header.bin"), "rb") as f:
        _v, _o, room, used, element = index_space._HNSW_HEADER.unpack(f.read(index_space._HNSW_HEADER.size))[:5]
    data, lengths = index_files(world.paths.chroma)
    assert 1000 <= used <= room and os.path.getsize(data) == used * element and os.path.getsize(lengths) == used * 4
    before = open(data, "rb").read()
    plant(lengths, 0)
    plant(lengths, used * 4 - len(LEFT))
    path, dest = unpacked(world, tmp_path)
    assert holders(dest) == []
    copy = os.path.join(dest, "chroma")
    assert open(index_files(copy)[0], "rb").read() == before
    again = chroma_store.open_chroma(copy).get_collection("big")
    assert again.count() == 2400
    # An exact check of the stored vectors: a nearest-match query asks the approximate index and may return a neighbour.
    wanted = (0, 999, 1200, 2399)
    got = again.get(ids=[str(i) for i in wanted], include=["embeddings"])
    stored = {k: [float(x) for x in e] for k, e in zip(got["ids"], got["embeddings"])}
    assert stored == {str(i): [float(i), 1.0, 0.5] for i in wanted}
    bk.close_vector_stores(copy)


def test_an_index_of_a_kind_we_do_not_know_is_copied_as_it_is(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "header.bin").write_bytes(b"\2\0\0\0" + b"\1" * 96)
    (src / "data_level0.bin").write_bytes(LEFT * 9)
    index_space.copy_index_folder(str(src), str(tmp_path / "dst"))
    assert (tmp_path / "dst" / "data_level0.bin").read_bytes() == LEFT * 9


def test_the_plain_zip_holds_everything_but_the_unused_space(world, tmp_path, monkeypatch):  # noqa: F811
    world.fill()
    for f in index_files(world.paths.chroma):
        plant(f, 40)
    other = os.path.join(world.root, "copy-of-mine", "chroma")                    # a store that is not in use
    shutil.copytree(world.paths.chroma, other)
    assert len(holders(other)) == 2
    monkeypatch.setattr(system, "DATA_DIR", world.root)
    out = system._plain_zip(str(tmp_path / "plain.zip"), str(tmp_path / "scratch"))
    with zipfile.ZipFile(io.BytesIO(open(out, "rb").read())) as z:
        names = {n for n in z.namelist() if not n.endswith("/")}
        assert not [n for n in names if LEFT in z.read(n)]
        z.extractall(tmp_path / "back")
    real = {os.path.relpath(os.path.join(b, n), world.root).replace(os.sep, "/") for b, _d, fs in os.walk(world.root) for n in fs}
    assert names == real
    assert not os.path.exists(tmp_path / "scratch")
    con = sqlite3.connect(tmp_path / "back" / "starkllm.db")
    assert con.execute("select count(*) from messages").fetchone() == (1,)
    con.close()


# --- the files in use ---------------------------------------------------------------------------------------------------

def dirty(chroma):
    """The unused places of every index file that are not cleared."""
    out, no_lengths = [], index_space.meaningless_lengths(chroma)
    for name in index_space.index_folders(chroma):
        folder = os.path.join(chroma, name)
        with open(os.path.join(folder, "header.bin"), "rb") as f:
            _v, _o, _room, used, element = index_space._HNSW_HEADER.unpack(f.read(index_space._HNSW_HEADER.size))[:5]
        for file, start in (("data_level0.bin", used * element), ("length.bin", 0 if name in no_lengths else used * 4)):
            if open(os.path.join(folder, file), "rb").read()[start:].strip(b"\0"):
                out.append(f"{name}/{file}")
    return out


def vectors(n, start=0):
    return {"ids": [str(i) for i in range(start, start + n)], "embeddings": [[float(i), 1.0, 0.5] for i in range(start, start + n)]}


@pytest.fixture
def plain_allocator(monkeypatch):
    """The unused space of every new index file is filled here, so that the test does not depend on chance."""
    real = index_space.UnusedSpace._changed

    def changed(self, saved_too):
        names = real(self, saved_too)
        for n in names:
            for file in ("data_level0.bin", "length.bin"):
                path = os.path.join(self._path, n, file)
                if os.path.isfile(path) and chroma_store._persisted_elements(os.path.dirname(path)) == 0:
                    plant(path)
        return names
    monkeypatch.setattr(index_space.UnusedSpace, "_changed", changed)


def test_new_index_files_are_cleared_by_the_call_that_made_them(tmp_path, plain_allocator):
    path = str(tmp_path / "chroma")
    client = chroma_store.open_chroma(path)
    for name in ("one", "two"):
        coll = client.create_collection(name)
        coll.add(**vectors(3))
        assert len(index_space.index_folders(path)) and not dirty(path) and not holders(path)
        assert coll.query(query_embeddings=[[2.0, 1.0, 0.5]], n_results=1)["ids"] == [["2"]]
    assert len(index_space.index_folders(path)) == 2


@pytest.mark.parametrize("space", ["l2", "cosine"])
def test_an_index_that_is_saved_again_and_again_stays_whole_and_cleared(tmp_path, space):
    path = str(tmp_path / "chroma")
    coll = chroma_store.open_chroma(path).create_collection("big", configuration={"hnsw": {"space": space}})
    at = 0
    for n in (500, 700, 1000, 100, 1500):
        coll.add(**vectors(n, at))
        at += n
        assert not dirty(path), at
    ask = [[i + 0.3, 1.0, 0.5] for i in (0, 1, 1199, 2250, 3799)]
    before = coll.query(query_embeddings=ask, n_results=5)
    copy = str(tmp_path / "copy")
    shutil.copytree(path, copy)
    again = chroma_store.open_chroma(copy).get_collection("big")      # read from the files, not from memory
    after = again.query(query_embeddings=ask, n_results=5)
    assert again.count() == at and (after["ids"], after["distances"]) == (before["ids"], before["distances"])
    bk.close_vector_stores(copy)


def test_files_of_earlier_versions_are_cleared_at_the_start_and_answer_the_same(tmp_path):
    path, copy = str(tmp_path / "chroma"), str(tmp_path / "copy")
    client = chroma_store.open_chroma(path)
    client.create_collection("small").add(**vectors(40))
    client.create_collection("saved").add(**vectors(1300))
    ask = [[i + 0.3, 1.0, 0.5] for i in (3, 39, 1111)]      # no two passages at the same distance
    before = {n: client.get_collection(n).query(query_embeddings=ask, n_results=4) for n in ("small", "saved")}
    assert index_space.clear_before_opening(path) is False, "never while the store is open"
    shutil.copytree(path, copy)
    for f in index_files(copy):
        if f.endswith("length.bin") or os.path.getsize(f) < 1000 * 152:
            plant(f)
    assert len(holders(copy)) == 3
    sizes = {f: os.path.getsize(f) for f in index_files(copy)}
    again = chroma_store.open_chroma(copy, maintained=True)      # as the engine opens its own store
    assert not holders(copy) and not dirty(copy) and sizes == {f: os.path.getsize(f) for f in index_files(copy)}
    for n, was in before.items():
        now = again.get_collection(n).query(query_embeddings=ask, n_results=4)
        assert (now["ids"], now["distances"]) == (was["ids"], was["distances"])
    bk.close_vector_stores(copy)


@pytest.mark.parametrize("damage", ["short header", "no header", "other version", "count too high", "data cut off", "first save cut off"])
def test_a_damaged_index_is_left_as_it_is(tmp_path, damage):
    path, copy = str(tmp_path / "chroma"), str(tmp_path / "copy")
    chroma_store.open_chroma(path).create_collection("saved").add(**vectors(1300))
    shutil.copytree(path, copy)
    folder = os.path.join(copy, index_space.index_folders(copy)[0])
    header, data = os.path.join(folder, "header.bin"), os.path.join(folder, "data_level0.bin")
    raw = bytearray(open(header, "rb").read())
    fields = list(index_space._HNSW_HEADER.unpack(raw[:100]))
    if damage == "short header":
        raw = raw[:40]
    elif damage == "other version":
        fields[0] = 7
    elif damage == "count too high":
        fields[3] = fields[2] + 1
    elif damage == "first save cut off":
        fields[3] = 0
    if damage != "short header":
        raw[:100] = index_space._HNSW_HEADER.pack(*fields)
    open(header, "wb").write(raw)
    if damage == "no header":
        os.remove(header)
    if damage == "data cut off":
        os.truncate(data, os.path.getsize(data) // 2)
    plant(os.path.join(folder, "length.bin"))
    was = {n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}
    index_space.clear_before_opening(copy)
    assert was == {n: open(os.path.join(folder, n), "rb").read() for n in os.listdir(folder)}


def test_a_call_under_way_is_not_disturbed(tmp_path, monkeypatch):
    """Nothing is cleared while another call runs: it could be the one that saves the index."""
    path = str(tmp_path / "chroma")
    client = chroma_store.open_chroma(path)
    monkeypatch.setattr(index_space.UnusedSpace, "WAIT", 0.01)
    cleared = []
    real = index_space.clear_unused
    monkeypatch.setattr(index_space, "clear_unused", lambda *a: cleared.append(a) or real(*a))
    (gate,) = chroma_store._gates(os.path.realpath(path))
    coll = client.create_collection("one")
    with gate.call():
        coll.add(**vectors(3))
        assert cleared == []
    assert coll.count() == 3 and len(cleared) == 1, "the next call clears it"
    coll.add(**vectors(3, 10))
    assert len(cleared) == 1 and not dirty(path), "and only once"


def test_an_index_saved_during_the_copy_is_copied_again_and_a_deleted_one_left_out(tmp_path, monkeypatch):
    path = str(tmp_path / "chroma")
    coll = chroma_store.open_chroma(path).create_collection("one")
    coll.add(**vectors(900))
    (name,) = index_space.index_folders(path)
    real, saved = shutil.copyfile, []

    def copyfile(src, dst):
        real(src, dst)
        if not saved:                                         # the vectors are saved right after the first file
            saved.append(src)
            coll.add(**vectors(200, 900))
    monkeypatch.setattr(index_space.shutil, "copyfile", copyfile)
    dst = str(tmp_path / "dst")
    assert index_space.copy_index_folder(os.path.join(path, name), dst, True) is True
    monkeypatch.undo()
    assert chroma_store._persisted_elements(dst) == 1100
    for n in ("data_level0.bin", "header.bin", "index_metadata.pickle"):
        assert open(os.path.join(dst, n), "rb").read() == open(os.path.join(path, name, n), "rb").read(), n
    assert index_space.copy_index_folder(os.path.join(path, "gone"), str(tmp_path / "none")) is False
    assert not os.path.exists(tmp_path / "none")


@pytest.fixture
def saved(world):  # noqa: F811
    """A saved index whose unused lengths were not cleared yet."""
    world.client.create_collection("saved").add(**vectors(1200))
    (name,) = index_space.index_folders(world.paths.chroma)
    plant(os.path.join(world.paths.chroma, name, "length.bin"))
    return world


def busy(monkeypatch, times):
    """The list of collections cannot be read that often, as while ChromaDB writes to it."""
    real, tries = index_space._unused_lengths, []

    class Locked:
        def execute(self, *a):
            raise sqlite3.OperationalError("database is locked")

    def read(con):
        tries.append(1)
        return real(Locked() if len(tries) <= times else con)
    monkeypatch.setattr(index_space, "_unused_lengths", read)
    monkeypatch.setattr(index_space, "COPY_WAITS", (0, 0, 0))
    return tries


def test_a_backup_while_the_collections_are_written_tries_again(saved, tmp_path, monkeypatch):
    tries = busy(monkeypatch, 2)
    _path, dest = unpacked(saved, tmp_path)
    assert len(tries) == 3 and not holders(dest)
    assert bk.restore_test(_path, PASS)["collections"] == 1


def test_no_backup_rather_than_one_with_unused_space(saved, tmp_path, monkeypatch, caplog):
    out = str(tmp_path / "x.starkbackup")
    open(out, "wb").write(b"the last one")
    before = {f: open(f, "rb").read() for f in index_files(saved.paths.chroma)}
    tries = busy(monkeypatch, 99)
    with pytest.raises(index_space.StoreBusy):
        make(saved, out=out)
    assert len(tries) == 4 and "No copy of the search index was made" in caplog.text
    assert open(out, "rb").read() == b"the last one" and not os.path.exists(out + ".part")
    assert before == {f: open(f, "rb").read() for f in before}, "the index itself is not touched"


def test_the_settings_page_is_told_why_there_is_no_backup(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app.api import backup

    def no_copy(*a, **k):
        raise index_space.StoreBusy("No backup was made.")
    monkeypatch.setattr(backup.backups, "create_and_test", no_copy)
    monkeypatch.setattr(backup, "_backup_dir", lambda: str(tmp_path))      # no folder is left for the tests after this one
    monkeypatch.setitem(sys.modules, "app.services.rag_service", SimpleNamespace(rag_service=SimpleNamespace(chroma_client=None)))
    with pytest.raises(backup.HTTPException) as e:
        backup.create(backup.CreateRequest(passphrase=PASS), current_user=None)
    assert e.value.status_code == 409 and e.value.detail == {"code": "index_busy", "message": "No backup was made."}


def test_no_plain_backup_either(saved, tmp_path, monkeypatch):
    monkeypatch.setattr(system, "DATA_DIR", saved.root)
    tries = busy(monkeypatch, 2)
    with zipfile.ZipFile(system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))) as z:
        assert len(tries) == 3 and not [n for n in z.namelist() if LEFT in z.read(n)]
    tries.clear()
    busy(monkeypatch, 99)
    with pytest.raises(index_space.StoreBusy):
        system._plain_zip(str(tmp_path / "b.zip"), str(tmp_path / "scratch"))


@pytest.mark.parametrize("where", ["chroma.damaged-20261220-101010", "restore-undo/20261220-101010/chroma", "copy-of-mine"])
@pytest.mark.parametrize("damage", ["header", "collections"])
def test_an_older_damaged_index_never_stops_the_plain_zip(saved, tmp_path, monkeypatch, where, damage):
    from types import SimpleNamespace
    from app.core import index_repair
    older = os.path.join(saved.root, *where.split("/"))
    shutil.copytree(saved.paths.chroma, older)
    database = os.path.join(older, "chroma.sqlite3")
    con = sqlite3.connect(database)
    size, page = (con.execute(q).fetchone()[0] for q in
                  ("PRAGMA page_size", "select rootpage from sqlite_master where name = 'collections'"))
    con.close()
    with open(database, "r+b") as f:
        f.seek(0 if damage == "header" else (page - 1) * size)
        f.write(b"\xff" * (100 if damage == "header" else size))
    monkeypatch.setattr(system, "DATA_DIR", saved.root)
    monkeypatch.setattr(system, "settings", SimpleNamespace(CHROMA_PERSIST_DIRECTORY=saved.paths.chroma))
    before = sorted(os.listdir(saved.root))
    with zipfile.ZipFile(system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))) as z:
        names = z.namelist()
    top = where.split("/")[0]
    assert "chroma/chroma.sqlite3" in names and "starkllm.db" in names
    assert any(n.startswith(top) for n in names) == (top == "copy-of-mine"), "older data stays out, a folder of the user does not"
    assert sorted(os.listdir(saved.root)) == before and not os.path.exists(older + index_repair.CHECK)


def test_the_plain_zip_still_refuses_when_the_index_in_use_is_damaged(saved, tmp_path, monkeypatch):
    """Also when it is not open: then its folder in the settings tells which it is."""
    from types import SimpleNamespace
    from app.core import index_repair
    saved.client = None
    bk.close_vector_stores(saved.root)
    with open(os.path.join(saved.paths.chroma, "chroma.sqlite3"), "r+b") as f:
        f.write(b"\xff" * 100)
    monkeypatch.setattr(system, "DATA_DIR", saved.root)
    monkeypatch.setattr(system, "settings", SimpleNamespace(CHROMA_PERSIST_DIRECTORY=saved.paths.chroma))
    with pytest.raises(index_space.StoreNotWhole):
        system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))
    assert os.path.exists(saved.paths.chroma + index_repair.CHECK)


def test_the_plain_zip_takes_everything_while_a_restore_is_not_finished(saved, tmp_path, monkeypatch):
    monkeypatch.setattr(system, "DATA_DIR", saved.root)
    for name in ("restore-undo/1/database", "restore-staging/READY"):
        os.makedirs(os.path.dirname(os.path.join(saved.root, name)))
        open(os.path.join(saved.root, name), "w").close()
    with zipfile.ZipFile(system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))) as z:
        assert {"restore-undo/1/database", "restore-staging/READY"} <= set(z.namelist())


def test_who_closes_the_gate_second_waits_for_the_first():
    gate = chroma_store._Gate()
    assert gate.close(0) and not gate.close(0.02)
    threading.Timer(0.1, gate.open).start()
    assert gate.close(5)
    gate.open()


# --- a save that was cut off ------------------------------------------------------------------------------------------

FILES = ("header.bin", "data_level0.bin", "length.bin", "link_lists.bin", "index_metadata.pickle")      # as they are written


def cut_stores(tmp_path, space, first, then):
    """The store before and after a save."""
    live, out = str(tmp_path / "live"), []
    coll = chroma_store.open_chroma(live).create_collection("coll", metadata={"hnsw:space": space})
    for n, (start, count) in enumerate((first, then)):
        coll.add(**vectors(count, start))
        out.append(str(tmp_path / f"state{n}"))
        shutil.copytree(live, out[-1])
    return out


@pytest.mark.parametrize("space", ["l2", "cosine"])
@pytest.mark.parametrize("first,then", [((0, 1200), (1200, 1100)), ((0, 10), (10, 1200))], ids=["later save", "first save"])
def test_no_vector_is_cleared_when_a_save_was_cut_off(tmp_path, space, first, then):
    """Every mix of old and new files, so whatever order they reach the disk in: an index that was saved keeps every byte
    of its vectors, and only lengths that the distance does not need are ever cleared."""
    old, new = cut_stores(tmp_path, space, first, then)
    (name,) = index_space.index_folders(new)
    no_lengths = name in index_space.meaningless_lengths(new)
    assert no_lengths == (space == "l2")
    for mix in range(2 ** len(FILES)):
        folder = tmp_path / f"mix{mix}"
        folder.mkdir()
        for bit, file in enumerate(FILES):
            src = os.path.join(new if mix >> bit & 1 else old, name, file)
            if os.path.exists(src):
                shutil.copyfile(src, folder / file)
        was = {f: (folder / f).read_bytes() for f in os.listdir(folder)}
        index_space.clear_unused(str(folder), no_lengths)
        touched = {f for f in was if (folder / f).read_bytes() != was[f]}
        assert touched <= ({"length.bin"} if no_lengths else set()), (mix, touched)


# --- ChromaDB writes while its database is copied ------------------------------------------------------------------------

@pytest.fixture
def slow_copy(monkeypatch):
    """The copy takes a moment: what happens meanwhile does not depend on chance."""
    import time
    real, marks = index_space.sqlite3.connect, {}

    class Slow:
        def __init__(self, con):
            self.con = con

        def backup(self, out):
            marks["from"] = time.monotonic()
            time.sleep(0.5)
            self.con.backup(out)
            marks["to"] = time.monotonic()

        def __getattr__(self, name):
            return getattr(self.con, name)

    class Sqlite:
        connect = staticmethod(lambda path, **kw: Slow(real(path, **kw)) if "mode=ro" in str(path) else real(path, **kw))

        def __getattr__(self, name):
            return getattr(sqlite3, name)
    monkeypatch.setattr(index_space, "sqlite3", Sqlite())
    return marks


def test_writing_waits_for_the_copy_and_reading_does_not(world, tmp_path, slow_copy):  # noqa: F811
    import time
    coll = world.client.create_collection("live")
    coll.add(**vectors(50))
    done = {"write": [], "read": []}
    stop = threading.Event()

    def loop(name, action):
        n = 0
        while not stop.is_set():
            n += 1
            action(n)
            done[name].append(time.monotonic())
            time.sleep(0.005)
    threads = [threading.Thread(target=loop, args=("write", lambda n: coll.upsert(**vectors(1, 100 + n)))),
               threading.Thread(target=loop, args=("read", lambda n: coll.query(query_embeddings=[[1.0, 1.0, 0.5]], n_results=1)))]
    for t in threads:
        t.start()
    index_space.snapshot(os.path.join(world.paths.chroma, "chroma.sqlite3"), str(tmp_path / "snap"))
    time.sleep(0.3)
    stop.set()
    for t in threads:
        t.join()
    during = {k: [t for t in v if slow_copy["from"] + 0.05 < t < slow_copy["from"] + 0.45] for k, v in done.items()}
    assert not during["write"] and during["read"], {k: len(v) for k, v in during.items()}
    assert done["write"][-1] > slow_copy["to"], "and it goes on afterwards"


def test_a_question_opens_its_workspace_during_the_copy(world, tmp_path, slow_copy):  # noqa: F811
    """Every question opens the collection by name (get_or_create_collection). Only a new one waits for the end of the copy."""
    import time
    world.client.create_collection("live").add(**vectors(50))
    took, made = [], {}
    stop = threading.Event()

    def question():
        while not stop.is_set():
            t = time.monotonic()
            coll = world.client.get_or_create_collection("live")
            assert coll.query(query_embeddings=[[1.0, 1.0, 0.5]], n_results=1)["ids"][0]
            took.append((t, time.monotonic()))
            time.sleep(0.005)

    def new():
        while "from" not in slow_copy:
            time.sleep(0.005)
        made["id"] = world.client.get_or_create_collection("new").id
        made["at"] = time.monotonic()
    threads = [threading.Thread(target=question), threading.Thread(target=new)]
    for t in threads:
        t.start()
    time.sleep(0.2)
    copy = index_space.snapshot(os.path.join(world.paths.chroma, "chroma.sqlite3"), str(tmp_path / "snap"))
    time.sleep(0.2)
    stop.set()
    for t in threads:
        t.join()
    begun, ended = slow_copy["from"], slow_copy["to"]
    during = [b - a for a, b in took if a < ended and b > begun]
    assert len(during) > 3 and max(during) < 0.25, f"{len(during)} questions, the longest took {max(during or [0]):.2f} s"
    assert made["at"] >= ended and world.client.get_collection("new").id == made["id"], "a new one is made afterwards"
    assert not index_space.faults(copy)
    con = sqlite3.connect(copy)
    assert con.execute("select name from collections").fetchall() == [("live",)]
    assert con.execute("select count(*) from embeddings").fetchone() == (50,)
    con.close()


def test_opening_an_existing_collection_gives_what_chromadb_gives(tmp_path, monkeypatch):
    client = chroma_store.open_chroma(str(tmp_path / "chroma"))
    first = client.get_or_create_collection("live", metadata={"k": "v"})
    first.add(**vectors(5))

    def seen():
        c = client.get_or_create_collection("live")
        return c.id, c.metadata, c.configuration_json, c.count(), c._model
    read = seen()
    monkeypatch.setattr(chroma_store._GatedBindings, "_there", lambda *a: None)
    assert seen() == read and read[0] == first.id
    with pytest.raises(Exception, match="already exists"):
        client.create_collection("live")


def spoil(database):
    """Pages of two states in one file, as a copy made during a write."""
    size = os.path.getsize(database)
    with open(database, "r+b") as f:
        f.seek(size // 4096 // 2 * 4096)
        f.write(os.urandom(4096 * 3))


def test_a_copy_that_is_not_whole_is_made_again_and_never_kept(world, tmp_path, monkeypatch):  # noqa: F811
    world.client.create_collection("live").add(**vectors(300))
    real, bad = index_space.faults, [1, 1]

    def faults(database):
        if bad:
            bad.pop()
            spoil(database)
            assert real(database)
        return real(database)
    monkeypatch.setattr(index_space, "faults", faults)
    assert bk.restore_test(make(world), PASS)["collections"] == 1 and not bad
    bad.extend([1] * 9)
    with pytest.raises(index_space.StoreBusy):
        make(world, out=str(tmp_path / "none.starkbackup"))
    assert len(bad) == 9 - index_space.SNAPSHOT_TRIES and not os.path.exists(tmp_path / "none.starkbackup")


def test_the_restore_test_finds_a_damaged_index_and_a_restore_still_takes_the_rest(world, tmp_path, monkeypatch):  # noqa: F811
    """Backups of earlier versions: the documents in them are whole, and the next start builds the index again."""
    from app.core import index_repair
    world.add_document("1_letter.txt", b"letter")
    world.client.create_collection("live").add(**vectors(300))
    real = index_space.snapshot

    def damaged_copy(database, dst, **kw):
        real(database, dst, **kw)
        spoil(dst)
        return dst
    monkeypatch.setattr(index_space, "snapshot", damaged_copy)
    path = make(world)
    with pytest.raises(bk.BackupError) as e:
        bk.restore_test(path, PASS)
    assert e.value.code == "mismatch" and "damaged" in e.value.message
    report = bk.stage_restore(path, PASS, world.paths)
    assert report["staged"] and report["documents"] == 1
    assert index_repair.problems(os.path.join(world.paths.staging, "chroma"))


def test_the_plain_zip_copies_the_database_while_nothing_is_written(world, tmp_path, monkeypatch):  # noqa: F811
    world.client.create_collection("live").add(**vectors(20))
    open(os.path.join(world.paths.chroma, "chroma.sqlite3-journal"), "wb").write(b"\0" * 16)
    copied, real = [], index_space.snapshot
    monkeypatch.setattr(system, "DATA_DIR", world.root)
    monkeypatch.setattr(index_space, "snapshot", lambda a, b: copied.append(a) or real(a, b))
    out = system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))
    os.remove(os.path.join(world.paths.chroma, "chroma.sqlite3-journal"))
    with zipfile.ZipFile(out) as z:
        assert len(copied) == 1 and "chroma/chroma.sqlite3" in z.namelist() and "chroma/chroma.sqlite3-journal" not in z.namelist()


def test_the_plain_zip_holds_the_app_database_as_it_was_before_a_change_under_way(world, tmp_path, monkeypatch):  # noqa: F811
    """Changed pages reach the file before the change is finished, so a raw copy would mix two states."""
    world.add_message("before")
    monkeypatch.setattr(system, "DATA_DIR", world.root)
    begun = threading.Event()

    def change():
        con = sqlite3.connect(world.paths.database, isolation_level=None)
        con.execute("PRAGMA cache_size = 5")
        con.execute("BEGIN IMMEDIATE")
        con.executemany("insert into messages (chat_id, content) values (1, ?)", [("half " + "x" * 3000,)] * 300)
        begun.set()
        threading.Event().wait(1)
        con.execute("ROLLBACK")
        con.close()
    size = os.path.getsize(world.paths.database)
    t = threading.Thread(target=change)
    t.start()
    assert begun.wait(20) and os.path.getsize(world.paths.database) > size, "it is in the file already"
    out = system._plain_zip(str(tmp_path / "a.zip"), str(tmp_path / "scratch"))
    t.join()
    with zipfile.ZipFile(out) as z:
        assert not [n for n in z.namelist() if n.startswith("starkllm.db-")]
        z.extract("starkllm.db", tmp_path / "back")
    con = sqlite3.connect(tmp_path / "back" / "starkllm.db")
    assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    assert con.execute("select content from messages").fetchall() == [("before",)]
    con.close()


def test_the_clean_up_after_a_migration_holds_everything_back(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app.services import protection_migration as pm
    path = str(tmp_path / "chroma")
    client = chroma_store.open_chroma(path)
    client.create_collection("live").add(**vectors(5))
    (bindings,) = [api.bindings for api in chroma_store._open_engines(os.path.realpath(path))]
    seen, real = [], pm._vacuum

    def vacuum(database):
        seen.append((bindings.writes._closed, bindings.gate._closed))
        return real(database)
    monkeypatch.setattr(pm, "_vacuum", vacuum)
    url = SimpleNamespace(get_backend_name=lambda: "other", database=None)
    result = pm._scrub(SimpleNamespace(engine=SimpleNamespace(url=url), chroma_client=client))
    assert result["vectors"] and seen == [(True, True)]
    client.get_collection("live").add(**vectors(5, 50))                  # and it goes on
    assert client.get_collection("live").count() == 10
