"""2.8.1: model loading, embeddings that free the graphics card, and thinking models without an answer.

MSI, 10 December 2026:
- an Ollama model reload hung ("timed out waiting for llama-server to start"); the chat stream sent nothing for 23
  minutes and then an empty answer. Now: after MODEL_LOADING_NOTICE_SECONDS a status note ("The model is loading…"),
  after FIRST_TOKEN_TIMEOUT_SECONDS the request is given up and asked once more, then a clear timeout error.
- after an upload, nomic-embed-text and the chat model did not both fit; Ollama swapped them several times before the
  first answer. Bulk embedding now ends with "keep_alive": 0, the embedding of a question keeps the normal keep_alive.
- inkling-2-mini:26b-a5b wrote only thinking and no answer on 2 of 10 Persian questions: asked once more without
  thinking; the thinking is never shown.
"""
import json
import threading
import time
import uuid

import pytest
import requests

from app.core.config import settings
from app.services import llm_service as L


class FakeResponse:
    """An Ollama stream. hang: the response waits (like Ollama while it loads the model) until it is closed or the
    test ends."""

    def __init__(self, lines=None, hang=0.0, status=200, body=None):
        self.status_code = status
        self._lines = [json.dumps(x).encode() for x in (lines or ([body] if body is not None else []))]
        self._hang = hang
        self._body = body
        self.text = json.dumps(body) if body is not None else ""
        self.closed = threading.Event()

    def json(self):
        return self._body

    def iter_lines(self):
        if self._hang:
            self.closed.wait(self._hang)
        if self.closed.is_set():
            return
        yield from self._lines

    def close(self):
        self.closed.set()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


ANSWER = [{"message": {"content": "PO"}}, {"message": {"content": "NG"}}, {"done": True}]


@pytest.fixture
def quick(monkeypatch):
    """A notice after 0.05 s and a hard limit of 0.4 s instead of 20 s and 180 s."""
    monkeypatch.setattr(settings, "MODEL_LOADING_NOTICE_SECONDS", 0.05)
    monkeypatch.setattr(settings, "FIRST_TOKEN_TIMEOUT_SECONDS", 0.4)


def _stream(monkeypatch, responses, statuses=None, seen=None, model="qwen3:4b"):
    given = list(responses)

    def post(url, json=None, **kw):
        if seen is not None:
            seen.append(json)
        return given.pop(0)
    monkeypatch.setattr(requests, "post", post)
    kw = {"on_status": statuses.append} if statuses is not None else {}
    return "".join(L.LLMService().generate_chat(model, [{"role": "user", "content": "hi"}], stream=True, **kw))


class SlowStream(FakeResponse):
    """A model that writes a word every `pause` seconds; silent_after: it says nothing more after that many words."""

    def __init__(self, words, pause, silent_after=None):
        super().__init__([{"message": {"role": "assistant", "content": w}} for w in words]
                         + [{"done": True, "message": {"role": "assistant", "content": ""}, "eval_count": len(words), "done_reason": "stop"}])
        self._pause, self._silent_after = pause, silent_after

    def iter_lines(self):
        for i, line in enumerate(self._lines):
            if i == self._silent_after:
                raise requests.exceptions.ReadTimeout("silent")
            time.sleep(self._pause)
            yield line


# ---- 0. only silence is limited, never the length of an answer (Topol, long chat L08: 504 after 150 s, nothing kept)

def test_an_answer_in_one_piece_is_asked_for_as_a_stream_and_may_take_longer_than_every_limit(monkeypatch, quick):
    monkeypatch.setattr(L, "REQUEST_TIMEOUT_SECONDS", 0.3)
    seen = []

    def post(url, json=None, timeout=None, **kw):
        seen.append(json)
        if not json["stream"]:   # Ollama without a stream is silent until the last word
            raise requests.exceptions.ReadTimeout("silent")
        return SlowStream([f"w{i} " for i in range(15)], 0.05)   # 0.75 s, more than 0.3 and 0.4
    monkeypatch.setattr(requests, "post", post)
    data = L.LLMService().generate_chat("qwen3:14b", [{"role": "user", "content": "hi"}], options={"num_ctx": 4096})
    assert data["message"] == {"role": "assistant", "content": "".join(f"w{i} " for i in range(15))}
    assert data["eval_count"] == 15 and data["done_reason"] == "stop" and len(seen) == 1


