"""After the next start, the text of a deleted document, workspace or knowledge base folder is in no file of the search
index, and nothing else changed. The clean-up runs before anything opens the store, so the tests fill and read the store in
processes of their own, like an engine that ran before and one that runs after."""
import json
import os
import random
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

import pytest

from app.core import chroma_clean
from app.core.chroma_clean import Skipped, clean, clean_at_start

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KILL_ROUNDS = int(os.environ.get("STARKLLM_KILL_ROUNDS", "4"))

PRELUDE = """
import sys, os, json
sys.path.insert(0, {backend!r})
from app.core.chroma_store import open_chroma
from app.core.config import settings
settings.CHROMA_PERSIST_DIRECTORY = {folder!r}
from app.services.protected_collection import wrap
client = open_chroma({folder!r})
def vectors(n, at=0):
    return [[float((i + at) % 13) + 1, float((i + at) % 7), (i + at) / 50.0] + [0.5] * 5 for i in range(n)]
def fill(col, mark, n=40):
    col.add(ids=[f"{{mark}}-{{i}}" for i in range(n)], documents=[f"Letter {{mark}} passage {{i}}. " + "Some more words. " * 12 for i in range(n)],
            metadatas=[{{"source": f"/up/{{mark}}.txt", "chunk": i}} for i in range(n)], embeddings=vectors(n, sum(map(ord, mark))))
def space(name):
    return wrap(client.get_or_create_collection(name))
"""

DUMP = """
import sys, json, chromadb
out = []
for folder in sys.argv[2:]:
    client = chromadb.PersistentClient(path=folder)
    state = {}
    for c in sorted(client.list_collections(), key=lambda c: c.name):
        def read():
            g = c.get(include=["documents", "metadatas", "embeddings"])
            rows = sorted(zip(g["ids"], g["documents"], (json.dumps(m, sort_keys=True) for m in g["metadatas"]), [[round(float(x), 4) for x in e] for e in g["embeddings"]]))
            n = c.count()
            # The search finds passages that are there, each with its text and its own distance. Which ones is not compared:
            # ChromaDB's graph is approximate and built anew at every start, and it can miss even the nearest passage.
            vector = dict(zip(g["ids"], g["embeddings"]))
            right = True
            for k in (1, 6, 12) if n else ():
                ask = [float(k), 2.0, 1.0] + [0.5] * 5
                q = c.query(query_embeddings=[ask], n_results=n)
                right = right and bool(q["ids"][0]) and all(q["documents"][0]) and all(
                    i in vector and (c.metadata or {}).get("hnsw:space") == "cosine"
                    or i in vector and abs(sum((float(x) - y) ** 2 for x, y in zip(vector[i], ask)) - d) < 0.01 * (1 + d)
                    for i, d in zip(q["ids"][0], q["distances"][0]))
            return [n, rows, right]
        state[c.name] = read()
        if sys.argv[1] == "write":   # the engine goes on working
            c.add(ids=["after-1", "after-2"], documents=["after", "after"], metadatas=[{"source": "n"}] * 2, embeddings=[[1.0] * 8] * 2)
            c.delete(ids=["after-2"])
            state[c.name] += [read()]
    out.append(state)
print(json.dumps(out))
"""


def run(code, *args, **kw):
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", code, *args], capture_output=True, text=True, timeout=600, **kw)
    assert r.returncode == 0, r.stderr[-1500:]
    return r.stdout


def engine(folder, code):
    """An engine that ran before: fills the store and is gone."""
    return run(PRELUDE.format(backend=BACKEND, folder=str(folder)) + code)


def dump(*folders, write=False):
    return json.loads(run(DUMP, "write" if write else "read", *map(str, folders)).strip().splitlines()[-1])


def files(folder):
    return {os.path.relpath(os.path.join(b, f), folder): os.path.join(b, f) for b, _d, fs in os.walk(folder) for f in fs}


def traces(folder, mark):
    out = []
    for rel, path in files(folder).items():
        with open(path, "rb") as f:
            if mark.lower().encode() in f.read().lower():
                out.append(rel)
    return out


def in_fulltext_index(folder, mark):
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    try:
        con.execute("CREATE VIRTUAL TABLE temp.words USING fts5vocab('main', 'embedding_fulltext_search', 'row')")
        return {mark.lower()[i:i + 3] for i in range(len(mark) - 2)} & {t for (t,) in con.execute("SELECT term FROM temp.words")}
    finally:
        con.close()


