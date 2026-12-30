"""An answer that would never end is stopped, with the text so far and a line under it (services/endless_answer.py)."""
import json
import os
import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import test_web_search_check_page as page  # noqa: E402
from app.services import endless_answer, ollama_first_token  # noqa: E402
from app.services import llm_service as L  # noqa: E402
from app.services.endless_answer import LONG, REPEATS, Watch, repeats  # noqa: E402

env = page.env
LOOP = json.loads((Path(__file__).parent / "fixtures" / "endless_answer.json").read_text(encoding="utf-8"))["text"]
QUESTION = [{"role": "user", "content": "Which languages do you speak?"}]


def stopped_at(text, messages=QUESTION, size=4, **options):
    """(why, characters given out) when the text comes in small pieces; (None, all) when nothing stops it."""
    watch, given = Watch({"model": "m", "messages": messages, "options": options}), 0
    for at in range(0, len(text), size):
        why = watch.why(text[at:at + size])
        given = min(len(text), at + size)
        if why:
            return why, given
    return None, given


def test_the_real_loop_of_a_model_is_stopped_early():
    why, given = stopped_at(LOOP)
    assert why == REPEATS and given < 3500 < len(LOOP)


@pytest.mark.parametrize("piece", ["\n", " la", "The museum is closed. ", "\u0627\u0644\u0627\u0646 \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 ", "x" * 99 + "y",
                                   " ".join(f"word{i}" for i in range(250)) + "\n"])
