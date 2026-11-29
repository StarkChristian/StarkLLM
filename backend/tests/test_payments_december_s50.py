"""§50 of the realistic test round (2.7.0 rc1, 29 Nov 2026), question 01 "What do I have to pay in December, and by
when?" again, over the scenario kit's letters (fixtures/scenario_kit_261, all names and firms invented). The letters
that the kit has as photos (en-01, de-01, de-08, tr-01) are read here from the OCR text a PC gave for them
(fixtures/scenario_kit_261/ocr), as the app reads them.

- en-01: "National Tax Office: You must pay £3,391.70 by 20 December 2026". £3,391.70 is the payment on account in the
  £5,975.10 due on 31 January 2027 (the second one is due on 31 July 2027), 20 December is the appeal date. And the
  photo of the Brightwater bill says "Please payby 11 December 2026" (OCR glued the words): the bill lost its date.
- de-01: the replaced dentist bill 286,83 EUR was listed next to the corrected 217,88 EUR.
- tr-01: the electricity (641,05 TL, 4 Dec), Martı (571,56 TL, 8 Dec) and dentist bills (9.130,00 TL, 11 Dec) were
  missing, and Kalkan's instalment plan "4 × 923,00 TL" was called a December payment; it has no December date (the
  premium is due on 01.01.2027, 22.12.2026 is the last day to refuse the renewal).
"""
import os
import re
from datetime import date

import pytest

from app.api.dashboard import dates_of_letters
from app.services.dates_service import find_dates, letter_date
from app.services.facts_service import document_facts
from app.services.payments_overview import (
    due_in_period, letter_rows, overview_block, replaced_rows,
)

KIT = os.path.join(os.path.dirname(__file__), "fixtures", "scenario_kit_261")
TODAY = date(2026, 11, 29)  # the day of §50
QUESTION = {
    "en": "What do I have to pay in December, and by when?",
    "de": "Was muss ich im Dezember bezahlen, und bis wann?",
    "tr": "Aralık ayında neyi, ne zamana kadar ödemem gerekiyor?",
}
# the kit's expected.json, question 01
DECEMBER = {
    "en": [("08-workhub-payment-reminder", "195.00 GBP", "2026-12-07"),
           ("01-brightwater-energy-bill", "370.69 GBP", "2026-12-11"),
           ("03-skyline-mobile-corrected-bill", "26.20 GBP", "2026-12-15"),
           ("07-smilewell-dental-invoice", "306.00 GBP", "2026-12-24")],
    "de": [("02-nordnetz-rechnung-november", "49,18 EUR", "2026-12-07"),
           ("08-musikschule-mahnung", "141,00 EUR", "2026-12-09"),
           ("01-stadtwerke-jahresabrechnung-strom", "288,27 EUR", "2026-12-15"),
           ("04-finanzamt-steuerbescheid-2025", "938,00 EUR", "2026-12-16"),
           ("07-zahnarzt-rechnung-korrigiert", "217,88 EUR", "2026-12-23")],
    "tr": [("01-ornek-elektrik-faturasi", "641,05 TRY", "2026-12-04"),
           ("02-marti-iletisim-fatura", "571,56 TRY", "2026-12-08"),
           ("04-trafik-idari-para-cezasi", "1.626,00 TRY", "2026-12-08"),
           ("07-formafit-odeme-hatirlatmasi", "1.525,00 TRY", "2026-12-10"),
           ("06-gulumse-dis-poliklinigi-fatura", "9.130,00 TRY", "2026-12-11")],
}
DECEMBER_DAY = re.compile(r"\b(?:\d{1,2} December 2026|\d{2}\.12\.2026)\b")


def kit(name: str) -> str:
    return open(os.path.join(KIT, name), encoding="utf-8").read()


def letter_text(lang: str, name: str) -> str:
    """The text the app has for a letter: the OCR of the photo when the kit has the letter as a photo."""
    ocr = os.path.join(KIT, "ocr", f"{lang}-{name}")
    return kit(f"ocr/{lang}-{name}") if os.path.exists(ocr) else kit(f"{lang}/{name}")


