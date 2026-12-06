"""A search finds the passages that are there: ChromaDB's graph search leaves some out (protected_collection.search)."""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
import pytest

from app.core.chroma_store import open_chroma
from app.services import protected_collection
from app.services.protected_collection import wrap
from test_secure_index import DOCS, EMBS, METAS, WHERE_DOCS, WHERES, same

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EVERYTHING = ["documents", "metadatas", "distances", "embeddings"]


class Forgetful:
    """A collection whose search does not reach its first passage, as a graph without a link to it."""

    def __init__(self, inner):
        self._inner, self.asked = inner, []

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def query(self, **kw):
        self.asked.append(kw)
        full = self._inner.query(**kw)
        for n, ids in enumerate(full["ids"]):
            keep = [k for k, id_ in enumerate(ids) if id_ != "p0"]
            for part in ("ids", "distances", "documents", "metadatas"):
                if full.get(part) is not None:
                    full[part][n] = [full[part][n][k] for k in keep]
        return full


def collection(tmp_path, n, dim=8):
    col = open_chroma(str(tmp_path / "chroma")).get_or_create_collection("passages")
    vectors = np.random.default_rng(4).normal(size=(n, dim)).astype(np.float32)
    for s in range(0, n, 500):
        part = range(s, min(n, s + 500))
        col.add(ids=[f"p{i}" for i in part], embeddings=vectors[s:s + 500].tolist(), documents=[f"text {i}" for i in part],
                metadatas=[{"source": f"/up/{i % 5}.pdf", "n": i} for i in part])
    return col, vectors


@pytest.mark.parametrize("n", [1, 2, 40, 1000])
def test_a_passage_without_a_link_is_found(tmp_path, n):
    col, vectors = collection(tmp_path, n)
    found = wrap(Forgetful(col)).query(query_embeddings=[vectors[0].tolist()], n_results=n)
    assert found["ids"][0][0] == "p0" and len(found["ids"][0]) == n == len(set(found["ids"][0]))
    assert found["documents"][0][0] == "text 0" and found["metadatas"][0][0]["n"] == 0 and found["distances"][0][0] < 1e-6
    assert found["distances"][0] == sorted(found["distances"][0])


def test_the_nearest_are_found_whatever_the_filter(tmp_path):
    col, vectors = collection(tmp_path, 300)
    for q in (vectors[5], vectors[200] + 0.1):
        away = ((vectors - q) ** 2).sum(1)
        for allowed, where in (([0], {"source": "/up/0.pdf"}), ([1, 3], {"source": {"$in": ["/up/1.pdf", "/up/3.pdf"]}})):
            want = [f"p{i}" for i in np.argsort(away) if i % 5 in allowed][:60]
            assert wrap(Forgetful(col)).query(query_embeddings=[q.tolist()], n_results=60, where=where)["ids"][0] == want


def test_the_same_answer_as_chromadb(tmp_path):
    col = open_chroma(str(tmp_path / "chroma")).get_or_create_collection("shape")
    col.add(ids=list("abcdef"), documents=DOCS, embeddings=EMBS, metadatas=METAS)
    mine, theirs = wrap(col), col
    cases = [{"where": w} for w in WHERES] + [{"where_document": w} for w in WHERE_DOCS] + [{"where": {"s": "x"}, "where_document": {"$contains": "a"}}]
    for case in cases + [{}]:
        for include in (EVERYTHING, ["documents", "metadatas"], ["embeddings"], ["distances"], []):
            for k in (1, 3, 50):
                kw = dict(query_embeddings=[[1, 0.1, 0.02], [0.3, 0.9, 0.04]], n_results=k, include=include, **case)
                a, b = mine.query(**kw), theirs.query(**kw)
                assert set(a) == set(b) and same(a, b) and sorted(a["included"]) == sorted(b["included"]), (kw, a, b)
                assert [x for x in sorted(a) if a[x] is None] == [x for x in sorted(b) if b[x] is None]
    a, b = mine.query(query_embeddings=[[1, 0.1, 0.02]]), theirs.query(query_embeddings=[[1, 0.1, 0.02]])
    assert same(a, b) and set(a) == set(b)


def test_a_vector_of_another_length_is_refused_as_before(tmp_path):
    col, _ = collection(tmp_path, 5)
    with pytest.raises(Exception, match="dimension"):
        wrap(col).query(query_embeddings=[[1.0, 2.0]], n_results=2)


