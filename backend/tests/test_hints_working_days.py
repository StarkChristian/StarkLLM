"""Hints before deadlines and working days (services/hints_service.py, the module's note): the last stage of a notice,
objection or payment counts working days, so weekends and public holidays make the hint come earlier, never later;
Friday is a day off for Persian and Arabic readers and for a letter dated in Arabic script; the date counted to is
the letter's own date, never the later legal day.

Non-Latin text is written with escapes (scripts/check-languages.py); the comments say what it means."""
from datetime import date, timedelta

import pytest

from app.services import hints_service
from app.services.hints_service import hints, is_day_off, stage_of, working_days_left
from app.services.locale_rules import gregorian_to_jalali, jalali_to_gregorian
from test_deadlines import D, FMT, TODAY, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user

HINTS = "/api/v1/hints"
FA_DIGITS = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")
# "Electricity company of Tehran", "Bill", "Amount payable: 1,250,000 rial", "Please pay by {date}"
FA_BILL = ("\u0634\u0631\u06a9\u062a \u062a\u0648\u0632\u06cc\u0639 \u0628\u0631\u0642 \u062a\u0647\u0631\u0627\u0646\n"
           "\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628\n"
           "\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: "
           "\u06f1\u066c\u06f2\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
           "\u0644\u0637\u0641\u0627\u064b \u062a\u0627 {date} \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f")
FA_DATE_LINE = "\u062a\u0627 \u06f1\u06f4\u06f0\u06f5/\u06f1\u06f0/\u06f2\u06f6"   # "by 1405/10/26" (16 January 2027)


def _on(due: str, today: str, kind="payment", friday_off=False, **extra):
    """The hints of one deadline entry on the given day."""
    days = (date.fromisoformat(due) - date.fromisoformat(today)).days
    key = f"ws:1:{due}:{kind}"
    entry = {"key": key, "keys": [key], "kind": kind, "date": due, "days": days, "scope": "ws", "document_id": 1,
             "workspace_id": 1, "filename": "bill.pdf", "page": 1, "line": 3, "sources": [], "done": False, **extra}
    return hints([entry], {}, friday_off=friday_off)["hints"]


def _stage(due, today, **kw):
    got = _on(due, today, **kw)
    return got[0]["stage"] if got else None


# ---------------------------------------------------------------- the days off

def test_days_off_are_the_weekend_and_the_public_holidays_of_any_land():
    assert is_day_off(date(2027, 1, 16)) and is_day_off(date(2027, 1, 17)), "Saturday and Sunday"
    assert not is_day_off(date(2027, 1, 15)), "a Friday is a working day"
    assert is_day_off(date(2027, 1, 15), friday_off=True), "but not for a Persian or Arabic reader"
    assert is_day_off(date(2027, 3, 26)) and is_day_off(date(2027, 3, 29)), "Good Friday and Easter Monday 2027"
    assert is_day_off(date(2026, 12, 25)) and not is_day_off(date(2026, 12, 24)), "Christmas Day; the Eve is a working day"
    assert is_day_off(date(2027, 11, 1)), "All Saints' Day: a holiday in five Lands counts everywhere (earlier, never later)"
    assert is_day_off(date(2027, 11, 17)), "the Day of Repentance (Saxony only) counts too"


def test_working_days_left_count_from_today_to_the_day_before_the_date():
    assert working_days_left(date(2027, 1, 12), date(2027, 1, 15)) == 3, "Tuesday to Friday: Tue, Wed, Thu"
    assert working_days_left(date(2027, 1, 15), date(2027, 1, 15)) == 0
    assert working_days_left(date(2027, 1, 20), date(2027, 1, 15)) == 0, "a passed date has none left"
    assert working_days_left(date(2027, 3, 23), date(2027, 3, 30)) == 3, "Tue to Tue over Easter: Tue, Wed, Thu"


# ---------------------------------------------------------------- the edges

def test_a_date_in_mid_week_keeps_the_three_calendar_days():
    assert _stage("2027-01-15", "2027-01-12") == 3, "Friday's payment: from Tuesday, as before"
    assert _stage("2027-01-15", "2027-01-11") is None, "Monday: four working days left, no hint yet"


def test_a_weekend_before_the_date_brings_the_last_hint_earlier():
    assert _stage("2027-01-18", "2027-01-13") == 3, "Monday's payment: from Wednesday (Wed, Thu, Fri are left)"
    assert _stage("2027-01-18", "2027-01-12") is None, "Tuesday: four working days left"


def test_easter_brings_the_last_hint_a_week_ahead():
    assert _stage("2027-03-30", "2027-03-23") == 3, "Tuesday after Easter: from the Tuesday before (7 days)"
    assert _stage("2027-03-30", "2027-03-22") is None
    assert _on("2027-03-30", "2027-03-23")[0]["days"] == 7, "the card still says the real number of days"


def test_christmas_and_a_land_holiday_bring_it_earlier_too():
    assert _stage("2026-12-28", "2026-12-22") == 3, "Monday after Christmas: from Tuesday the 22nd (24th is a working day)"
    assert _stage("2026-12-28", "2026-12-21") is None
    assert _stage("2027-11-03", "2027-10-28") == 3, "Wednesday after All Saints' Day: from the Thursday before"


def test_the_date_in_the_letter_is_counted_never_the_later_legal_day():
    # a payment due on a Sunday may legally be made on the Monday (section 193 BGB); the hint counts to the Sunday
    got = _on("2027-01-17", "2027-01-13")
    assert got and got[0]["date"] == "2027-01-17" and got[0]["days"] == 4 and got[0]["stage"] == 3
    assert _stage("2027-01-17", "2027-01-12") is None, "Tuesday: Tue, Wed, Thu, Fri are left"


