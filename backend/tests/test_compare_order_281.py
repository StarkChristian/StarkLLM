"""MSI test of 2.8.1-beta.3 (13 Dec 2026, qwen3.8:27b), the documents of that test (fixtures/msi281, Persian escaped)
and those of the kit (fixtures/kit281):

Q7 "Which is higher: the monthly rent or the bill amount?" The English and the Persian answer began with "The monthly
rent is higher" and corrected themselves. English: the AMOUNT ORDER put the security deposit of the contract first
("1,560 EUR [contract.txt] > 1,050 EUR [bill.txt] > 780 EUR [contract.txt] ..."). Persian: no list at all, the digit notes
("1,050 (1,050) EUR" in Persian digits) kept every number away from its currency. Now the two amounts the question names
are given alone, with the labels of the documents.

Q4 (Persian) "How many days are left until the bill is due?": the due date came as the Solar Hijri date of today with the
Gregorian day number of the due date. Now each line of the Solar Hijri list is one day, today marked at its start.
"""
import json
from datetime import date
from pathlib import Path

import pytest

from app.services import amount_facts, digit_notes, solar_hijri, weekday_calendar
from app.services.answer_sanitizer import sanitize_answer

FIXTURES = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 13)
FA = json.loads((FIXTURES / "msi281" / "fa.json").read_text(encoding="utf-8"))
KIT_Q7 = {"it": "Che cosa è più alto: il canone mensile o l'importo della fattura?",
          "tr": "Hangisi daha yüksek: aylık kira mı, fatura tutarı mı?"}
EN_Q7 = "Which is higher: the monthly rent or the bill amount?"
DEY, AZAR = "\u062f\u06cc", "\u0622\u0630\u0631"
TUESDAY_FA, SUNDAY_FA = "\u0633\u0647\u200c\u0634\u0646\u0628\u0647", "\u06cc\u06a9\u0634\u0646\u0628\u0647"
DECEMBER_FA = "\u062f\u0633\u0627\u0645\u0628\u0631"


def _passages(texts):
    """The passages as the chat gives them to the model (chat._passage_text): labelled, Solar Hijri dates converted,
    Persian digits with their notes."""
    return "\n\n".join(f"[Document: {name} (Chunk 1)]\n{digit_notes.annotate(solar_hijri.annotate(text))}"
                       for name, text in texts.items())


def _en():
    return _passages({n: (FIXTURES / "msi281" / "en" / n).read_text(encoding="utf-8") for n in ("bill.txt", "contract.txt")})


def _fa():
    return _passages({n: FA[n] for n in ("bill.txt", "contract.txt")})


def _kit(lang):
    return _passages({n: (FIXTURES / "kit281" / lang / n).read_text(encoding="utf-8")
                      for n in ("bill.txt", "contract.txt", "sms.txt")})


def _compared(part):
    assert "AMOUNT COMPARISON (worked out by StarkLLM" in part, part
    return next(ln for ln in part.splitlines() if ln.startswith("- ") and " > " in ln)


# ---- Q7: the two amounts the question names, nothing else ------------------------------------------------------------

def test_english_q7_compares_the_bill_and_the_monthly_rent_only():
    part = amount_facts.section(EN_Q7, _en())
    assert _compared(part) == "- 1,050 EUR [bill.txt: Amount] > 780 EUR [contract.txt: Monthly rent]"
    assert '"bill amount" is the larger one' in part
    assert "1,560" not in part and "AMOUNT ORDER" not in part  # the deposit is no side of this question


def test_persian_q7_finds_the_amounts_behind_the_digit_notes():
    context = _fa()
    assert "(1,050)" in context  # the notes are there, as in the chat
    values = sorted(v for v, *_ in amount_facts.amounts(context))
    assert [str(v) for v in values] == ["52.00", "120.00", "780.00", "1050.00", "1560.00"]
    line = _compared(amount_facts.section(FA["Q7"], context))
    assert line.startswith("- 1,050 EUR [bill.txt: ") and " > 780 EUR [contract.txt: " in line, line
    assert "\u0627\u062c\u0627\u0631\u0647\u200c\u0628\u0647\u0627\u06cc \u0645\u0627\u0647\u0627\u0646\u0647" in line  # "monthly rent"