def same_after_cleaning(folder, whole=True):
    """Clean the store; everything in it must read the same as in an untouched copy, also after more work."""
    control = str(folder) + "-control"
    shutil.rmtree(control, ignore_errors=True)
    shutil.copytree(folder, control)
    result = clean_at_start(str(folder))
    assert result == ("done" if whole else "again"), result
    assert chroma_clean.needed(str(folder)) is (not whole)
    # Each in a process of its own: hnswlib writes uncleared memory into new index files, and a process that has read the
    # untouched copy has the deleted text in its memory (on Windows it was found in the cleaned store's files for that).
    a, = dump(control, write=True)
    b, = dump(folder, write=True)
    assert a == b, [k for k in a if a[k] != b.get(k)]
    assert all(v[2] and v[3][2] for v in b.values())
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    assert con.execute("PRAGMA integrity_check").fetchone() == ("ok",)
    con.close()
    return b


DOC, OTHER, SPACE, FOLDER = "QZXVKJ", "WYQJXK", "XQWZJV", "KVXZQY"     # letters in no other text here


# --- what is deleted is gone, the rest is the same ----------------------------------------------------------------

@pytest.mark.parametrize("n", [40, 1300], ids=["small", "saved index"])
def test_a_deleted_document(tmp_path, n):
    engine(tmp_path / "c", f"a = space('user_1_workspace_1'); fill(a, '{DOC}', {n}); fill(a, '{OTHER}', 60)\n"
           f"a.delete(where={{'source': '/up/{DOC}.txt'}}); print(a.count())")
    folder = str(tmp_path / "c")
    assert traces(folder, f"letter {DOC}")                                # ChromaDB leaves it there
    state = same_after_cleaning(folder)
    assert traces(folder, f"letter {DOC}") == [] and not in_fulltext_index(folder, DOC)
    assert state["user_1_workspace_1"][0] == 60
    if n == 40:
        assert traces(folder, DOC) == []                                  # nor its file name


def test_a_document_that_was_indexed_again_and_a_changed_memory(tmp_path):
    engine(tmp_path / "c", f"""
a = space('user_1_workspace_1'); fill(a, '{OTHER}', 30)
ids = [f'p{{i}}' for i in range(10)]
for text in ('Letter {DOC}', 'New text'):
    a.delete(where={{'source': '/up/a.txt'}})
    a.upsert(ids=ids, documents=[f'{{text}} {{i}}' for i in range(10)], metadatas=[{{'source': '/up/a.txt'}}] * 10, embeddings=vectors(10))
a.upsert(ids=['u'], documents=['{SPACE}'], metadatas=[{{'source': 'u'}}], embeddings=vectors(1))
a.upsert(ids=['u'], documents=['replaced'], metadatas=[{{'source': 'u'}}], embeddings=vectors(1))
m = space('long_term_memory')
m.add(ids=['m'], documents=['The user likes {FOLDER}'], metadatas=[{{'workspace_id': 1}}], embeddings=vectors(1))
m.update(ids=['m'], documents=['The user likes tea'], embeddings=vectors(1))
m.update(ids=['m'], metadatas=[{{'workspace_id': 1, 'pinned': True}}])
""")
    state = same_after_cleaning(tmp_path / "c")
    for mark in (DOC, SPACE, FOLDER):
        assert traces(tmp_path / "c", mark) == [], mark
    assert state["long_term_memory"][1][0][1] == "The user likes tea" and "pinned" in state["long_term_memory"][1][0][2]
    assert state["user_1_workspace_1"][0] == 41


@pytest.mark.parametrize("n", [40, 1300], ids=["small", "saved index"])
def test_a_deleted_workspace_and_a_knowledge_base_folder(tmp_path, n):
    """The same calls as api/workspaces._purge_workspace_data and kb_service.delete_folder."""
    engine(tmp_path / "c", f"""
fill(space('user_1_workspace_7'), '{SPACE}', {n}); fill(space('user_1_workspace_8'), '{OTHER}', 50)
kb = space('user_1_knowledge_base')
for doc, mark in ((1, '{FOLDER}'), (2, '{OTHER}')):
    kb.add(ids=[f'kb{{doc}}-{{i}}' for i in range(30)], documents=[f'Letter {{mark}} {{i}}' for i in range(30)], embeddings=vectors(30, doc),
           metadatas=[{{'document_id': doc, 'file_name': mark}} for i in range(30)])
client.delete_collection('user_1_workspace_7')
kb.delete(where={{'document_id': {{'$in': [1]}}}})
""")
    folder = str(tmp_path / "c")
    assert traces(folder, f"letter {SPACE}") and traces(folder, f"letter {FOLDER}")
    state = same_after_cleaning(folder)
    for mark in (SPACE, FOLDER):
        assert traces(folder, mark) == [] and not in_fulltext_index(folder, mark)
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    live = {r[0] for r in con.execute("select id from segments")}
    con.close()
    assert [d for d in os.listdir(folder) if os.path.isdir(os.path.join(folder, d)) and d not in live] == []   # nor its vectors
    assert sorted(state) == ["user_1_knowledge_base", "user_1_workspace_8"] and state["user_1_knowledge_base"][0] == 30


