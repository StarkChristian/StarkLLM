"""Deadlines and hints from Russian, Hindi and Indonesian letters (docs/design/proactive.md, section 4; the letters'
rules are those of locale_ru.py, locale_hi.py and locale_data/id.json): a payment date written with the month's name
("15 \u044f\u043d\u0432\u0430\u0440\u044f 2027 \u0433.", "15 \u091c\u0928\u0935\u0930\u0940 2027", "15 Januari 2027"), in figures (15.01.2027, 15/01/2027) or in Hindi digits
(\u0967\u096b/\u0966\u0967/\u0968\u0966\u0968\u096d) lands in the deadline list on the right day with its amount (RUB, INR, IDR, also "Rp 1.250.000"), and the
hints built from that list (hints_service, #1021) give a payment hint on that day; the card's words (sender, title)
carry none of the letter's sentence.

Non-Latin text is written with escapes; the comments say what it means."""
from datetime import date

import pytest

from test_deadlines import API, D, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user

MONTHS = {
    "ru": "\u044f\u043d\u0432\u0430\u0440\u044f \u0444\u0435\u0432\u0440\u0430\u043b\u044f \u043c\u0430\u0440\u0442\u0430 \u0430\u043f\u0440\u0435\u043b\u044f \u043c\u0430\u044f \u0438\u044e\u043d\u044f \u0438\u044e\u043b\u044f \u0430\u0432\u0433\u0443\u0441\u0442\u0430 \u0441\u0435\u043d\u0442\u044f\u0431\u0440\u044f \u043e\u043a\u0442\u044f\u0431\u0440\u044f \u043d\u043e\u044f\u0431\u0440\u044f \u0434\u0435\u043a\u0430\u0431\u0440\u044f".split(),
    "hi": "\u091c\u0928\u0935\u0930\u0940 \u092b\u093c\u0930\u0935\u0930\u0940 \u092e\u093e\u0930\u094d\u091a \u0905\u092a\u094d\u0930\u0948\u0932 \u092e\u0908 \u091c\u0942\u0928 \u091c\u0941\u0932\u093e\u0908 \u0905\u0917\u0938\u094d\u0924 \u0938\u093f\u0924\u0902\u092c\u0930 \u0905\u0915\u094d\u091f\u0942\u092c\u0930 \u0928\u0935\u0902\u092c\u0930 \u0926\u093f\u0938\u0902\u092c\u0930".split(),
    "uk": "січня лютого березня квітня травня червня липня серпня вересня жовтня листопада грудня".split(),
    "id": "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split(),
}
WORDS = {"ru": "{d} {m} {y} \u0433.", "hi": "{d} {m} {y}", "id": "{d} {m} {y}", "uk": "{d} {m} {y} р."}
HINDI_DIGITS = str.maketrans("0123456789", "\u0966\u0967\u0968\u0969\u096a\u096b\u096c\u096d\u096e\u096f")
# (letter, a word of its sentence, the currency of its amount)
BILLS = {
    # "Mosenergosbyt", "Bill for electricity", "Amount: 1 250 \u20bd", "Pay by {date}."
    "ru": ("\u041c\u043e\u0441\u044d\u043d\u0435\u0440\u0433\u043e\u0441\u0431\u044b\u0442\n\u0421\u0447\u0451\u0442 \u0437\u0430 \u044d\u043b\u0435\u043a\u0442\u0440\u043e\u044d\u043d\u0435\u0440\u0433\u0438\u044e\n\u0421\u0443\u043c\u043c\u0430: 1 250 \u20bd\n\u041e\u043f\u043b\u0430\u0442\u0438\u0442\u044c \u0434\u043e {date}.\n", "\u041e\u043f\u043b\u0430\u0442\u0438\u0442\u044c", "RUB"),
    # the same with "\u0440\u0443\u0431." and "the last day of payment: {date}"
    "ru_rub": ("\u041c\u043e\u0441\u044d\u043d\u0435\u0440\u0433\u043e\u0441\u0431\u044b\u0442\n\u0421\u0447\u0451\u0442 \u0437\u0430 \u044d\u043b\u0435\u043a\u0442\u0440\u043e\u044d\u043d\u0435\u0440\u0433\u0438\u044e\n\u0421\u0443\u043c\u043c\u0430 \u043a \u043e\u043f\u043b\u0430\u0442\u0435: 1 250 \u0440\u0443\u0431.\n\u0421\u0440\u043e\u043a \u043e\u043f\u043b\u0430\u0442\u044b: {date}\n", "\u0421\u0440\u043e\u043a", "RUB"),
    # "Tata Power", "Electricity bill", "Amount: \u20b91,250", "Please pay by {date}."
    "hi": ("\u091f\u093e\u091f\u093e \u092a\u093e\u0935\u0930\n\u092c\u093f\u091c\u0932\u0940 \u0915\u093e \u092c\u093f\u0932\n\u0930\u093e\u0936\u093f: \u20b91,250\n\u0915\u0943\u092a\u092f\u093e {date} \u0924\u0915 \u092d\u0941\u0917\u0924\u093e\u0928 \u0915\u0930\u0947\u0902\u0964\n", "\u092d\u0941\u0917\u0924\u093e\u0928", "INR"),
    # "Kyivenergozbut", "Bill for electricity", "Amount: 1 250 \u20b4", "Pay by {date}."; the same in hryvnia, "due date"
    "uk": ("КиївЕнергоЗбут\nРахунок за електроенергію\nСума: 1 250 ₴\nСплатити до {date}.\n", "Сплатити", "UAH"),
    "uk_uah": ("КиївЕнергоЗбут\nРахунок за електроенергію\nСума до сплати: 1 250 грн\nСтрок сплати: {date}\n", "Строк", "UAH"),
    # "PLN", "Electricity bill", "Amount: Rp 1.250.000", "Please pay before {date}."
    "id": ("PLN Persero\nTagihan listrik\nJumlah: Rp 1.250.000\nHarap bayar sebelum {date}.\n", "bayar", "IDR"),
    # "Due date: {date}", "Total: IDR 1.250.000"
    "id_idr": ("PLN Persero\nTagihan listrik\nTotal: IDR 1.250.000\nJatuh tempo: {date}\n", "Jatuh", "IDR"),
}


