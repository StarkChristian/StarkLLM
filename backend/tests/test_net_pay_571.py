"""Net pay worked out by the program, and a worked-out yearly increase that is no false "amount not found" (#571).

MSI rounds of 2.8.1, everyday kit: Q05 ("How much more net pay did I get in November than in October, and why?") got a
wrong difference (Turkish: 4,467.40 TL for 1,644.57 TL) or none; the Turkish Q25 answer ("257,50 TL a month, 3.090,00 TL a
year") got the note that its amount is not in the document. The payslips of the kit in the ten languages, the November
one and the scanned October one (OCR mix-ups like "NETT0VERDIENST", "LlQUlD0" included).
"""
import json
import os
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import net_pay, payment_check, weekday_calendar  # noqa: E402
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: E402,F401  (the fixture)

FIXTURES = Path(__file__).parent / "fixtures" / "net_pay"
QUESTIONS = json.loads((FIXTURES / "questions.json").read_text(encoding="utf-8"))
LANGUAGES = ["en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it"]
NOVEMBER, OCTOBER = "02_payslip_2026-11.txt", "14_payslip_2026-10_scan.txt"
# (November, October, the difference) as the payslips write them
EXPECTED = {
    "en": ("2,131.82", "2,035.34", "96.48"),
    "de": ("2.471,05", "2.364,62", "106,43"),
    "fr": ("2 148,63", "2 027,52", "121,11"),
    "es": ("2.093,04", "1.997,00", "96,04"),
    "it": ("1.669,31", "1.588,90", "80,41"),
    "tr": ("36.942,28", "35.297,71", "1.644,57"),
    "ar": ("15,098.14", "14,522.50", "575.64"),
    "fa": ("\u06f4\u06f4\u06f8\u066c\u06f7\u06f5\u06f4\u066c\u06f4\u06f0\u06f0", "\u06f4\u06f2\u06f3\u066c\u06f0\u06f0\u06f0\u066c\u06f0\u06f0\u06f0",
           "\u06f2\u06f5\u066c\u06f7\u06f5\u06f4\u066c\u06f4\u06f0\u06f0"),
    "zh": ("10,301.88", "9,231.00", "1,070.88"),
    "ja": ("244,768", "227,954", "16,814"),
}


def _text(code, name):
    return (FIXTURES / f"{code}-{name}").read_text(encoding="utf-8")


def _passages(code, names=(NOVEMBER, OCTOBER)):
    return "".join(f"[Document: {n} (Chunk 1)]\n{_text(code, n)}\n\n" for n in names)


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_net_pay_of_both_payslips_and_the_difference(code):
    facts = net_pay.section(QUESTIONS[code], _passages(code))
    november, october, diff = EXPECTED[code]
    assert f"[{NOVEMBER}]" in facts and november in facts and october in facts, facts
    assert f"= {diff}: [{NOVEMBER}] is {diff} higher" in facts, facts


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_block_is_in_the_prompt_part(code):
    part = weekday_calendar.prompt_part(date(2026, 12, 14), QUESTIONS[code], _passages(code))
    assert "NET PAY FACTS (worked out by StarkLLM" in part and EXPECTED[code][2] in part


@pytest.mark.parametrize("code", LANGUAGES)
def test_one_payslip_gives_its_net_pay_and_no_difference(code):
    facts = net_pay.section(QUESTIONS[code], _passages(code, (NOVEMBER,)))
    assert EXPECTED[code][0] in facts and "- difference:" not in facts


@pytest.mark.parametrize("code", LANGUAGES)
def test_no_block_for_another_question_or_without_payslips(code):
    assert net_pay.section("When is the school trip?", _passages(code)) == ""
    assert net_pay.section(QUESTIONS[code], "[Document: a.txt (Chunk 1)]\nRent 780 EUR\n") == ""


def test_scan_letters_are_read_alike():
    assert net_pay.fold("NETT0VERDIENST") == net_pay.fold("Nettoverdienst")
    assert net_pay.fold("LlQUlD0") == net_pay.fold("LÍQUIDO")
    assert len(net_pay.fold("LÍQUIDO ﬁ")) == len("LÍQUIDO ﬁ")


# ---- the note after the answer ---------------------------------------------------------------------------------------
TR_READ = "- Mevcut aylık prim: 1.485,00 TL\n- 1 Ocak 2027'den itibaren yeni aylık prim: 1.742,50 TL\n"


def test_a_yearly_increase_worked_out_of_two_monthly_amounts_is_no_alarm():
    answer = "Ayda 257,50 TL'lik bir artış; yıllık 3.090,00 TL'lik bir fark."
    assert payment_check.check(answer, TR_READ, "tr") == ""


def test_a_wrong_yearly_figure_still_gets_the_note():
    assert payment_check.check("Yıllık 3.190,00 TL'lik bir fark.", TR_READ, "tr").startswith("\n\n**")


@pytest.mark.parametrize("code", ["tr", "de", "en"])
def test_the_right_difference_is_no_alarm_and_a_wrong_one_is(code):
    read = _passages(code)
    unit = {"tr": " TL", "de": " EUR", "en": ""}[code]
    sign = "\u00a3" if code == "en" else ""
    assert payment_check.check(f"{sign}{EXPECTED[code][2]}{unit}", read, code) == ""
    assert payment_check.check(f"{sign}4.467,40{unit}" if code != "en" else "\u00a34,467.40", read, code) != ""


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("stream", [False, True])
def test_q05_through_the_chat_the_model_reads_the_difference(chat_env, code, stream):  # noqa: F811
    state, prompts, store, ask = chat_env
    store({NOVEMBER: _text(code, NOVEMBER), OCTOBER: _text(code, OCTOBER)})
    state["found"] = [_passage(NOVEMBER, _text(code, NOVEMBER)), _passage(OCTOBER, _text(code, OCTOBER))]
    state["reply"] = "OK."
    ask(QUESTIONS[code], stream=stream, language=code)
    system = prompts[-1][0]["content"]
    assert "NET PAY FACTS (worked out by StarkLLM" in system and f"is {EXPECTED[code][2]} higher" in system