def test_the_product_asks_for_it(tmp_path, monkeypatch):
    """Every way to delete or replace text takes the note away, before the text is deleted."""
    from app.core.config import settings
    from app.services import protected_collection as pc
    monkeypatch.setattr(settings, "CHROMA_PERSIST_DIRECTORY", str(tmp_path))
    monkeypatch.setattr(pc, "seal_documents", lambda d: d)
    mark = tmp_path / chroma_clean.MARK
    had = []

    class Inner:
        ids = []

        def get(self, **k):
            return {"ids": self.ids}

        def __getattr__(self, name):
            return lambda *a, **k: had.append((name, mark.exists()))
    col = pc.ProtectedCollection(Inner())

    def after(call):
        mark.write_text("1")
        had.clear()
        call()
        return mark.exists(), had[-1][1]
    assert after(lambda: col.add(ids=["a"], documents=["x"])) == (True, True)
    assert after(lambda: col.upsert(ids=["a"], documents=["x"])) == (True, True)            # a new one
    Inner.ids = ["a"]
    assert after(lambda: col.upsert(ids=["a"], documents=["x"])) == (False, False)          # in place of an old one
    assert after(lambda: col.update(ids=["a"], metadatas=[{}])) == (False, False)
    assert after(lambda: col.delete(where={"source": "a"})) == (False, False)
    from app.api import workspaces
    from app.services import rag_service as rag
    for module, words in ((workspaces, "_purge_workspace_data(db, ws, ws.user_id)"), (rag, "collection_names .recreate (")):
        with open(module.__file__, encoding="utf-8") as f:
            src = f.read()
        before = src[:src.index(words)]
        assert "note_deleted" in before[-400:], module.__name__


def test_what_is_deleted_only_at_the_next_start_is_cleaned_at_the_one_after(tmp_path):
    """index_deletions: the clean-up comes before it in the start sequence and notes that all is clean."""
    folder = str(tmp_path / "c")
    engine(folder, f"fill(space('user_1_workspace_7'), '{SPACE}', 20); fill(space('user_1_workspace_8'), '{OTHER}', 20); "
           f"from app.core import index_deletions; index_deletions.note({folder!r}, 'user_1_workspace_7')")
    assert clean_at_start(folder) == "done" and not chroma_clean.needed(folder)
    engine(folder, f"from app.core import index_deletions; assert index_deletions.settle({folder!r}, client, None) == 0")
    assert chroma_clean.needed(folder) and traces(folder, f"letter {SPACE}")
    same_after_cleaning(folder)
    assert traces(folder, SPACE) == []


def test_many_collections_are_the_same_before_and_after(tmp_path):
    engine(tmp_path / "c", f"""
import random
random.seed(3)
for k in range(63):
    a = space(f'user_{{k}}_workspace_{{k}}')
    fill(a, f'keep{{k}}', 1100 if k in (5, 40) else random.randint(1, 60))
    if k % 3: fill(a, f'{DOC}{{k}}', 25); a.delete(where={{'source': f'/up/{DOC}{{k}}.txt'}})
    if k % 4 == 1: fill(a, f'second{{k}}', 12)
    if k % 7 == 2: a.delete(ids=[f'keep{{k}}-0'])
for k in (3, 9, 62): client.delete_collection(f'user_{{k}}_workspace_{{k}}')
""")
    state = same_after_cleaning(tmp_path / "c")
    assert len(state) == 60 and traces(tmp_path / "c", f"letter {DOC}") == []


# large buffers are taken from freed memory, as Windows does, instead of fresh pages
HEAP = {"MALLOC_MMAP_THRESHOLD_": "1073741824", "MALLOC_TRIM_THRESHOLD_": "1073741824", "MALLOC_ARENA_MAX": "1"}


