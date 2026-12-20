"""What qwen3:8b still answered wrongly in the real chat (20 December 2026)."""
from datetime import date

import pytest

from app.services import about_question, weekday_fix
from app.services.about_facts import MAKER, model_info
from app.services.language_detect import language_of

QWEN = model_info("qwen3:8b")


@pytest.mark.parametrize("question", [
    "\u0686\u0647 \u06a9\u0633\u06cc StarkLLM \u0631\u0627 \u062a\u0623\u0633\u06cc\u0633 \u06a9\u0631\u062f\u0647 \u0627\u0633\u062a\u061f", "StarkLLM \u0631\u0648 \u06a9\u06cc \u062a\u0627\u0633\u06cc\u0633 \u06a9\u0631\u062f\u061f", "\u0686\u0647 \u06a9\u0633\u06cc StarkLLM \u0631\u0627 \u0628\u0646\u06cc\u0627\u0646 \u06af\u0630\u0627\u0634\u062a\u061f",
    "谁创立了StarkLLM？", "StarkLLMを設立したのは誰ですか？", "Who started StarkLLM?"])
def test_who_founded_the_app_is_a_question_about_its_maker(question):
    found = about_question.find(question)
    assert found and "maker" in found.kinds
    assert MAKER in about_question.turn(question, QWEN, None).ready()


def test_who_founded_something_else_is_none():
    for question in ("\u0686\u0647 \u06a9\u0633\u06cc \u0627\u06cc\u0646 \u0634\u0631\u06a9\u062a \u0631\u0627 \u062a\u0623\u0633\u06cc\u0633 \u06a9\u0631\u062f\u0647 \u0627\u0633\u062a\u061f", "谁创立了这家公司？", "Who started the fire?", "この会社を設立したのは誰ですか？"):
        assert not about_question.find(question), question


@pytest.mark.parametrize("question,yes", [("\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc \u0628\u0627 \u0645\u0646 \u0641\u0627\u0631\u0633\u06cc \u0635\u062d\u0628\u062a \u06a9\u0646\u06cc\u061f", "\u0628\u0644\u0647"), ("mitooni ba man farsi chat koni?", "\u0628\u0644\u0647"),
                                          ("Sprichst du Deutsch?", "Ja"), ("Can you speak English?", "Yes")])
def test_asked_for_the_language_of_the_question_the_answer_begins_with_yes(question, yes):
    assert about_question.turn(question, QWEN, None).ready().startswith(yes)