def _words(lang, days):
    d = D(days)
    return WORDS[lang].format(d=d.day, m=MONTHS[lang][d.month - 1], y=d.year)


def _dots(days):
    return D(days).strftime("%d.%m.%Y")


def _slashes(days, hindi_digits=False):
    text = D(days).strftime("%d/%m/%Y")
    return text.translate(HINDI_DIGITS) if hindi_digits else text


FORMS = [  # (bill, how the date is written)
    ("ru", lambda days: _words("ru", days)), ("ru", _dots), ("ru_rub", _dots),
    ("uk", lambda days: _words("uk", days)), ("uk", _dots), ("uk_uah", _dots),
    ("hi", lambda days: _words("hi", days)), ("hi", _slashes), ("hi", lambda days: _slashes(days, hindi_digits=True)),
    ("id", lambda days: _words("id", days)), ("id", _slashes), ("id_idr", lambda days: _words("id", days)),
]
IDS = ["ru-words", "ru-figures", "ru-rub", "uk-words", "uk-figures", "uk-uah", "hi-words", "hi-figures", "hi-digits", "id-words", "id-figures", "id-idr"]


def _letter(bill, days, form):
    return BILLS[bill][0].format(date=form(days))


def _read(tmp_path, letter, path):
    ids, headers, _ = _user(tmp_path, [("bill.pdf", letter)])
    try:
        return client.get(path, headers=headers).json()
    finally:
        _drop(ids)


def _card_shows_no_letter_words(item, word):
    shown = " ".join(str(item.get(k) or "") for k in ("sender", "title"))
    assert word not in shown, "the card shows the sender, not the letter's words"


@pytest.mark.parametrize("bill,form", FORMS, ids=IDS)
def test_the_payment_date_is_in_the_deadline_list_on_the_right_day_with_its_amount(tmp_path, bill, form):
    found = [d for d in _read(tmp_path, _letter(bill, 2, form), f"{API}/deadlines")["deadlines"] if not d.get("past")]
    _, word, currency = BILLS[bill]
    assert [d["date"] for d in found] == [D(2).isoformat()]
    assert currency in (found[0].get("amount") or ""), found[0].get("amount")
    _card_shows_no_letter_words(found[0], word)


@pytest.mark.parametrize("bill,form", FORMS, ids=IDS)
def test_a_bill_due_in_two_days_gives_a_payment_hint_on_the_right_day(tmp_path, bill, form):
    pytest.importorskip("app.services.hints_service", reason="the hints come with #1021")
    hints = _read(tmp_path, _letter(bill, 2, form), "/api/v1/hints")["hints"]
    assert [(h["kind"], h["stage"], h["date"]) for h in hints] == [("payment_ahead", 3, D(2).isoformat())]
    _, word, currency = BILLS[bill]
    assert currency in (hints[0].get("amount") or ""), hints[0].get("amount")
    _card_shows_no_letter_words(hints[0], word)
    assert word in (hints[0].get("text") or ""), "the line of the date, for the viewer to mark"


@pytest.mark.parametrize("bill", ["ru", "uk", "hi", "id"])
def test_a_month_ahead_no_hint_yet_and_two_days_after_it_has_passed(tmp_path, bill):
    pytest.importorskip("app.services.hints_service", reason="the hints come with #1021")
    form = lambda days: _words(bill, days)
    assert _read(tmp_path, _letter(bill, 30, form), "/api/v1/hints")["hints"] == []
    passed = _read(tmp_path, _letter(bill, -2, form), "/api/v1/hints")["hints"]
    assert [(h["kind"], h["date"]) for h in passed] == [("overdue", D(-2).isoformat())]


def test_the_month_names_of_the_whole_year_are_read():
    from app.services.dates_service import find_dates
    for lang, names in MONTHS.items():
        for month, name in enumerate(names, start=1):
            text = BILLS[lang][0].format(date=WORDS[lang].format(d=15, m=name, y=2027))
            assert {d.date for d in find_dates(text)} == {date(2027, month, 15).isoformat()}, (lang, name)
