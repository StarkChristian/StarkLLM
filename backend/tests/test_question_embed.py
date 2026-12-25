"""One embedding per question (services/question_embed.py, fix F2 of docs/design/speed-and-routing-2.10.md): the three
searches of a chat turn share one request to Ollama, at the same time or one after the other."""
import threading
import time

import pytest

from app.core import netguard
from app.services import question_embed
from app.services.llm_service import llm_service


class _Answer:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


@pytest.fixture
def ollama(monkeypatch):
    asked = []

    def post(url, **kw):
        asked.append(kw["json"])
        time.sleep(0.2)               # a slow embedding model: the other searches come in meanwhile
        return _Answer({"embedding": [float(len(kw["json"]["prompt"])), 1.0]})
    monkeypatch.setattr(netguard, "post", post)
    monkeypatch.setattr(llm_service, "_check_embedding_model", lambda model: None)
    return asked


def _ask_together(texts):
    out, threads = {}, []
    for i, text in enumerate(texts):
        def run(i=i, text=text):
            out[i] = llm_service.generate_embeddings("nomic-embed-text", text, timeout=(10, 90))
        threads.append(threading.Thread(target=run))
    [t.start() for t in threads]
    [t.join() for t in threads]
    return [out[i] for i in range(len(texts))]


def test_the_three_searches_of_a_turn_make_one_request(ollama):
    got = _ask_together(["Wann endet mein Mietvertrag?"] * 3)
    assert len(ollama) == 1 and got[0] == got[1] == got[2] == [28.0, 1.0]
    got[0].append(9.9)                                  # every caller has its own copy
    assert llm_service.generate_embeddings("nomic-embed-text", "Wann endet mein Mietvertrag?") == [28.0, 1.0]
    assert len(ollama) == 1                             # one after the other: from memory


def test_another_question_or_model_is_asked_anew(ollama):
    llm_service.generate_embeddings("nomic-embed-text", "first question")
    llm_service.generate_embeddings("nomic-embed-text", "second question")
    llm_service.generate_embeddings("bge-m3", "first question")
    assert len(ollama) == 3


def test_the_answer_is_used_again_only_for_a_short_while(ollama, monkeypatch):
    llm_service.generate_embeddings("nomic-embed-text", "how much is the rent?")
    later = time.monotonic() + question_embed.TTL + 1
    monkeypatch.setattr(question_embed.time, "monotonic", lambda: later)
    llm_service.generate_embeddings("nomic-embed-text", "how much is the rent?")
    assert len(ollama) == 2


def test_requests_with_their_own_keep_alive_always_go_to_ollama(ollama):
    llm_service.generate_embeddings("nomic-embed-text", "ping", keep_alive=0)
    llm_service.generate_embeddings("nomic-embed-text", "ping", keep_alive=0)
    assert len(ollama) == 2 and all(body["keep_alive"] == 0 for body in ollama)


def test_a_failed_request_is_not_kept_and_the_next_search_asks_again():
    def fails_once():
        if not getattr(fails_once, "done", False):
            fails_once.done = True
            raise OSError("Ollama busy")
        return [1.0]
    with pytest.raises(OSError):
        question_embed.once(("x", "m", "q"), fails_once)
    assert question_embed.once(("x", "m", "q"), fails_once) == [1.0]


def test_an_empty_answer_is_not_kept():
    calls = []
    make = lambda: calls.append(1) or []
    question_embed.once(("x", "m", "empty"), make)
    question_embed.once(("x", "m", "empty"), make)
    assert len(calls) == 2
