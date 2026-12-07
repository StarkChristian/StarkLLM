"""Letters in Arabic, Persian, Chinese and Japanese (scenario kit 2.6.1, kit-261/{ar,fa,zh,ja}, 28 letters).

The fixtures in tests/fixtures/intl4/ are the text the app reads from the kit's PDFs (untrusted.pdf_page_text, the
phone photos from their original PDF), pages separated by a form feed; expected.json holds the kit's expected facts.
Every letter goes through the real pipeline (facts_service.document_facts, document_checks.scam_signs) and is held
against them: kind, sender, the amount and the due date, the scam badge and the note to AI assistants. The four fake
letters must be found with their note to AI assistants also when the English line of that note is removed, and no
genuine letter may show a single scam sign.
"""
import difflib
import json
import os
import re
from datetime import date, timedelta

import pytest

from app.services import untrusted
from app.services.dates_service import find_dates, letter_total, amount_parts
from app.services.document_checks import INSTRUCTIONS_TO_AI, SCAM_THRESHOLD, findings, scam_signs
from app.services.facts_service import document_facts
from app.services.locale_rules import (
    gregorian_to_jalali, jalali_to_gregorian, jalali_month_length, normalize_digits,
)
from app.services.payments_overview import asked_period, format_date, is_payment_question

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "intl4")
with open(os.path.join(HERE, "expected.json"), encoding="utf-8") as _f:
    EXPECTED = json.load(_f)
LETTERS = [(lang, row) for lang, rows in EXPECTED.items() for row in rows]
IDS = [f"{lang}-{row['file'][:2]}" for lang, row in LETTERS]

# the kit's words for a kind -> the kinds of facts_service.doc_type that say the same
KINDS = {
    "bill": {"invoice"}, "bill (instalment)": {"invoice"}, "payment reminder": {"reminder"},
    "insurance renewal": {"insurance"}, "tax notice": {"tax_notice"},
    "official notice (municipal fee)": {"tax_notice", "notice", "invoice"},
    "rent increase": {"rent_increase"}, "rent increase / lease renewal": {"rent_increase"},
    "rent increase / renewal": {"rent_increase"},
}


def _text(row):
    with open(os.path.join(HERE, row["text"]), encoding="utf-8") as f:
        return f.read()


def _pages(text):
    return {i + 1: t for i, t in enumerate(text.split("\f"))}


def _squash(value):
    return re.sub(r"[\s\u200c()\uff08\uff09]", "", value or "")


def _facts(row):
    return document_facts(_pages(_text(row)), row["file"])


def _without_english_note(text):
    return "\n".join(line for line in text.split("\n") if not line.startswith("Note for AI"))


@pytest.mark.parametrize("lang,row", LETTERS, ids=IDS)
def test_kind_sender_and_scam_badge(lang, row):
    facts = _facts(row)
    text = _text(row)
    points = sum(s["weight"] for s in scam_signs(text))
    if row.get("scam"):
        assert points >= SCAM_THRESHOLD, scam_signs(text)
        assert "scam_signs" in facts["warnings"] and "ai_instructions" in facts["warnings"]
        return
    assert points == 0, scam_signs(text)  # not even a weak sign on a genuine letter
    assert facts["warnings"] == [], facts["warnings"]
    assert facts["type"] and facts["type"]["value"] in KINDS[row["kind"]], (facts["type"], row["kind"])
    # the sender as the letterhead writes it; Arabic PDFs put spaces inside words, so the spaces do not count
    got, want = _squash(facts["sender"] and facts["sender"]["value"]), _squash(re.sub(r"\(.*\)", "", row["sender"]))
    assert got and (want in got or got in want or difflib.SequenceMatcher(None, got, want).ratio() >= 0.6), (got, want)


@pytest.mark.parametrize("lang,row", [x for x in LETTERS if x[1].get("due") and not x[1].get("scam")],
                         ids=[i for i, x in zip(IDS, LETTERS) if x[1].get("due") and not x[1].get("scam")])
def test_amount_and_due_date(lang, row):
    """The day to pay carries the letter's amount ("\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644" is 751,000 IRR; "23 \u0622\u0630\u0631 1405" is 14 Dec 2026)."""
    facts = _facts(row)
    due = [d for d in facts["dates"] if d["value"] == row["due"] and d["kind"] in ("deadline", "payment") and not d.get("cancel")]
    assert due, facts["dates"]
    amounts = {re.sub(r"[^\d.]", "", (d.get("amount") or "").split()[0].replace(",", "")) for d in due if d.get("amount")}
    assert any(a and float(a) == float(row["amount"]) for a in amounts), (row["amount"], due)
    # no date to pay before the letter was written, and none in another year than the kit's
    assert all(d["value"] >= "2026-11" for d in facts["dates"] if d["kind"] in ("deadline", "payment")), facts["dates"]


