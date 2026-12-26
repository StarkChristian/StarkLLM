"""Hints before deadlines from Spanish, French, Italian and Portuguese letters (docs/design/proactive.md, section 4):
a payment date written with the month's name ("15 de enero de 2027", "15 janvier 2027", "15 gennaio 2027",
"15 de janeiro de 2027") or in figures (15/01/2027) becomes the same hint, on the right day, as a date in a German
letter; the amount keeps its currency (EUR, BRL); the card's words (sender, title) carry none of the letter's sentence."""
import pytest

from test_deadlines import D, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user

HINTS = "/api/v1/hints"
MONTHS = {
    "es": "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(),
    "fr": "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(),
    "it": "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split(),
    "pt": "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split(),
}
WORDS = {"es": "{d} de {m} de {y}", "fr": "{d} {m} {y}", "it": "{d} {m} {y}", "pt": "{d} de {m} de {y}"}
BILLS = {
    "es": ("Iberdrola Clientes\nFactura de electricidad\nImporte: 96,00 €\nPagar antes del {date}.\n", "Pagar", "EUR"),
    "fr": ("EDF Service Client\nFacture d'électricité\nMontant : 96,00 €\nÀ payer avant le {date}.\n", "payer", "EUR"),
    "it": ("Enel Energia\nBolletta della luce\nImporto: 96,00 €\nPagare entro il {date}.\n", "Pagare", "EUR"),
    "pt": ("Enel Distribuição São Paulo\nConta de luz\nValor: R$ 96,00\nPagar até {date}.\n", "Pagar", "BRL"),
}


def _in_words(lang, days):
    d = D(days)
    return WORDS[lang].format(d=d.day, m=MONTHS[lang][d.month - 1], y=d.year)


def _in_figures(days):
    return D(days).strftime("%d/%m/%Y")


def _bill(lang, date):
    return BILLS[lang][0].format(date=date)


def _hints_of(tmp_path, letters):
    ids, headers, _ = _user(tmp_path, letters)
    try:
        return client.get(HINTS, headers=headers).json()["hints"]
    finally:
        _drop(ids)


@pytest.mark.parametrize("lang", ["es", "fr", "it", "pt"])
@pytest.mark.parametrize("written", ["words", "figures"])
def test_a_bill_due_in_two_days_gives_a_payment_hint_on_the_right_day(tmp_path, lang, written):
    date = _in_words(lang, 2) if written == "words" else _in_figures(2)
    hints = _hints_of(tmp_path, [("bill.pdf", _bill(lang, date))])
    assert [(h["kind"], h["stage"], h["date"]) for h in hints] == [("payment_ahead", 3, D(2).isoformat())]
    _, word, currency = BILLS[lang]
    assert currency in (hints[0].get("amount") or ""), hints[0].get("amount")
    shown = " ".join(str(hints[0].get(k) or "") for k in ("sender", "title"))
    assert word not in shown, "the card shows the sender, not the letter's words"
    assert word in (hints[0].get("text") or ""), "the line of the date, for the viewer to mark"


@pytest.mark.parametrize("lang", ["es", "fr", "it", "pt"])
def test_a_month_ahead_there_is_no_hint_yet_and_two_days_after_it_has_passed(tmp_path, lang):
    assert _hints_of(tmp_path, [("bill.pdf", _bill(lang, _in_words(lang, 30)))]) == []
    passed = _hints_of(tmp_path, [("bill.pdf", _bill(lang, _in_words(lang, -2)))])
    assert [(h["kind"], h["date"]) for h in passed] == [("overdue", D(-2).isoformat())]


def test_the_month_names_of_the_whole_year_are_read():
    # every month once, so a name with an accent (février, août, décembre, março) is not missed
    from datetime import date

    from app.services.dates_service import find_dates
    for lang, names in MONTHS.items():
        for month, name in enumerate(names, start=1):
            text = _bill(lang, WORDS[lang].format(d=15, m=name, y=2027))
            assert {d.date for d in find_dates(text)} == {date(2027, month, 15).isoformat()}, (lang, name)
