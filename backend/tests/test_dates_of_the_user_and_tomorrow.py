"""A date the user writes stays in its calendar, conversions are computed, and "tomorrow" has its weekday (MSI 19 Dec 2026).

fa: "change the start date to 11 March 2027" wrote "21 Esfand 1405" into the file (it is 20 Esfand, and nobody asked).
en: "tomorrow, Saturday" for 20 December 2026, a Sunday. Arabic script as escapes (docs/RULES.md, R2).
"""
from datetime import date

import pytest

from app.services import language_guard as lg
from app.services import weekday_calendar, weekday_fix

TODAY = date(2026, 12, 19)  # a Saturday
MARCH = "\u06f1\u06f1 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7"   # 11 March 2027 in Persian
FA = "\u062a\u0627\u0631\u06cc\u062e \u0634\u0631\u0648\u0639 \u0631\u0627 \u062f\u0631 \u0641\u0627\u06cc\u0644 \u0628\u0647 " + MARCH + " \u062a\u063a\u06cc\u06cc\u0631 \u0628\u062f\u0647."
AR = "\u063a\u064a\u0651\u0631 \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0628\u062f\u0621 \u0625\u0644\u0649 11 \u0645\u0627\u0631\u0633 2027."
ESFAND = "\u06a9\u0645 \u0627\u0633\u0641\u0646\u062f"


@pytest.mark.parametrize("question", [FA, AR, "Change the start date to 11 March 2027.", "Cambia la fecha al 11 de marzo de 2027."])
def test_the_date_of_the_user_is_not_to_be_converted(question):
    part = weekday_calendar.prompt_part(TODAY, question, "")
    assert weekday_calendar.KEEP_RULE in part
    # without a date of the user the prompt stays as it was
    assert weekday_calendar.KEEP_RULE not in weekday_calendar.prompt_part(TODAY, "Hello", "The bill is due on 11 March 2027.")


def test_the_persian_rule_does_not_ask_for_it_and_the_list_has_the_right_day():
    part = weekday_calendar.prompt_part(TODAY, FA, "")
    assert "not one the user wrote in another calendar" in part and "so every date of the answer is a Solar Hijri date" not in part
    assert "20 \u0627\u0633\u0641\u0646\u062f 1405 (11 \u0645\u0627\u0631\u0633 2027) = Thursday, 11 March 2027" in part


def test_a_conversion_the_user_asks_for_is_computed_also_far_away():
    far = "11 \u0645\u0627\u0631\u0633 2031 \u0628\u0647 \u0634\u0645\u0633\u06cc \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f"
    assert "20 \u0627\u0633\u0641\u0646\u062f 1409" in weekday_calendar.prompt_part(TODAY, far, "")


@pytest.mark.parametrize("code, wrong, right", [
    ("en", "It is set for tomorrow, Saturday, at 7:30.", "It is set for tomorrow, Sunday, at 7:30."),
    ("en", "It runs **tomorrow (Saturday)** at 7:30.", "It runs **tomorrow (Sunday)** at 7:30."),
    ("en", "Tomorrow is a Monday.", "Tomorrow is a Sunday."),
    ("en", "On Monday (tomorrow) it runs.", "On Sunday (tomorrow) it runs."),
    ("de", "Der Termin ist morgen, Samstag, um 7:30 Uhr.", "Der Termin ist morgen, Sonntag, um 7:30 Uhr."),
    ("de", "\u00dcbermorgen ist Sonntag.", "\u00dcbermorgen ist Montag."),
    ("fr", "C'est pour demain, samedi, \u00e0 7 h 30.", "C'est pour demain, dimanche, \u00e0 7 h 30."),
    ("es", "Es para ma\u00f1ana, s\u00e1bado, a las 7:30.", "Es para ma\u00f1ana, domingo, a las 7:30."),
    ("it", "\u00c8 per domani, sabato, alle 7:30.", "\u00c8 per domani, domenica, alle 7:30."),
    ("tr", "Yar\u0131n, Cumartesi, 7:30 i\u00e7in.", "Yar\u0131n, Pazar, 7:30 i\u00e7in."),
    ("zh", "\u660e\u5929\uff08\u661f\u671f\u516d\uff097:30\u3002", "\u660e\u5929\uff08\u661f\u671f\u65e5\uff097:30\u3002"),
    ("ja", "\u660e\u65e5\uff08\u571f\u66dc\u65e5\uff09\u306e7:30\u3067\u3059\u3002", "\u660e\u65e5\uff08\u65e5\u66dc\u65e5\uff09\u306e7:30\u3067\u3059\u3002"),
    ("ar", "\u0627\u0644\u0645\u0648\u0639\u062f \u063a\u062f\u064b\u0627\u060c \u0627\u0644\u0633\u0628\u062a.", "\u0627\u0644\u0645\u0648\u0639\u062f \u063a\u062f\u064b\u0627\u060c \u0627\u0644\u0623\u062d\u062f."),
    ("fa", "\u0641\u0631\u062f\u0627\u060c \u0634\u0646\u0628\u0647\u060c \u0633\u0627\u0639\u062a 7:30.", "\u0641\u0631\u062f\u0627\u060c \u06cc\u06a9\u0634\u0646\u0628\u0647\u060c \u0633\u0627\u0639\u062a 7:30."),
])
def test_the_weekday_beside_tomorrow_is_put_right(code, wrong, right):
    assert weekday_fix.fix(wrong, TODAY, code) == right
    assert weekday_fix.fix(right, TODAY, code) == right