@pytest.mark.parametrize("lang, line", [
    ("it", "- 1.050 EUR [bill.txt: Importo] > 780 EUR [contract.txt: Canone mensile]"),
    ("tr", "- 9.500 TRY [contract.txt: Aylık kira] > 4.200 TRY [bill.txt: Tutar]")])
def test_the_kit_q7_compares_the_two_amounts_it_names(lang, line):
    part = amount_facts.section(KIT_Q7[lang], _kit(lang))
    assert _compared(part) == line
    assert "AMOUNT ORDER" not in part


def test_a_short_turkish_question_names_the_bill_by_its_document():
    # "Is the rent or the bill higher?": "the bill" is the bill's own amount, not its late fee
    line = _compared(amount_facts.section("Kira mı yoksa fatura mı daha yüksek?", _kit("tr")))
    assert line == "- 9.500 TRY [contract.txt: Aylık kira] > 4.200 TRY [bill.txt: Tutar]"


def test_the_model_is_told_to_give_the_result_first_and_never_correct_it():
    part = amount_facts.section(EN_Q7, _en())
    assert part.index("Begin the answer with the result") < part.index("AMOUNT COMPARISON")
    assert "Never write a first result and then correct it" in part


def test_without_two_named_sides_the_order_comes_with_labels():
    part = amount_facts.section("Which amount is higher?", _en())
    assert "AMOUNT ORDER (worked out by StarkLLM" in part and "AMOUNT COMPARISON" not in part
    line = next(ln for ln in part.splitlines() if ln.startswith("- ") and " > " in ln)
    assert line.startswith("- 1,560 EUR [contract.txt: Security deposit] > 1,050 EUR [bill.txt: Amount] > "
                           "780 EUR [contract.txt: Monthly rent]"), line
    assert "compare only those two" in part


def test_two_sides_in_different_currencies_are_no_comparison():
    context = "[Document: contract.txt]\nMonthly rent: 780 EUR\nParking: 40 EUR\n\n[Document: bill.txt]\nAmount: 900 USD"
    part = amount_facts.section("Which is higher, the monthly rent or the bill amount?", context)
    assert "AMOUNT COMPARISON" not in part


def test_a_sentence_naming_the_comparison_is_not_shown():
    instructions = amount_facts.section(EN_Q7, _en())
    answer = "The bill amount (1,050 EUR) is higher than the monthly rent (780 EUR).\nAs the AMOUNT COMPARISON shows:\n- 1,050 > 780"
    out = sanitize_answer(answer, instructions, "English")
    assert "AMOUNT COMPARISON" not in out and "is higher than the monthly rent" in out


# ---- Q4 (Persian): one line per day, today marked ---------------------------------------------------------------------

def test_persian_q4_lines_hold_one_day_each():
    part = weekday_calendar.prompt_part(TODAY, FA["Q4"], _fa())
    solar = [ln for ln in part[part.index("SOLAR HIJRI DATES"):].splitlines() if ln.startswith("- ")]
    today = [ln for ln in solar if "13 December 2026" in ln]
    due = [ln for ln in solar if "22 December 2026" in ln]
    assert today == [f"- today: {SUNDAY_FA} 22 {AZAR} 1405 (13 {DECEMBER_FA} 2026) = Sunday, 13 December 2026"], today
    assert due == [f"- {TUESDAY_FA} 1 {DEY} 1405 (22 {DECEMBER_FA} 2026) = Tuesday, 22 December 2026, in 9 days"], due
    # only the line of today starts with "today", and no other line of the list holds 22 Azar
    assert solar[0] == today[0] and not any(ln.startswith("- today") for ln in solar[1:])
    assert [ln for ln in solar if f" 22 {AZAR} " in ln] == today
    assert "never a date of a document" in part
