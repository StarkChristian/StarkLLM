"""One system message at the start for models that accept no other (services/one_system.py), and the plain words in the
chat when the engine stops with an error (services/engine_error.py).

Found on a real PC with app 2.8.5 (21 Dec 2026): hf.co/mradermacher/Qwen3.5-Queen-27B-GGUF answered every chat, also an
empty one, with HTTP 500 "Jinja Exception: System message must be at the beginning", and the chat showed that text.
"""
import itertools
import json

import pytest
import requests

from app.services import empty_answer, engine_error, ollama_first_token as oft, one_system
from app.services import llm_service as L

from test_answer_own_question import engine, env, pairs, whole  # noqa: F401  (the stand-in for Ollama)

JINJA = "Jinja Exception: System message must be at the beginning."
QUEEN = "hf.co/mradermacher/Qwen3.5-Queen-27B-GGUF:latest"


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(one_system, "_only_one", set())


def _sys(text):
    return {"role": "system", "content": text}


def _systems(messages):
    return [i for i, m in enumerate(messages) if m.get("role") == "system"]


def test_all_joined_always_gives_exactly_one_system_message_first_in_order():
    parts = [_sys("A"), _sys("B"), {"role": "user", "content": "u1"}, {"role": "assistant", "content": "a1"},
             _sys("C"), {"role": "user", "content": "u2"}, _sys("D")]
    for n in range(1, len(parts) + 1):
        for chosen in itertools.permutations(parts, n):
            out = one_system.all_joined(list(chosen))
            names = [m["content"] for m in chosen if m["role"] == "system"]
            if not names:
                assert out == list(chosen)
                continue
            assert _systems(out) == [0]
            assert out[0]["content"] == "\n\n".join(names)   # every part, in its order: a late note ends the system message
            assert out[1:] == [m for m in chosen if m["role"] != "system"]


def test_the_note_next_to_the_question_becomes_the_end_of_the_one_system_message():
    msgs = [_sys("rules"), _sys("documents"), {"role": "user", "content": "q1"}, {"role": "assistant", "content": "a1"},
            _sys("this turn: answer in German"), {"role": "user", "content": "q2"}]
    out = one_system.all_joined(msgs)
    assert out[0]["content"].endswith("this turn: answer in German") and out[-1] == {"role": "user", "content": "q2"}


def test_leading_system_messages_are_always_joined_later_ones_stay_for_other_models():
    msgs = [_sys("rules"), _sys("documents"), {"role": "user", "content": "q"}, _sys(empty_answer.NUDGE)]
    out = one_system.for_model({"model": "qwen3:14b", "messages": msgs})["messages"]
    assert out[0] == _sys("rules\n\ndocuments") and out[1:] == msgs[2:]   # the engine's cache of the history stays
    one = [_sys("rules"), {"role": "user", "content": "q"}]
    payload = {"model": "qwen3:14b", "messages": one}
    assert one_system.for_model(payload) is payload


def test_a_model_that_refused_gets_one_system_message_from_then_on():
    payload = {"model": QUEEN, "messages": [_sys("rules"), {"role": "user", "content": "q"}, _sys(oft.ANSWER_NOW)]}
    assert one_system.learn(payload, JINJA) is True
    out = one_system.for_model(payload)["messages"]
    assert _systems(out) == [0] and out[0]["content"].endswith(oft.ANSWER_NOW)
    assert one_system.learn(payload, JINJA) is False   # known now: not asked a third time


def test_other_errors_and_requests_already_in_one_form_are_not_asked_again():
    payload = {"model": QUEEN, "messages": [_sys("rules"), {"role": "user", "content": "q"}, _sys("late")]}
    assert one_system.learn(payload, "llama runner process has terminated") is False
    single = {"model": "other:1b", "messages": [_sys("rules"), {"role": "user", "content": "q"}]}
    assert one_system.learn(single, JINJA) is False
    for text in ("System message must be at the beginning.", "Only one system message is supported",
                 "Error rendering prompt with jinja template: \"System prompt must be the first message\""):
        assert one_system.REFUSES_LATE_SYSTEM.search(text), text


class _Response:
    def __init__(self, status, body=None, lines=()):
        self.status_code, self._body, self._lines, self.closed = status, body, list(lines), False
        self.text = json.dumps(body) if body is not None else ""

    def json(self):
        return self._body

    def iter_lines(self):
        return iter(self._lines)

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ollama_with_one_system_only(monkeypatch):
    """Ollama with the template of that model: 500 for any system message that is not the first message."""
    sent = []

    def post(url, **kw):
        if not url.endswith("/api/chat"):
            return _Response(404, {"error": "not here"})
        messages = kw["json"]["messages"]
        sent.append(messages)
        if any(m["role"] == "system" for m in messages[1:]):
            return _Response(500, {"error": JINJA})
        return _Response(200, lines=[json.dumps({"message": {"content": "Hallo."}}).encode(),
                                     json.dumps({"done": True}).encode()])
    monkeypatch.setattr(requests, "post", post)
    return sent


def test_the_chat_answers_with_such_a_model_also_with_notes_after_the_history(monkeypatch):
    sent = _ollama_with_one_system_only(monkeypatch)
    msgs = [_sys("rules"), _sys("documents"), {"role": "user", "content": "q1"}, {"role": "assistant", "content": "a1"},
            _sys("this turn"), {"role": "user", "content": "q2"}]
    assert "".join(L.LLMService().generate_chat(QUEEN, msgs, stream=True)) == "Hallo."
    assert len(sent) == 2 and _systems(sent[-1]) == [0] and sent[-1][0]["content"].endswith("this turn")
    # the next question goes in the one form at once
    assert L.LLMService().generate_chat(QUEEN, msgs)["message"]["content"] == "Hallo."
    assert len(sent) == 3 and _systems(sent[-1]) == [0]


def test_an_empty_chat_with_two_system_messages_works_at_the_first_try(monkeypatch):
    sent = _ollama_with_one_system_only(monkeypatch)
    msgs = [_sys("rules"), _sys("memory"), {"role": "user", "content": "hi"}]
    assert "".join(L.LLMService().generate_chat(QUEEN, msgs, stream=True)) == "Hallo."
    assert len(sent) == 1 and _systems(sent[0]) == [0]


@pytest.mark.parametrize("language", ["en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa"])
def test_every_language_has_the_plain_texts(language):
    for kind in ("server_error", "out_of_memory"):
        text = engine_error.note(L.LLMBackendError("x", kind), language)
        assert text and text == engine_error.TEXTS[kind][language] and "Jinja" not in text and "HTTP" not in text
    assert engine_error.note(L.LLMBackendError("x", "timeout"), language) is None
    assert engine_error.note(RuntimeError("x"), language) is None


def test_the_chat_shows_plain_words_not_the_engines_text(env, monkeypatch):  # noqa: F811
    from app.api import chat as chat_module

    def broken(*a, **k):
        raise L.explain_ollama_error(QUEEN, JINJA, 500)
        yield ""
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", broken)
    r = env.ask("Tell me about Q-first.")
    assert engine_error.TEXTS["server_error"]["en"] in r.text
    assert "Jinja" not in r.text and "HTTP 500" not in r.text