def test_a_notice_and_an_objection_count_working_days_only_in_their_last_stage():
    assert _stage("2027-03-30", "2027-03-23", kind="objection") == 3
    assert _stage("2027-03-30", "2027-03-23", cancel=True) == 3, "notice: the 3-day stage"
    assert _stage("2027-03-30", "2027-03-16", cancel=True) == 14, "the 14-day stage stays in calendar days"
    assert _stage("2027-03-30", "2027-02-27", cancel=True) is None, "31 days before: no hint yet, holidays or not"
    assert stage_of("objection_ahead", 20, working=2) == 14, "a working-day count never skips the stages before"


def test_appointments_and_overdue_dates_do_not_count_working_days():
    assert _stage("2027-01-18", "2027-01-15", kind="appointment") is None, "Monday's appointment: only the day before"
    assert _stage("2027-01-18", "2027-01-17", kind="appointment") == 1
    assert _stage("2027-01-11", "2027-01-13") == 0, "overdue"


def test_not_now_hides_the_early_last_stage_until_nothing_is_left():
    key = "ws:1:2027-03-30:payment"
    later = {("payment_ahead", key): {"state": "later", "stage": 3}}
    entry = {"key": key, "keys": [key], "kind": "payment", "date": "2027-03-30", "days": 7, "scope": "ws",
             "document_id": 1, "workspace_id": 1, "filename": "bill.pdf", "sources": [], "done": False}
    assert hints([entry], later, friday_off=False)["hints"] == []


# ---------------------------------------------------------------- Persian and Arabic: Friday, Solar Hijri dates

def test_friday_off_brings_the_last_hint_earlier_for_a_persian_reader():
    assert _stage("2027-01-16", "2027-01-12") is None, "Saturday's date: Tue, Wed, Thu, Fri are left"
    assert _stage("2027-01-16", "2027-01-12", friday_off=True) == 3, "without Friday: Tue, Wed, Thu"


def test_a_letter_dated_in_arabic_script_counts_friday_as_a_day_off():
    assert jalali_to_gregorian(1405, 10, 26).isoformat() == "2027-01-16", "the date line's day"
    assert _stage("2027-01-16", "2027-01-12", text=FA_DATE_LINE) == 3, "the letter's own date line is Persian"
    assert _stage("2027-01-16", "2027-01-12", text="bis zum 16.01.2027") is None


def test_the_app_language_decides_friday_when_not_given(monkeypatch):
    from app.core import ui_language
    entry_hints = lambda: hints([{"key": "k", "keys": ["k"], "kind": "payment", "date": "2027-01-16", "days": 4,
                                  "scope": "ws", "document_id": 1, "filename": "bill.pdf", "sources": [],
                                  "done": False}], {})["hints"]
    for language, shown in (("fa", True), ("ar", True), ("de", False), (None, False)):
        monkeypatch.setattr(ui_language, "saved", lambda language=language: language)
        assert bool(entry_hints()) is shown, language


# ---------------------------------------------------------------- through the API, on the engine's own day

def _first_day(friday_off: bool, other: bool):
    """The first date 4 to 12 days ahead whose last hint comes by working days only (and, for other, not with the
    other Friday rule): the engine's day is today's date, so the test finds its own edge."""
    for k in range(4, 13):
        if working_days_left(TODAY, D(k), friday_off) <= 3 and (not other or working_days_left(TODAY, D(k), not friday_off) > 3):
            return k
    pytest.skip("no such date in the next days (holidays)")


def _hints_of(tmp_path, letters):
    ids, headers, _ = _user(tmp_path, letters)
    try:
        return client.get(HINTS, headers=headers).json()["hints"]
    finally:
        _drop(ids)


def test_api_a_german_bill_after_a_weekend_gets_its_hint_early(tmp_path, monkeypatch):
    from app.core import ui_language
    monkeypatch.setattr(ui_language, "saved", lambda: "de")
    k = _first_day(False, False)
    bill = f"Stadtwerke Rheinstadt\nDatum: 06.11.2026\nZahlungserinnerung\nBitte \u00fcberweisen Sie 96,00 EUR bis zum {FMT(k)}."
    got = _hints_of(tmp_path, [("Stadtwerke.pdf", bill)])
    assert [(h["kind"], h["stage"], h["days"]) for h in got] == [("payment_ahead", 3, k)]


def test_api_a_persian_bill_counts_friday_as_a_day_off(tmp_path, monkeypatch):
    from app.core import ui_language
    monkeypatch.setattr(ui_language, "saved", lambda: "de")   # a German app; the letter's own date line decides
    k = _first_day(True, True)
    y, m, d = gregorian_to_jalali(D(k))
    got = _hints_of(tmp_path, [("barq.pdf", FA_BILL.format(date=f"{y}/{m:02d}/{d:02d}".translate(FA_DIGITS)))])
    assert [(h["kind"], h["stage"], h["date"]) for h in got] == [("payment_ahead", 3, D(k).isoformat())]


def test_the_owner_values_are_in_one_place():
    assert hints_service.WORKING_DAY_KINDS == ("notice_ahead", "objection_ahead", "payment_ahead")
    assert hints_service.FRIDAY_OFF_LANGUAGES == ("fa", "ar")
    assert timedelta(days=min(hints_service.STAGES["payment_ahead"])).days == 3
