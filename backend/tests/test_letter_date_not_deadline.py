"""The letter's own date never becomes a deadline (services/dates_service.py, 2.10.1).

2.10 on the Mac: a letter dated 2 January 2027 had that date listed as a "payment", beside the right deadline (12 April).
The date stood behind the letter's title on its first line ("Beitragsrechnung 2. Januar 2027"); it was not read as the
letter's date, and the next line ("Zahlung: 84,20 EUR") made it a payment. Persian and Arabic in escapes (docs/RULES.md,
R2).
"""
import pytest

from app.services.dates_service import letter_date, letter_dates

LETTERS = [
    ("Beitragsrechnung 2. Januar 2027\nZahlung: 84,20 EUR\nF\u00e4llig am 12. April 2027", "2027-01-02"),
    ("Rechnung \u2013 02.01.2027\nZahlung: 84,20 EUR\nZahlbar bis 12.04.2027", "2027-01-02"),
    ("Zahlungserinnerung 2. Januar 2027\nZahlung: 84,20 EUR\nBitte zahlen Sie bis zum 12. April 2027.", "2027-01-02"),
    ("Invoice 2 January 2027\nPayment: 84.20 EUR\nDue 12 April 2027", "2027-01-02"),
    ("Payment reminder 2 January 2027\nPayment: 84.20 EUR\nPlease pay by 12 April 2027.", "2027-01-02"),
    ("Rechnung vom 02.01.2027\nZahlung: 84,20 EUR\nF\u00e4llig am 12.04.2027", "2027-01-02"),
    ("Invoice dated 2027-01-02\nPayment: 84.20 EUR\nDue 2027-04-12", "2027-01-02"),
    ("Invoice of 2 January 2027\nPayment: 84.20 EUR\nDue 12 April 2027", "2027-01-02"),
    ("Fatura 02.01.2027\n\u00d6deme: 84,20 TL\nSon \u00f6deme tarihi: 12.04.2027", "2027-01-02"),
    ("02.01.2027 tarihli fatura\n\u00d6deme: 84,20 TL\nSon \u00f6deme tarihi: 12.04.2027", "2027-01-02"),
    ("\u0641\u0627\u062a\u0648\u0631\u0629 \u0628\u062a\u0627\u0631\u064a\u062e 2 \u064a\u0646\u0627\u064a\u0631 2027\n"
     "\u0627\u0644\u062f\u0641\u0639: 84.20 \u062f\u0631\u0647\u0645\n"
     "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u062f\u0641\u0639: 12 \u0623\u0628\u0631\u064a\u0644 2027", "2027-01-02"),
    ("\u0641\u0627\u062a\u0648\u0631\u0629 2027/01/02\n\u0627\u0644\u062f\u0641\u0639: 84.20 \u062f\u0631\u0647\u0645\n"
     "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u062f\u0641\u0639: 2027/04/12", "2027-01-02"),
    # Persian: the title and a Solar Hijri date (12 Dey 1405), the deadline 23 Farvardin 1406
    ("\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628 \u06f1\u06f2 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5\n"
     "\u067e\u0631\u062f\u0627\u062e\u062a: \u06f8\u06f4\u06f0\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
     "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f2\u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6", None),
    ("\u062a\u0627\u0631\u06cc\u062e: \u06f1\u06f2 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5\n"
     "\u067e\u0631\u062f\u0627\u062e\u062a: \u06f8\u06f4\u06f0\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
     "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f2\u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6", None),
]


@pytest.mark.parametrize("text,written", LETTERS)
def test_only_the_deadline_is_listed(text, written):
    found = [(f.date, f.kind) for _, f in letter_dates({1: text}, added="2027-01-03")]
    assert found == [("2027-04-12", "deadline")], found


@pytest.mark.parametrize("text,written", [x for x in LETTERS if x[1]])
def test_the_date_behind_the_title_is_the_letters_date(text, written):
    assert letter_date(text) == written


@pytest.mark.parametrize("text", [
    "Bitte zahlen Sie 84,20 EUR bis 12. April 2027",        # a sentence, not a title
    "Zahlbar bis 12.04.2027",                                 # a label of a day
    "Due date 12 April 2027",
    "Rechnung 2. Januar 2027 \u00fcber 84,20 EUR",           # more than the date after it
])
def test_other_lines_are_no_letter_date(text):
    assert letter_date(text) is None
