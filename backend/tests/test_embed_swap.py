"""A small PC (8 GB, no graphics card): Ollama holds one model at a time. A question about the documents loaded the
embedding model, which unloaded the chat model, and the answer loaded the chat model again, for every question. As a
last resort, once that was seen for two questions in a row, a question in a running chat is searched by its words and
the chat model stays loaded; the log says so. A PC that holds both models embeds every question as before."""
import logging
import time
import uuid

import pytest

from app.services import embed_swap, model_window
from app.services import llm_service as ls
from app.services.memory_service import memory_service
from app.services.rag_service import rag_service

CHAT, EMBEDDER = "qwen3:4b", "nomic-embed-text"
LETTER = "Stadtwerke Birkenfelde. Nachzahlung 187,42 Euro bis zum 27.11.2026."


class Ollama:
    """Holds `room` models; a request for one that is not loaded unloads the one used longest ago."""

    def __init__(self, room):
        self.room, self.loaded, self.loads, self.embedded = room, [], [], 0

    def use(self, model):
        name = model_window._name(model)
        if name in self.loaded:
            self.loaded.remove(name)
        else:
            self.loads.append(name)
            del self.loaded[:max(0, len(self.loaded) - self.room + 1)]
        self.loaded.append(name)

    def get(self, url, **kw):
        assert url.endswith("/api/ps")
        return Reply({"models": [{"name": n, "expires_at": "2999-01-01T00:00:00.123456789Z"} for n in self.loaded]})

    def post(self, url, json=None, **kw):
        self.use(json["model"])
        self.embedded += 1
        return Reply({"embedding": [0.1] * 8, "embeddings": [[0.1] * 8 for _ in json.get("input") or []]})


class Reply:
    def __init__(self, body):
        self.body, self.status_code = body, 200

    def json(self):
        return self.body

    def raise_for_status(self):
        pass

    def close(self):
        pass


@pytest.fixture
def pc(monkeypatch):
    def make(room):
        ollama = Ollama(room)
        monkeypatch.setattr(ls.netguard, "get", ollama.get)
        monkeypatch.setattr(ls.netguard, "post", ollama.post)
        monkeypatch.setattr(ls.llm_service, "base_url", "http://127.0.0.1:11434")
        monkeypatch.setattr(model_window, "_last_chat", {"model": CHAT, "window": 4096, "at": time.time()})
        embed_swap.forget()
        return ollama
    yield make
    embed_swap.forget()


def ask(ollama, n):
    """n questions of a chat: the search embeds the question, then the chat model answers."""
    vectors = []
    for i in range(n):
        vectors.append(ls.llm_service.embed_question(EMBEDDER, f"Wie hoch ist die Nachzahlung? ({i})"))
        ollama.use(CHAT)
    return vectors


def test_a_small_pc_stops_swapping_the_models(pc, caplog):
    ollama = pc(room=1)
    ollama.use(CHAT)                                        # the chat is running: its model is loaded
    with caplog.at_level(logging.WARNING):
        vectors = ask(ollama, 7)
    assert None not in vectors[:2]                          # two questions in a row show what this PC holds
    assert vectors[2:] == [None] * 5                        # from then on: by words, the chat model stays
    assert ollama.loads.count(CHAT) == 3, ollama.loads      # loaded for the chat, and again after these two questions
    assert ollama.loads.count(EMBEDDER) == 2
    assert caplog.text.count("do not fit together in the memory of this PC") == 1      # the last resort is logged, once


def test_one_unloaded_chat_model_is_no_reason(pc):
    ollama = pc(room=1)
    ollama.use(CHAT)
    ask(ollama, 1)                                          # once the chat model was unloaded ...
    ollama.room = 3
    ask(ollama, 1)                                          # ... the next question found room for both
    ollama.room = 1
    ollama.loaded[:] = [CHAT]
    assert ask(ollama, 1) == [[0.1] * 8]                    # so this is the first of two again


def test_a_pc_that_holds_both_embeds_every_question(pc):
    ollama = pc(room=3)
    ollama.use(CHAT)
    assert all(v == [0.1] * 8 for v in ask(ollama, 6))
    assert ollama.loads == [CHAT, EMBEDDER] and ollama.embedded == 6


def test_a_question_is_embedded_when_the_chat_model_has_to_be_loaded_anyway(pc):
    ollama = pc(room=1)
    ollama.use(CHAT)
    ask(ollama, 2)
    ollama.loaded.clear()                                   # after a pause Ollama has unloaded the chat model
    assert ls.llm_service.embed_question(EMBEDDER, "Wann ist die Rechnung f\u00e4llig?") == [0.1] * 8
    assert ls.llm_service.embed_question(EMBEDDER, "Und der Betrag?") == [0.1] * 8   # the embedding model is loaded


