"""#633: a wrong weekday beside its date is put right in the answer itself, not only in a note after it.

MSI 15 Dec 2026 (qwen3.8:27b), answers of the branch runs: en Q11 "on **Tuesday**, 21 January 2027" (a Thursday), en Q15
"12 January 2027. ... this is a **Thursday**." (a Tuesday), fa Q07 "Thursday 18 Dey 1405" (a Friday); each with a right
"Correction:" line under a wrong sentence. Persian in escapes (R2).
"""
from datetime import date

import pytest

from app.services import date_check, weekday_calendar, weekday_fix

TODAY = date(2026, 12, 15)
EN_Q11 = "On which day of the week is Lily's school trip?"
EN_Q11_ANSWER = ("Lily's school trip to the Northern Discovery Museum is on **Tuesday**, 21 January 2027. According to "
                 "[08_school_letter.txt], the Year 5 science trip is scheduled for that date.")
EN_Q15 = "When is my follow-up blood test, and what day of the week is that?"
EN_Q15_ANSWER = ("Your follow-up blood test is scheduled for **12 January 2027**. According to the letter from your doctor, "
                 "this is a **Thursday**.\n\nYou are asked to bring the letter with you.")
FA_Q07 = "\u0631\u0648\u06cc \u0647\u0645 \u0686\u0642\u062f\u0631 \u0628\u0627\u06cc\u062f \u0628\u0627\u0628\u062a \u0645\u0627\u0628\u0647\u200c\u0627\u0644\u062a\u0641\u0627\u0648\u062a \u0628\u0631\u0642 \u0648 \u06af\u0627\u0632 \u0628\u067e\u0631\u062f\u0627\u0632\u0645 \u0648 \u0639\u0644\u06cc\u200c\u0627\u0644\u062d\u0633\u0627\u0628 \u0645\u0627\u0647\u0627\u0646\u0647\u200c\u0627\u0645 \u0686\u0637\u0648\u0631 \u062a\u063a\u06cc\u06cc\u0631 \u0645\u06cc\u200c\u06a9\u0646\u062f\u061f"
FA_WRONG = "\u0627\u06cc\u0646 \u0645\u0628\u0644\u063a \u062f\u0631 \u062a\u0627\u0631\u06cc\u062e **\u067e\u0646\u062c\u0634\u0646\u0628\u0647 \u06f1\u06f8 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 (\u06f8 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7)** \u06cc\u0627 \u0686\u0646\u062f \u0631\u0648\u0632 \u067e\u0633 \u0627\u0632 \u0622\u0646\u060c \u0628\u0647\u200c\u0635\u0648\u0631\u062a \u062e\u0648\u062f\u06a9\u0627\u0631 \u0627\u0632 \u062d\u0633\u0627\u0628 \u0634\u0645\u0627 \u06a9\u0633\u0631 \u0645\u06cc\u200c\u0634\u0648\u062f."
FA_RIGHT = "\u0627\u06cc\u0646 \u0645\u0628\u0644\u063a \u062f\u0631 \u062a\u0627\u0631\u06cc\u062e **\u062c\u0645\u0639\u0647 \u06f1\u06f8 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 (\u06f8 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f7)** \u06cc\u0627 \u0686\u0646\u062f \u0631\u0648\u0632 \u067e\u0633 \u0627\u0632 \u0622\u0646\u060c \u0628\u0647\u200c\u0635\u0648\u0631\u062a \u062e\u0648\u062f\u06a9\u0627\u0631 \u0627\u0632 \u062d\u0633\u0627\u0628 \u0634\u0645\u0627 \u06a9\u0633\u0631 \u0645\u06cc\u200c\u0634\u0648\u062f."
CODES = ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"]


def test_en_q11_the_weekday_in_front_of_the_date_is_put_right():
    out = weekday_fix.fix(EN_Q11_ANSWER, TODAY, "en", EN_Q11)
    assert "on **Thursday**, 21 January 2027" in out and "Tuesday" not in out
    assert date_check.check(out, "", EN_Q11, "", TODAY, "en") == ""


def test_en_q15_the_one_weekday_of_a_weekday_question_is_put_right():
    out = weekday_fix.fix(EN_Q15_ANSWER, TODAY, "en", EN_Q15)
    assert "this is a **Tuesday**." in out and "Thursday" not in out
    assert date_check.check(out, "", EN_Q15, "", TODAY, "en") == ""


def test_fa_q07_the_persian_weekday_is_put_right():
    assert date_check.check(FA_WRONG, "", FA_Q07, "", TODAY, "fa") != ""
    out = weekday_fix.fix(FA_WRONG, TODAY, "fa", FA_Q07)
    assert out == FA_RIGHT
    assert date_check.check(out, "", FA_Q07, "", TODAY, "fa") == ""


@pytest.mark.parametrize("code", CODES)
def test_a_wrong_weekday_beside_its_date_in_ten_languages(code):
    day = date(2027, 1, 21)  # a Thursday
    right = date_check.say(day, code)
    wrong = right.replace(date_check.weekday_name(3, code), date_check.weekday_name(1, code), 1)
    assert wrong != right
    text = f"{wrong}\n"
    assert weekday_fix.fix(text, TODAY, code) == f"{right}\n"
    assert weekday_fix.fix(f"{right}\n", TODAY, code) == f"{right}\n"  # a right one stays as it is


def test_lower_case_and_the_japanese_short_form_stay_as_written():
    assert weekday_fix.fix("La gita è martedì 21 gennaio 2027.", TODAY, "it") == "La gita è giovedì 21 gennaio 2027."
    assert weekday_fix.fix("遠足は2027年1月21日（火）です。", TODAY, "ja") == "遠足は2027年1月21日（木）です。"


def test_the_stream_gives_the_same_text_put_right():
    sanitizer = type("Plain", (), {"feed": lambda self, c: c, "finish": lambda self: "", "copied": False})()
    stream = weekday_fix.wrap(sanitizer, TODAY, "en", EN_Q15)
    out = "".join(stream.feed(c) for c in EN_Q15_ANSWER) + stream.finish()
    assert out == weekday_fix.fix(EN_Q15_ANSWER, TODAY, "en", EN_Q15)
    assert stream.copied is False


def test_a_long_paragraph_is_let_go_at_a_sentence_end():
    sanitizer = type("Plain", (), {"feed": lambda self, c: c, "finish": lambda self: ""})()
    stream = weekday_fix.Stream(sanitizer, TODAY, "en")
    first = stream.feed("A sentence. " * 120 + "More")
    assert first.endswith("A sentence.") and stream.held == " More"


def test_english_weekday_questions_get_the_weekday_list():
    part = weekday_calendar.prompt_part(TODAY, EN_Q11, "[Document: 08_school_letter.txt]\nTrip: 21 January 2027")
    assert "- 21 January 2027 = Thursday" in part.splitlines()
    other = weekday_calendar.prompt_part(TODAY, "If I cancel today, when does the 3 months notice end?", "")
    assert "WEEKDAY NAMES" not in other
