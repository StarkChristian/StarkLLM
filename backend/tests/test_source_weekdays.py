"""The weekdays of web results stand in Persian in the prompt of a Persian answer (services/source_weekdays.py)."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import test_web_search_check_page as page  # noqa: E402
from app.services.date_check import weekday_name  # noqa: E402
from app.services.source_weekdays import NAMED, named  # noqa: E402
from chat_code import patch_chat

env = page.env


@pytest.mark.parametrize("text,wanted", [
    ("Open Tuesday to Sunday, closed on Mondays.", "Open {Tue} to {Sun}, closed on {Mon}."),
    ("Monday-Friday 9-17", "{Mon}-{Fri} 9-17"),
    ("Mon-Fri 9-17, Sat 10:00-14:00", "{Mon}-{Fri} 9-17, {Sat} 10:00-14:00"),
    ("On Sunday (20 December)", "On {Sun} (20 December)"),
    ("Mon to Fri", "{Mon} to {Fri}"),
    ("Di\u2013So 10\u201318 Uhr, montags geschlossen", "{Tue}\u2013{Sun} 10\u201318 Uhr, {Mon} geschlossen"),
    ("Mittwoch Ruhetag, Do 9 Uhr", "{Wed} Ruhetag, {Thu} 9 Uhr"),
    ("Ouvert du mardi au dimanche", "Ouvert du {Tue} au {Sun}"),
    ("de lunes a viernes, s\u00e1bados cerrado", "de {Mon} a {Fri}, {Sat} cerrado"),
    ("chiuso il luned\u00ec", "chiuso il {Mon}"),
])
def test_the_persian_name_stands_instead_of_the_day(text, wanted):
    for number, short in enumerate("Mon Tue Wed Thu Fri Sat Sun".split()):
        wanted = wanted.replace("{%s}" % short, weekday_name(number, "fa"))
    assert named(text, "fa") == wanted
    assert named(wanted, "fa") == wanted, "never twice"


@pytest.mark.parametrize("text", [
    "He sat down in the sun. So 5 Euro. Do 10 things. Mo has a cat.", "Pl\u00e1cido Domingo and Ernesto Sabato",
    "URL: https://museum.example/Monday-menu", "[Source 1: Sunday Times]\nURL: https://a.example", "Mondayish", "Black Friday and Cyber Monday offers",
    "Mardi Gras, Mardi gras, Ash Wednesday, Palm Sunday, Good Friday, Easter Monday", ""])
def test_what_is_no_weekday_stays(text):
    assert named(text, "fa") == text


@pytest.mark.parametrize("text, wanted", [
    ("Herr Freitag ist am Freitag im Haus.", "Herr Freitag ist am {Fri} im Haus."),
    ("Sonntag GmbH, sonntags geschlossen", "Sonntag GmbH, {Sun} geschlossen"),
    ("Hausverwaltung Sonntag & S\u00f6hne GmbH, Frau Dr. Eva Montag", "Hausverwaltung Sonntag & S\u00f6hne GmbH, Frau Dr. Eva Montag"),
    ("Freitag Haustechnik GmbH: bis sp\u00e4testens Freitag, 10 Uhr", "Freitag Haustechnik GmbH: bis sp\u00e4testens {Fri}, 10 Uhr"),
    ("Herr Freitag ruft an. Freitag sagt, der Termin am Montag bleibt.", "Herr Freitag ruft an. Freitag sagt, der Termin am {Mon} bleibt."),
    ("Mit freundlichen Gr\u00fc\u00dfen\n\nPeter Freitag", "Mit freundlichen Gr\u00fc\u00dfen\n\nPeter Freitag"),
    ("Termin Frau Beispiel Dienstag, den 12. Januar 2027", "Termin Frau Beispiel {Tue}, den 12. Januar 2027"),
    ("Mr. Friday comes on Friday.", "Mr. Friday comes on {Fri}."),
    ("Sonntagstra\u00dfe 4, Montagabend, Mittwochskurs, Sonntagszuschlag, info@freitag.example, www.sonntag.example", None),
    ("[Document: Freitag.pdf (Page 1)]\nAm Freitag", "[Document: Freitag.pdf (Page 1)]\nAm {Fri}"),
])
def test_names_of_people_and_firms_stay(text, wanted):
    wanted = text if wanted is None else wanted
    for number, short in enumerate("Mon Tue Wed Thu Fri Sat Sun".split()):
        wanted = wanted.replace("{%s}" % short, weekday_name(number, "fa"))
    assert named(text, "fa") == wanted


def test_only_persian_answers_get_the_names():
    assert named("closed on Mondays", "fa") == "closed on \u062f\u0648\u0634\u0646\u0628\u0647"
    for code in ("en", "de", "fr", "es", "it", "tr", "ar", "zh", "ja", None):
        assert code not in NAMED and named("closed on Mondays", code) == "closed on Mondays"


def test_the_model_reads_the_names(env, monkeypatch):
    ask, state = env

    class Library:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **k):
            return [{"title": "Museum Lindenhain", "href": "https://museum.example/visit", "body": "The Museum Lindenhain is closed on Mondays."}]
    patch_chat(monkeypatch, "DDGS", Library)
    monkeypatch.setattr(page.web_search, "watch", lambda library, backend: [])
    ask("\u0645\u0648\u0632\u0647 Lindenhain \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a\u061f")
    assert "closed on \u062f\u0648\u0634\u0646\u0628\u0647." in state["prompts"][-1]
    ask("Wann ist das Museum Lindenhain geschlossen?")
    assert "closed on Mondays." in state["prompts"][-1]


LETTER = "Hausverwaltung Sonntag GmbH\nBitte geben Sie den Schl\u00fcssel zum Keller bis sp\u00e4testens Mittwoch, 10:00 Uhr, bei Herrn Freitag ab."
FA_KEY = "\u06a9\u0644\u06cc\u062f \u0632\u06cc\u0631\u0632\u0645\u06cc\u0646 \u0631\u0627 \u0628\u0631 \u0627\u0633\u0627\u0633 \u0646\u0627\u0645\u0647 \u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u062a\u062d\u0648\u06cc\u0644 \u0628\u062f\u0647\u0645\u061f"
WEDNESDAY = "\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647"


@pytest.mark.parametrize("knowledge_base", [False, True])
def test_a_letter_is_read_with_persian_days_and_shown_with_its_own_words(env, monkeypatch, tmp_path, knowledge_base):
    from app.db import models
    from app.db.session import SessionLocal
    from app.services.rag_service import rag_service
    ask, state = env
    path = str(tmp_path / "Freitag.txt")
    with SessionLocal() as db:
        db.add(models.Document(workspace_id=state["workspace"], filename="Freitag.txt", filepath=path, file_type="txt", status="indexed"))
        db.commit()
    found = [{"id": "c1", "content": LETTER, "distance": 0.1, "score": 0.9, "reranker_score": 5.0,
              "metadata": {"file_name": "Freitag.txt", "source": path, "file_path": path, "page": 0, "chunk": 0}}]
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], [dict(f) for f in found]) if knowledge_base else ([dict(f) for f in found], []))
    ask(FA_KEY, web=False, use_knowledge_base=knowledge_base)
    prompt = state["prompts"][-1]
    assert f"sp\u00e4testens {WEDNESDAY}, 10:00 Uhr, bei Herrn Freitag ab." in prompt and "sp\u00e4testens Mittwoch" not in prompt
    assert "Hausverwaltung Sonntag GmbH" in prompt and "Freitag.txt" in prompt
    with SessionLocal() as db:
        kept = db.query(models.Message).filter(models.Message.role == "assistant").order_by(models.Message.id.desc()).first().sources
    assert "testens Mittwoch, 10:00 Uhr" in kept and WEDNESDAY not in kept and "\\u0686\\u0647\\u0627\\u0631" not in kept
    ask("Bis wann muss ich laut dem Brief den Kellerschl\u00fcssel abgeben?", web=False, use_knowledge_base=knowledge_base)
    assert "sp\u00e4testens Mittwoch, 10:00 Uhr" in state["prompts"][-1]


# "write a German letter about it", "answer in German", and one that asks for no other language
FA_GERMAN_LETTER = "\u0628\u0631 \u0627\u0633\u0627\u0633 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u06cc\u06a9 \u0646\u0627\u0645\u0647 \u0628\u0647 \u0632\u0628\u0627\u0646 \u0622\u0644\u0645\u0627\u0646\u06cc \u0628\u0646\u0648\u06cc\u0633"
FA_IN_PERSIAN = FA_GERMAN_LETTER.replace("\u0622\u0644\u0645\u0627\u0646\u06cc", "\u0641\u0627\u0631\u0633\u06cc")


def test_a_text_wished_in_another_language_gets_no_persian_days(env, monkeypatch, tmp_path):
    from app.db import models
    from app.db.session import SessionLocal
    from app.services.rag_service import rag_service
    from app.services.source_weekdays import answer_code
    assert answer_code(FA_GERMAN_LETTER, "fa") is None
    assert answer_code(FA_IN_PERSIAN, "fa") == answer_code(FA_KEY, "fa") == "fa"
    ask, state = env
    path = str(tmp_path / "Brief.txt")
    with SessionLocal() as db:
        db.add(models.Document(workspace_id=state["workspace"], filename="Brief.txt", filepath=path, file_type="txt", status="indexed"))
        db.commit()
    found = [{"id": "c1", "content": LETTER, "distance": 0.1, "score": 0.9, "reranker_score": 5.0,
              "metadata": {"file_name": "Brief.txt", "source": path, "file_path": path, "page": 0, "chunk": 0}}]
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([dict(f) for f in found], []))
    ask(FA_GERMAN_LETTER, web=False)
    assert "sp\u00e4testens Mittwoch, 10:00 Uhr" in state["prompts"][-1] and f"sp\u00e4testens {WEDNESDAY}" not in state["prompts"][-1]
    ask(FA_IN_PERSIAN, web=False)
    assert f"sp\u00e4testens {WEDNESDAY}, 10:00 Uhr" in state["prompts"][-1]


def test_the_dates_get_no_weekday_in_the_language_of_the_question_either():
    from datetime import date
    from app.services.weekday_calendar import prompt_part
    part = lambda question: prompt_part(date(2026, 12, 20), question, "Termin am 11. Januar 2027.")
    monday = "\u062f\u0648\u0634\u0646\u0628\u0647"
    assert "SOLAR HIJRI DATES" in part(FA_IN_PERSIAN) and monday in part(FA_IN_PERSIAN)
    assert "SOLAR HIJRI DATES" not in part(FA_GERMAN_LETTER) and monday not in part(FA_GERMAN_LETTER)
    assert "Montag" in part("Schreibe dem Hausmeister einen Brief zum Termin am 11. Januar 2027.")
    english = part("Schreibe dem Hausmeister einen Brief auf Englisch zum Termin am 11. Januar 2027.")
    assert "Montag" not in english and "CALENDAR (worked out by StarkLLM" in english


def test_a_quotation_with_the_persian_day_is_no_false_one():
    from app.services.chat_pipeline.citations import _sources_used
    persian = "\u062f\u0631 \u0646\u0627\u0645\u0647 \u0622\u0645\u062f\u0647 \u0627\u0633\u062a \u06a9\u0647 \u06a9\u0644\u06cc\u062f \u0631\u0627 \u0628\u0627\u06cc\u062f \u062a\u062d\u0648\u06cc\u0644 \u062f\u0647\u06cc\u062f: "

    def unverified(quote):
        return json.loads(_sources_used(json.dumps({"ws": [], "evidence": []}), f'{persian}"{quote}"', [LETTER, ""]))["unverified_quotes"]
    assert unverified(f"den Schl\u00fcssel zum Keller bis sp\u00e4testens {WEDNESDAY}, 10:00 Uhr") == []
    assert unverified("den Schl\u00fcssel zum Keller bis sp\u00e4testens Mittwoch, 10:00 Uhr") == []
    assert len(unverified("den Schl\u00fcssel zum Dachboden immer nur dem Hausmeister Beispiel geben")) == 1


def test_the_question_about_one_file_reads_them_too(monkeypatch):
    import uuid
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.llm_service import llm_service
    name, seen = f"file_{uuid.uuid4().hex[:8]}", []
    with SessionLocal() as db:
        db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
        db.commit()
    monkeypatch.setattr(llm_service, "generate_chat", lambda m, messages, *a, **k: seen.append(messages[1]["content"]) or iter(["Yes."]))
    for question in (FA_KEY, "Bis wann muss ich den Kellerschl\u00fcssel abgeben?"):
        r = TestClient(app).post("/api/v1/chat/file-question", headers={"Authorization": f"Bearer {create_access_token({'sub': name})}"},
                                 data={"question": question, "model": "m"}, files={"file": ("a.txt", LETTER.encode("utf-8"))})
        assert r.status_code == 200
    assert f"sp\u00e4testens {WEDNESDAY}, 10:00 Uhr, bei Herrn Freitag" in seen[0] and "sp\u00e4testens Mittwoch, 10:00 Uhr" in seen[1]
