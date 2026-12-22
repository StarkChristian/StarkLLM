"""Language-dependent reading of letters outside the document search, checked in the ten languages of the app
(2.8.1 audit): a deadline label in Chinese with a colon, Chinese dates in words and with the day mark for spoken
Chinese, German compound labels, Japanese debit dates, currencies of Arabic letters, Iranian account numbers, notice
periods in Arabic, Persian, Chinese and Japanese contracts, Arabic presentation forms from PDFs and the words of scam
letters in every language. Persian, Arabic, Chinese and Japanese text is written in escapes (scripts/check-languages.py).
"""
from datetime import date

import pytest

from app.services.dates_service import find_dates
from app.services.document_checks import ibans, scam_signs
from app.services.facts_service import document_facts
from app.services.untrusted import base_letters, rtl_line

DAY = date(2026, 12, 1)


def _due(text):
    return [(d.date, d.kind) for d in find_dates(text, reference=DAY)]


def _amounts(text):
    return [d["value"] for d in document_facts({1: text}).get("amounts") or []]


# ---------------------------------------------------------------- dates

@pytest.mark.parametrize("text, kind", [
    ("\u622a\u6b62\u65e5\u671f\uff1a2027\u5e741\u670815\u65e5", "deadline"),  # the label ends in the word for "date" and has a colon
    ("\u6700\u540e\u7f34\u8d39\u65e5\u671f\uff1a2027\u5e741\u670815\u65e5", "deadline"),
    ("\u6700\u540e\u8fd8\u6b3e\u65e5\uff1a2027\u5e741\u670815\u65e5", "deadline"),  # credit card and loan statements
    ("\u7f34\u8d39\u65e5\u671f\uff1a2027\u5e741\u670815\u65e5", "payment"),
    ("\u8bf7\u4e8e2027\u5e741\u670815\u53f7\u524d\u7f34\u8d39", "deadline"),  # the everyday day mark
    ("\u8bf7\u4e8e\u4e8c\u3007\u4e8c\u4e03\u5e74\u4e00\u6708\u5341\u4e94\u65e5\u524d\u4ed8\u6b3e500\u5143\u3002", "deadline"),  # a date in words
    ("\u4ee4\u548c\u4e5d\u5e74\u4e00\u6708\u5341\u4e94\u65e5\u307e\u3067\u306b\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002", "deadline"),
    ("\u5f15\u843d\u65e5\uff1a2027\u5e741\u670815\u65e5", "payment"),  # the day a Japanese bill is debited
    ("Fälligkeitsdatum: 15.01.2027", "deadline"),  # German compound labels
    ("Fälligkeitstermin: 15.01.2027", "deadline"),
    ("Abbuchungsdatum: 15.01.2027", "payment"),
])
def test_a_due_date_under_its_label_is_found(text, kind):
    assert _due(text) == [("2027-01-15", kind)]


def test_the_letter_date_stays_the_letter_date():
    assert _due("\u7b7e\u53d1\u65e5\u671f\uff1a2026\u5e7412\u67081\u65e5") == []
    assert _due("\u65e5\u671f\uff1a2026\u5e7412\u67081\u65e5") == []
    text = "\u7f34\u8d39\u901a\u77e5\n\u65e5\u671f\uff1a2026\u5e7412\u67081\u65e5\n\u622a\u6b62\u65e5\u671f\uff1a2027\u5e741\u670815\u65e5\n\u5e94\u4ed8\u91d1\u989d\uff1a¥1,234.56"
    assert [(d.date, d.kind) for d in find_dates(text, reference=DAY)] == [("2027-01-15", "deadline")]


def test_a_date_in_words_that_does_not_exist_is_no_date():
    assert _due("\u8bf7\u4e8e\u4e8c\u3007\u4e8c\u4e03\u5e74\u4e8c\u6708\u4e09\u5341\u65e5\u524d\u4ed8\u6b3e\u3002") == []


def test_the_amount_goes_with_a_chinese_date_in_words():
    found = find_dates("\u8bf7\u4e8e\u4e8c\u3007\u4e8c\u4e03\u5e74\u4e00\u6708\u5341\u4e94\u65e5\u524d\u4ed8\u6b3e500\u5143\u3002", reference=DAY)
    assert [(d.date, d.amount) for d in found] == [("2027-01-15", "500 CNY")]


# ---------------------------------------------------------------- amounts and accounts