def test_the_engine_that_cleaned_does_not_write_it_back(tmp_path):
    """The start sequence as it is: one process cleans, then opens the store and makes new index files, into which hnswlib
    writes uncleared memory. What the clean-up has read must not be in it."""
    for k in range(3):
        folder = tmp_path / f"c{k}"
        engine(folder, f"""
for k in range(40):
    a = space(f'user_{{k}}_workspace_{{k}}'); fill(a, f'keep{{k}}', 10); fill(a, f'{DOC}{{k}}', 25); a.delete(where={{'source': f'/up/{DOC}{{k}}.txt'}})
""")
        assert traces(folder, f"letter {DOC}")
        code = (f"import sys; sys.path.insert(0, {BACKEND!r}); from app.core.chroma_clean import clean_at_start; "
                "assert clean_at_start(sys.argv[2], say=lambda *a, **k: None) == 'done'") + DUMP
        state = json.loads(run(code, "write", str(folder), env={**os.environ, **HEAP}).strip().splitlines()[-1])[0]
        assert len(state) == 40 and all(v[0] == 10 for v in state.values())
        assert traces(folder, f"letter {DOC}") == [] and not chroma_clean.needed(str(folder))


def test_the_start_cleans_in_a_process_of_its_own(dirty, monkeypatch):
    """The engine process never reads the deleted text: at the start the store is cleaned in a child process."""
    def here(*a, **k):
        raise AssertionError("cleaned in the engine process")
    monkeypatch.setattr(chroma_clean, "_clean_store", here)
    assert clean_at_start(dirty, say=lambda *a, **k: None) == "done"
    assert traces(dirty, f"letter {DOC}") == []


def test_what_is_written_after_the_newest_document_was_deleted(tmp_path):
    """The log's numbers: the rows of the newest document go, and the next ones must not get their numbers."""
    folder = tmp_path / "c"
    engine(folder, f"a, b = space('user_1_workspace_1'), space('user_1_workspace_2'); fill(a, '{OTHER}', 20); fill(b, '{OTHER}', 20)\n"
           f"fill(b, '{DOC}', 20); b.delete(where={{'source': '/up/{DOC}.txt'}})")
    assert clean_at_start(str(folder)) == "done"
    for k in range(3):
        out = engine(folder, f"a, b = space('user_1_workspace_1'), space('user_1_workspace_2'); fill(a, 'a{k}', 3); fill(b, 'b{k}', 4)\n"
                     f"b.delete(where={{'source': '/up/b{k}.txt'}}); print(a.count(), b.count())")
        assert out.split() == [str(20 + 3 * (k + 1)), "20"]
        assert clean_at_start(str(folder)) == "done"
    out = engine(folder, "a = space('user_1_workspace_1'); fill(a, 'grow', 1500); a.delete(where={'source': '/up/grow.txt'}); fill(a, 'last', 4); print(a.count())")
    assert out.split() == ["33"]
    assert same_after_cleaning(folder)["user_1_workspace_1"][0] == 33
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    assert con.execute("select count(*) from embeddings_queue where topic = ?", (chroma_clean.PLACEHOLDER,)).fetchone()[0] <= 1
    con.close()


def test_protected_text_and_the_names_beside_it(tmp_path):
    folder = tmp_path / "c"
    engine(folder, f"""
from app.core import crypto
from app.core.protection import protection
protection.set_directory({str(tmp_path / 'protection')!r}); protection.set_key(b'k' * 32); protection.mark_enabled(True)
a = space('user_1_workspace_1'); fill(a, '{DOC}'); fill(a, '{OTHER}')
assert b'Letter' not in open({str(folder)!r} + '/chroma.sqlite3', 'rb').read()
a.delete(where={{'source': '/up/{DOC}.txt'}})
import time; time.sleep(6)   # the clean-up of the index files that protection asks for
""")
    assert traces(folder, DOC)                                            # the file name
    same_after_cleaning(folder)
    assert traces(folder, DOC) == []
    out = engine(folder, f"""
from app.core.protection import protection
protection.set_directory({str(tmp_path / 'protection')!r}); protection.set_key(b'k' * 32)
g = space('user_1_workspace_1').get(include=['documents']); print(sum('Letter {OTHER}' in d for d in g['documents']))""")
    assert out.split() == ["40"]


def test_the_encrypted_index_is_not_touched(tmp_path):
    folder = tmp_path / "c"
    engine(folder, f"""
from app.services import secure_index as si
store = si.SecureStore({str(tmp_path / 'secure' / 'index.db')!r}, state=type('S', (), {{'key': b'k' * 32}})())
col = si.SecureClient(store).get_or_create_collection('user_1_workspace_1'); fill(col, '{OTHER}', 20); store.close()
a = space('user_1_workspace_1'); fill(a, '{DOC}', 20); client.delete_collection('user_1_workspace_1')   # moved to it
""")
    with open(tmp_path / "secure" / "index.db", "rb") as f:
        before = f.read()
    assert clean_at_start(str(folder)) == "done"
    with open(tmp_path / "secure" / "index.db", "rb") as f:
        assert f.read() == before
    assert traces(folder, DOC) == []


