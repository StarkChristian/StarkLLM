"""Temporary diagnosis: which part of the churn makes ChromaDB crash on macOS (run one test per process)."""
from app.core import chroma_store

from test_index_space import _vectors, service, store  # noqa: F401


def _churn(service, store, rounds, every, action):
    coll = service._open_or_create("user_1_workspace_1")
    coll.add(ids=["keep"], embeddings=_vectors(1, 1), documents=["stays"], metadatas=[{"source": "a"}])
    for r in range(rounds):
        ids = [f"d{r}_{j}" for j in range(100)]
        coll.add(ids=ids, embeddings=_vectors(100, r), documents=["t"] * 100, metadatas=[{"source": "b"}] * 100)
        coll.delete(where={"source": "b"})
        if every and r % every == every - 1:
            action(coll)
    assert coll.count() == 1


def test_churn_only(service, store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    _churn(service, store, 180, 0, None)


def test_churn_with_reopen_only(service, store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    monkeypatch.setattr(chroma_store, "_compactor", None)              # the engine is dropped and opened again
    _churn(service, store, 180, 20, lambda coll: chroma_store.release_now(store))


def test_churn_with_rebuild_only(service, store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    _churn(service, store, 180, 20, lambda coll: service.compact_collection("user_1_workspace_1"))


def test_churn_with_both(service, store, monkeypatch):
    monkeypatch.setattr(chroma_store, "RELEASE_DELAY", 3600.0)
    _churn(service, store, 180, 20, lambda coll: (chroma_store.release_now(store), chroma_store.release_now(store)))
