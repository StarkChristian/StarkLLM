"""The deadline of an action card, counted by the program from dates the user's letter (or the user) gives.

Every rule names its paragraph; the facts were checked against the official text on 23 Dec 2026
(plan-2026-12-23/law-phase0.md). Where the official text leaves a point open, the rule takes the EARLIER day: a user
who acts early loses nothing, a user who acts late can lose money or a right.

Counting (§ 26 Abs. 1 SGB X and §§ 187-193 BGB): the day of the event is not counted (§ 187 Abs. 1); a period of days
ends at the end of its last day (§ 188 Abs. 1); a period of weeks or months ends on the day with the same name or
number (§ 188 Abs. 2), the last day of a shorter month when that day does not exist (§ 188 Abs. 3, date_math.add_months).
A last day on a Saturday, Sunday or holiday moves to the next working day for the withdrawal (§ 193 BGB), the claim
against a dismissal (§ 222 Abs. 2 ZPO, § 193 BGB) and the job-seeking duty (§ 26 Abs. 3 SGB X); the card shows
both days and asks the user to act by the earlier one. For the other periods no move is made: the earlier day.

A rule returns a dict: due (the day to act by, ISO), legal_due (only when § 193 moves it later), earliest (the first
day the step is possible), start_from (a tip, not law), basis (which part of the rule applied). Every value is
None when the dates it needs are missing: the card then says what to check instead of guessing.
"""
import calendar
from datetime import date, timedelta
from typing import Callable, Dict, Optional

from app.services import date_math
from app.services.action_cards import holidays_de


def _iso(day: Optional[date]) -> Optional[str]:
    return day.isoformat() if day else None


def _result(due=None, legal_due=None, earliest=None, start_from=None, basis=None, last_day=None) -> Dict:
    """last_day: the last day that still counts, when it is later than due for a reason other than § 193 (the card
    says "today is the last day" on it, never "passed")."""
    return {"due": _iso(due), "legal_due": _iso(legal_due) if legal_due and legal_due != due else None,
            "earliest": _iso(earliest), "start_from": _iso(start_from), "basis": basis,
            "last_day": _iso(last_day) if last_day and last_day != due else None}


def job_seeking(end: Optional[date] = None, known: Optional[date] = None, land: Optional[str] = None, **_) -> Dict:
    """§ 38 Abs. 1 SGB III: at the latest three months before the job ends; when the end is known later than that,
    within three days of knowing it (the day of knowing not counted). § 26 Abs. 3 SGB X: the last of the three days on
    a weekend or holiday moves to the next working day (legal_due); due stays the earlier day. The three months are
    counted back from the end: whether such a day moves at all is open, so no later day is shown for it."""
    if not end:
        return _result()
    three_months = date_math.add_months(end, -3)
    if known is None or known <= three_months:
        due, basis = three_months, "three_months"
    else:
        due, basis = date_math.add_days(known, 3), "three_days"
    moved = holidays_de.next_working_day(due, land)
    if basis == "three_days":
        return _result(due=due, legal_due=moved, basis=basis)
    # counted back: the moved day is not shown, but until it the card says "today is the last day", never "passed"
    return _result(due=due, last_day=moved, basis=basis)


def unemployment(end: Optional[date] = None, **_) -> Dict:
    """§§ 137, 141 Abs. 1 SGB III: registered as unemployed at the latest on the first day without work (the day after
    the job ends); allowed from three months before (§ 141 Abs. 1). § 323 Abs. 1: this also applies for the money."""
    if not end:
        return _result()
    first_day = date_math.add_days(end, 1)
    return _result(due=first_day, earliest=date_math.add_months(first_day, -3), basis="first_day")


def withdrawal(start: Optional[date] = None, land: Optional[str] = None, **_) -> Dict:
    """§ 355 Abs. 2, § 356 Abs. 2 Nr. 1 BGB: 14 days from the contract (goods: from the day they arrived), the start day
    not counted; § 193 BGB: a last day on a Saturday, Sunday or holiday at the user's place moves to the next working
    day. due is the unmoved day (act by it), legal_due the moved one."""
    if not start:
        return _result()
    last = date_math.add_days(start, 14)
    return _result(due=last, legal_due=holidays_de.next_working_day(last, land), basis="fourteen_days")