def test_the_lengths_of_a_cosine_index_are_not_touched(tmp_path):
    folder = tmp_path / "c"
    out = engine(folder, f"""
for s in ('cosine', 'l2'):
    c = client.create_collection(f'user_1_{{s}}', metadata={{'hnsw:space': s}}); fill(wrap(c), '{OTHER}', 1300); print(s, c.id)
""")
    ids = dict(line.split() for line in out.splitlines())
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    path = {s: os.path.join(folder, con.execute("select id from segments where scope='VECTOR' and collection=?", (i,)).fetchone()[0],
                            "length.bin") for s, i in ids.items()}
    con.close()
    with open(path["cosine"], "rb") as f:
        before = f.read()
    same_after_cleaning(folder)
    # the dump has written to both since; the first bytes are what matters here
    with open(path["cosine"], "rb") as f:
        assert f.read(200) == before[:200] and before[:200].strip(b"\0")
    with open(path["l2"], "rb") as f:
        assert not f.read().strip(b"\0")


# --- the log rows ChromaDB has not applied yet ---------------------------------------------------------------------

def put_back(folder, rows):
    """As after a crash: the log has these rows, the rest of the store does not know them yet."""
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    con.executemany("INSERT INTO embeddings_queue VALUES (?, ?, ?, ?, ?, ?, ?, ?)", rows)
    con.commit()
    con.close()


def log(folder):
    con = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"))
    try:
        return con.execute("SELECT * FROM embeddings_queue ORDER BY seq_id").fetchall()
    finally:
        con.close()


@pytest.mark.parametrize("what", ["delete", "add", "add and delete", "update", "upsert"])
def test_pending_rows_are_applied_by_the_next_engine(tmp_path, what):
    folder = tmp_path / "c"
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{OTHER}', 30); fill(a, '{DOC}', 10); a.delete(ids=['{DOC}-0', '{DOC}-1'])")
    shutil.copytree(folder, tmp_path / "before")
    work = {"delete": f"a.delete(ids=[f'{OTHER}-{{i}}' for i in range(5)])",
            "add": "fill(a, 'pending', 6)",
            "add and delete": f"fill(a, 'pending', 6); a.delete(ids=['pending-1', '{OTHER}-3'])",
            "update": f"a.update(ids=['{OTHER}-2'], documents=['new words'], embeddings=vectors(1), metadatas=[{{'source': 'new'}}])",
            "upsert": f"a.upsert(ids=['{OTHER}-2', 'fresh'], documents=['new words', 'fresh'], embeddings=vectors(2), metadatas=[{{'source': 'new'}}] * 2)"}[what]
    engine(folder, f"a = space('user_1_workspace_1'); {work}")
    old = {r[0] for r in log(tmp_path / "before")}
    pending = [r for r in log(folder) if r[0] not in old]
    assert pending
    put_back(tmp_path / "before", pending)
    state = same_after_cleaning(tmp_path / "before", whole=False)         # it says so and comes again
    assert state["user_1_workspace_1"] == dump(folder, write=True)[0]["user_1_workspace_1"]
    # once they are applied, the next start finishes
    assert clean_at_start(str(tmp_path / "before")) == "done"


def test_no_pending_row_is_changed(tmp_path):
    folder = tmp_path / "c"
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{OTHER}', 30); fill(a, '{DOC}', 10); a.delete(where={{'source': '/up/{DOC}.txt'}})")
    top = log(folder)[-1]
    rows = [(top[0] + 1 + i, top[1], op, top[3], f"{OTHER}-{i}", vec, enc, meta) for i, (op, vec, enc, meta) in
            enumerate([(3, None, None, None), (0, b"\0" * 32, "FLOAT32", '{"chroma:document": "later"}'), (3, None, None, None)])]
    put_back(folder, rows)
    assert clean_at_start(str(folder)) == "again"
    assert [r for r in log(folder) if r[0] > top[0] and r[3] != chroma_clean.PLACEHOLDER] == rows
    assert traces(folder, f"letter {DOC}") == []                          # what is applied is cleaned all the same


