"""Hindi written in Latin letters (locale_hi.py: LATIN_MONTHS, LATIN_BY_DATE, LATIN_BY_DATE_AFTER): a payment date with
"tak" behind it, behind the labels "antim tithi" and "aakhri tareekh", in figures or with the month's name in its Hindi
spelling ("Janvari", "Farvari", "Maarch") or the English one, is a deadline on the right day. "tak" without a date makes
none, and an English letter reads as before."""
import pytest

from app.services.dates_service import find_dates

HEAD = "Tata Power\nDinank: 18.11.2026\n"


def _deadlines(sentence):
    return [(f.date, f.kind) for f in find_dates(HEAD + sentence)]


@pytest.mark.parametrize("sentence, day", [
    ("Kripya 15 January 2027 tak bhugtan karein. Rashi: Rs. 1,250", "2027-01-15"),
    ("Kripya 15 Janvari 2027 tak bhugtan karen.", "2027-01-15"),
    ("Kripya 15/01/2027 tak bhugtan karein.", "2027-01-15"),
    ("Kripya 20 Farvari 2027 tak bil jama karein.", "2027-02-20"),
    ("Kripya 1 Maarch 2027 tak ya usse pehle bhugtan karein.", "2027-03-01"),
    ("Kripya 1 March 2027 se pehle bhugtan karein.", "2027-03-01"),
    ("Antim tithi: 15/01/2027", "2027-01-15"),
    ("Bhugtan ki antim tithi: 15-01-2027", "2027-01-15"),
    ("Aakhri tareekh: 15 Maarch 2027", "2027-03-15"),
    ("Aakhri tarikh - 10 Aprail 2027", "2027-04-10"),
])
def test_a_payment_date_in_latin_hindi_is_a_deadline(sentence, day):
    assert _deadlines(sentence) == [(day, "deadline")]


@pytest.mark.parametrize("name, month", [
    ("Janvari", 1), ("Farvari", 2), ("Maarch", 3), ("Aprail", 4), ("Mai", 5), ("Joon", 6), ("Julai", 7),
    ("Agast", 8), ("Sitambar", 9), ("Aktubar", 10), ("Navambar", 11), ("Disambar", 12),
])
def test_every_month_in_its_latin_hindi_spelling(name, month):
    assert _deadlines(f"Kripya 5 {name} 2027 tak bhugtan karein.") == [(f"2027-{month:02d}-05", "deadline")]


@pytest.mark.parametrize("sentence", [
    "Hum aapko jaldi tak jawab denge.",
    "Aap kal tak humein bata sakte hain.",
    "Antim tithi ki jaankari baad mein di jayegi.",
])
def test_tak_or_a_label_without_a_date_makes_no_deadline(sentence):
    assert _deadlines(sentence) == []


def test_an_english_letter_reads_as_before():
    assert _deadlines("Please pay by 15 January 2027.") == [("2027-01-15", "deadline")]