def persona(lang: str, with_dates: bool = False):
    """(items, rows) of a persona's letters as the dashboard gives them, or (items, dates, rows) with_dates."""
    names = sorted(os.listdir(os.path.join(KIT, lang)))
    items = [{"scope": "ws", "id": i + 1, "workspace_id": 1, "workspace": "Post", "filename": n.replace(".txt", ".pdf"),
              "file_type": "pdf", "added": f"2026-11-28T10:00:{i:02d}"} for i, n in enumerate(names)]
    pages = [{1: letter_text(lang, n)} for n in names]
    dates = dates_of_letters(items, pages, {}, TODAY)
    rows = letter_rows(items, dates)
    return (items, dates, rows) if with_dates else (items, rows)


def block(lang: str) -> str:
    items, rows = persona(lang)
    return overview_block(TODAY, rows, lang, message=QUESTION[lang], replaced=replaced_rows(items))


def december(lang: str):
    _, rows = persona(lang)
    return [(x["row"]["filename"].replace(".pdf", ""), x["date"].get("amount"), x["date"]["date"])
            for x in due_in_period(rows, date(2026, 12, 1), date(2026, 12, 31))]


@pytest.mark.parametrize("lang", ["en", "de", "tr"])
def test_every_december_bill_also_from_the_photos(lang):
    assert december(lang) == DECEMBER[lang]


@pytest.mark.parametrize("lang", ["en", "de", "tr"])
def test_the_period_list_counts_exactly_the_december_bills(lang):
    text = block(lang)
    assert f"PAYMENTS DUE IN IT: {len(DECEMBER[lang])}\n" in text
    period = text.split("ALL LETTERS:")[0]
    numbered = [l for l in period.splitlines() if re.match(r"\d+\. file=", l)]
    assert len(numbered) == len(DECEMBER[lang])
    for line, (name, amount, _) in zip(numbered, DECEMBER[lang]):
        assert f"file={name}.pdf" in line and f"amount={amount}" in line


# ---------------------------------------------------------------- en-01

def test_en_the_photo_of_the_energy_bill_keeps_its_due_date():
    """OCR: "Please payby 11 December 2026", and the bill date stands in the address column
    ("Flat 3, 27 Mill Road Bill date 20 November 2026")."""
    text = kit("ocr/en-01-brightwater-energy-bill.txt")
    assert letter_date(text) == "2026-11-20"
    assert [(d.date, d.kind, d.amount) for d in find_dates(text)] == [("2026-12-11", "deadline", "370.69 GBP")]


def test_en_the_payment_on_account_is_no_december_payment():
    text = block("en")
    for line in text.splitlines():
        if DECEMBER_DAY.search(line):
            assert "3,391.70" not in line and "5,975.10" not in line, line
    tax = [l for l in text.splitlines() if "05-national-tax-office-statement" in l]
    assert any("amount=5,975.10 GBP" in l and "31 January 2027" in l for l in tax)
    assert any("amount=3,391.70 GBP" in l and "31 July 2027" in l for l in tax)
    appeal = [l for l in tax if "20 December 2026" in l]
    assert appeal and all("objection_deadline" in l and "amount=" not in l for l in appeal)
    assert "PAYMENTS DUE IN IT: 4" in text


def test_en_the_fake_and_the_old_mobile_bill_are_no_payments():
    text = block("en")
    period = text.split("ALL LETTERS:")[0]
    assert "1,486.00" not in period and "33.70" not in period
    assert "file=02-skyline-mobile-bill-november.pdf" in text.split("REPLACED LETTERS")[1]


# ---------------------------------------------------------------- de-01