WORKER = """
import random, time
random.seed({seed})
cols = [space(f'user_1_workspace_{{k}}') for k in range(4)]
print('ready', flush=True)
i = {seed} * 100000
while True:
    i += 1
    c = random.choice(cols)
    if random.random() < 0.55:
        fill(c, f'doc{{i}}', random.choice((1, 5, 30, 200)))
    else:
        got = c.get(limit=1, offset=random.randint(0, max(0, c.count() - 1)), include=['metadatas'])
        if got['ids']:
            c.delete(where={{'source': got['metadatas'][0]['source']}})
"""


@pytest.mark.skipif(os.name == "nt", reason="kill -9")
def test_killed_in_the_middle_again_and_again(tmp_path):
    folder = tmp_path / "c"
    random.seed(11)
    waiting = broken = 0
    for k in range(KILL_ROUNDS):
        p = subprocess.Popen([sys.executable, "-W", "ignore", "-c", PRELUDE.format(backend=BACKEND, folder=str(folder)) + WORKER.format(seed=k + 1)],
                             stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        assert p.stdout.readline().strip() == b"ready"
        time.sleep(random.uniform(0.05, 0.9))
        p.send_signal(signal.SIGKILL)
        p.wait()
        control = str(folder) + "-control"
        shutil.rmtree(control, ignore_errors=True)
        shutil.copytree(folder, control)
        chroma_clean.note_deleted(str(folder))                            # also when it was killed before its first deletion
        result = clean_at_start(str(folder), say=lambda *a, **kw: None)
        assert result in ("done", "again"), (k, result)
        waiting += result == "again"
        try:
            a, = dump(control)
        except AssertionError as e:
            # ChromaDB itself: killed while it saves an index, it cannot open it again, also without any clean-up
            assert "hnsw segment" in str(e), e
            broken += 1
            shutil.rmtree(folder)
            continue
        b, = dump(folder)
        assert a == b, (k, result)
        if k % 8 == 7:
            shutil.rmtree(folder)                                         # or the indexes grow until they are always being saved
    print(f"{KILL_ROUNDS} rounds, {waiting} with rows not applied yet, {broken} broken by ChromaDB itself")
    assert broken <= KILL_ROUNDS // 10 + 1


@pytest.mark.skipif(os.name == "nt", reason="kill -9")
def test_the_clean_up_itself_is_killed(tmp_path):
    folder = tmp_path / "c"
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{OTHER}', 4000); fill(a, '{DOC}', 4000); a.delete(where={{'source': '/up/{DOC}.txt'}})")
    want, = dump(folder)
    random.seed(5)
    for k in range(KILL_ROUNDS):
        p = subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {BACKEND!r}); from app.core import chroma_clean as c; print('go', flush=True); c.clean({str(folder)!r})"],
                             stdout=subprocess.PIPE)
        p.stdout.readline()
        time.sleep(random.uniform(0.0, 0.25))
        p.send_signal(signal.SIGKILL)
        p.wait()
    assert dump(folder)[0] == want                                        # ChromaDB plays the journal back
    assert clean_at_start(str(folder)) == "done" and dump(folder)[0] == want
    assert traces(folder, f"letter {DOC}") == []


# --- when it does not run, or fails --------------------------------------------------------------------------------

@pytest.fixture()
def dirty(tmp_path):
    folder = tmp_path / "c"
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{OTHER}', 60); fill(a, '{DOC}', 300); a.delete(where={{'source': '/up/{DOC}.txt'}})")
    return str(folder)


def content(folder):
    out = {}
    for rel, path in files(folder).items():
        with open(path, "rb") as f:
            out[rel] = f.read()
    return out


def test_it_waits_and_touches_nothing(dirty, monkeypatch, capsys):
    before = content(dirty)
    assert clean_at_start(dirty, restore_pending=True).startswith("skipped: a restore")
    for state in ({"state": "running"}, {"state": "failed", "vector_swaps": {"a": "b"}}):
        assert clean_at_start(dirty, protection_state={"migration": state}).startswith("skipped: protection")
    with monkeypatch.context() as m:
        m.setattr(chroma_clean.shutil, "disk_usage", lambda p: type("D", (), {"free": int(2.1 * os.path.getsize(os.path.join(dirty, "chroma.sqlite3")))})())
        assert clean_at_start(dirty) == "skipped: not enough free disk space"
    with pytest.raises(Skipped, match="too big"):
        clean(dirty, max_bytes=1000)
    other = sqlite3.connect(os.path.join(dirty, "chroma.sqlite3"), isolation_level=None)
    other.execute("BEGIN IMMEDIATE")                                      # another engine on the same folder
    assert clean_at_start(dirty).startswith("skipped: the store is in use")
    other.execute("ROLLBACK")
    other.close()
    assert content(dirty) == before and "deleted text stays in its files for now" in capsys.readouterr().out
    assert clean_at_start(dirty, protection_state={"migration": {"state": "done"}}) == "done"
    assert clean_at_start(dirty) == "clean"                               # and not again at the next start