@pytest.mark.parametrize("message,language", [
    ("\u0627\u0644\u0627\u0646 \u062f\u0631 \u062a\u0647\u0631\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "Persian"), ("\u0627\u0644\u0627\u0646 \u0633\u0627\u0639\u062a \u0686\u0646\u062f\u0647\u061f", "Persian"), ("\u0627\u0644\u0627\u0646 \u0647\u0648\u0627 \u0633\u0631\u062f \u0627\u0633\u062a", "Persian"),
    ("\u0633\u0627\u0639\u062a \u0627\u0644\u0627\u0646 \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "Persian"), ("\u0627\u0644\u0627\u0646 \u062f\u0631 \u062a\u0648\u0643\u064a\u0648 \u0633\u0627\u0639\u062a \u0686\u0646\u062f \u0627\u0633\u062a\u061f", "Persian"), ("\u0627\u0644\u0628\u062a\u0647 \u0627\u06cc\u0646 \u062f\u0631\u0633\u062a \u0627\u0633\u062a", "Persian"),
    ("\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0627\u0644\u0627\u0646 \u0641\u064a \u0637\u0647\u0631\u0627\u0646\u061f", "Arabic"), ("\u0627\u0644\u0627\u0646 \u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0641\u064a \u0628\u0627\u0631\u064a\u0633\u061f", "Arabic"), ("\u0643\u0645 \u0627\u0644\u0633\u0627\u0639\u0629 \u0627\u0644\u0622\u0646 \u0641\u064a \u0643\u0631\u0627\u0686\u064a\u061f", "Arabic"),
    ("\u0627\u0644\u0627\u0646 \u0648\u064a\u0646 \u0627\u0646\u062a\u061f", "Arabic"), ("\u0647\u0644 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629 \u0645\u062f\u0641\u0648\u0639\u0629\u061f", "Arabic"), ("\u0645\u0627 \u0645\u0648\u0639\u062f \u0627\u0644\u062f\u0641\u0639\u061f", "Arabic"),
])
def test_a_persian_question_that_begins_with_now_is_not_arabic(message, language):
    assert language_of(message) == language


@pytest.mark.parametrize("language", ["ar", "fa", "de", "en"])
def test_a_wrong_weekday_is_put_right_in_the_language_it_is_written_in(language):
    answer = "\u0633\u0627\u0639\u062a 05:27 \u0627\u0633\u062a\u060c \u0631\u0648\u0632 \u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647\u060c 20 \u062f\u0633\u0627\u0645\u0628\u0631 2026."
    assert weekday_fix.fix(answer, date(2026, 12, 20), language) == "\u0633\u0627\u0639\u062a 05:27 \u0627\u0633\u062a\u060c \u0631\u0648\u0632 \u06cc\u06a9\u0634\u0646\u0628\u0647\u060c 20 \u062f\u0633\u0627\u0645\u0628\u0631 2026."
    assert weekday_fix.fix("Heute ist Mittwoch, 20. Dezember 2026.", date(2026, 12, 20), language) == "Heute ist Sonntag, 20. Dezember 2026."


@pytest.mark.parametrize("language", ["fa", "ar"])
def test_which_day_is_no_weekday(language):
    asked = "\u0627\u0645\u0631\u0648\u0632 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f"
    assert weekday_fix.fix("\u0627\u0645\u0631\u0648\u0632 20 \u062f\u0633\u0627\u0645\u0628\u0631 2026 \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a.", date(2026, 12, 20), language, asked) == "\u0627\u0645\u0631\u0648\u0632 20 \u062f\u0633\u0627\u0645\u0628\u0631 2026 \u0627\u0633\u062a \u0648 \u06cc\u06a9\u0634\u0646\u0628\u0647 \u0627\u0633\u062a."
    for other in ("\u0627\u0645\u0631\u0648\u0632 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a\u061f", "\u0641\u0631\u062f\u0627 21 \u062f\u0633\u0627\u0645\u0628\u0631 2026 \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a.", "\u0627\u0645\u0631\u0648\u0632 19 \u062f\u0633\u0627\u0645\u0628\u0631 2026 \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a."):
        assert weekday_fix.fix(other, date(2026, 12, 20), language, asked) == other


def test_a_persian_month_beside_the_year_2026_becomes_the_month_of_today():
    today = date(2026, 12, 20)
    assert weekday_fix.fix("\u0627\u0645\u0631\u0648\u0632 \u06f2\u06f0 \u062f\u06cc \u06f2\u06f0\u06f2\u06f6 \u0627\u0633\u062a \u0648 \u0686\u0646\u062f\u0634\u0646\u0628\u0647 \u0627\u0633\u062a.", today, "fa") == "\u0627\u0645\u0631\u0648\u0632 \u06f2\u06f0 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6 \u0627\u0633\u062a \u0648 \u06cc\u06a9\u0634\u0646\u0628\u0647 \u0627\u0633\u062a."
    for right in ("\u0627\u0645\u0631\u0648\u0632 \u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 \u0627\u0633\u062a.", "\u0627\u0645\u0631\u0648\u0632 \u06cc\u06a9\u0634\u0646\u0628\u0647 \u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 (\u06f2\u06f0 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6) \u0627\u0633\u062a.", "\u0646\u0627\u0645\u0647 \u06f2\u06f0 \u062f\u06cc \u06f2\u06f0\u06f2\u06f6 \u0622\u0645\u062f."):
        assert weekday_fix.fix(right, today, "fa") == right