def test_an_answer_in_one_piece_leaves_the_speed_of_the_streamed_one_alone(monkeypatch, quick):
    monkeypatch.setattr(requests, "post", lambda url, **kw: FakeResponse(
        [{"message": {"content": "PONG"}}, {"done": True, "eval_count": 9, "eval_duration": 10 ** 9}]))
    L._stream_stats.value = {"tokens": 5, "seconds": 1.0}
    L.LLMService().generate_chat("qwen3:4b", [{"role": "user", "content": "hi"}])
    assert L.take_stream_stats() == {"tokens": 5, "seconds": 1.0}


def test_a_model_that_stops_in_the_middle_ends_its_answer_after_the_words_it_wrote(monkeypatch, quick):
    # no error any more: what it wrote stays and is marked as cut off (slow_answer.py, tests/test_slow_answer.py)
    monkeypatch.setattr(requests, "post", lambda url, **kw: SlowStream(["one ", "two ", "three"], 0.0, silent_after=2))
    got = list(L.LLMService().generate_chat("qwen3:4b", [{"role": "user", "content": "hi"}], stream=True))
    assert "".join(got) == "one two "
    assert L.take_stream_stats() == {"tokens": 0, "seconds": 0.0, "cut": True, "endless": "slow"}


def test_a_long_prompt_gets_more_time_for_its_first_word():
    from app.services import ollama_first_token as F
    ask = lambda words: {"messages": [{"role": "user", "content": "word " * words}]}
    assert F.first_word_limit(ask(100)) == 180
    assert 300 < F.first_word_limit(ask(4000)) < 600
    assert F.first_word_limit(ask(60000)) == F.LONGEST_FIRST_WORD
    for words in (100, 4000, 60000):   # the watch of the first word decides, not the socket
        assert F.stream_socket_timeout(ask(words)) > F.first_word_limit(ask(words))


# ---- 1. the wait for the first word

def test_defaults_are_20_and_180_seconds():
    assert settings.MODEL_LOADING_NOTICE_SECONDS == 20
    assert settings.FIRST_TOKEN_TIMEOUT_SECONDS == 180


def test_normal_answer_has_no_status_note_and_one_request(monkeypatch, quick):
    statuses, seen = [], []
    assert _stream(monkeypatch, [FakeResponse(ANSWER)], statuses, seen) == "PONG"
    assert statuses == [] and len(seen) == 1


class Notes(list):
    """The notes the page gets; `given` is set with the first one."""

    def __init__(self):
        super().__init__()
        self.given = threading.Event()

    def append(self, status):
        super().append(status)
        self.given.set()


class AfterTheNote(FakeResponse):
    """A model that writes its first word only after the page got the loading note (no race with the clock)."""

    def __init__(self, lines, note):
        super().__init__(lines)
        self._note = note

    def iter_lines(self):
        self._note.wait(30)
        yield from self._lines


def test_slow_first_word_shows_the_loading_note_and_waits(monkeypatch, quick):
    # a hard limit far beyond the wait: on a slow test machine a fixed 0.2 s against 0.4 s could reach the limit
    monkeypatch.setattr(settings, "FIRST_TOKEN_TIMEOUT_SECONDS", 60)
    statuses, seen = Notes(), []
    assert _stream(monkeypatch, [AfterTheNote(ANSWER, statuses.given)], statuses, seen) == "PONG"
    assert statuses and set(statuses) == {L.MODEL_LOADING}
    assert len(seen) == 1  # within the hard limit: no second request


