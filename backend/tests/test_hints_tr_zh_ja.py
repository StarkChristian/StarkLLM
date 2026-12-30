"""Hints before deadlines from Turkish, Chinese and Japanese letters (docs/design/proactive.md, section 4): a payment
date written as 15.01.2027, 15 Ocak 2027, 2027\u5e741\u670815\u65e5, in the Japanese era (\u4ee4\u548c9\u5e741\u670815\u65e5) or in full-width digits
becomes the same hint, on the right Gregorian day, as a date in a German letter; the amount keeps its currency (TL, \u00a5, \u5143,
\u5186); the card's words (sender, title) carry none of the letter's sentence.

Non-Latin text is written with escapes; the comments say what it means."""
import pytest

from test_deadlines import D, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user

HINTS = "/api/v1/hints"
TR_MONTHS = "Ocak \u015eubat Mart Nisan May\u0131s Haziran Temmuz A\u011fustos Eyl\u00fcl Ekim Kas\u0131m Aral\u0131k".split()
FULL_WIDTH = str.maketrans("0123456789", "\uff10\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18\uff19")


def _tr_dots(days):
    return D(days).strftime("%d.%m.%Y")


def _tr_words(days):
    d = D(days)
    return f"{d.day} {TR_MONTHS[d.month - 1]} {d.year}"


def _cjk(days, full_width=False):
    d = D(days)
    text = f"{d.year}\u5e74{d.month}\u6708{d.day}\u65e5"
    return text.translate(FULL_WIDTH) if full_width else text


def _reiwa(days):
    d = D(days)
    return f"\u4ee4\u548c{d.year - 2018}\u5e74{d.month}\u6708{d.day}\u65e5"


# "Electricity bill", "Last day of payment: {date}", "Amount: 1.250 TL"
TR_BILL = "Rheinstadt Elektrik A.\u015e.\nFatura\nSon \u00f6deme tarihi: {date}\nTutar: 1.250 TL\n"
# "Shanghai power company", "Payment notice", "Amount due: \u00a51,234.56", "Last day: {date}"
ZH_BILL = "\u4e0a\u6d77\u7535\u529b\u516c\u53f8\n\u7f34\u8d39\u901a\u77e5\n\u5e94\u4ed8\u91d1\u989d\uff1a\u00a51,234.56\n\u622a\u6b62\u65e5\u671f\uff1a{date}\n"
# "Please pay 500 yuan before {date}." (the amount in the same sentence)
ZH_NOTE = "\u4e0a\u6d77\u71c3\u6c14\u516c\u53f8\n\u8bf7\u4e8e{date}\u524d\u4ed8\u6b3e500\u5143\u3002\n"
# "Tokyo electricity", "Billed amount: 12,800 yen", "Please pay by {date}."
JA_BILL = "\u6771\u4eac\u96fb\u529b\n\u3054\u8acb\u6c42\u91d1\u984d\uff1a12,800\u5186\n{date}\u307e\u3067\u306b\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002\n"
# the same with \u00a5 and full-width figures: "Billed amount: \u00a512,800"
JA_BILL_YEN = "\u6771\u4eac\u96fb\u529b\n\u3054\u8acb\u6c42\u91d1\u984d\uff1a\u00a5\uff11\uff12,\uff18\uff10\uff10\n{date}\u307e\u3067\u306b\u304a\u652f\u6255\u3044\u304f\u3060\u3055\u3044\u3002\n"


def _hints_of(tmp_path, letters):
    ids, headers, _ = _user(tmp_path, letters)
    try:
        return client.get(HINTS, headers=headers).json()["hints"]
    finally:
        _drop(ids)


def _card_shows_no_letter_words(hint, word):
    # the card writes its own sentence with the sender; the letter's line is only there for the viewer to mark it
    shown = " ".join(str(hint.get(k) or "") for k in ("sender", "title"))
    assert word not in shown, "the card shows the sender, not the letter's words"
    assert word in (hint.get("text") or ""), "the line of the date, for the viewer to mark"


@pytest.mark.parametrize("name,letter,days,currency,word", [
    ("fatura.pdf", TR_BILL.format(date=_tr_dots(2)), 2, "TRY", "\u00f6deme"),           # 15.01.2027
    ("fatura.pdf", TR_BILL.format(date=_tr_words(3)), 3, "TRY", "\u00f6deme"),          # 15 Ocak 2027
    ("dianfei.pdf", ZH_BILL.format(date=_cjk(1)), 1, "CNY", "\u622a\u6b62"),               # 2027\u5e741\u670815\u65e5, \u00a5 in a Chinese letter
    ("ranqi.pdf", ZH_NOTE.format(date=_cjk(2)), 2, "CNY", "\u4ed8\u6b3e"),                 # \u5143
    ("denki.pdf", JA_BILL.format(date=_reiwa(3)), 3, "JPY", "\u304a\u652f\u6255\u3044"),          # \u4ee4\u548c9\u5e741\u670815\u65e5, \u5186
    ("denki.pdf", JA_BILL_YEN.format(date=_cjk(2, full_width=True)), 2, "JPY", "\u304a\u652f\u6255\u3044"),   # full-width, \u00a5
])
def test_a_bill_due_within_three_days_gives_a_payment_hint_on_the_right_day(tmp_path, name, letter, days, currency, word):
    hints = _hints_of(tmp_path, [(name, letter)])
    assert [(h["filename"], h["kind"], h["stage"], h["date"]) for h in hints] == \
        [(name, "payment_ahead", 3, D(days).isoformat())]
    assert currency in (hints[0].get("amount") or ""), hints[0].get("amount")
    _card_shows_no_letter_words(hints[0], word)


@pytest.mark.parametrize("letter", [TR_BILL.format(date=_tr_words(30)), ZH_BILL.format(date=_cjk(30)),
                                    JA_BILL.format(date=_reiwa(30))])
def test_a_month_ahead_there_is_no_hint_yet(tmp_path, letter):
    assert _hints_of(tmp_path, [("bill.pdf", letter)]) == []


@pytest.mark.parametrize("letter", [TR_BILL.format(date=_tr_dots(-2)), ZH_NOTE.format(date=_cjk(-2)),
                                    JA_BILL_YEN.format(date=_reiwa(-2))])
def test_two_days_after_the_date_the_hint_says_it_has_passed(tmp_path, letter):
    assert [(h["kind"], h["date"]) for h in _hints_of(tmp_path, [("bill.pdf", letter)])] == [("overdue", D(-2).isoformat())]


def test_every_way_of_writing_the_day_is_the_same_day():
    from app.services.dates_service import find_dates
    days = {frozenset(d.date for d in find_dates(text)) for text in (
        TR_BILL.format(date=_tr_dots(2)), TR_BILL.format(date=_tr_words(2)), ZH_BILL.format(date=_cjk(2)),
        JA_BILL.format(date=_reiwa(2)), JA_BILL_YEN.format(date=_cjk(2, full_width=True)))}
    assert days == {frozenset({D(2).isoformat()})}