def test_not_while_the_store_is_open_in_this_process(dirty):
    from app.core.chroma_store import open_chroma
    from app.services.backup_service import close_vector_stores
    client = open_chroma(dirty)
    client.heartbeat()
    assert clean_at_start(dirty) == "skipped: the store is open already"
    client = None
    close_vector_stores(dirty)
    assert clean_at_start(dirty) == "done"


def test_not_while_collections_are_exchanged(tmp_path):
    folder = tmp_path / "c"
    engine(folder, "fill(space('user_1_workspace_1'), 'a', 5); fill(space('user_1_workspace_1__protecting'), 'a', 5)")
    assert clean_at_start(str(folder)) == "skipped: the search index is being changed"


def test_the_time_limit(dirty):
    want, = dump(dirty)
    with pytest.raises(sqlite3.OperationalError, match="interrupt"):
        clean(dirty, max_seconds=-1)
    assert dump(dirty)[0] == want and chroma_clean.needed(dirty)


def test_after_the_time_limit_it_is_tried_once_a_day(dirty, monkeypatch):
    with monkeypatch.context() as m:
        m.setattr(chroma_clean, "_clean_in_child", lambda folder: (_ for _ in ()).throw(sqlite3.OperationalError("interrupted")))
        assert clean_at_start(dirty).startswith("failed")
    assert clean_at_start(dirty).startswith("skipped: the last attempt did not come to its end")
    real = time.time
    monkeypatch.setattr(chroma_clean.time, "time", lambda: real() + chroma_clean.TRY_AGAIN + 1)
    assert clean_at_start(dirty) == "done"
    assert not os.path.exists(os.path.join(dirty, chroma_clean.TRIED))


@pytest.mark.skipif(os.name == "nt", reason="needs a limit on the size of files")
@pytest.mark.parametrize("room", [0, 4096 * 8, 4096 * 60])
def test_a_full_disk_leaves_the_store_as_it_is(dirty, room):
    """Files cannot grow past a limit, as on a disk that is full: the journal, the copy or the index itself."""
    want, = dump(dirty)
    size = os.path.getsize(os.path.join(dirty, "chroma.sqlite3"))
    out = run(f"import sys, signal, resource; sys.path.insert(0, {BACKEND!r})\nfrom app.core import chroma_clean as c\n"
              "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
              f"resource.setrlimit(resource.RLIMIT_FSIZE, ({room}, {room}))\nprint(c.clean_at_start({dirty!r}))")
    assert "failed: " in out and "cannot rollback" not in out             # and the cause is named, not the rollback
    assert chroma_clean.needed(dirty) and os.path.getsize(os.path.join(dirty, "chroma.sqlite3")) <= size
    assert dump(dirty)[0] == want
    assert clean_at_start(dirty) == "done" and dump(dirty)[0] == want and traces(dirty, f"letter {DOC}") == []


def test_an_attempt_that_never_ended_is_not_repeated_at_every_start(dirty, monkeypatch):
    tried = os.path.join(dirty, chroma_clean.TRIED)
    with monkeypatch.context() as m:
        m.setattr(chroma_clean, "_clean_in_child", lambda folder: (_ for _ in ()).throw(AssertionError if not os.path.exists(tried) else MemoryError()))
        assert clean_at_start(dirty).startswith("failed")                 # an error it can tell: tried again at the next start
    assert not os.path.exists(tried)
    run(f"import sys, os; sys.path.insert(0, {BACKEND!r}); from app.core import chroma_clean as c; "
        f"c._clean_in_child = lambda folder: os._exit(0); c.clean_at_start({dirty!r})")    # killed in it, as by the kernel
    assert os.path.exists(tried)
    assert clean_at_start(dirty).startswith("skipped: the last attempt did not come to its end")
    os.remove(tried)
    assert clean_at_start(dirty) == "done" and not os.path.exists(tried)


def test_the_folders_are_wiped_while_the_file_is_locked(dirty, monkeypatch):
    from app.core import chroma_store
    real, seen = chroma_store.wipe_index_leftovers, []

    def watched(folder, while_in_use=False, con=None):
        other = sqlite3.connect(os.path.join(folder, "chroma.sqlite3"), timeout=0, isolation_level=None)
        try:
            other.execute("BEGIN IMMEDIATE")
            seen.append("open")
        except sqlite3.OperationalError as e:
            seen.append(str(e))
        finally:
            other.close()
        return real(folder, while_in_use, con=con)
    monkeypatch.setattr(chroma_store, "wipe_index_leftovers", watched)
    assert clean(dirty) is True and seen == ["database is locked"]       # in this process: the start runs the same in a child