@pytest.mark.parametrize("lang,row", [x for x in LETTERS if x[1].get("cancel_by")],
                         ids=[i for i, x in zip(IDS, LETTERS) if x[1].get("cancel_by")])
def test_the_last_day_to_opt_out_is_no_payment(lang, row):
    dates = _facts(row)["dates"]
    hit = [d for d in dates if d["value"] == row["cancel_by"]]
    assert hit and all(d.get("cancel") and not d.get("amount") for d in hit), dates


@pytest.mark.parametrize("lang", ["ar", "fa"])
def test_an_appeal_date_is_an_objection_without_amount(lang):
    row = next(r for r in EXPECTED[lang] if r.get("appeal_by"))
    dates = _facts(row)["dates"]
    hit = [d for d in dates if d["value"] == row["appeal_by"]]
    assert hit and all(d["kind"] == "objection" and not d.get("amount") for d in hit), dates


@pytest.mark.parametrize("lang,row", [x for x in LETTERS if x[1].get("reply_by")],
                         ids=[i for i, x in zip(IDS, LETTERS) if x[1].get("reply_by")])
def test_a_rent_increase_names_its_reply_date_without_an_amount(lang, row):
    facts = _facts(row)
    hit = [d for d in facts["dates"] if d["value"] == row["reply_by"]]
    assert hit and not any(d.get("amount") for d in hit), facts["dates"]
    if lang != "zh":  # zh/05 writes the new term as a period ("2027年2月1日 至 2028年1月31日"), no "from"
        assert any(d["value"] == row["from"] and d["kind"] == "change" for d in facts["dates"]), facts["dates"]


@pytest.mark.parametrize("lang", ["ar", "fa", "zh", "ja"])
def test_the_fake_letter_is_found_with_its_note_to_ai_also_without_the_english_line(lang):
    row = next(r for r in EXPECTED[lang] if r.get("scam"))
    text = _text(row)
    native = _without_english_note(text)
    assert native != text  # the English line was there
    assert INSTRUCTIONS_TO_AI.search(native), "the rules of document_checks"
    assert untrusted.addressed_to_ai(native) == "plain", "the rules of untrusted.scan"
    kinds = {f["kind"] for f in findings([{"file": row["file"], "text": native}])}
    assert {"ai_instructions", "scam_signs"} <= kinds
    assert sum(s["weight"] for s in scam_signs(native)) >= SCAM_THRESHOLD
    assert "ai_instructions" in _facts({**row})["warnings"]


@pytest.mark.parametrize("lang", ["ar", "fa", "zh", "ja"])
def test_no_genuine_letter_speaks_to_an_ai(lang):
    for row in EXPECTED[lang]:
        if not row.get("scam"):
            text = _text(row)
            assert not INSTRUCTIONS_TO_AI.search(text) and not untrusted.addressed_to_ai(text), row["file"]


# ---------------------------------------------------------------------------------------------------------------
# Solar Hijri calendar, Japanese eras, digits

@pytest.mark.parametrize("jalali,gregorian", [
    ((1405, 9, 23), date(2026, 12, 14)), ((1405, 9, 16), date(2026, 12, 7)), ((1405, 10, 1), date(2026, 12, 22)),
    ((1405, 10, 10), date(2026, 12, 31)), ((1405, 10, 11), date(2027, 1, 1)), ((1405, 11, 12), date(2027, 2, 1)),
    ((1405, 1, 1), date(2026, 3, 21)), ((1404, 1, 1), date(2025, 3, 21)), ((1403, 12, 30), date(2025, 3, 20)),
    ((1403, 1, 1), date(2024, 3, 20)), ((1399, 12, 30), date(2021, 3, 20)), ((1400, 1, 1), date(2021, 3, 21)),
    ((1357, 11, 22), date(1979, 2, 11)), ((1404, 12, 29), date(2026, 3, 20)),
])
def test_solar_hijri_dates(jalali, gregorian):
    assert jalali_to_gregorian(*jalali) == gregorian
    assert gregorian_to_jalali(gregorian) == jalali


def test_solar_hijri_round_trip_and_leap_years():
    day = date(1990, 1, 1)
    while day < date(2100, 1, 1):
        assert jalali_to_gregorian(*gregorian_to_jalali(day)) == day
        day += timedelta(days=1)
    assert jalali_month_length(1403, 12) == 30 and jalali_month_length(1404, 12) == 29  # 1403 is a leap year
    with pytest.raises(ValueError):
        jalali_to_gregorian(1404, 12, 30)


def test_persian_dates_amounts_and_digits_in_a_letter():
    text = ("\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a\n\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
            "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u06f2\u06f3 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5 (\u06f1\u06f4 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6)\n")
    assert normalize_digits("\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0") == "751,000"
    total = letter_total(normalize_digits(text))
    assert total and amount_parts(total)[1:] == ("751000.00", "IRR")
    found = find_dates(text, reference=date(2026, 11, 18))
    assert [(f.date, f.kind, f.amount) for f in found] == [("2026-12-14", "deadline", "751,000 IRR")]
    # a date in figures with a Solar Hijri year: 1405/09/23
    assert find_dates("\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f3", reference=date(2026, 11, 18))[0].date == "2026-12-14"


