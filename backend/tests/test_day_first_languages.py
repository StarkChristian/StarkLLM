"""Slash dates in letters of languages whose countries write the day first: "02/01/2027" is the 2nd of January, also
when the day is 12 or less, so the payment date lands in the deadline list instead of staying an open question. English
is written both ways and stays open; Chinese and Japanese write the year first. A fixed date, so the test does not
depend on today (test_hints_ru_hi_id.py failed on 31 Dec 2026, when "today + 2" became 02/01/2027).

Non-Latin text is written with escapes; each bill is "the sender, bill for electricity, amount, please pay by {d}"."""
from datetime import date

import pytest

from app.services.dates_service import find_dates, language_order

BILLS = [
    ("de", "Stadtwerke Rheinstadt\nRechnung f\u00fcr Strom\nBetrag: 1.250,00 EUR\nBitte zahlen Sie bis zum {d}.\n"),
    ("tr", "Enerjisa\nElektrik faturas\u0131\nTutar: 1.250,00 TL\nL\u00fctfen {d} tarihine kadar \u00f6deyiniz.\n"),
    ("fr", "EDF\nFacture d'\u00e9lectricit\u00e9\nMontant : 1 250,00 EUR\nMerci de payer avant le {d}.\n"),
    ("es", "Iberdrola\nFactura de electricidad\nImporte: 1.250,00 EUR\nPor favor, pague antes del {d}.\n"),
    ("it", "Enel Energia\nBolletta della luce\nImporto: 1.250,00 EUR\nSi prega di pagare entro il {d}.\n"),
    ("pt", "EDP Comercial\nFatura de eletricidade\nValor: 1.250,00 EUR\nPor favor, pague at\u00e9 ao dia {d}.\n"),
    ("id", "PLN Persero\nTagihan listrik\nJumlah: 1.250.000\nHarap bayar sebelum tanggal {d}.\n"),
    ("ar", "\u0634\u0631\u0643\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621\n\u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621\n\u0627\u0644\u0645\u0628\u0644\u063a: 1250 \u062f\u0631\u0647\u0645\n\u064a\u0631\u062c\u0649 \u0627\u0644\u062f\u0641\u0639 \u0642\u0628\u0644 {d}.\n"),
    ("fa", "\u0634\u0631\u06a9\u062a \u0628\u0631\u0642\n\u0642\u0628\u0636 \u0628\u0631\u0642\n\u0645\u0628\u0644\u063a: 1250000 \u0631\u06cc\u0627\u0644\n\u0644\u0637\u0641\u0627\u064b \u062a\u0627 {d} \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f.\n"),
    ("ru", "\u041c\u043e\u0441\u044d\u043d\u0435\u0440\u0433\u043e\u0441\u0431\u044b\u0442\n\u0421\u0447\u0451\u0442 \u0437\u0430 \u044d\u043b\u0435\u043a\u0442\u0440\u043e\u044d\u043d\u0435\u0440\u0433\u0438\u044e\n\u0421\u0443\u043c\u043c\u0430: 1 250 \u0440\u0443\u0431.\n\u041e\u043f\u043b\u0430\u0442\u0438\u0442\u044c \u0434\u043e {d}.\n"),
    ("hi", "\u091f\u093e\u091f\u093e \u092a\u093e\u0935\u0930\n\u092c\u093f\u091c\u0932\u0940 \u0915\u093e \u092c\u093f\u0932\n\u0930\u093e\u0936\u093f: \u20b91,250\n\u0915\u0943\u092a\u092f\u093e {d} \u0924\u0915 \u092d\u0941\u0917\u0924\u093e\u0928 \u0915\u0930\u0947\u0902\u0964\n"),
    ("uk", "\u041a\u0438\u0457\u0432\u0435\u043d\u0435\u0440\u0433\u043e\n\u0420\u0430\u0445\u0443\u043d\u043e\u043a \u0437\u0430 \u0435\u043b\u0435\u043a\u0442\u0440\u043e\u0435\u043d\u0435\u0440\u0433\u0456\u044e\n\u0421\u0443\u043c\u0430: 1 250 \u0433\u0440\u043d\n\u0421\u043f\u043b\u0430\u0442\u0438\u0442\u0438 \u0434\u043e {d}.\n"),
]
TODAY = date(2026, 12, 31)


@pytest.mark.parametrize("lang,bill", BILLS, ids=[k for k, _ in BILLS])
def test_the_language_writes_the_day_first(lang, bill):
    assert language_order(bill.format(d="02/01/2027")) == "dmy", lang


@pytest.mark.parametrize("lang,bill", BILLS, ids=[k for k, _ in BILLS])
def test_a_slash_date_with_a_small_day_is_the_payment_date(lang, bill):
    found = [(d.date, d.ambiguous) for d in find_dates(bill.format(d="02/01/2027"), reference=TODAY)]
    assert found == [("2027-01-02", False)], lang


def test_hindi_digits_too():
    bill = dict(BILLS)["hi"].format(d="\u0966\u0968/\u0966\u0967/\u0968\u0966\u0968\u096d")  # 02/01/2027
    assert [d.date for d in find_dates(bill, reference=TODAY)] == ["2027-01-02"]


def test_a_hindi_date_without_the_word_for_by_is_no_payment_date():
    # "bill date: 02/01/2027": no "\u0924\u0915" (by) behind it
    bill = "\u091f\u093e\u091f\u093e \u092a\u093e\u0935\u0930\n\u092c\u093f\u091c\u0932\u0940 \u0915\u093e \u092c\u093f\u0932\n\u0930\u093e\u0936\u093f: \u20b91,250\n\u092c\u093f\u0932 \u0915\u0940 \u0924\u093e\u0930\u0940\u0916: 02/01/2027\n"
    assert find_dates(bill, reference=TODAY) == []


@pytest.mark.parametrize("bill", [
    "Power Company\nElectricity bill\nAmount: 1,250.00\nPlease pay by 02/01/2027.\n",
    "\u7535\u529b\u516c\u53f8\n\u7535\u8d39\u8d26\u5355\n\u91d1\u989d\uff1a1250\u5143\n\u8bf7\u4e8e02/01/2027\u524d\u4ed8\u6b3e\u3002\n",
], ids=["en", "zh"])
def test_english_and_chinese_name_no_order(bill):
    assert language_order(bill) is None