def test_the_size_limit_is_a_gigabyte():
    assert chroma_clean.MAX_BYTES == 1 << 30


def test_a_store_of_another_kind_or_a_damaged_one_never_stops_the_start(tmp_path):
    folder = tmp_path / "c"
    folder.mkdir()
    assert clean_at_start(str(tmp_path / "none")) == "clean"
    (folder / "chroma.sqlite3").write_bytes(b"not a database" * 1000)
    assert clean_at_start(str(folder)).startswith("failed")
    (folder / "chroma.sqlite3").unlink()
    con = sqlite3.connect(folder / "chroma.sqlite3")
    con.execute("create table x (y)")
    con.commit()
    con.close()
    assert clean_at_start(str(folder)) == "skipped: the store has another layout"


def test_a_path_with_signs_that_mean_something_in_an_address(tmp_path):
    folder = str(tmp_path / "Frau Müller #1 100% ok")
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{DOC}', 5); a.delete(where={{'source': '/up/{DOC}.txt'}})")
    assert clean_at_start(folder) == "done" and traces(folder, DOC) == []


# --- the start sequence and the backup ------------------------------------------------------------------------------

def test_the_engine_cleans_before_anything_opens_the_store(tmp_path):
    folder = tmp_path / "data" / "chroma"
    engine(folder, f"a = space('user_1_workspace_1'); fill(a, '{DOC}', 20); fill(a, '{OTHER}', 20); a.delete(where={{'source': '/up/{DOC}.txt'}})")
    out = run(f"import sys; sys.path.insert(0, {BACKEND!r})\nfrom app.core import chroma_clean as c\nreal = c.clean_at_start\n"
              "def watched(*a, **k):\n    m = sys.modules.get('chromadb.api.shared_system_client')\n"
              "    print('open stores:', len(m.SharedSystemClient._identifier_to_system) if m else 0, 'rag:', 'app.services.rag_service' in sys.modules)\n"
              "    return real(*a, **k)\nc.clean_at_start = watched\nimport app.main\n"
              "from app.services.rag_service import rag_service\nprint('count', rag_service.chroma_client.get_collection('user_1_workspace_1').count())",
              cwd=str(tmp_path))
    assert "open stores: 0 rag: False" in out and "Search index: done in" in out and "count 20" in out
    assert traces(folder, DOC) == [] and not chroma_clean.needed(str(folder))


def test_a_backup_has_no_journal_no_temporary_file_and_no_note(tmp_path, monkeypatch):
    from app.core.config import settings
    from app.core.protection import ProtectionState
    from app.services import backup_service as bk
    monkeypatch.setattr(settings, "TEMP_DIR", str(tmp_path / "tmp"))
    root = tmp_path / "data"
    engine(root / "chroma", f"fill(space('user_1_workspace_1'), '{OTHER}', 20)")
    for name in ("chroma.sqlite3-journal", "etilqs_abc", chroma_clean.MARK, chroma_clean.TRIED):
        (root / "chroma" / name).write_text("x")
    (root / "uploads").mkdir()
    (root / "uploads" / "1_travel-journal").write_text("a letter")        # a document of the user stays in it
    paths = bk.Paths(database="", uploads=str(root / "uploads"), chroma=str(root / "chroma"), protection_dir=str(root / "p"), root=str(root))
    (root / "chroma" / "chroma.sqlite3-journal").unlink()                 # SQLite would look at it while the copy is made
    manifest = None
    real = bk._walk
    monkeypatch.setattr(bk, "_walk", lambda top: list(real(top)) + ([(str(root / "chroma" / "etilqs_abc"), "chroma.sqlite3-journal")] if top == paths.chroma else []))
    manifest = bk.create_backup(str(tmp_path / "b.starkbackup"), "correct horse battery", paths=paths,
                                state=ProtectionState(paths.protection_dir), kdf=dict(time_cost=1, memory_kib=64, parallelism=1))
    names = [f.rsplit("/", 1)[-1] for f in manifest["files"]]
    assert "chroma.sqlite3" in names and "1_travel-journal" in names
    assert not [n for n in names if n.startswith(("etilqs_", ".deleted")) or n == "chroma.sqlite3-journal"]
    monkeypatch.setattr(bk, "_walk", real)
    assert bk.restore_test(str(tmp_path / "b.starkbackup"), "correct horse battery")["ok"]
