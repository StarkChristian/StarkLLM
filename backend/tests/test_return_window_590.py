"""#590: a return window counted from the receipt's date, and its last day still open, in all ten languages.

MSI, 2.8.1 everyday-v1.1, run on 14 December 2026, Q24 "Can I still return the laptop?": the receipt of 14 November
allows returns within 30 days, so 14 December is the last day. The English answer said "30 days have passed, you can
no longer return the laptop", the Spanish one that the purchase date was missing. The scans read "3O days", "l4
giorni dal1a data di acquist0", "次曰起", and most receipts do not say from when the days run.

Now (services/letter_periods.py) the period under a receipt's return rule is counted from the receipt's date, with the
usual misreadings of a scan put right, and the DATE FACTS say where today stands: still open, the last day itself
("IS that last day: the period is still open today"), or over. A shop's period is never moved off a weekend.

The receipts and questions are those of the kit (tests/fixtures/return_window).
"""
import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from app.services import date_facts, letter_periods
from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: F401  (the fixture)

FIXTURES = Path(__file__).parent / "fixtures" / "return_window"
LANGUAGES = ("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it")
RECEIPT = "09_receipt_warranty_scan.txt"
QUESTIONS = json.loads((FIXTURES / "questions.json").read_text(encoding="utf-8"))
BOUGHT = date(2026, 11, 14)
# the last day to return the laptop, as the kit's reference answers give it
LAST = {"en": date(2026, 12, 14), "es": date(2026, 12, 14), "fr": date(2026, 12, 14), "de": date(2026, 12, 14),
        "ja": date(2026, 12, 14), "tr": date(2026, 12, 14), "zh": date(2026, 11, 21), "fa": date(2026, 11, 21),
        "ar": date(2026, 11, 28), "it": date(2026, 11, 28)}


def _passages(code):
    return f"[Document: {RECEIPT} (Chunk 1)]\n" + (FIXTURES / f"{code}-{RECEIPT}").read_text(encoding="utf-8")


def _window(code):
    found = [p for p in letter_periods.found(_passages(code)) if p.unit == "days"]
    assert len(found) == 1, found
    return found[0]


@pytest.mark.parametrize("code", LANGUAGES)
def test_the_return_window_runs_from_the_receipts_date(code):
    p = _window(code)
    assert (p.letter, p.result, p.purchase, p.moved) == (BOUGHT, LAST[code], True, None)


@pytest.mark.parametrize("code", LANGUAGES)
@pytest.mark.parametrize("offset, words", [(-3, "the period is still open: 3 more days"),
                                            (0, "IS that last day: the period is still open today"),
                                            (1, "the period ended 1 day before today")])
def test_the_date_facts_say_where_today_stands(code, offset, words):
    today = LAST[code] + timedelta(days=offset)
    facts = date_facts.section(today, QUESTIONS[code], _passages(code))
    cal = date_facts.calendar_of(QUESTIONS[code], "")
    row = next(line for line in facts.splitlines() if f"the period ends on {date_facts.say(LAST[code], cal)}" in line)
    assert "counted from the day of purchase" in row and words in row
    assert f"{date_facts.say(today, cal)} + {_window(code).n} days" not in facts


def test_the_usual_misreadings_of_a_scan_are_put_right():
    assert letter_periods._repair("within 3O days, l4 giorni dal1a data di acquist0, 2O26, 次曰起") == \
        "within 30 days, 14 giorni dalla data di acquisto, 2026, 次日起"
    for word in ("16GB", "Op", "J0NATHAN", "COVID-19", "A4", "Level"):
        assert letter_periods._repair(word) in (word, "JoNATHAN")


def test_a_period_after_another_event_is_no_return_window():
    text = ("Date of order: 18 July 2025\n\n- Router: on loan, must be returned within 30 days after the contract "
            "ends, otherwise £60 is charged")
    assert letter_periods.found(text) == []


def test_a_receipt_without_a_labelled_date_has_its_date_at_the_head():
    text = "SHOP\n2026年11月14日(土) 14:32\n\n【返品・交換】未使用品に限り\nお買上げ日から30日以内"
    assert [p.result for p in letter_periods.found(text)] == [date(2026, 12, 14)]


@pytest.mark.parametrize("code", LANGUAGES)
def test_q24_through_the_chat(chat_env, code):  # noqa: F811
    state, prompts, store, ask = chat_env
    text = (FIXTURES / f"{code}-{RECEIPT}").read_text(encoding="utf-8")
    store({RECEIPT: text})
    state["found"] = [_passage(RECEIPT, text)]
    state["reply"] = "OK."
    ask(QUESTIONS[code], language=code)
    system = prompts[-1][0]["content"]
    cal = date_facts.calendar_of(QUESTIONS[code], "")
    assert f"counted from the day of purchase, the date of the receipt, {date_facts.say(BOUGHT, cal)}" in system
    assert f"the period ends on {date_facts.say(LAST[code], cal)}" in system