@pytest.mark.parametrize("code, text", [
    ("en", "The shop is open today, Sunday and Monday."),         # a list of days
    ("en", "If tomorrow is Monday, it runs at 7:30."),
    ("en", "The letter says \"we come tomorrow, Friday\"."),      # quoted
    ("en", "It runs every Monday. Tomorrow it is off."),
    ("de", "Am Samstag morgen l\u00e4uft es."), ("de", "Es ist hier Montag und Dienstag offen."),
    ("es", "Por la ma\u00f1ana, lunes y martes."), ("ar", "\u0641\u064a \u0647\u0630\u0627 \u0627\u0644\u064a\u0648\u0645 \u0627\u0644\u062c\u0645\u0639\u0629."),
])
def test_what_is_no_claim_about_tomorrow_stays(code, text):
    assert weekday_fix.fix(text, TODAY, code) == text


def test_a_weekday_of_the_question_or_of_the_letter_stays():
    text = "The technician comes tomorrow, Friday."
    assert weekday_fix.fix(text, TODAY, "en", "Write: the technician comes tomorrow, Friday") == text
    assert weekday_fix.fix(text, TODAY, "en", "When?", passages="We will come tomorrow, Friday, at 9.") == text
    assert weekday_fix.fix(text, TODAY, "en", "When?") == "The technician comes tomorrow, Sunday."


def test_the_streamed_answer_too():
    class Plain:
        def feed(self, chunk):
            return chunk

        def finish(self):
            return ""
    stream = weekday_fix.wrap(Plain(), TODAY, "en", "7:30 please")
    text = "It is set for tomorrow, Saturday, at 7:30. You can change it."
    assert "".join(stream.feed(c) for c in text) + stream.finish() == text.replace("Saturday", "Sunday")


# ---- after a change of the language the old answer comes again (the chat's part: test_answer_other_language_592_664.py)
OLD = "Las hojas cambian de color."
SPANISH = [{"role": "user", "content": "\u00bfPor qu\u00e9 cambian de color las hojas en oto\u00f1o?"}, {"role": "assistant", "content": OLD}]


def test_an_answer_repeated_in_the_old_language_is_noticed_even_when_short():
    before = lg.answers_before(SPANISH)
    assert before == [("Spanish", OLD)]
    french = lg.Check("French", "Pourquoi les feuilles changent-elles ?", before=before)
    assert french.found_other(OLD) == "Spanish"
    assert french.found_other("Les feuilles changent de couleur.") is None
    assert lg.Check("Spanish", before=before).found_other(OLD) is None   # the same language: the user asked again


def test_an_answer_that_is_the_same_in_both_languages_is_no_repetition():
    for text in ("850 EUR", "- NovaTel: 39.90\n- Brightwave: 112.00"):
        assert lg.Check("French", before=[("Spanish", text)]).found_other(text) is None