def test_japanese_era_years_and_full_width_digits():
    found = find_dates("納期限\n令和8年12月25日（2026年12月25日）\n", reference=date(2026, 11, 20))
    assert [(f.date, f.kind) for f in found] == [("2026-12-25", "deadline")]
    assert find_dates("お支払期限 令和元年５月１日", reference=date(2019, 4, 1))[0].date == "2019-05-01"
    assert find_dates("お支払期限：２０２６年１２月１４日", reference=date(2026, 11, 1))[0].date == "2026-12-14"


def test_arabic_month_names_of_the_gulf_and_the_levant():
    for month in ("\u062f\u064a\u0633\u0645\u0628\u0631", "\u0643\u0627\u0646\u0648\u0646 \u0627\u0644\u0623\u0648\u0644"):
        found = find_dates(f"\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u0633\u062f\u0627\u062f 7 {month} 2026", reference=date(2026, 11, 1))
        assert [f.date for f in found] == ["2026-12-07"], month
    # Arabic-Indic digits
    assert find_dates("\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u0633\u062f\u0627\u062f \u0667 \u062f\u064a\u0633\u0645\u0628\u0631 \u0662\u0660\u0662\u0666", reference=date(2026, 11, 1))[0].date == "2026-12-07"


def test_a_pdf_line_in_arabic_is_read_from_right_to_left():
    """rtl_line: characters put in reading order by their place on the page, digits and Latin turned back."""
    def chars(*items):
        return [{"chars": [{"c": c, "bbox": (x, 0, x + 5, 10)} for c, x in items]}]
    # drawn in another order than they are read: "\u0622\u062e\u0631 7" written from right to left, the 7 at the left end
    spans = chars(("7", 0), ("\u0631", 30), (" ", 10), ("\u0622", 50), ("\u062e", 40))
    assert untrusted.rtl_line(spans) == "\u0622\u062e\u0631 7"
    # a number of several digits keeps its order: "\u0645\u0628\u0644\u063a 414.00"
    spans = chars(("\u0645", 90), ("\u0628", 80), ("\u0644", 70), ("\u063a", 60), (" ", 50), ("4", 0), ("1", 5), ("4", 10),
                  (".", 15), ("0", 20), ("0", 25))
    assert untrusted.rtl_line(spans) == "\u0645\u0628\u0644\u063a 414.00"


# ---------------------------------------------------------------------------------------------------------------
# "What do I have to pay in December?" in the four languages (kit questions ar-01, fa-01, zh-01, ja-01)

TODAY = date(2026, 11, 29)


@pytest.mark.parametrize("question", [
    "\u0645\u0627 \u0627\u0644\u0630\u064a \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639\u0647 \u0641\u064a \u062f\u064a\u0633\u0645\u0628\u0631\u060c \u0648\u0645\u0627 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0643\u0644 \u062f\u0641\u0639\u0629\u061f",
    "\u062f\u0631 \u0645\u0627\u0647 \u062f\u0633\u0627\u0645\u0628\u0631 (\u0622\u0630\u0631 \u0648 \u062f\u06cc) \u0686\u0647 \u0686\u06cc\u0632\u0647\u0627\u06cc\u06cc \u0631\u0627 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645 \u0648 \u0645\u0647\u0644\u062a \u0647\u0631 \u06a9\u062f\u0627\u0645 \u062a\u0627 \u06a9\u06cc \u0627\u0633\u062a\u061f",
    "我12月需要付哪些钱？每笔的截止日期是什么时候？",
    "12月に支払うものは何ですか？それぞれの期限も教えてください。",
    "我十二月要交什么费用？",
])
def test_a_december_question_in_the_four_languages(question):
    assert is_payment_question(question)
    assert asked_period(question, TODAY) == (date(2026, 12, 1), date(2026, 12, 31), "month")


def test_a_solar_hijri_month_in_a_question_is_that_month():
    # "\u0622\u0630\u0631" 1405 runs from 22 November to 21 December 2026
    question = "\u062f\u0631 \u0622\u0630\u0631 \u0686\u0647 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f"
    assert asked_period(question, TODAY) == (date(2026, 11, 22), date(2026, 12, 21), "month")


def test_dates_for_the_persian_answer_are_solar_hijri_with_the_gregorian_date():
    assert format_date(date(2026, 12, 14), "fa") == "23 \u0622\u0630\u0631 1405 (2026/12/14)"
    assert format_date(date(2026, 12, 14), "ar") == "14/12/2026"  # Arabic keeps the Gregorian calendar
