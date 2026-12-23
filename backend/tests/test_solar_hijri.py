"""Solar Hijri dates are converted in code and handed to the model (services/solar_hijri.py, dates_service).

Persian text is written with escapes here (docs/RULES.md, R2)."""
import os
from datetime import date, timedelta

import pytest

from app.services import quote_check, solar_hijri
from app.services.dates_service import find_dates, letter_date
from app.services.locale_rules import (
    JALALI_MONTH_NAMES as MONTHS, gregorian_to_jalali, jalali_month_length, jalali_to_gregorian,
)

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "intl4")
DATE_LABEL = "\u062a\u0627\u0631\u06cc\u062e"  # "date", the label of the letter's date
UNTIL = "\u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627"  # "at the latest by"
APPOINTMENT = "\u0646\u0648\u0628\u062a \u0628\u0639\u062f\u06cc \u0634\u0645\u0627"  # "your next appointment"
HOUR = "\u0633\u0627\u0639\u062a"  # "o'clock"
NUMBER = "\u0634\u0645\u0627\u0631\u0647"  # "number"
THURSDAY, WEDNESDAY = "\u067e\u0646\u062c\u0634\u0646\u0628\u0647", "\u0686\u0647\u0627\u0631\u0634\u0646\u0628\u0647"
THURSDAY_JOINED = "\u067e\u0646\u062c\u200c\u0634\u0646\u0628\u0647"  # with a zero-width non-joiner
SATURDAY = "\u0634\u0646\u0628\u0647"  # the end of every other weekday but one
MONTH_WORD, YEAR_WORD = "\u0645\u0627\u0647", "\u0633\u0627\u0644"
PAY = "\u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f"  # "pay"
FARVARDIN, ORDIBEHESHT, MEHR, ABAN, AZAR, DEY, ESFAND = (MONTHS[i] for i in (0, 1, 6, 7, 8, 9, 11))
OPEN_YEAR = " (= year not stated, not converted)"


def fa(text):
    """The text with Persian digits."""
    return str(text).translate({ord(str(i)): chr(0x06F0 + i) for i in range(10)})


# 1405/08/27, 1405/09/23 and 1405/10/24 are dates of the kit's letters; the others are edges of years and of the half-years,
# 30 Esfand of the leap years 1399, 1403 and 1408 among them
KNOWN = [
    ((1405, 8, 27), "2026-11-18", "Wednesday"), ((1405, 9, 19), "2026-12-10", "Thursday"),
    ((1405, 10, 24), "2027-01-14", "Thursday"), ((1403, 12, 30), "2025-03-20", "Thursday"),
    ((1404, 1, 1), "2025-03-21", "Friday"), ((1404, 12, 29), "2026-03-20", "Friday"),
    ((1405, 1, 1), "2026-03-21", "Saturday"), ((1399, 12, 30), "2021-03-20", "Saturday"),
    ((1400, 1, 1), "2021-03-21", "Sunday"), ((1403, 1, 1), "2024-03-20", "Wednesday"),
    ((1405, 6, 31), "2026-09-22", "Tuesday"), ((1405, 7, 1), "2026-09-23", "Wednesday"),
    ((1405, 9, 23), "2026-12-14", "Monday"), ((1357, 11, 22), "1979-02-11", "Sunday"),
    ((1408, 12, 30), "2030-03-20", "Wednesday"),
]


@pytest.mark.parametrize("solar,iso,weekday", KNOWN)
def test_known_pairs(solar, iso, weekday):
    when = jalali_to_gregorian(*solar)
    assert when.isoformat() == iso
    assert gregorian_to_jalali(when) == solar
    assert solar_hijri.say(when).startswith(weekday + ", ")


def pournader(jy, jm, jd):
    """Solar Hijri to Gregorian after jalali.c of Roozbeh Pournader and Mohammad Toossi: the 33-year cycle, another
    algorithm than the one in locale_rules (Borkowski's breaks)."""
    y, m = jy - 979, jm - 1
    days = 365 * y + y // 33 * 8 + (y % 33 + 3) // 4 + min(m, 6) * 31 + max(m - 6, 0) * 30 + jd - 1
    return date(1600, 1, 1) + timedelta(days=days + 79)


def test_every_day_of_200_years_agrees_with_another_algorithm():
    when = jalali_to_gregorian(1300, 1, 1)
    for jy in range(1300, 1500):
        for jm in range(1, 13):
            for jd in range(1, jalali_month_length(jy, jm) + 1):
                assert jalali_to_gregorian(jy, jm, jd) == when == pournader(jy, jm, jd), (jy, jm, jd)
                when += timedelta(days=1)  # no day is left out and none comes twice
    assert [y for y in range(1390, 1413) if jalali_month_length(y, 12) == 30] == [1391, 1395, 1399, 1403, 1408, 1412]