def test_it_is_found_out_again_after_an_hour(pc):
    ollama = pc(room=1)
    ollama.use(CHAT)
    ask(ollama, 2)
    key = (EMBEDDER, CHAT)
    embed_swap._seen[key]["at"] -= embed_swap.REMEMBER_SECONDS + 1
    ollama.room = 3                                         # the user closed a big program: both fit now
    assert all(v is not None for v in ask(ollama, 3))
    assert key not in embed_swap._seen


def test_a_chat_model_that_ollama_unloads_by_itself_teaches_nothing(pc, monkeypatch):
    ollama = pc(room=3)
    ollama.use(CHAT)
    soon = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 5))
    monkeypatch.setattr(ls.netguard, "get",
                        lambda url, **kw: Reply({"models": [{"name": n, "expires_at": soon} for n in ollama.loaded]}))
    assert embed_swap.chat_model_at_risk("http://127.0.0.1:11434", EMBEDDER) is None


def test_other_engines_are_not_watched(pc, monkeypatch):
    ollama = pc(room=1)
    ollama.use(CHAT)
    assert embed_swap.chat_model_at_risk("http://192.168.0.20:11434", EMBEDDER) is None    # an Ollama on another device
    monkeypatch.setattr(model_window, "_last_chat", {})
    assert embed_swap.chat_model_at_risk("http://127.0.0.1:11434", EMBEDDER) is None       # no chat yet
    monkeypatch.setattr(ls.netguard, "get", lambda *a, **k: (_ for _ in ()).throw(OSError("no answer")))
    monkeypatch.setattr(model_window, "_last_chat", {"model": CHAT, "window": 4096, "at": time.time()})
    assert ls.llm_service.embed_question(EMBEDDER, "Frage") == [0.1] * 8                   # the watch never stops a search


@pytest.mark.parametrize("hybrid", [True, False])
def test_the_documents_are_still_found_by_their_words(pc, hybrid):
    ollama = pc(room=1)
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 7
    cols = [rag_service.get_or_create_collection(ws_id, user_id), rag_service.get_or_create_kb_collection(user_id)]
    cols[0].add(ids=["a_p0_c0"], documents=[LETTER], metadatas=[{"source": "/data/a.pdf", "file_name": "a.pdf"}],
                embeddings=[[1.0, 0.0]])
    cols[1].add(ids=["k"], documents=["Stadtwerke im Wissen"], metadatas=[{"source": "/kb/k.pdf"}], embeddings=[[1.0, 0.0]])
    ollama.use(CHAT)
    ask(ollama, 2)
    before, status = ollama.embedded, {}
    try:
        ws, kb = rag_service.query_merged(ws_id, user_id, "Wie hoch ist die Nachzahlung der Stadtwerke?", use_kb=True,
                                          use_hybrid_search=hybrid, use_query_rewriting=False, translate_model="", status=status)
    finally:
        for c in cols:
            rag_service.chroma_client.delete_collection(c.name)
    assert [r["metadata"]["file_name"] for r in ws][:1] == ["a.pdf"] and [r["id"] for r in kb] == ["k"]
    assert ollama.embedded == before and ollama.loaded == [CHAT]
    assert status.get("words_only") and not status.get("embedding_failed")     # nothing failed: no "ask again" note


def test_memories_are_chosen_by_their_words(pc, monkeypatch):
    ollama = pc(room=1)
    rows = [{"id": "a", "content": "Der Vermieter hei\u00dft Herr Brandt.", "pinned": False},
            {"id": "b", "content": "Die Tochter geht in die Grundschule.", "pinned": False},
            {"id": "c", "content": "Antworten immer kurz.", "pinned": True}]

    class Coll:
        def count(self):
            return 3

        def query(self, **kw):
            raise AssertionError("no search by meaning here")
    monkeypatch.setattr(type(memory_service), "memory_collection", property(lambda self: Coll()))
    monkeypatch.setattr(memory_service, "get_memories", lambda scope: rows)
    ollama.use(CHAT)
    ask(ollama, 2)
    before = ollama.embedded
    chosen = memory_service.retrieve("Wie hei\u00dft mein Vermieter?", 7)
    assert [r["id"] for r in chosen] == ["c", "a"] and ollama.embedded == before