def test_pieces_of_every_length_are_found(piece):
    why, given = stopped_at("A normal beginning of an answer. " + piece * (40000 // len(piece)))
    assert why == REPEATS and given < max(2500, 9 * len(piece)) + 500


def test_honest_long_answers_are_never_stopped():
    rnd = random.Random(7)
    numbered = "".join(f"{i}. The museum is closed on Mondays.\n" for i in range(1, 900))
    table = "| Month | Rent |\n|---|---|\n" + "".join(f"| {m % 12 + 1}/{2026 + m // 12} | 650.00 EUR |\n" for m in range(600))
    song = "".join(" ".join(rnd.choice("sun moon river road night home".split()) for _ in range(40)) + "\n" + "Oh, come home with me tonight. " * 4 + "\n" for _ in range(60))
    zeros = "0, " * 700 + "1, " + "0, " * 700
    code = "```python\n" + "".join(f"    self.button_{i}.clicked.connect(self.on_button_{i})\n" for i in range(400)) + "```\n"
    same_code = "Here it is:\n```c\n" + "    0x00, 0x00, 0x00, 0x00, 0xff, 0xff,\n" * 300 + "```\nDone."
    sheet = "".join(f"Day {d}: warm up, 3 x 10 squats, 3 x 10 push-ups, 60 seconds plank, stretch\n" for d in range(1, 91))
    lines_to_fill = "Name: ______________________\n" * 60
    table_to_fill = "| Date | Place | Amount |\n|---|---|---|\n" + "|      |       |        |\n" * 300
    csv = "date,city,value\n" + "".join(f"2026-12-{d % 28 + 1:02d},Berlin,0\n" for d in range(2000))
    for text in (code, same_code, sheet, lines_to_fill, table_to_fill, csv):
        assert stopped_at(text)[0] is None, text[:60]
    line = "Text above\n" + "-" * 2000 + "\nText below"
    for text in (numbered, table, song, zeros, line):
        assert stopped_at(text)[0] is None, text[:60]


def test_a_song_with_a_chorus_is_never_stopped():
    chorus = "Oh, come home with me tonight,\nwhere the river meets the light.\n"
    verses = ["The road is long, the moon is low,\n", "I count the lamps, I walk them slow,\n", "The wind is warm, the bells are near,\n"]
    song = "".join(verse * 2 + chorus * 2 for verse in verses)  # 18 lines, the same ones again and again
    assert len(song.splitlines()) == 18
    for text in (song, song + chorus, "\n".join(["La la la, la la la la"] * 20)):
        for size in (1, 4, 50):
            assert stopped_at(text, size=size) == (None, len(text))


def test_the_texts_of_this_project_hold_nothing_that_would_be_stopped():
    root, seen = Path(__file__).resolve().parents[2], 0
    for path in [*root.glob("docs/**/*.md"), *root.glob("*.md"), *(root / "backend" / "app").glob("**/*.py"), *(root / "frontend" / "src").glob("**/*.js*")]:
        text = path.read_text(encoding="utf-8", errors="replace")
        assert not any(repeats(text[max(0, end - endless_answer.KEPT):end]) for end in range(2500, len(text) + 1, 800)), path
        seen += 1
    assert seen > 300


def test_asked_for_a_hundred_times_the_same_it_may():
    asked = [{"role": "user", "content": "Write 100 times: I must not talk in class."}]
    text = "I must not talk in class today, not even quietly.\n" * 100
    assert stopped_at(text, asked)[0] is None and stopped_at(text)[0] == REPEATS
    assert stopped_at(text * 10, asked)[0] == REPEATS, "but not for ever"


@pytest.mark.parametrize("asked", ["Write 200 rows of sample data", "Write it two hundred times", "Schreib das hundert Mal",
                                   "200 satır yaz", "\u5199\u4e00\u767e\u904d", "\u0627\u06cc\u0646 \u0631\u0627 \u0635\u062f \u0628\u0627\u0631 \u0628\u0646\u0648\u06cc\u0633", "\u0627\u06cc\u0646 \u0631\u0627 \u06f1\u06f0\u06f0 \u0628\u0627\u0631 \u0628\u0646\u0648\u06cc\u0633", "\u0627\u0643\u062a\u0628\u0647\u0627 \u0645\u0626\u0629 \u0645\u0631\u0629"])
def test_rows_that_were_asked_for_are_written(asked):
    assert stopped_at("Berlin,0,0,open,none\n" * 1000, [{"role": "user", "content": asked}])[0] is None
    assert stopped_at("Berlin is a city.\n" * 1000, [{"role": "user", "content": asked}])[0] is None
    assert stopped_at("Berlin is a city.\n" * 1000)[0] == REPEATS


def test_an_answer_past_the_window_ends_and_one_with_a_limit_of_its_own_does_not():
    words = "".join(f"{i:05d} " for i in range(20000))
    why, given = stopped_at(words, size=6, num_ctx=4096)
    assert why == LONG and given == (16384 + 1) * 6, "never before 16384 pieces"
    assert stopped_at(words, size=6, num_ctx=32768)[0] is None
    assert stopped_at(words, size=6, num_ctx=4096, num_predict=50000)[0] is None


class Model:
    status_code = 200

    def __init__(self, text, thinking=False):
        self.text, self.thinking, self.given, self.closed = text, thinking, 0, False

    def iter_lines(self):
        for at in range(0, len(self.text), 4):
            self.given += 1
            yield json.dumps({"message": {"thinking" if self.thinking else "content": self.text[at:at + 4]}}).encode()
        yield json.dumps({"done": True, "done_reason": "stop", "message": {"content": ""}}).encode()

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
        return False


def test_the_connection_is_closed_and_the_text_kept(monkeypatch):
    model = Model(LOOP)
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: model)
    text = "".join(L.LLMService().generate_chat("m", QUESTION, stream=True, options={"num_ctx": 4096}))
    assert LOOP.startswith(text) and 2500 <= len(text) < 3500
    assert model.closed and model.given * 4 < 3500
    assert L.take_stream_stats()["endless"] == REPEATS
    whole = L.LLMService().generate_chat("m", QUESTION, options={"num_ctx": 4096})
    assert whole["endless"] == REPEATS and whole["message"]["content"] == text


class Cloud(Model):
    """The same stream as an OpenAI-compatible service (LM Studio, a cloud model) sends it."""

    def raise_for_status(self):
        pass

    def iter_lines(self):
        for at in range(0, len(self.text), 4):
            self.given += 1
            key = "reasoning_content" if self.thinking else "content"
            yield b"data: " + json.dumps({"choices": [{"delta": {key: self.text[at:at + 4]}}]}).encode()
        yield b"data: [DONE]"


def test_every_provider_is_watched_for_repetition(monkeypatch):
    def ask(model):
        monkeypatch.setattr(L.netguard, "post", lambda *a, **k: model)
        return "".join(L.LLMService().generate_chat("m", QUESTION, stream=True, provider="openai", base_url="http://127.0.0.1:1234/v1"))
    L.take_stream_stats()
    loop = Cloud(LOOP)
    text = ask(loop)
    assert LOOP.startswith(text) and 2500 <= len(text) < 3500 and loop.closed and loop.given * 4 < 3500
    assert L.take_stream_stats()["endless"] == REPEATS
    long = "".join(f"{i:05d} " for i in range(20000))
    assert ask(Cloud(long)) == long and L.take_stream_stats() is None, "no limit of the size there"
    thinking = Cloud("Hmm, let me see. " * 2000, thinking=True)
    with pytest.raises(L.LLMBackendError):
        ask(thinking)
    assert thinking.closed and thinking.given < 1000


def test_endless_thinking_is_asked_again_without_it(monkeypatch):
    models = [Model("Hmm, let me see. " * 2000, thinking=True), Model("Persian and German.")]
    first = models[0]
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: models.pop(0))
    assert "".join(L.LLMService().generate_chat("m", QUESTION, stream=True, options={"num_ctx": 4096})) == "Persian and German."
    assert first.closed and first.given < 1000