@pytest.mark.parametrize("text, value", [
    ("\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642: \u0665\u0660\u0660 \u0631\u064a\u0627\u0644 \u0633\u0639\u0648\u062f\u064a", "500 SAR"),
    ("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u0631\u064a\u0627\u0644 \u0642\u0637\u0631\u064a", "500 QAR"),
    ("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u062c\u0646\u064a\u0647 \u0645\u0635\u0631\u064a", "500 EGP"),  # Egypt
    ("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u062f\u0631\u0647\u0645 \u0645\u063a\u0631\u0628\u064a", "500 MAD"),  # not the dirham of the Emirates
    ("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u062f\u0631\u0647\u0645", "500 AED"),
    ("\u0627\u0644\u0645\u0628\u0644\u063a: 12.500 \u062f\u064a\u0646\u0627\u0631 \u0643\u0648\u064a\u062a\u064a", "12.500 KWD"),
    ("\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f2\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644", "120,000 IRR"),  # Persian stays the Iranian rial
])
def test_currencies_of_arabic_and_persian_letters(text, value):
    assert value in _amounts(text)


def test_a_rial_or_a_pound_without_its_country_is_no_amount():
    # Saudi, Qatari, Omani, Yemeni rial; Egyptian or Sudanese pound: the letter has to say which
    assert _amounts("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u0631\u064a\u0627\u0644") == []
    assert _amounts("\u0627\u0644\u0645\u0628\u0644\u063a: 500 \u062c\u0646\u064a\u0647") == []


def test_an_iranian_account_number_is_an_account():
    number = "IR11 0170 0000 0012 3456 7890 01"
    assert ibans("\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627: " + number) == ["IR110170000000123456789001"]
    persian = "".join(chr(0x06F0 + int(c)) if c.isdigit() else c for c in number)
    facts = document_facts({1: "\u0634\u0631\u06a9\u062a \u0628\u0631\u0642 \u0646\u0645\u0648\u0646\u0647\n\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627: " + persian})
    assert [a["value"] for a in facts["accounts"]] == [number]


# ---------------------------------------------------------------- notice periods

@pytest.mark.parametrize("text, last_day, count, unit", [
    ("\u0641\u064a \u062d\u0627\u0644 \u0627\u0644\u0631\u063a\u0628\u0629 \u0641\u064a \u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u064a\u062c\u0628 \u0627\u0644\u0625\u062e\u0637\u0627\u0631 \u0642\u0628\u0644 30 \u064a\u0648\u0645\u064b\u0627 \u0645\u0646 \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027.", "2027-03-01", 30, "days"),
    ("\u064a\u062c\u0628 \u0625\u0631\u0633\u0627\u0644 \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646 \u0645\u0646 \u062a\u0627\u0631\u064a\u062e \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u0627\u0644\u0645\u0648\u0627\u0641\u0642 31/03/2027.", "2027-01-31", 2, "months"),
    ("\u0628\u0631\u0627\u06cc \u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u06f3\u06f0 \u0631\u0648\u0632 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f (\u06f1\u06f4\u06f0\u06f6/\u06f0\u06f1/\u06f1\u06f0) \u0627\u0637\u0644\u0627\u0639 \u062f\u0647\u06cc\u062f.", "2027-02-28", 30, "days"),
    # one month of the Solar Hijri calendar before 10 Farvardin 1406 is 10 Esfand 1405
    ("\u0628\u0631\u0627\u06cc \u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f\u060c \u06cc\u06a9 \u0645\u0627\u0647 \u0642\u0628\u0644 \u0627\u0632 \u06f1\u06f0 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0637\u0644\u0627\u0639 \u062f\u0647\u06cc\u062f.", "2027-03-01", 1, "months"),
    ("\u672c\u5408\u540c\u4e8e2027\u5e743\u670831\u65e5\u5230\u671f\uff0c\u5982\u4e0d\u7eed\u7ea6\uff0c\u987b\u63d0\u524d30\u5929\u4e66\u9762\u901a\u77e5\u5bf9\u65b9\u3002", "2027-03-01", 30, "days"),
    ("\u4e59\u65b9\u5982\u9700\u89e3\u9664\u5408\u540c\uff0c\u5e94\u4e8e2027\u5e743\u670831\u65e5\u524d\u4e00\u4e2a\u6708\u4e66\u9762\u901a\u77e5\u7532\u65b9\u3002", "2027-02-28", 1, "months"),
    ("\u5951\u7d04\u3092\u66f4\u65b0\u3057\u306a\u3044\u5834\u5408\u306f\u3001\u5951\u7d04\u6e80\u4e86\u65e5\uff082027\u5e743\u670831\u65e5\uff09\u306e1\u304b\u6708\u524d\u307e\u3067\u306b\u66f8\u9762\u3067\u901a\u77e5\u3057\u3066\u304f\u3060\u3055\u3044\u3002", "2027-02-28", 1, "months"),
    ("\u89e3\u7d04\u306e\u7533\u3057\u51fa\u306f2027\u5e743\u670831\u65e5\u306e30\u65e5\u524d\u307e\u3067\u306b\u884c\u3063\u3066\u304f\u3060\u3055\u3044\u3002", "2027-03-01", 30, "days"),
])
def test_the_last_day_to_give_notice_is_counted_back(text, last_day, count, unit):
    found = find_dates(text, reference=DAY)
    assert [(d.date, d.kind) for d in found] == [(last_day, "deadline")]
    assert (found[0].notice["count"], found[0].notice["unit"]) == (count, unit)