def test_hung_load_is_given_up_and_asked_once_more(monkeypatch, quick):
    statuses, seen = [], []
    hung = FakeResponse(ANSWER, hang=30)
    started = time.monotonic()
    assert _stream(monkeypatch, [hung, FakeResponse(ANSWER)], statuses, seen) == "PONG"
    assert time.monotonic() - started < 5
    assert hung.closed.is_set()  # the first request was ended, so Ollama drops it
    assert len(seen) == 2 and L.MODEL_LOADING in statuses


def test_a_request_without_even_a_header_is_watched_too(monkeypatch, quick):
    """Ollama sends not even the HTTP header while it loads the model: the wait is inside the request itself."""
    release, seen, statuses = threading.Event(), [], []

    def post(url, json=None, **kw):
        seen.append(json)
        if len(seen) == 1:
            release.wait(30)
        return FakeResponse(ANSWER)
    monkeypatch.setattr(requests, "post", post)
    try:
        text = "".join(L.LLMService().generate_chat("qwen3:4b", [{"role": "user", "content": "hi"}], stream=True,
                                                    on_status=statuses.append))
    finally:
        release.set()
    assert text == "PONG" and len(seen) == 2 and L.MODEL_LOADING in statuses


def test_two_hung_loads_end_with_a_timeout_error_not_an_empty_answer(monkeypatch, quick):
    seen = []
    with pytest.raises(L.LLMBackendError) as e:
        _stream(monkeypatch, [FakeResponse(ANSWER, hang=30), FakeResponse(ANSWER, hang=30)], [], seen)
    assert e.value.kind == "timeout" and e.value.http_status == 504
    assert "did not start to answer" in str(e.value) and "qwen3:4b" in str(e.value)
    assert len(seen) == 2


def test_an_error_while_waiting_is_still_explained(monkeypatch, quick):
    def post(url, **kw):
        raise requests.exceptions.ConnectionError("refused")
    monkeypatch.setattr(requests, "post", post)
    with pytest.raises(L.LLMBackendError) as e:
        list(L.LLMService().generate_chat("qwen3:4b", [{"role": "user", "content": "hi"}], stream=True))
    assert e.value.kind == "unreachable"


def test_status_marker_is_not_text_a_model_writes():
    mark = L.status_marker(L.MODEL_LOADING)
    assert mark.startswith("\x1e") and mark.endswith("\x1e")
    assert json.loads(mark.strip("\x1e")) == {"status": "model_loading"}


@pytest.fixture
def chat_env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"load_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Loading", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    calls = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        calls.append(k)
        if not stream:
            return {"message": {"content": "Paris."}}

        def pieces():
            if k.get("on_status"):
                k["on_status"](L.MODEL_LOADING)  # the model loads
            yield "Par"
            yield "is."
        return pieces()
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return client, headers, ws_id, calls


@pytest.mark.parametrize("asked", [True, False])
def test_the_page_gets_the_note_only_when_it_asks_and_it_is_never_saved(chat_env, asked):
    client, headers, ws_id, calls = chat_env
    body = {"workspace_id": ws_id, "message": "What is the capital of France?", "stream": True, "model": "m"}
    if asked:
        body["stream_status"] = True
    r = client.post("/api/v1/chat/", headers=headers, json=body)
    assert r.status_code == 200, r.text
    assert ("on_status" in calls[-1]) is asked
    assert (L.status_marker(L.MODEL_LOADING) in r.text) is asked
    assert r.text.replace(L.status_marker(L.MODEL_LOADING), "").strip().endswith("Paris.")
    msgs = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()
    msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
    saved = [m["content"] for m in msgs if m["role"] == "assistant"]
    assert saved and "\x1e" not in saved[-1] and "Paris." in saved[-1]


# ---- 2. embeddings free the graphics card

