"""A day an answer writes in two calendars that are two different days (services/user_dates.py, date_pairs.py)."""
from datetime import date

import pytest

from app.services import weekday_fix
from app.services.user_dates import UserDates

TODAY = date(2026, 12, 20)
DAY = "\u06f2\u06f9 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f4"                # 19 May 2025
SAID = f"\u0628\u0628\u062e\u0634\u06cc\u062f: \u062a\u0627\u0631\u06cc\u062e \u0631\u0633\u06cc\u062f {DAY} \u0627\u0633\u062a."
WRONG = "\u06f2\u06f6 \u0698\u0627\u0646\u0648\u06cc\u0647 \u06f2\u06f0\u06f2\u06f5"
RIGHT = "\u06f1\u06f9 \u0645\u0647 \u06f2\u06f0\u06f2\u06f5"


def answer(text, said=SAID, sources="", code="fa"):
    """The answer as the chat gives it out, in small pieces and in one."""
    class Plain:
        def feed(self, chunk):
            return chunk

        def finish(self):
            return ""
    mine = UserDates([said], [said, sources], code, sources)
    stream = weekday_fix.wrap(Plain(), TODAY, code, said, mine=mine)
    pieces = "".join(stream.feed(text[i:i + 5]) for i in range(0, len(text), 5)) + stream.finish()
    whole = weekday_fix.fix(text, TODAY, code, said, mine=UserDates([said], [said, sources], code, sources))
    assert pieces == whole
    return whole


def test_the_wrong_gregorian_day_beside_the_date_of_the_user_goes():
    for wrong in (WRONG, f"= {WRONG}", "= 26 May 2025"):
        assert answer(f"\u0631\u0633\u06cc\u062f \u0645\u06cc\u0632 \u0628\u0647 \u062a\u0627\u0631\u06cc\u062e {DAY} ({wrong}) \u0635\u0627\u062f\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a.") == f"\u0631\u0633\u06cc\u062f \u0645\u06cc\u0632 \u0628\u0647 \u062a\u0627\u0631\u06cc\u062e {DAY} \u0635\u0627\u062f\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a."
    assert answer(f"**{DAY}** ({WRONG})") == f"**{DAY}**"
    assert answer(f"\u0628\u0647 \u062a\u0627\u0631\u06cc\u062e **{DAY} (= {WRONG})** \u0635\u0627\u062f\u0631 \u0634\u062f.") == f"\u0628\u0647 \u062a\u0627\u0631\u06cc\u062e **{DAY}** \u0635\u0627\u062f\u0631 \u0634\u062f."
    assert answer(f"**{WRONG}** ({DAY})") == f"**{DAY}**"


def test_the_date_of_a_document_counts_too():
    assert answer(f"The receipt of {DAY} ({WRONG}) is enclosed.", "Write the objection.", f"The receipt: {DAY}.", "en") == (
        f"The receipt of {DAY} is enclosed.")


def test_the_persian_half_beside_the_gregorian_day_of_the_user_is_put_right():
    """The Gregorian date stays; the Persian one becomes the same day (test_fa_answer_solar_half.py)."""
    said = f"\u0627\u0645\u0631\u0648\u0632 {RIGHT} \u0627\u0633\u062a."
    assert answer(f"\u0631\u0633\u06cc\u062f \u06f2\u06f0 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 ({RIGHT}) \u0627\u0633\u062a.", said) == (
        f"\u0631\u0633\u06cc\u062f {DAY} ({RIGHT}) \u0627\u0633\u062a.")


@pytest.mark.parametrize("text, said", [
    (f"\u0631\u0633\u06cc\u062f {DAY} ({RIGHT}) \u0627\u0633\u062a.", SAID),                     # right
    (f"\u0631\u0633\u06cc\u062f {DAY} ({WRONG}) \u0627\u0633\u062a.", "\u0627\u0639\u062a\u0631\u0627\u0636 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633."),        # nothing says which half is right
    (f"\u0627\u0632 {DAY} \u062a\u0627 {WRONG} \u0628\u0627\u0632 \u0627\u0633\u062a.", SAID),                  # two days, not one
    ("\u0627\u0644\u0645\u0648\u0639\u062f 13 \u0631\u062c\u0628 1448 (21 \u062f\u064a\u0633\u0645\u0628\u0631 2026).", "\u0627\u0644\u0645\u0648\u0639\u062f 21 \u062f\u064a\u0633\u0645\u0628\u0631 2026."),
    ("13.07.1448 (21.12.2026)", "21.12.2026"),
])
def test_everything_else_stays(text, said):
    assert answer(text, said) == text