def test_an_empty_collection(tmp_path):
    col = open_chroma(str(tmp_path / "chroma")).get_or_create_collection("empty")
    assert wrap(col).query(query_embeddings=[[1.0, 2.0]], n_results=2)["ids"] == [[]]


def test_another_measure_is_left_to_chromadb(tmp_path):
    col = open_chroma(str(tmp_path / "chroma")).get_or_create_collection("cosine", metadata={"hnsw:space": "cosine"})
    col.add(ids=["a", "b"], embeddings=[[1.0, 0.0], [0.0, 5.0]], documents=["x", "y"])
    got = wrap(col).query(query_embeddings=[[0.0, 1.0]], n_results=2)
    assert got["ids"] == [["b", "a"]] and abs(got["distances"][0][0]) < 1e-6


def test_a_big_collection_is_searched_wider(tmp_path):
    col, vectors = collection(tmp_path, protected_collection.EXACT_MOST + 1)
    inner = Forgetful(col)
    got = wrap(inner).query(query_embeddings=[vectors[5].tolist()], n_results=15, include=EVERYTHING)
    assert inner.asked[0]["n_results"] == protected_collection.WIDTH and inner.asked[0]["include"] == ["distances"]
    assert got["ids"][0][0] == "p5" and len(got["ids"][0]) == len(got["documents"][0]) == len(got["embeddings"][0]) == 15
    want = np.sort(((vectors - vectors[5]) ** 2).sum(1))[:15]
    assert np.allclose(got["distances"][0], want, atol=1e-4)
    few = wrap(inner).query(query_embeddings=[vectors[6].tolist()], n_results=15, where={"n": {"$lt": 7}})
    assert len(few["ids"][0]) == 6 and "p6" == few["ids"][0][0]                        # p1 to p6; p0 cannot be reached here


def test_a_passage_deleted_while_searching_is_left_out(tmp_path):
    col, vectors = collection(tmp_path, 20)

    class Deleting(Forgetful):
        def get(self, *a, **kw):
            got = self._inner.get(*a, **kw)
            if "ids" not in kw:
                self._inner.delete(ids=["p1"])
            return got
    got = wrap(Deleting(col)).query(query_embeddings=[vectors[1].tolist()], n_results=20)
    assert len(got["ids"][0]) == 19 and "p1" not in got["ids"][0] and len(got["documents"][0]) == len(got["distances"][0]) == 19


BUILD = """
import sys, chromadb
c = chromadb.PersistentClient(path=sys.argv[1]).get_or_create_collection("again")
v = [[float(i), 2.0, 1.0] + [0.5] * 5 for i in range(40)]
ids = [f"p{i}" for i in range(40)]
c.add(ids=ids, embeddings=v, documents=["t"] * 40, metadatas=[{"d": 1}] * 40)
for s in range(0, 40, 10):       # read again: passages are replaced
    c.upsert(ids=ids[s:s + 10:2], embeddings=v[s:s + 10:2], documents=["t"] * 5, metadatas=[{"d": 2}] * 5)
"""
ASK = """
import sys, json, chromadb
sys.path.insert(0, sys.argv[2])
from app.services.protected_collection import wrap
c = wrap(chromadb.PersistentClient(path=sys.argv[1]).get_collection("again"))
r = [c.query(query_embeddings=[[k + 0.2, 2.0, 1.0] + [0.5] * 5], n_results=40, include=["distances"]) for k in range(40)]
print(json.dumps([[len(x["ids"][0]), x["ids"][0][0], round(x["distances"][0][0], 3)] for x in r]))
"""


def test_every_start_finds_all_and_the_same_nearest(tmp_path):
    """The graph is built anew at every start, and differently each time; what a search finds must not depend on that."""
    def run(code, *args):
        r = subprocess.run([sys.executable, "-W", "ignore", "-c", code, *map(str, args)], capture_output=True, text=True, timeout=300)
        assert r.returncode == 0, r.stderr[-1000:]
        return r.stdout
    run(BUILD, tmp_path / "s")
    for start in range(14):
        shutil.copytree(tmp_path / "s", tmp_path / f"c{start}")
        got = json.loads(run(ASK, tmp_path / f"c{start}", BACKEND).strip().splitlines()[-1])
        assert got == [[40, f"p{k}", 0.04] for k in range(40)], start