class EmbedResponse:
    def __init__(self, n):
        self.status_code = 200
        self._n = n

    def raise_for_status(self):
        pass

    def json(self):
        return {"embeddings": [[0.1, 0.2]] * self._n, "embedding": [0.1, 0.2]}


def _embed_posts(monkeypatch):
    seen = []

    def post(url, json=None, **kw):
        seen.append((url, json))
        return EmbedResponse(len(json.get("input") or [1]))
    monkeypatch.setattr(requests, "post", post)
    return seen


def test_bulk_embedding_unloads_the_embedding_model_after_its_last_request(monkeypatch):
    seen = _embed_posts(monkeypatch)
    out = L.LLMService().generate_embeddings_batch("nomic-embed-text", [f"passage {i}" for i in range(L.EMBED_BATCH * 2 + 5)])
    assert len(out) == L.EMBED_BATCH * 2 + 5 and len(seen) == 3
    # the embedding model stays for the next group of the same document, and goes after the last one
    assert [("keep_alive" in body, body.get("keep_alive")) for _, body in seen] == [(False, None), (False, None), (True, 0)]


def test_a_small_batch_is_one_request_that_unloads(monkeypatch):
    seen = _embed_posts(monkeypatch)
    L.LLMService().generate_embeddings_batch("nomic-embed-text", ["one", "two"])
    assert len(seen) == 1 and seen[0][1]["keep_alive"] == 0


def test_the_embedding_of_a_question_keeps_the_normal_keep_alive(monkeypatch):
    seen = _embed_posts(monkeypatch)
    L.LLMService().generate_embeddings("nomic-embed-text", "What is due?", timeout=L.QUERY_EMBED_TIMEOUT)
    assert len(seen) == 1 and "keep_alive" not in seen[0][1]


def test_single_passage_fallback_of_the_last_group_unloads_too(monkeypatch):
    seen = []

    def post(url, json=None, **kw):
        seen.append((url, json))
        if url.endswith("/api/embed"):
            r = requests.Response()
            r.status_code = 400
            raise requests.exceptions.HTTPError("refused", response=r)
        return EmbedResponse(1)
    monkeypatch.setattr(requests, "post", post)
    L.LLMService().generate_embeddings_batch("nomic-embed-text", ["a", "b"])
    single = [body for url, body in seen if url.endswith("/api/embeddings")]
    assert len(single) == 2 and "keep_alive" not in single[0] and single[1]["keep_alive"] == 0


# ---- 3. thinking without an answer

THINKING_ONLY = [{"message": {"content": "", "thinking": "Der Nutzer fragt nach ..."}},
                 {"message": {"content": "", "thinking": "Ich sollte ..."}}, {"done": True}]
# Persian, written as escapes (Arabic script only in translation files, scripts/check-languages.py):
# "the payment period " + "is 30 days."
# ---- 0b. a model that thinks for minutes on a slow PC: the thought is not shown, so the page saw nothing and its own
# wait for a word (180 s) ended an answer that was still being thought out. The page now hears that the model works.

def _thinks(pieces, pause):
    stream = SlowStream([], pause)
    stream._lines = [json.dumps({"message": {"role": "assistant", "thinking": f"t{i} "}}).encode() for i in range(pieces)] \
        + [json.dumps(x).encode() for x in ANSWER]
    return stream


def test_a_long_thought_tells_the_page_that_the_model_works_and_is_never_shown(monkeypatch, quick):
    statuses = []
    # 12 pieces of a thought, 0.6 s: longer than the wait for a first word (0.4 s), and no piece of it is silent
    assert _stream(monkeypatch, [_thinks(12, 0.05)], statuses) == "PONG"
    thinking = [s for s in statuses if s == L.ollama_first_token.THINKING]   # the first piece may come after a loading note
    assert 3 <= len(thinking) <= 11   # about one note every MODEL_LOADING_NOTICE_SECONDS, and none before a piece came
    assert set(statuses) <= {L.ollama_first_token.THINKING, L.MODEL_LOADING}


