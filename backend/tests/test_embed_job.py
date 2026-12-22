"""A reading job keeps the embedding model loaded between its pages and releases it at the end (embed_job.py)."""
import pytest

from app.services import embed_job, llm_service as ls
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service


class Wire:
    def __init__(self):
        self.bodies = []

    def post(self, url, feature=None, json=None, timeout=None, **kw):
        self.bodies.append(json)
        n = len(json["input"])

        class R:
            def raise_for_status(self): pass
            def json(self): return {"embeddings": [[0.1]] * n}
        return R()


@pytest.fixture
def wire(monkeypatch):
    w = Wire()
    monkeypatch.setattr(ls.netguard, "post", w.post)
    monkeypatch.setattr(llm_service, "_check_embedding_model", lambda m: None)
    return w


def keep_alives(w):
    return [b.get("keep_alive", "unset") for b in w.bodies]


def test_without_a_job_every_batch_unloads_after_its_last_group(wire):
    for _ in range(3):                                               # three pages
        llm_service.generate_embeddings_batch("nomic-embed-text", ["a", "b"])
    assert keep_alives(wire) == [0, 0, 0]                            # as before: the cause of 3 loads


def test_in_a_job_the_model_stays_loaded_between_pages_and_is_released_once_at_the_end(wire):
    with embed_job.reading():
        for _ in range(3):
            llm_service.generate_embeddings_batch("nomic-embed-text", ["a", "b"])
        assert keep_alives(wire) == ["unset"] * 3                    # nothing unloads it between the pages
    assert keep_alives(wire) == ["unset"] * 3 + [0]                  # one release at the end
    assert wire.bodies[-1]["model"] == "nomic-embed-text"


def test_the_model_is_released_after_an_error_and_after_a_stop(wire):
    for exc in (RuntimeError("page 7 failed"), KeyboardInterrupt(), SystemExit()):
        wire.bodies.clear()
        with pytest.raises(type(exc)):
            with embed_job.reading():
                llm_service.generate_embeddings_batch("nomic-embed-text", ["a"])
                raise exc
        assert keep_alives(wire) == ["unset", 0], type(exc)
        assert not embed_job.active()


def test_a_job_inside_a_job_releases_only_at_the_outer_end(wire):
    with embed_job.reading():
        with embed_job.reading():
            llm_service.generate_embeddings_batch("m1", ["a"])
        assert keep_alives(wire) == ["unset"]
        llm_service.generate_embeddings_batch("m2", ["a"])
    assert [b["model"] for b in wire.bodies if b.get("keep_alive") == 0] == ["m1", "m2"]


def test_a_job_that_embedded_nothing_sends_nothing(wire):
    with embed_job.reading():
        pass
    assert wire.bodies == []


def test_a_failed_release_does_not_hide_the_result(monkeypatch, wire):
    def boom(*a, **k):
        raise ConnectionError("Ollama is gone")
    with embed_job.reading():
        llm_service.generate_embeddings_batch("m", ["a"])
        monkeypatch.setattr(ls.netguard, "post", boom)
    assert not embed_job.active()


def test_reading_a_document_is_one_job(wire, monkeypatch):
    seen = []
    monkeypatch.setattr(rag_service, "get_or_create_collection", lambda *a: type("C", (), {"name": "c"})())

    def pages(path):
        for _ in range(4):                                           # the semantic chunker of every page
            llm_service.generate_embeddings_batch("nomic-embed-text", ["s1", "s2"])
        seen.append(embed_job.active())
        raise RuntimeError("stopped")
    monkeypatch.setattr(rag_service, "_process_file_to_chunks", pages)
    with pytest.raises(RuntimeError):
        rag_service.add_document(1, 1, "x.pdf")
    assert seen == [True]
    assert keep_alives(wire) == ["unset"] * 4 + [0]
