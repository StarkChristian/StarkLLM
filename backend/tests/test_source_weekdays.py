"""The weekdays of web results stand in the prompt with their names in the language of the answer (services/source_weekdays.py)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import test_web_search_check_page as page  # noqa: E402
from app.services.source_weekdays import NAMED, named  # noqa: E402

env = page.env


@pytest.mark.parametrize("text,wanted", [
    ("Open Tuesday to Sunday, closed on Mondays.", "Open Tuesday (Salı) to Sunday (Pazar), closed on Mondays (Pazartesi)."),
    ("Monday-Friday 9-17", "Monday (Pazartesi)-Friday (Cuma) 9-17"),
    ("Mon-Fri 9-17, Sat 10:00-14:00", "Mon (Pazartesi)-Fri (Cuma) 9-17, Sat (Cumartesi) 10:00-14:00"),
    ("Mon to Fri", "Mon (Pazartesi) to Fri (Cuma)"),
    ("Di\u2013So 10\u201318 Uhr, montags geschlossen", "Di (Salı)\u2013So (Pazar) 10\u201318 Uhr, montags (Pazartesi) geschlossen"),
    ("Mittwoch Ruhetag, Do 9 Uhr", "Mittwoch (Çarşamba) Ruhetag, Do (Perşembe) 9 Uhr"),
    ("Ouvert du mardi au dimanche", "Ouvert du mardi (Salı) au dimanche (Pazar)"),
    ("de lunes a viernes, s\u00e1bados cerrado", "de lunes (Pazartesi) a viernes (Cuma), s\u00e1bados (Cumartesi) cerrado"),
    ("chiuso il luned\u00ec", "chiuso il luned\u00ec (Pazartesi)"),
])
def test_the_name_stands_behind_the_day(text, wanted):
    assert named(text, "tr") == wanted
    assert named(wanted, "tr") == wanted, "never twice"


@pytest.mark.parametrize("text", [
    "He sat down in the sun. So 5 Euro. Do 10 things. Mo has a cat.", "Pl\u00e1cido Domingo and Ernesto Sabato",
    "URL: https://museum.example/Monday-menu", "[Source 1: Sunday Times]\nURL: https://a.example", "Mondayish", ""])
def test_what_is_no_weekday_stays(text):
    assert named(text, "fa") == text


def test_persian_arabic_japanese_and_chinese_names():
    assert named("closed on Mondays", "fa") == "closed on Mondays (\u062f\u0648\u0634\u0646\u0628\u0647)"
    assert named("closed on Mondays", "ar") == "closed on Mondays (\u0627\u0644\u0627\u062b\u0646\u064a\u0646)"
    assert named("closed on Mondays", "ja") == "closed on Mondays (\u6708\u66dc\u65e5)"
    assert named("closed on Mondays", "zh") == "closed on Mondays (\u661f\u671f\u4e00)"
    for code in ("en", "de", "fr", "es", "it", None):
        assert code not in NAMED and named("closed on Mondays", code) == "closed on Mondays"


def test_the_model_reads_the_names(env, monkeypatch):
    from app.api import chat
    ask, state = env

    class Library:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def text(self, query, **k):
            return [{"title": "Museum Lindenhain", "href": "https://museum.example/visit", "body": "The Museum Lindenhain is closed on Mondays."}]
    monkeypatch.setattr(chat, "DDGS", Library)
    monkeypatch.setattr(page.web_search, "watch", lambda library, backend: [])
    ask("\u0645\u0648\u0632\u0647 Lindenhain \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0633\u062a\u0647 \u0627\u0633\u062a\u061f")
    assert "closed on Mondays (\u062f\u0648\u0634\u0646\u0628\u0647)." in state["prompts"][-1]
    ask("Wann ist das Museum Lindenhain geschlossen?")
    assert "closed on Mondays." in state["prompts"][-1]