@pytest.mark.parametrize("stream", [False, True])
def test_the_user_reads_why_under_the_answer(env, monkeypatch, stream):
    ask, state = env
    real = L.LLMService().generate_chat
    from app.api import chat
    monkeypatch.setattr(chat.llm_service, "generate_chat", lambda *a, **k: real(*a, **k))
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: Model("Canberra is the capital. " * 900))
    text = ask("What is the capital of Australia?", web=False, stream=stream)
    assert text.startswith("Canberra is the capital.") and len(text) < 4000
    assert text.endswith(endless_answer.TEXTS["en"][REPEATS])
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: Model("Canberra is the capital."))
    assert ask("What is the capital of Australia?", web=False, stream=stream).strip() == "Canberra is the capital."


def test_the_line_in_ten_languages():
    assert set(endless_answer.TEXTS) == {"en", "de", "fr", "es", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa"}
    assert all(endless_answer.note(why, code).startswith("\n\n") and "StarkLLM" in endless_answer.note(why, code)
               for code in endless_answer.TEXTS for why in (REPEATS, LONG))
    assert endless_answer.note(None, "fa") == ""
    assert "parou esta resposta" in endless_answer.note(REPEATS, "pt") and "continue" in endless_answer.note(LONG, "pt-BR")
    assert "остановил этот ответ" in endless_answer.note(REPEATS, "ru") and "слишком длинным" in endless_answer.note(LONG, "ru-RU")
    assert "यह जवाब रोक दिया" in endless_answer.note(REPEATS, "hi") and "बहुत लंबा" in endless_answer.note(LONG, "hi-IN")
    assert "menghentikan jawaban ini" in endless_answer.note(REPEATS, "id") and "“lanjutkan”" in endless_answer.note(LONG, "id-ID")
    assert endless_answer._MANY.search("Tulis seratus nama") and endless_answer._MANY.search("ribuan baris") and not endless_answer._MANY.search("Tulis tiga nama")


# gemma3:4b, Arabic long chat (gcase, Topol, 24 Dec 2026): the loop of turn 39, as it stood in the chat
AR_FIRST = ("\u0625\u0630\u0627 \u0643\u0646\u062a \u062a\u062d\u0628 \u0627\u0644\u0631\u0648\u0627\u064a\u0627\u062a "
            "\u0627\u0644\u0628\u0648\u0644\u064a\u0633\u064a\u0629\u060c \u0641\u0627\u0628\u0642\u064e \u0641\u064a "
            "\u0639\u0627\u0644\u0645\u0647\u0627. ")
AR_A = "\u0627\u0628\u062d\u062b\u0648\u0627 \u0639\u0646 \u0643\u062a\u0628 \u0642\u0635\u0635 \u0645\u062b\u064a\u0631\u0629. "
AR_B = "\u0627\u0628\u062d\u062b\u0648\u0627 \u0639\u0646 \u0643\u062a\u0628 \u0642\u0635\u0635 \u0645\u0631\u064a\u062d\u0629. "
AR_LOOP = AR_FIRST + (AR_A + AR_B) * 60 + AR_A[:12]


@pytest.mark.parametrize("code", sorted(endless_answer.TEXTS))
def test_a_stopped_loop_is_read_again_only_once(code):
    for loop, piece in ((AR_LOOP, AR_A.strip()), (LOOP[:4000], None), ("Intro.\n\n" + "The same line again.\n" * 200, "The same line again.")):
        stored = loop + "\n\n" + endless_answer.TEXTS[code][REPEATS]
        read = endless_answer.strip(stored)
        assert endless_answer.TEXTS[code][REPEATS] not in read
        assert 0 < len(read) < 400 and loop.startswith(read[:100])
        if piece:
            assert read.count(piece) == 1
    assert endless_answer.strip(AR_LOOP).startswith(AR_FIRST + AR_A.strip())


def test_notes_of_the_app_under_the_loop_stay():
    stored = "Intro.\n\n" + "The same line again.\n" * 200 + "\n\nA line of the app.\n\n" + endless_answer.TEXTS["de"][REPEATS]
    assert endless_answer.strip(stored) == "Intro.\n\nThe same line again.\n\nA line of the app."


def test_other_answers_are_read_as_they_are():
    for text in ("Canberra is the capital.", "Berlin is a city.\n" * 300, AR_LOOP, "", None):
        assert endless_answer.strip(text) == text, "only an answer the app stopped is folded"
    note_only = "Canberra.\n\n" + endless_answer.TEXTS["en"][REPEATS]
    assert endless_answer.strip(note_only) == "Canberra."


def test_the_next_turn_reads_the_loop_once(env, monkeypatch):
    """The loop stayed whole in the prompt of every later turn: it filled the window and showed the model a loop to copy."""
    from app.api import chat
    from app.db import models
    from app.db.session import SessionLocal
    ask, state = env
    real, prompts = L.LLMService().generate_chat, []

    def model(name, messages, *a, **k):
        prompts.append("\n".join(str(m.get("content") or "") for m in messages))
        return real(name, messages, *a, **k)
    monkeypatch.setattr(chat.llm_service, "generate_chat", model)
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: Model("Read crime novels. Read short stories. " * 120))
    first = ask("Which books should I try if I like crime novels?", web=False)
    assert first.endswith(endless_answer.TEXTS["en"][REPEATS]) and first.count("Read short stories.") > 20
    db = SessionLocal()
    try:
        chat_id = db.query(models.Chat.id).filter(models.Chat.workspace_id == state["workspace"]).order_by(models.Chat.id.desc()).first()[0]
    finally:
        db.close()
    monkeypatch.setattr(ollama_first_token.netguard, "post", lambda *a, **k: Model("Your name is Mara."))
    assert ask("What is my name?", web=False, chat_id=chat_id).strip() == "Your name is Mara."
    prompt = next(p for p in reversed(prompts) if "What is my name?" in p and "Which books should I try" in p)
    assert prompt.count("Read short stories.") == 1 and endless_answer.TEXTS["en"][REPEATS] not in prompt