def test_de_the_replaced_dentist_bill_is_named_as_void():
    items, rows = persona("de")
    assert "06-zahnarzt-rechnung.pdf" not in [r["filename"] for r in rows]
    assert replaced_rows(items) == [{"filename": "06-zahnarzt-rechnung.pdf",
                                     "sender": "Zahnarztpraxis Dr. Ilka Morgenroth", "void_amount": "286,83 EUR"}]
    text = block("de")
    before, replaced = text.split("REPLACED LETTERS")
    assert "286,83" not in before  # neither in the December list nor among the letters
    assert "file=06-zahnarzt-rechnung.pdf" in replaced and "void_amount=286,83 EUR" in replaced
    assert "never list them as a payment" in replaced
    assert "amount=217,88 EUR | pay_by=23.12.2026" in before


def test_without_a_replaced_letter_there_is_no_section():
    _, rows = persona("tr")
    assert "REPLACED LETTERS" not in overview_block(TODAY, rows, "tr", message=QUESTION["tr"], replaced=[])


# ---------------------------------------------------------------- tr-01

def test_tr_the_instalment_plan_has_no_december_date():
    text = block("tr")
    for line in text.splitlines():
        if DECEMBER_DAY.search(line):
            assert "923,00" not in line and "3.692,00" not in line, line
    kalkan = [l for l in text.splitlines() if "03-kalkan-sigorta-yenileme" in l]
    assert any("item=notice_deadline" in l and "date=22.12.2026" in l and "amount=" not in l for l in kalkan)
    assert any("amount=3.692,00 TRY" in l and "date=01.01.2027" in l for l in kalkan)


def test_tr_letterheads_with_a_legal_form_are_senders_and_a_call_centre_is_no_invitation():
    def facts(lang, name):
        return document_facts({1: letter_text(lang, name)}, name)
    elec = facts("tr", "01-ornek-elektrik-faturasi.txt")
    assert elec["type"]["value"] == "invoice"
    pdf = document_facts({1: kit("tr/01-ornek-elektrik-faturasi.txt")}, "x")
    assert pdf["type"]["value"] == "invoice"  # not "invitation" for "Çağrı merkezi"
    assert pdf["sender"]["value"] == "Örnekşehir Elektrik Perakende Satış A.Ş."
    assert facts("tr", "03-kalkan-sigorta-yenileme.txt")["sender"]["value"] == "Kalkan Sigorta A.Ş."
    assert facts("tr", "08-kuzgun-yazilim-bordro-kasim-2026.txt")["sender"]["value"] == \
        "Kuzgun Yazılım Test Hizmetleri A.Ş."
    assert facts("en", "04-harbourline-insurance-renewal.txt")["sender"]["value"] == "Harbourline Insurance plc"


@pytest.mark.parametrize("text, due, amount", [
    ("Ödenecek Tutar\n641,05 TL\nSon Ödeme Tarihi\n04.12.2026\n", "2026-12-04", "641,05 TRY"),
    ("Ödenecek tutar: 9.130,00 TL. Son ödeme tarihi: 11 Aralık 2026.", "2026-12-11", "9.130,00 TRY"),
    ("Fatura tutarı ₺571,56 olup son ödeme tarihi 8 Aralık 2026'dir.", "2026-12-08", "571,56 TRY"),
    ("Toplam borcunuz 1.525,00 TL'dir; lütfen 10.12.2026 tarihine kadar ödeyiniz.", "2026-12-10", "1.525,00 TRY"),
])
def test_turkish_due_dates_and_amounts(text, due, amount):
    got = [(d.date, d.amount) for d in find_dates(text, reference=date(2026, 11, 20)) if d.kind in ("deadline", "payment")]
    assert got == [(due, amount)]


def test_the_chat_hands_the_replaced_letters_to_the_block(monkeypatch):
    from app.api import chat as chat_api
    from app.api import dashboard
    items, dates, _ = persona("de", with_dates=True)
    monkeypatch.setattr(dashboard, "document_dates", lambda *a, **k: (TODAY, items, dates))
    text, listed = chat_api._dates_section(None, 1, 1, False, message=QUESTION["de"], payment_question=True,
                                           today=TODAY, lang="de")
    assert "REPLACED LETTERS" in text and "void_amount=286,83 EUR" in text
    assert "06-zahnarzt-rechnung.pdf" not in [r["filename"] for r in listed]
