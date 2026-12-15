"""Smaller answer defects of the 2.8.1 baseline (#591), in the ten languages.

* A weekday the answer gives apart from its date, for a question for the weekday (English Q11: "is on a **Tuesday**.
  ... scheduled for **21 January 2027**", a Thursday, and no correction): date_check.wrong_weekdays reads the one
  weekday of the answer as that of its one day.
* The English conversion note of the prompt in an answer in another language (Persian Q25: "(= Sunday, 31 January
  2027)" in Persian text): written in the answer language by rule (date_check.local_notes, in the answer sanitizer).
"""
import os
import sys
from datetime import date

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import date_check, reply_letters  # noqa: E402
from app.services.answer_sanitizer import sanitize_answer, sanitize_stream  # noqa: E402

LANGUAGES = ["en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it"]
NAMES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish",
         "ar": "Arabic", "fa": "Persian", "zh": "Chinese", "ja": "Japanese"}
TODAY = date(2026, 12, 14)
TRIP = date(2027, 1, 21)  # a Thursday
# the kit's Q11 (everyday-v1.1): "On which day of the week is the school trip?"
Q11 = {
    "en": "On which day of the week is Lily's school trip?",
    "de": "An welchem Wochentag ist Emilias Klassenausflug?",
    "fr": "Quel jour de la semaine a lieu la sortie scolaire de Léa ?",
    "es": "¿Qué día de la semana es la excursión de Sara?",
    "it": "In che giorno della settimana è la gita scolastica di Sofia?",
    "tr": "Defne'nin okul gezisi haftanın hangi gününe denk geliyor?",
    "ar": "\u0641\u064a \u0623\u064a \u064a\u0648\u0645 \u0645\u0646 \u0623\u064a\u0627\u0645 \u0627\u0644\u0623\u0633\u0628\u0648\u0639 \u062a\u0643\u0648\u0646 \u0631\u062d\u0644\u0629 \u0633\u0644\u0645\u0649 \u0627\u0644\u0645\u062f\u0631\u0633\u064a\u0629\u061f",
    "fa": "\u0628\u0627\u0632\u062f\u06cc\u062f \u0639\u0644\u0645\u06cc \u0645\u062f\u0631\u0633\u0647 \u0633\u0627\u0631\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0632 \u0647\u0641\u062a\u0647 \u0627\u0633\u062a\u061f",
    "zh": "小雨的研学活动是星期几？",
    "ja": "結衣の社会科見学は何曜日ですか？",
}


def _apart(code, weekday):
    """An answer that gives the weekday in one sentence and the date two lines further on."""
    return (f"**{date_check.weekday_name(weekday, code)}**.\n\n"
            f"08_school_letter.txt: **{reply_letters.format_date(TRIP.isoformat(), code)}**.")


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_wrong_weekday_apart_from_its_date_is_corrected_for_a_weekday_question(code):
    line = date_check.weekday_line(_apart(code, 1), TODAY, code, Q11[code])
    assert line and date_check.weekday_name(3, code) in line, (code, line)
    # the same through check(), as the chat calls it
    assert date_check.weekday_name(3, code) in date_check.check(_apart(code, 1), "", Q11[code], "", TODAY, code)


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_right_weekday_apart_from_its_date_gets_no_line(code):
    assert date_check.weekday_line(_apart(code, 3), TODAY, code, Q11[code]) == ""


@pytest.mark.parametrize("code", LANGUAGES)
def test_without_a_weekday_question_a_weekday_apart_is_not_read_as_that_of_the_date(code):
    # "When is the trip?": a weekday in another sentence may be another day (the day of a meeting)
    assert date_check.weekday_line(_apart(code, 1), TODAY, code, "") == ""


@pytest.mark.parametrize("code", LANGUAGES)
def test_two_weekdays_or_two_days_are_left_alone(code):
    two_days = _apart(code, 1) + f" {reply_letters.format_date('2027-01-08', code)}."
    assert date_check.weekday_line(two_days, TODAY, code, Q11[code]) == ""
    two_weekdays = f"{date_check.weekday_name(0, code)}, " + _apart(code, 1)
    assert date_check.weekday_line(two_weekdays, TODAY, code, Q11[code]) == ""


def test_the_msi_answer():
    answer = ("Lily's school trip to the Northern Discovery Museum is on a **Tuesday**.\n\nAccording to the letter from "
              "Oakfield Primary School (`08_school_letter.txt`), the trip is scheduled for **21 January 2027**.")
    assert date_check.weekday_line(answer, TODAY, "en", Q11["en"]) == "\n\n**Correction:** 21 January 2027 is a Thursday."


NOTE = "(= Sunday, 31 January 2027)"


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_english_conversion_note_is_written_in_the_answer_language(code):
    text = f"**{reply_letters.format_date('2027-01-31', code)}** {NOTE}."
    for language in (code, NAMES[code]):
        shown = date_check.local_notes(text, language)
        if code == "en":
            assert shown == text
            continue
        assert "Sunday" not in shown and "January" not in shown, (code, shown)
        assert date_check.weekday_name(6, code) in shown, (code, shown)
    whole = sanitize_answer(text, language=NAMES[code])
    streamed = "".join(sanitize_stream([text[i:i + 5] for i in range(0, len(text), 5)], language=NAMES[code]))
    assert whole.strip() == streamed.strip() == date_check.local_notes(text, code).strip()


def test_the_msi_persian_answer():
    text = "\u062a\u0627 **\u06cc\u06a9\u0634\u0646\u0628\u0647 \u06f1\u06f1 \u0628\u0647\u0645\u0646 \u06f1\u06f4\u06f0\u06f5** " + NOTE
    assert sanitize_answer(text, language="Persian").endswith(
        "(= \u06cc\u06a9\u0634\u0646\u0628\u0647 \u06f3\u06f1 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7)")


def test_a_note_of_another_kind_and_an_unknown_language_stay():
    text = "11 Bahman 1405 (= Sunday, 31 January 2027; the letter names another weekday)"
    assert date_check.local_notes(text, "fa") == text
    assert date_check.local_notes(NOTE, None) == NOTE
