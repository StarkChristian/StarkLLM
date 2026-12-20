"""A letter the user asks the chat for gets four lines in its language, in front of the last line the model reads
(services/letter_lines.py); nothing else does, and nothing the model copies from them is taken out of the letter."""
import json
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import letter_lines
from test_chat_pipeline_characterization import env  # noqa: F401 (the fixture)

REQUESTS = json.loads((Path(__file__).parent / "fixtures" / "letter_lines" / "requests.json").read_text(encoding="utf-8"))
LINES = {name: "\n".join(d["lines"]) for name, d in letter_lines._LANGUAGES.items()}
GERMAN = "Schreibe einen kurzen Brief an meinen Vermieter, Herrn Becker: Die Heizung in meiner Wohnung funktioniert seit Montag nicht."


def _sent(env, message, **kw):
    """What the model gets first (a second request may follow: the fake answer is in English)."""
    before = len(env["model"].calls)
    env["ask"](message, **kw)
    return env["model"].calls[before]["messages"]


@pytest.mark.parametrize("language", sorted(REQUESTS))
def test_a_request_for_a_letter_is_told_from_a_question_about_one(language):
    assert len(REQUESTS[language]["letter"]) >= 4
    assert [m for m in REQUESTS[language]["letter"] if not letter_lines.asks_for_letter(m)] == []
    assert [m for m in REQUESTS[language]["other"] if letter_lines.asks_for_letter(m)] == []
    assert [m for m in REQUESTS[language]["friends"] if letter_lines.asks_for_letter(m)] == []


@pytest.mark.parametrize("language", sorted(REQUESTS))
def test_every_letter_gets_the_lines_of_its_language_in_the_last_message(env, language):
    messages = _sent(env, REQUESTS[language]["letter"][0])
    assert messages[-1]["role"] == "system" and messages[-1]["content"].startswith(LINES[language] + "\n")
    assert all(LINES[language] not in m["content"] for m in messages[:-1])


def test_the_language_the_user_wishes_counts(env):
    messages = _sent(env, "Please write a letter in French to my landlord: the heating does not work.")
    assert messages[-1]["content"].startswith(LINES["French"])


def test_other_questions_and_letters_from_documents_or_the_web_are_as_before(env):
    for kw in ({"message": "Erkl\u00e4re mir bitte, was eine Heizung ist."},
               {"message": "Schreibe einen Brief zu der Rechnung.", "workspace": "letters"},
               {"message": "Write a letter about the capital of France.", "use_web_search": True}):
        messages = _sent(env, **kw)
        assert not any(lines in m["content"] for m in messages for lines in LINES.values()), kw


def test_a_persian_letter_gets_today_in_the_calendar_of_iran(env):
    system = _sent(env, REQUESTS["Persian"]["letter"][0])[0]["content"]
    assert letter_lines._solar(date(2026, 12, 14)) in system and "Solar Hijri) today is" in system
    assert "Solar Hijri) today is" not in _sent(env, GERMAN)[0]["content"]


def test_the_calendar_of_iran():
    ct = SimpleNamespace(tool_result_turn=False, ws_context="", kb_context="", web_section="", web_empty=False, _wished=[],
                         _lang="Persian", _today=date(2026, 12, 20), req=SimpleNamespace(message=REQUESTS["Persian"]["letter"][0]))
    line = letter_lines.today_for_chat(ct)
    assert "\u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5" in line   # 29 Azar 1405
    assert "\u06f3\u06f0 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5" in line   # 30 Azar 1405


@pytest.mark.parametrize("stream", [True, False])
def test_the_opening_and_the_end_the_lines_name_stay_in_the_letter(env, monkeypatch, stream):
    letter = ("Sehr geehrter Herr Becker,\n\ndie Heizung in meiner Wohnung funktioniert seit Montag nicht.\n\n"
              "Mit freundlichen Gr\u00fc\u00dfen\n[Ihr Name]")
    monkeypatch.setattr(env["model"], "answer", lambda messages: letter)
    r = env["ask"](GERMAN, stream=stream)
    assert letter in (r.text if stream else r.json()["response"])