def child_benefit(birth: Optional[date] = None, **_) -> Dict:
    """§ 66 Abs. 2 and § 70 Abs. 1 Satz 2 EStG: paid from the month of birth, back only for the six months before the
    month the application arrives. Every month is paid when it arrives by the end of the sixth month after birth."""
    if not birth:
        return _result()
    month = date_math.add_months(birth.replace(day=1), 6)
    return _result(due=month.replace(day=calendar.monthrange(month.year, month.month)[1]), basis="six_months")


def registration(moved_in: Optional[date] = None, **_) -> Dict:
    """§ 17 Abs. 1 BMG: within two weeks after moving in (§ 188 Abs. 2: the same weekday two weeks later)."""
    if not moved_in:
        return _result()
    return _result(due=date_math.add_days(moved_in, 14), basis="two_weeks")


def residence(expiry: Optional[date] = None, **_) -> Dict:
    """§ 81 Abs. 4 Satz 1 AufenthG: apply BEFORE the title runs out, then it counts as continuing. due is the day
    before the expiry date printed on the card; the expiry day itself is the last day (an application that day is
    still before the end of the title, owner's decision of 24 Dec 2026, confirmed by the agent review); start_from (three
    months before) is advice: offices need time."""
    if not expiry:
        return _result()
    return _result(due=expiry - timedelta(days=1), start_from=date_math.add_months(expiry, -3), basis="before_expiry",
                   last_day=expiry)


def benefit_renewal(period_end: Optional[date] = None, **_) -> Dict:
    """§ 37 Abs. 1, 2 and § 41 Abs. 3 SGB II: Grundsicherungsgeld only on application and not for time before it; apply for the
    next period by the last day of the current one."""
    if not period_end:
        return _result()
    return _result(due=period_end, basis="period_end")


def dismissal(letter_date: Optional[date] = None, received: Optional[date] = None, land: Optional[str] = None,
              **_) -> Dict:
    """§ 4 Satz 1 KSchG: a claim at the labour court within three weeks after the written notice arrived. Without the
    day of arrival the letter's own date is used: it can only be earlier. § 222 Abs. 2 ZPO and § 193 BGB: a
    last day on a weekend or holiday moves to the next working day (legal_due); due stays the earlier day."""
    start = received or letter_date
    if not start:
        return _result()
    due = date_math.add_days(start, 21)
    return _result(due=due, legal_due=holidays_de.next_working_day(due, land), basis="three_weeks")


def objection(letter_date: Optional[date] = None, received: Optional[date] = None, land: Optional[str] = None,
              **_) -> Dict:
    """§ 355 Abs. 1 AO (Einspruch) and § 84 Abs. 1 SGG (Widerspruch): one month after the decision was made known; a
    letter by post counts as made known on the fourth day after it was posted (§ 122 Abs. 2 Nr. 1 AO, § 37 Abs. 2
    SGB X). The month is counted from the date of the letter, which can only be earlier than the day it was posted;
    the day the letter arrived counts only when the letter has no date. § 108 Abs. 3 AO and § 64 Abs. 3 SGG: a last
    day on a weekend or holiday moves to the next working day (legal_due); due stays the earlier day."""
    start = letter_date or received
    if not start:
        return _result()
    due = date_math.add_months(start, 1)
    basis = "one_month" if letter_date else "one_month_received"
    return _result(due=due, legal_due=holidays_de.next_working_day(due, land), basis=basis)


def rent_consent(letter_date: Optional[date] = None, received: Optional[date] = None, land: Optional[str] = None,
                 **_) -> Dict:
    """§ 558b Abs. 2 Satz 1 BGB: the tenant may consent to a rent increase until the end of the second calendar month
    after the request arrived; only then may the landlord sue. Without the day it arrived the letter's own date is
    used: it can only be earlier. § 193 BGB: a last day on a weekend or holiday moves to the next working day."""
    start = received or letter_date
    if not start:
        return _result()
    month = date_math.add_months(start.replace(day=1), 2)
    due = month.replace(day=calendar.monthrange(month.year, month.month)[1])
    return _result(due=due, legal_due=holidays_de.next_working_day(due, land), basis="two_months")


def no_deadline(**_) -> Dict:
    """Cards whose law sets no date we can count (contract notice is in the contract; the rail claim period is unclear;
    the broadcasting-fee exemption reaches three years back)."""
    return _result()


RULES: Dict[str, Callable[..., Dict]] = {
    "job_seeking": job_seeking, "unemployment": unemployment, "withdrawal": withdrawal,
    "child_benefit": child_benefit, "registration": registration, "residence": residence,
    "benefit_renewal": benefit_renewal, "dismissal": dismissal, "objection": objection,
    "rent_consent": rent_consent, "none": no_deadline,
}
