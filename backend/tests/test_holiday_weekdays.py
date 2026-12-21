"""A named fixed day with its year gets the weekday check, too (services/holiday_dates.py, date_check.py).

German 32-turn chat, 20 Dec 2026, gemma4:12b and qwen3.8:27b: "Weihnachten 2026 ist ein Donnerstag" (a Friday) stayed
uncorrected, because the check looked for a written date only. No model, no network."""
from datetime import date

import pytest

from app.services import date_check, holiday_dates

TODAY = date(2026, 12, 20)
# 25 Dec 2026 Friday, 24 Dec Thursday, 31 Dec Thursday, 1 Jan 2027 Friday
WRONG = [
    ("de", "Weihnachten 2026 ist ein Donnerstag.", "25.12.2026", 4),
    ("de", "Weihnachten 2026 fällt auf einen Donnerstag.", "25.12.2026", 4),
    ("de", "Der erste Weihnachtstag 2026 ist ein Montag.", "25.12.2026", 4),
    ("de", "Heiligabend 2026 ist ein Freitag.", "24.12.2026", 3),
    ("de", "Silvester 2026 ist ein Freitag.", "31.12.2026", 3),
    ("de", "Neujahr 2027 ist ein Donnerstag.", "1.1.2027", 4),
    ("en", "Christmas 2026 is on a Thursday.", "25.12.2026", 4),
    ("en", "Christmas Day 2026 falls on a Sunday.", "25.12.2026", 4),
    ("en", "New Year's Eve 2026 is a Friday.", "31.12.2026", 3),
    ("fr", "Noël 2026 est un jeudi.", "25.12.2026", 4),
    ("es", "Navidad 2026 es jueves.", "25.12.2026", 4),
    ("it", "Natale 2026 è un giovedì.", "25.12.2026", 4),
    ("tr", "Noel 2026 Perşembe günüdür.", "25.12.2026", 4),
    ("zh", "2026年圣诞节是星期四。", "25.12.2026", 4),
    ("ja", "2026年のクリスマスは木曜日です。", "25.12.2026", 4),
    ("ar", "\u0639\u064a\u062f \u0627\u0644\u0645\u064a\u0644\u0627\u062f 2026 \u064a\u0648\u0627\u0641\u0642 \u064a\u0648\u0645 \u0627\u0644\u062e\u0645\u064a\u0633.", "25.12.2026", 4),
    ("fa", "\u06a9\u0631\u06cc\u0633\u0645\u0633 \u06f2\u06f0\u06f2\u06f6 \u0631\u0648\u0632 \u067e\u0646\u062c\u0634\u0646\u0628\u0647 \u0627\u0633\u062a.", "25.12.2026", 4),
]


@pytest.mark.parametrize("code,answer,written,right", WRONG)
def test_wrong_weekday_of_a_named_day_is_found(code, answer, written, right):
    assert [(w, i) for w, i, _ in date_check.wrong_weekday_words(answer, TODAY)] == [(written, right)]
    assert written in date_check.weekday_line(answer, TODAY, code)


RIGHT = ["Weihnachten 2026 ist ein Freitag.", "Heiligabend 2026 ist ein Donnerstag.", "Christmas 2026 is on a Friday.",
         "Noël 2026 est un vendredi.", "2026年圣诞节是星期五。", "Silvester 2026 ist ein Donnerstag.",
         "Neujahr 2027 ist ein Freitag.", "Der zweite Weihnachtstag 2026 ist ein Samstag.",
         # no year, other words that begin like a holiday, a holiday beside no weekday
         "Weihnachten ist ein Donnerstag, wenn man will.", "Der Weihnachtsmarkt 2026 beginnt am Montag.",
         "Die Weihnachtsferien 2026 sind schön, der Donnerstag ist frei.", "Wir sehen uns Weihnachten 2026 in Berlin.",
         "Das Silvesterfeuerwerk 2026 ist am Donnerstag.", "Nach Neujahr 20 Personen: Montag."]


@pytest.mark.parametrize("answer", RIGHT)
def test_right_or_unrelated_is_left_alone(answer):
    assert date_check.wrong_weekday_words(answer, TODAY) == []


def test_find_names_and_years():
    assert [(f[2][0]) for f in holiday_dates.find("Weihnachten 2026 und Heiligabend 2027")] == [date(2026, 12, 25), date(2027, 12, 24)]
    assert holiday_dates.find("Weihnachten 20261") == []
    assert holiday_dates.find("Weihnachten 25.12.2026") == []        # a written date is the date check's matter
    assert holiday_dates.find("Ostern 2026") == []                    # a movable feast is not computed


def test_question_for_the_weekday_of_a_named_day():
    q = "Welcher Wochentag ist Weihnachten 2026?"
    assert [(w, i) for w, i, _ in date_check.wrong_weekday_words("Donnerstag.", TODAY, q)] == [("25.12.2026", 4)]
    assert date_check.wrong_weekday_words("Freitag.", TODAY, q) == []
    assert date_check.wrong_weekday_words("Das weiß ich nicht.", TODAY, q) == []
    # two days named: nothing is guessed
    assert date_check.wrong_weekday_words("Donnerstag.", TODAY, "Welcher Wochentag ist Heiligabend 2026 oder Weihnachten 2027?") == []
    # the question names no weekday: the answer's weekday belongs to its own words
    assert date_check.wrong_weekday_words("Donnerstag.", TODAY, "Wann ist Weihnachten 2026?") == []
    # other languages
    assert date_check.wrong_weekday_words("Thursday.", TODAY, "Which day of the week is Christmas 2026?")[0][:2] == ("25.12.2026", 4)
    assert date_check.wrong_weekday_words("\u067e\u0646\u062c\u0634\u0646\u0628\u0647", TODAY, "\u06a9\u0631\u06cc\u0633\u0645\u0633 2026 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f") != []