def test_a_short_thought_and_a_written_answer_send_no_note(monkeypatch):
    statuses = []   # the usual 20 s between two notes
    assert _stream(monkeypatch, [_thinks(5, 0.0)], statuses) == "PONG"
    assert _stream(monkeypatch, [SlowStream(["a ", "b "], 0.0)], statuses) == "a b "
    assert statuses == []


def test_a_thought_without_a_page_that_listens_and_a_note_that_fails_do_not_end_the_answer(monkeypatch, quick):
    assert _stream(monkeypatch, [_thinks(6, 0.05)]) == "PONG"

    def broken(status):
        raise RuntimeError("the page is gone")
    monkeypatch.setattr(requests, "post", lambda url, **kw: _thinks(6, 0.05))
    assert "".join(L.LLMService().generate_chat("qwen3:8b", [{"role": "user", "content": "hi"}], stream=True,
                                                on_status=broken)) == "PONG"


def test_the_thinking_note_is_a_status_marker_the_page_takes_out():
    assert L.status_marker(L.ollama_first_token.THINKING) == '\x1e{"status": "thinking"}\x1e'


FA_START, FA_END = "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a ", "\u06f3\u06f0 \u0631\u0648\u0632 \u0627\u0633\u062a."
FA_ANSWER = [{"message": {"content": FA_START}}, {"message": {"content": FA_END}}, {"done": True}]


def test_stream_with_only_thinking_is_asked_again_without_thinking(monkeypatch):
    seen = []
    text = _stream(monkeypatch, [FakeResponse(THINKING_ONLY), FakeResponse(FA_ANSWER)], seen=seen,
                   model="inkling-2-mini:26b-a5b")
    assert text == FA_START + FA_END
    assert "Nutzer" not in text and "sollte" not in text  # the thinking is never shown
    assert len(seen) == 2 and seen[1]["think"] is False
    assert seen[1]["messages"][-1] == {"role": "system", "content": L.ANSWER_NOW}
    assert seen[1]["messages"][:-1] == seen[0]["messages"]


def test_thinking_twice_ends_with_the_empty_answer_error(monkeypatch):
    seen = []
    with pytest.raises(L.LLMBackendError) as e:
        _stream(monkeypatch, [FakeResponse(THINKING_ONLY), FakeResponse(THINKING_ONLY)], seen=seen)
    assert e.value.kind == "empty_answer" and len(seen) == 2


def test_empty_answer_without_thinking_is_asked_again_once(monkeypatch):
    # until 2.8.3 it was the error at once (2 of 150 requests with a tool on a real PC)
    seen = []
    empty = [{"message": {"content": " "}}, {"done": True}]
    with pytest.raises(L.LLMBackendError) as e:
        _stream(monkeypatch, [FakeResponse(empty), FakeResponse(empty)], seen=seen)
    assert e.value.kind == "empty_answer" and len(seen) == 2


def test_not_streamed_answer_with_only_thinking_is_asked_again(monkeypatch):
    seen = []
    given = [FakeResponse(body={"message": {"content": "", "thinking": "Hmm"}}),
             FakeResponse(body={"message": {"content": "\u06f3\u06f0 \u0631\u0648\u0632"}})]

    def post(url, json=None, **kw):
        seen.append(json)
        return given.pop(0)
    monkeypatch.setattr(requests, "post", post)
    data = L.LLMService().generate_chat("inkling-2-mini:26b-a5b", [{"role": "user", "content": "\u0645\u0647\u0644\u062a\u061f"}])
    assert data["message"]["content"] == "\u06f3\u06f0 \u0631\u0648\u0632"
    assert len(seen) == 2 and seen[1]["think"] is False and seen[1]["messages"][-1]["content"] == L.ANSWER_NOW
