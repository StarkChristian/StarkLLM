"""2.8 rc2 smoke test findings: chat titles cut at a word, the model's own speed kept with the answer, the Persian
"no live information" notice without the word for "documents"."""
import io
import json
from contextlib import contextmanager

from app.api import chat as chat_api
from app.services import current_info
from app.services import llm_service as llm_module
from app.services.chat_title import chat_title

PARIS = "\u067e\u0627\u06cc\u062a\u062e\u062a \u0641\u0631\u0627\u0646\u0633\u0647 \u06a9\u062c\u0627\u0633\u062a\u061f"


def test_a_short_question_is_the_whole_title():
    assert chat_title(PARIS) == PARIS
    assert chat_title("  What is\n the   capital of France?  ") == "What is the capital of France?"


def test_a_long_question_is_cut_at_a_word_with_an_ellipsis():
    words = ["\u0637\u0628\u0642", "\u0641\u0627\u06cc\u0644", "\u0627\u0646\u0628\u0627\u0631\u060c"] + [
        "\u0686\u0646\u062f\u0645\u06cc\u0646"] * 12
    question = " ".join(words)
    title = chat_title(question)
    assert title.endswith("\u2026") and len(title) <= 51
    assert question.startswith(title[:-1]) and question[len(title) - 1] == " ", "cut before a space, never in a word"
    long_en = "Suche die \u00d6ffnungszeiten des B\u00fcrgerservice in Aachen und sag mir, wann am Samstag offen ist"
    assert chat_title(long_en) == "Suche die \u00d6ffnungszeiten des B\u00fcrgerservice in\u2026"
    assert chat_title("x" * 80) == "x" * 50 + "\u2026", "one very long word is cut where it must be"


def test_a_list_mark_in_front_is_not_part_of_the_title():
    for mark in ("\u2022 ", "\u2022", "- ", "* ", "1. ", "2) ", "\u2022 \u2022 "):
        assert chat_title(mark + PARIS) == PARIS, repr(mark)
    assert chat_title("-5 degrees in Berlin?") == "-5 degrees in Berlin?", "a minus sign is no list mark"
    assert chat_title("2024 tax notice") == "2024 tax notice"


def test_every_chat_title_of_the_engine_uses_the_rule():
    src = open(chat_api.__file__, encoding="utf-8").read()
    assert "[:50]" not in src
    assert src.count("chat_title(") >= 6


class _Lines:
    def __init__(self, lines):
        self.status_code = 200
        self._lines = [json.dumps(x).encode() for x in lines]

    def iter_lines(self):
        return iter(self._lines)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_ollama_stream_keeps_the_models_own_count_and_time(monkeypatch):
    lines = [{"message": {"content": "Paris "}}, {"message": {"content": "is the capital."}},
             {"done": True, "eval_count": 7, "eval_duration": 350_000_000, "load_duration": 8_000_000_000}]
    monkeypatch.setattr(llm_module.netguard, "post", lambda *a, **k: _Lines(lines))
    svc = llm_module.LLMService()
    assert "".join(svc._stream_response("http://127.0.0.1:11434/api/chat", {"model": "m"})) == "Paris is the capital."
    got = llm_module.take_stream_stats()
    assert got == {"tokens": 7, "seconds": 0.35}, "the load time (8 s) is not in it"
    assert llm_module.take_stream_stats() is None, "taken once"


def test_the_speed_is_kept_with_the_answer_without_the_load_time():
    speed = {"tokens": 0, "seconds": 0.0}

    def model():
        llm_module._stream_stats.value = None
        yield "Paris"
        llm_module._stream_stats.value = {"tokens": 12, "seconds": 0.5}

    assert list(chat_api._measured(model(), speed)) == ["Paris"]
    assert speed == {"tokens": 12, "seconds": 0.5}
    saved = json.loads(chat_api._with_speed(json.dumps({"mode": "none"}), speed))
    assert saved["speed"] == {"tokens": 12, "seconds": 0.5}
    assert chat_api._with_speed('{"mode": "none"}', {"tokens": 0, "seconds": 0.0}) == '{"mode": "none"}', \
        "a model that does not say (a cloud model): nothing is made up"
    assert chat_api._with_speed(None, speed) is None


def test_the_persian_notice_says_your_own_files():
    files = "\u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u062e\u0648\u062f\u062a\u0627\u0646"
    for kind in ("off", "offline"):
        text = current_info.TEXTS["fa"][kind]
        assert files in text, kind
        assert "\u0633\u0646\u062f" not in text, kind  # the owner's wording rule: no "sanad" in what the user reads


def test_a_copied_note_of_starkllm_is_not_part_of_the_answer():
    """rc2 N1: the answer to a question with real web results was the internal note itself."""
    from app.services.answer_sanitizer import sanitize_answer
    instructions = "Answer the question of the user.\n" + current_info.WEB_NOTE
    copied = current_info.WEB_NOTE.strip() + "\n\nThe news site reports that the council met today."
    out = sanitize_answer(copied, instructions)
    assert "checked by StarkLLM" not in out and "Do not mention or quote this check" not in out
    assert "The news site reports that the council met today." in out
    # without the note in the instructions (before the fix in api/chat.py) its sentences stayed
    assert "the question asks about something current" in sanitize_answer(copied, "Answer the question of the user.")
