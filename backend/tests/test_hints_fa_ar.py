"""Hints before deadlines from Persian and Arabic letters (docs/design/proactive.md, section 4): a payment date in the
Solar Hijri calendar (Persian digits, year first or day first) and in the Hijri (Umm al-Qura) calendar becomes the same
hint, on the right Gregorian day, as a date in a German letter; the hint carries no word of the letter.

Non-Latin text is written with escapes (scripts/check-languages.py); the comments say what it means."""
import pytest

from app.services.locale_rules import gregorian_to_jalali
from test_deadlines import D, TODAY, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user

HINTS = "/api/v1/hints"
FA_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
AR_DIGITS = str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669")

# "Electricity company of Tehran", "Bill", "Amount payable: 1,250,000 rial", "Please pay by {date}"
FA_BILL = ("\u0634\u0631\u06a9\u062a \u062a\u0648\u0632\u06cc\u0639 \u0628\u0631\u0642 \u062a\u0647\u0631\u0627\u0646\n"
           "\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628\n"
           "\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: "
           "\u06f1\u066c\u06f2\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
           "\u0644\u0637\u0641\u0627\u064b \u062a\u0627 {date} \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f")
# "National Water Company", "Amount due: 500 Saudi riyal", "Please pay before {date}"
AR_BILL = ("\u0634\u0631\u0643\u0629 \u0627\u0644\u0645\u064a\u0627\u0647 \u0627\u0644\u0648\u0637\u0646\u064a\u0629\n"
           "\u0627\u0644\u0645\u0628\u0644\u063a \u0627\u0644\u0645\u0633\u062a\u062d\u0642: \u0665\u0660\u0660 "
           "\u0631\u064a\u0627\u0644 \u0633\u0639\u0648\u062f\u064a\n"
           "\u064a\u0631\u062c\u0649 \u0627\u0644\u0633\u062f\u0627\u062f \u0642\u0628\u0644 {date}.")


def _solar(days, year_first=True):
    y, m, d = gregorian_to_jalali(D(days))
    text = f"{y}/{m:02d}/{d:02d}" if year_first else f"{d:02d}/{m:02d}/{y}"
    return text.translate(FA_DIGITS)


def _hijri(days, arabic_digits=False):
    hijridate = pytest.importorskip("hijridate")
    h = hijridate.Gregorian(D(days).year, D(days).month, D(days).day).to_hijri()
    text = f"{h.day:02d}/{h.month:02d}/{h.year}\u0647\u0640"   # day first, with the mark of the Hijri year
    return text.translate(AR_DIGITS) if arabic_digits else text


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


@pytest.mark.parametrize("year_first", [True, False])
def test_a_persian_bill_due_in_two_days_gives_a_payment_hint_on_the_right_day(tmp_path, year_first):
    hints = _hints_of(tmp_path, [("barq.pdf", FA_BILL.format(date=_solar(2, year_first)))])
    assert [(h["filename"], h["kind"], h["stage"], h["date"]) for h in hints] == \
        [("barq.pdf", "payment_ahead", 3, D(2).isoformat())]
    _card_shows_no_letter_words(hints[0], "\u067e\u0631\u062f\u0627\u062e\u062a")   # "pay"


def test_a_persian_bill_a_month_ahead_has_no_hint_yet_and_one_that_passed_is_overdue(tmp_path):
    later = _hints_of(tmp_path, [("barq.pdf", FA_BILL.format(date=_solar(30)))])
    assert later == [], "a payment in 30 days has no hint yet, as in a German letter"
    passed = _hints_of(tmp_path, [("barq.pdf", FA_BILL.format(date=_solar(-2)))])
    assert [(h["kind"], h["date"]) for h in passed] == [("overdue", D(-2).isoformat())]


@pytest.mark.parametrize("arabic_digits", [False, True])
def test_an_arabic_bill_with_a_hijri_date_gives_a_payment_hint_on_the_right_day(tmp_path, arabic_digits):
    hints = _hints_of(tmp_path, [("miyah.pdf", AR_BILL.format(date=_hijri(3, arabic_digits)))])
    assert [(h["filename"], h["kind"], h["stage"], h["date"]) for h in hints] == \
        [("miyah.pdf", "payment_ahead", 3, D(3).isoformat())]
    _card_shows_no_letter_words(hints[0], "\u0627\u0644\u0633\u062f\u0627\u062f")   # "payment"


def test_the_days_count_from_the_engine_day_not_from_the_letter_calendar():
    # the same day written in both calendars is one deadline day: Solar Hijri and Hijri agree with the Gregorian D(2)
    from app.services.dates_service import find_dates
    fa = {d.date for d in find_dates(FA_BILL.format(date=_solar(2)))}
    ar = {d.date for d in find_dates(AR_BILL.format(date=_hijri(2)))}
    assert fa == ar == {D(2).isoformat()}
    assert TODAY.isoformat() < D(2).isoformat()
