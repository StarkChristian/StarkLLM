"""The weekdays of web results stand in Persian in the prompt of a Persian answer (services/source_weekdays.py)."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))
import test_web_search_check_page as page  # noqa: E402
from app.services.date_check import weekday_name  # noqa: E402
from app.services.source_weekdays import NAMED, named  # noqa: E402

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


def test_only_persian_answers_get_the_names():
    assert named("closed on Mondays", "fa") == "closed on \u062f\u0648\u0634\u0646\u0628\u0647"
    for code in ("en", "de", "fr", "es", "it", "tr", "ar", "zh", "ja", None):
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
    assert "closed on \u062f\u0648\u0634\u0646\u0628\u0647." in state["prompts"][-1]
    ask("Wann ist das Museum Lindenhain geschlossen?")
    assert "closed on Mondays." in state["prompts"][-1]