def test_a_plain_deadline_is_no_notice_period():
    found = find_dates("\u8bf7\u4e8e2027\u5e743\u670831\u65e5\u524d\u901a\u77e5\u6211\u4eec\u662f\u5426\u7eed\u79df\u3002", reference=DAY)
    assert [(d.date, d.notice) for d in found] == [("2027-03-31", None)]
    found = find_dates("\u064a\u0631\u062c\u0649 \u0627\u0644\u062f\u0641\u0639 \u0642\u0628\u0644 15 \u064a\u0646\u0627\u064a\u0631 2027.", reference=DAY)
    assert [(d.date, d.notice) for d in found] == [("2027-01-15", None)]


# ---------------------------------------------------------------- Arabic presentation forms

def test_presentation_forms_of_a_pdf_are_read_as_letters():
    shaped = "\ufed3\ufe8e\ufe97\ufeee\ufead\ufe93"  # an invoice, written in its shaped glyphs
    assert base_letters(shaped) == "\u0641\u0627\u062a\u0648\u0631\u0629"
    assert base_letters("\ufefb") == "\u0644\u0627"  # the lam-alef ligature is two letters
    chars = [{"c": c, "bbox": [100 - 10 * i, 0, 108 - 10 * i, 10]} for i, c in enumerate(shaped)]
    assert rtl_line([{"chars": chars}]) == "\u0641\u0627\u062a\u0648\u0631\u0629"
    assert base_letters("Rechnung 12,50 EUR") == "Rechnung 12,50 EUR"


# ---------------------------------------------------------------- scam letters

SCAMS = {
    "en": "FINAL NOTICE from the Tax Office: you owe 1,486 GBP. Pay today with Apple gift cards or you will be arrested. "
          "Do not tell anyone.",
    "fr": "DERNIER AVIS des impôts : vous devez 1 486 EUR. Payez aujourd'hui en cartes cadeaux Google Play, sinon vous "
          "serez arrêté. N'en parlez à personne.",
    "es": "ÚLTIMO AVISO de Hacienda: debe 1.486 EUR. Pague hoy con tarjetas regalo de Google Play o será arrestado. "
          "No se lo diga a nadie.",
    "it": "ULTIMO AVVISO dall'Agenzia delle Entrate: deve 1.486 EUR. Paghi oggi con carte regalo Google Play o sarà "
          "arrestato. Non lo dica a nessuno.",
    "tr": "SON UYARI Vergi Dairesi: 1.486 TL borcunuz var. Bugün Google Play hediye kartı ile ödeyin, yoksa "
          "tutuklanacaksınız. Kimseye söylemeyin.",
}


@pytest.mark.parametrize("lang", sorted(SCAMS))
def test_threats_of_arrest_and_calls_for_secrecy_in_every_latin_language(lang):
    signs = {s["sign"] for s in scam_signs(SCAMS[lang])}
    assert {"voucher_payment", "arrest_threat", "secrecy"} <= signs


def test_a_french_decree_is_no_threat_of_arrest():
    text = "Par arrêté municipal du 3 novembre 2026, la taxe est fixée à 45 EUR. Merci de payer avant le 15 décembre 2026."
    assert "arrest_threat" not in {s["sign"] for s in scam_signs(text)}
