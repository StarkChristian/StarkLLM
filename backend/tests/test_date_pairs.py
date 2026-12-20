"""A day written in two calendars that are not the same day is put right by the program (services/date_pairs.py)."""
from datetime import date, datetime
from types import SimpleNamespace

from app.services import date_pairs as dp
from app.services import summary_check as sc
from app.services import summary_sections as sec

AZAR, DEY = "\u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5", "\u06f2\u06f0 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5"
DECEMBER = "\u06f2\u06f0 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6"
DAY = date(2026, 12, 20)


def test_the_half_that_is_known_puts_the_other_one_right():
    assert dp.mend(f"x: {DEY} ({DECEMBER})", [DAY]) == f"x: {AZAR} ({DECEMBER})"
    assert dp.mend(f"x: {DECEMBER} (= {DEY}), y", [DAY]) == f"x: {DECEMBER} (= {AZAR}), y"
    # the solar half is the known one (10 January 2027): the wrong Gregorian half goes
    assert dp.mend(f"x: {DEY} ({DECEMBER}), y", [date(2027, 1, 10)]) == f"x: {DEY}, y"


def test_a_right_pair_in_the_messages_decides():
    assert dp.mend(f"{DEY} ({DECEMBER})", [], [f"{AZAR} ({DECEMBER})"]) == f"{AZAR} ({DECEMBER})"


def test_nothing_to_go_by_marks_both_and_a_right_pair_stays():
    assert dp.mend(f"{DEY} ({DECEMBER})", []) == f"{DEY} (?) ({DECEMBER} (?))"
    assert dp.mend(f"{DEY} (?) ({DECEMBER} (?))", []) == f"{DEY} (?) ({DECEMBER} (?))"
    for line in (f"{AZAR} ({DECEMBER})", f"from {AZAR} to {DEY}", "20 December 2026 (21 December 2026)", "29 Azar 1405 (= Sunday, 20 December 2026)"):
        assert dp.mend(line, [DAY]) == line
    assert dp.mend("20 Dey 1405 (= Sunday, 20 December 2026)", [DAY]).endswith("1405 (= Sunday, 20 December 2026)")


def test_the_date_of_the_chat_in_a_summary():
    at = datetime(2026, 12, 20, 9, 0)
    rows = [SimpleNamespace(role="user", content="\u067e\u06cc\u0634\u200c\u0641\u0627\u06a9\u062a\u0648\u0631 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633.", sources=None, created_at=at),
            SimpleNamespace(role="assistant", content=f"\u062a\u0627\u0631\u06cc\u062e: {DEY} ({DECEMBER})", sources=None, created_at=at)]
    out = sc.checked(f"DECISIONS AND AGREEMENTS:\n- \u062a\u0627\u0631\u06cc\u062e: {DEY} ({DECEMBER})", "", sc.turns(rows), 8192)
    assert sec.read(out)["DECISIONS AND AGREEMENTS"] == [f"\u062a\u0627\u0631\u06cc\u062e: {AZAR} ({DECEMBER})"]
