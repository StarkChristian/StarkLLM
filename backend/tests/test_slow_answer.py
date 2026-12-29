"""An answer that takes too long on a slow computer is not lost (services/slow_answer.py).

Small PC (8 GB, no graphics card, qwen3:4b-instruct and gemma3:4b), December 2026: hard questions ended with no answer
at all (8 of 20 date questions in German, 5 of 20 in Persian), and what the chat said was English, or about Ollama not
running.
"""
import json
import os
import sys

import pytest
import requests
from urllib3.exceptions import ReadTimeoutError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import test_web_search_check_page as page  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.services import endless_answer, engine_error, slow_answer  # noqa: E402
from app.services import llm_service as L  # noqa: E402
from app.services import ollama_first_token as F  # noqa: E402

env = page.env

LANGUAGES = ("en", "de", "es", "fr", "it", "pt", "ru", "hi", "id", "uk", "tr", "zh", "ja", "ar", "fa")


def silent():
    """What requests raises when a stream says nothing for the read timeout: not a Timeout."""
    return requests.exceptions.ConnectionError(ReadTimeoutError(None, "http://ollama", "Read timed out."))


class Stream:
    """An Ollama stream that writes its lines and then falls silent (or ends, with `done`)."""

    status_code = 200

    def __init__(self, lines, then=None):
        self._lines, self._then = [json.dumps(x).encode() for x in lines], then

    def iter_lines(self):
        yield from self._lines
        if self._then is not None:
            raise self._then

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def word(text):
    return {"message": {"role": "assistant", "content": text}}


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    monkeypatch.setattr(slow_answer, "_read", {})
    monkeypatch.setattr(settings, "MODEL_LOADING_NOTICE_SECONDS", 0.05)
    L._stream_stats.value = None


def ask(monkeypatch, response, stream=True, statuses=None):
    monkeypatch.setattr(requests, "post", lambda url, **kw: response)
    kw = {"on_status": statuses.append} if statuses is not None else {}
    got = L.LLMService().generate_chat("gemma3:4b", [{"role": "user", "content": "hi"}], stream=stream, **kw)
    return "".join(got) if stream else got


# ---- 1. what was written stays, and is marked as cut off

def test_a_model_that_falls_silent_in_the_middle_keeps_what_it_wrote(monkeypatch):
    statuses = []
    assert ask(monkeypatch, Stream([word("The deadline "), word("is ")], silent()), statuses=statuses) == "The deadline is "
    stats = L.take_stream_stats()
    assert stats["cut"] is True and stats["endless"] == slow_answer.SLOW
    assert statuses == [slow_answer.TOO_SLOW]   # the page offers the Model Hub


def test_the_note_under_the_cut_answer_is_in_the_language_of_the_chat():
    for code in LANGUAGES:
        note = endless_answer.note(slow_answer.SLOW, code)
        assert note == "\n\n" + slow_answer.TEXTS[code][slow_answer.CUT]
    assert endless_answer.note(slow_answer.SLOW, "pt-BR") == "\n\n" + slow_answer.TEXTS["pt"][slow_answer.CUT]  # Portuguese is a language of the app
    assert endless_answer.note(slow_answer.SLOW, "nl") == "\n\n" + slow_answer.TEXTS["en"][slow_answer.CUT]
    assert endless_answer.note(None, "de") == ""


def test_an_answer_asked_for_in_one_piece_is_kept_too(monkeypatch):
    data = ask(monkeypatch, Stream([word("Der Termin "), word("ist")], silent()), stream=False)
    assert data["message"]["content"] == "Der Termin ist"
    assert data["endless"] == slow_answer.SLOW and data["done_reason"] == "length"
    assert "nicht vollständig" in endless_answer.note(data["endless"], "de")


def test_a_timeout_of_requests_itself_counts_as_silence(monkeypatch):
    assert ask(monkeypatch, Stream([word("one "), word("two ")], requests.exceptions.ReadTimeout("silent"))) == "one two "
    assert L.take_stream_stats()["endless"] == slow_answer.SLOW


@pytest.fixture
def real_engine(monkeypatch):
    """The chat asks the real llm_service, and Ollama is the given stream."""
    real = L.LLMService().generate_chat
    from app.api import chat
    monkeypatch.setattr(chat.llm_service, "generate_chat", lambda *a, **k: real(*a, **k))
    return lambda response: monkeypatch.setattr(F.netguard, "post", lambda *a, **k: response)


@pytest.mark.parametrize("stream", [False, True])
def test_in_the_chat_the_cut_answer_stands_with_the_note_under_it(env, real_engine, stream):
    ask, state = env
    real_engine(Stream([word("Canberra is "), word("the capital")], silent()))
    text = ask("What is the capital of Australia?", web=False, stream=stream)
    assert text.startswith("Canberra is the capital")
    assert text.endswith("\n\n" + slow_answer.TEXTS["en"][slow_answer.CUT])
    assert "Error generating response" not in text and "Ollama" not in text