@pytest.mark.parametrize("written", [
    "1405/08/27", "1405-8-27", "1405.08.27", "27/08/1405", f"27 {ABAN} 1405", f"27{ABAN}1405",
    f"27 {ABAN}\u200c{MONTH_WORD} 1405", f"27 {ABAN}{MONTH_WORD} {YEAR_WORD} 1405", f"27 {ABAN} {YEAR_WORD} 1405",
    f"{WEDNESDAY} 27 {ABAN} 1405",
])
def test_each_way_to_write_a_date_gets_its_conversion(written):
    for text in (written, fa(written)):  # Latin and Persian digits
        assert solar_hijri.annotate(f"{DATE_LABEL}: {text}") == f"{DATE_LABEL}: {text} (= Wednesday, 18 November 2026)"
        assert letter_date(f"{DATE_LABEL}: {text}") == "2026-11-18"


def test_a_month_in_latin_letters():
    assert solar_hijri.annotate("The letter of 27 Aban 1405, paid.") == \
        "The letter of 27 Aban 1405 (= Wednesday, 18 November 2026), paid."
    assert letter_date("Date: 19 Azar 1405") == "2026-12-10"


def test_a_date_without_a_year_takes_it_from_the_letter():
    text = f"{UNTIL} {fa(19)} {AZAR}"
    assert solar_hijri.has_open_year(text)
    assert solar_hijri.annotate(text, "2026-11-18") == text + " (= Thursday, 10 December 2026)"
    # over the turn of the year, in both directions
    assert solar_hijri.annotate(f"{fa(5)} {FARVARDIN}", "2027-03-10").endswith("(= Thursday, 25 March 2027)")
    assert solar_hijri.annotate(f"{fa(25)} {ESFAND}", "2026-04-02").endswith("(= Monday, 16 March 2026)")


def test_a_year_is_never_invented():
    text = f"{UNTIL} {fa(19)} {AZAR}"
    assert solar_hijri.annotate(text) == text + OPEN_YEAR  # no letter date, and today's is not taken
    assert solar_hijri.annotate(f"{fa(20)} {ORDIBEHESHT}", "2026-11-18").endswith(OPEN_YEAR)  # half a year both ways
    # 19 Azar 1405 is a Thursday: no year near the letter fits a Wednesday
    assert solar_hijri.annotate(f"{WEDNESDAY} {fa(19)} {AZAR}", "2026-11-18").endswith(OPEN_YEAR)
    assert solar_hijri.annotate(f"{THURSDAY} {fa(19)} {AZAR}", "2026-11-18").endswith("(= Thursday, 10 December 2026)")
    assert find_dates(f"{UNTIL} {fa(19)} {AZAR} {PAY}.") == []


@pytest.mark.parametrize("word,fits", [(THURSDAY, True), (THURSDAY_JOINED, True), (WEDNESDAY, False), (SATURDAY, False)])
def test_a_weekday_that_does_not_fit_is_named(word, fits):
    out = solar_hijri.annotate(f"{word}\u060c {fa(19)} {AZAR} {fa(1405)}")
    assert out.endswith("(= Thursday, 10 December 2026)" if fits else
                        "(= Thursday, 10 December 2026; the letter names another weekday)")


@pytest.mark.parametrize("text", [
    f"{fa(31)} {MEHR} {fa(1405)}", f"{NUMBER} {fa('1405/7/77104')}", f"{NUMBER} {fa('1405/13/01')}",
    f"{NUMBER} {fa('1404/441/552190')}", f"{NUMBER} {fa('1405/02/15/3')}", f"{ABAN} {fa(1405)}", "",
])
def test_what_is_no_date_stays(text):
    assert solar_hijri.annotate(text, "2026-11-18") == text


@pytest.mark.parametrize("text", [
    "Datum: 03.11.2026, Aktenzeichen 1405/08/27, bitte zahlen Sie bis zum 15.12.2026 10 Mehr.",
    "Dear Azar, pay for 19 Azar by 10 December 2026. Ref 1405-08-27.",
    "\u0627\u0644\u062a\u0627\u0631\u064a\u062e \u0661\u0664\u0664\u0668/\u0660\u0666/\u0660\u0668 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629",  # Arabic, lunar year 1448
    "\u0627\u0644\u062a\u0627\u0631\u064a\u062e 1448/06/08",
])
def test_other_letters_stay_character_for_character(text):
    assert solar_hijri.annotate(text, "2026-11-18") == text
    assert not solar_hijri.has_open_year(text)


