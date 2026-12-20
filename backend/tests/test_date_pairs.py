"""A day written in two calendars that are not the same day: the program drops or marks the wrong one (services/date_pairs.py)."""
from datetime import date, datetime
from types import SimpleNamespace

from app.services import date_pairs as dp
from app.services import summary_check as sc
from app.services import summary_sections as sec

AZAR, DEY = "\u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5", "\u06f2\u06f0 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5"
DECEMBER = "\u06f2\u06f0 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6"
DAY = date(2026, 12, 20)


def test_a_wrong_gregorian_half_goes_and_a_persian_date_is_only_marked():
    assert dp.mend(f"x: {DEY} ({DECEMBER})", [DAY]) == f"x: {DEY} (?) ({DECEMBER})"
    assert dp.mend(f"x: {DECEMBER} (= {DEY}), y", [DAY]) == f"x: {DECEMBER} (= {DEY} (?)), y"
    assert dp.mend(f"x: {DEY} (?) ({DECEMBER})", [DAY]) == f"x: {DEY} (?) ({DECEMBER})"
    # the solar half is the known one (10 January 2027): the wrong Gregorian half goes
    assert dp.mend(f"x: {DEY} ({DECEMBER}), y", [date(2027, 1, 10)]) == f"x: {DEY}, y"


def test_a_right_pair_in_the_messages_decides():
    assert dp.mend(f"{DEY} ({DECEMBER})", [], [f"{AZAR} ({DECEMBER})"]) == f"{DEY} (?) ({DECEMBER})"


def test_nothing_to_go_by_marks_both_and_a_right_pair_stays():
    assert dp.mend(f"{DEY} ({DECEMBER})", []) == f"{DEY} (?) ({DECEMBER} (?))"
    assert dp.mend(f"{DEY} (?) ({DECEMBER} (?))", []) == f"{DEY} (?) ({DECEMBER} (?))"
    for line in (f"{AZAR} ({DECEMBER})", f"from {AZAR} to {DEY}", "20 December 2026 (21 December 2026)", "29 Azar 1405 (= Sunday, 20 December 2026)"):
        assert dp.mend(line, [DAY]) == line
    assert dp.mend("20 Dey 1405 (= Sunday, 20 December 2026)", [DAY]) == "20 Dey 1405 (?) (= Sunday, 20 December 2026)"


def test_the_date_of_the_chat_in_a_summary():
    at = datetime(2026, 12, 20, 9, 0)
    rows = [SimpleNamespace(role="user", content="\u067e\u06cc\u0634\u200c\u0641\u0627\u06a9\u062a\u0648\u0631 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633.", sources=None, created_at=at),
            SimpleNamespace(role="assistant", content=f"\u062a\u0627\u0631\u06cc\u062e: {DEY} ({DECEMBER})", sources=None, created_at=at)]
    out = sc.checked(f"DECISIONS AND AGREEMENTS:\n- \u062a\u0627\u0631\u06cc\u062e: {DEY} ({DECEMBER})", "", sc.turns(rows), 8192)
    assert sec.read(out)["DECISIONS AND AGREEMENTS"] == [f"\u062a\u0627\u0631\u06cc\u062e: {DEY} (?) ({DECEMBER})"]


RAJAB, HIJRI = "\u0631\u062c\u0628", "\u0647\u0640"
DECEMBER_AR = "\u062f\u064a\u0633\u0645\u0628\u0631"


def test_a_lunar_date_is_never_touched():
    """Arabic and Turkish users write the lunar year, 1448 now. Its day differs by one from country to country."""
    lines = [f"12/7/{y} (21/12/2026)" for y in (1448, 1405)] + [
        "1448/7/12 (2026-12-21)", "2026-12-21 (1448-07-13)", "13.07.1448 (21.12.2026)", "5/9/1405 (25 May 1985)",
        "\u0661\u0664\u0664\u0668/\u0667/\u0661\u0663 (\u0662\u0661 " + DECEMBER_AR + " \u0662\u0660\u0662\u0666)",
        "12 Recep 1448 (21 Aral\u0131k 2026)", "21 Aral\u0131k 2026 (13 Recep 1448)", "13 Rajab 1448 (21 December 2026)"]
    for day in (11, 12, 13, 14):
        lines += [f"{day} {RAJAB} 1448 (21 {DECEMBER_AR} 2026)", f"21 {DECEMBER_AR} 2026 ({day} {RAJAB} 1448 {HIJRI})",
                  f"{day} {RAJAB} 1448 {HIJRI} (\u0627\u0644\u0645\u0648\u0627\u0641\u0642 21 {DECEMBER_AR} 2026)"]
    for line in lines + [f"{AZAR} (11 {RAJAB} 1448)"]:
        for known in ([], [date(2026, 12, 21)], [date(2026, 12, 20)], [date(1985, 5, 25)]):
            assert dp.mend(line, known, [line]) == line