def test_in_the_chat_no_word_at_all_is_said_in_the_language_of_the_chat_and_the_page_is_told(env, real_engine):
    ask, state = env
    real_engine(Stream([], silent()))
    text = ask("Was ist die Hauptstadt von Australien?", web=False, stream=True, language="de", stream_status=True)
    assert slow_answer.TEXTS["de"][slow_answer.NONE] in text
    assert F.status_marker(slow_answer.TOO_SLOW) in text
    assert "Error generating response" not in text and "Ollama" not in text


# ---- 2. no word at all: a clear message, in every language, not "Ollama is not running"

def test_silence_without_a_word_is_the_slow_computer_and_not_a_missing_ollama(monkeypatch):
    statuses = []
    with pytest.raises(L.LLMBackendError) as e:
        ask(monkeypatch, Stream([{"message": {"role": "assistant", "content": "", "thinking": "hm"}}], silent()), statuses=statuses)
    assert e.value.kind == "timeout" and e.value.http_status == 504 and e.value.slow is True
    assert slow_answer.TOO_SLOW in statuses
    from app.services import ollama_restart
    assert not ollama_restart.unreachable(e.value)
    assert engine_error.note(e.value, "de") == slow_answer.TEXTS["de"][slow_answer.NONE]


def test_no_first_word_twice_says_the_same(monkeypatch):
    e = F.no_first_word_error("qwen3:4b-instruct", 180)
    for code in LANGUAGES:
        assert engine_error.note(e, code) == slow_answer.TEXTS[code][slow_answer.NONE]
    assert engine_error.note(e, "fa-IR") == slow_answer.TEXTS["fa"][slow_answer.NONE]


def test_an_online_service_that_is_late_is_not_called_a_slow_computer():
    assert engine_error.note(L._openai_compatible_error(requests.exceptions.ReadTimeout("late")), "de") is None


def test_a_lost_connection_is_still_a_lost_connection(monkeypatch):
    with pytest.raises(L.LLMBackendError) as e:
        ask(monkeypatch, Stream([word("one ")], requests.exceptions.ConnectionError("connection refused")))
    assert e.value.kind == "unreachable" and not getattr(e.value, "slow", False)


def test_every_language_has_both_texts_and_names_what_helps():
    assert set(slow_answer.TEXTS) == set(LANGUAGES)
    for code, texts in slow_answer.TEXTS.items():
        assert set(texts) == {slow_answer.NONE, slow_answer.CUT}
        assert texts[slow_answer.NONE] != texts[slow_answer.CUT] and all(len(t) > 20 for t in texts.values())


# ---- 3. the wait for the first word follows the computer

def prompt(words, model="gemma3:4b"):
    return {"model": model, "messages": [{"role": "user", "content": "word " * words}]}


def test_a_computer_that_reads_slowly_gets_the_time_it_needs():
    before = F.first_word_limit(prompt(1000))
    assert before == 180
    slow_answer.note_read("gemma3:4b", 1200, 200 * 10 ** 9)   # 6 tokens a second
    after = F.first_word_limit(prompt(1000))
    assert 300 < after <= F.LONGEST_FIRST_WORD
    assert F.stream_socket_timeout(prompt(1000)) > after
    assert F.first_word_limit(prompt(1000, "qwen3:14b")) == 180   # another model was not measured
    assert F.first_word_limit(prompt(60000)) == F.LONGEST_FIRST_WORD   # never for ever


def test_a_measurement_only_ever_makes_the_wait_longer():
    slow_answer.note_read("gemma3:4b", 4000, 4 * 10 ** 9)     # 1000 tokens a second
    assert F.first_word_limit(prompt(1000)) == 180
    slow_answer.note_read("gemma3:4b", 1200, 200 * 10 ** 9)
    slow_answer.note_read("gemma3:4b", 4000, 4 * 10 ** 9)     # the slowest reading stays
    assert F.first_word_limit(prompt(1000)) > 300


def test_a_prompt_from_memory_or_a_short_one_measures_nothing():
    slow_answer.note_read("gemma3:4b", 5000, 10 ** 8)   # 0.1 s: Ollama still had it
    slow_answer.note_read("gemma3:4b", 20, 30 * 10 ** 9)
    slow_answer.note_read("gemma3:4b", None, None)
    slow_answer.note_read("gemma3:4b", "x", "y")
    assert slow_answer.read_seconds("gemma3:4b", 3000) == 0.0


def test_the_speed_is_read_from_the_last_line_of_an_answer(monkeypatch):
    ask(monkeypatch, Stream([word("ok"), {"done": True, "prompt_eval_count": 900, "prompt_eval_duration": 180 * 10 ** 9}]))
    assert slow_answer.read_seconds("gemma3:4b", 1000) == pytest.approx(1.5 * 1000 / 5)