def test_the_kit_letters_of_other_languages_stay_and_every_persian_one_is_converted():
    seen = 0
    for name in sorted(os.listdir(HERE)):
        if not name.endswith(".txt"):
            continue
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            text = f.read()
        out = solar_hijri.annotate(text, letter_date(text))
        if not name.startswith("fa-"):
            assert out == text, name
            continue
        seen += 1
        assert solar_hijri.strip(out) == text, name
        assert f"(= {solar_hijri.say(date.fromisoformat(letter_date(text)))})" in out, name
        assert "another weekday" not in out and "not stated" not in out, name
        if "06-klinik" in name:
            assert "(= Thursday, 14 January 2027)" in out
    assert seen == 7


def test_a_note_in_the_document_itself_is_not_ours():
    text = f"{fa(19)} {AZAR} {fa(1405)}"
    assert solar_hijri.annotate(text + " (= Monday, 1 January 2035)") == text + " (= Thursday, 10 December 2026)"


def test_find_dates_reads_a_date_without_a_year():
    head = f"{DATE_LABEL}: {fa('1405/08/27')}\n\n"
    assert [(f.date, f.kind) for f in find_dates(head + f"{UNTIL} {fa(19)} {AZAR} {PAY}.")] == [("2026-12-10", "deadline")]
    found = find_dates(head + f"{APPOINTMENT}: {fa(24)} {DEY}\u060c {HOUR} {fa('10:30')}.")
    assert [(f.date, f.kind, f.time) for f in found] == [("2027-01-14", "appointment", "10:30")]
    assert find_dates(head + f"{UNTIL} {WEDNESDAY} {fa(19)} {AZAR} {PAY}.") == []  # no such Wednesday: left open


def test_the_second_page_takes_the_year_from_the_letters_first_page():
    page = f"{UNTIL} {fa(19)} {AZAR} {PAY}."
    assert [f.date for f in find_dates(page, written="2026-11-18")] == ["2026-12-10"]


def test_a_date_with_its_year_is_found_once():
    head = f"{DATE_LABEL}: {fa('1405/08/27')}\n\n"
    for text in (f"{fa(19)} {AZAR} {fa(1405)}", f"{fa(19)} {AZAR}{MONTH_WORD} {YEAR_WORD} {fa(1405)}", fa("19/09/1405")):
        assert [f.date for f in find_dates(head + f"{UNTIL} {text} {PAY}.")] == ["2026-12-10"], text


def test_the_chat_hands_the_model_the_conversion(monkeypatch):
    from app.api import chat
    letter = f"{DATE_LABEL}: {fa('1405/08/27')}"
    later = f"{UNTIL} {fa(19)} {AZAR}"
    asked = []

    class Pieces:
        def get(self, ids=None, include=None):
            asked.append(ids)
            return {"ids": ["1_a.pdf_p0_c0"], "documents": [letter]}

    monkeypatch.setattr(chat.rag_service, "get_or_create_collection", lambda *a: Pieces())

    def passage(text, source, piece):
        return {"id": piece, "content": text, "metadata": {"source": source}}

    # the letter's date stands in another piece of the document
    result = passage(later, "a.pdf", "1_a.pdf_p1_c3")
    written = chat._solar_letter_dates([result], [], 1, 1)
    assert written == {"a.pdf": "2026-11-18"} and "1_a.pdf_p0_c0" in asked[0]
    # the Persian digits also carry their Latin form (services/digit_notes.py)
    assert chat._passage_text(result, written) == f"{UNTIL} {fa(19)} (19) {AZAR} (= Thursday, 10 December 2026)"
    # nothing is looked up for other documents, and their text is what it was
    german = passage("Bitte zahlen Sie bis zum 15.12.2026.", "b.pdf", "1_b.pdf_p0_c0")
    assert chat._solar_letter_dates([german, passage(letter, "c.pdf", "1_c.pdf_c0")], [], 1, 1) == {} and len(asked) == 1
    assert chat._passage_text(german, {}) == german["content"]


def test_a_quotation_with_the_conversion_is_still_the_letters():
    words = f"{UNTIL} {fa(19)} {AZAR} {fa(1405)} {PAY} \u0648 \u0631\u0633\u06cc\u062f \u0631\u0627 \u0627\u0631\u0633\u0627\u0644 \u06a9\u0646\u06cc\u062f"
    passage = solar_hijri.annotate(words)
    assert passage != words
    for quote in (words, passage):
        sources = quote_check.unverified(solar_hijri.strip(f"\u00ab{quote}\u00bb"), [solar_hijri.strip(passage)])
        assert sources == []
