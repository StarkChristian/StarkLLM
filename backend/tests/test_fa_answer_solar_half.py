"""A Persian answer writes a day in both calendars, "15 January 2027 (15 Bahman 1405)": when the Gregorian day is one of
the documents, of the user's own text or one the program worked out for this turn (DATE FACTS), the Solar
Hijri half is put right and the Gregorian one stays
(services/date_pairs.py, user_dates.py). Mac, 2.9.0-beta.1, qwen3:8b: an invoice "bis zum 15.01.2027" was answered with
15 Bahman 1405, twenty days after the right 25 Dey 1405. Arabic script as escapes (docs/RULES.md, R2)."""
from datetime import date

from app.services import weekday_calendar, weekday_fix
from app.services.user_dates import UserDates

TODAY = date(2027, 1, 10)
INVOICE = "Rechnung Nr. 4711\nBitte zahlen Sie 245,80 EUR bis zum 15.01.2027.\n"
LETTER = ("Beispielstadt, 15.01.2027\nMahnung\nBitte zahlen Sie 245,80 EUR innerhalb von 20 Tagen ab dem Datum dieses "
          "Schreibens.\n")
ASK = ("\u0686\u0647 \u0645\u0628\u0644\u063a\u06cc \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a "
       "\u06a9\u0646\u0645 \u0648 \u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc\u061f")
UNTIL = "\u062a\u0627"                                   # "until"
JAN, FEB = "\u0698\u0627\u0646\u0648\u06cc\u0647", "\u0641\u0648\u0631\u06cc\u0647"
DEY, BAHMAN = "\u062f\u06cc", "\u0628\u0647\u0645\u0646"
JADI = "\u062c\u062f\u06cc"                                # the Afghan name of the tenth month
IS = "\u0627\u0633\u062a."
FA = str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")


def answer(text, sources="", said=ASK, prompt=""):
    """The answer as the chat gives it out, in small pieces and in one; prompt: the system prompt the model read."""
    class Plain:
        def feed(self, chunk):
            return chunk

        def finish(self):
            return ""

    def mine():
        return UserDates([said], [prompt, said, sources], "fa", sources)
    stream = weekday_fix.wrap(Plain(), TODAY, "fa", said, mine=mine())
    pieces = "".join(stream.feed(text[i:i + 5]) for i in range(0, len(text), 5)) + stream.finish()
    whole = weekday_fix.fix(text, TODAY, "fa", said, mine=mine())
    assert pieces == whole
    return whole


def test_the_solar_half_beside_the_day_of_the_invoice_is_put_right():
    wrong = f"245,80 EUR {UNTIL} 15 {JAN} 2027 (15 {BAHMAN} 1405) {IS}"
    assert answer(wrong, INVOICE) == f"245,80 EUR {UNTIL} 15 {JAN} 2027 (25 {DEY} 1405) {IS}"
    # in Persian figures, and with the Solar half first
    assert answer(f"{UNTIL} 15 {JAN} 2027 (15 {BAHMAN} 1405) {IS}".translate(FA), INVOICE) == (
        f"{UNTIL} 15 {JAN} 2027 (25 {DEY} 1405) {IS}".translate(FA))
    assert answer(f"{UNTIL} **15 {BAHMAN} 1405 (15 {JAN} 2027)** {IS}", INVOICE) == (
        f"{UNTIL} **25 {DEY} 1405 (15 {JAN} 2027)** {IS}")


def test_a_day_the_user_wrote_counts_too():
    said = f"\u0645\u0647\u0644\u062a \u0645\u0646 15.01.2027 \u0627\u0633\u062a. {ASK}"
    assert answer(f"{UNTIL} 15 {JAN} 2027 (15 {BAHMAN} 1405) {IS}", said=said) == f"{UNTIL} 15 {JAN} 2027 (25 {DEY} 1405) {IS}"


def test_a_right_pair_stays():
    for text in (f"{UNTIL} 15 {JAN} 2027 (25 {DEY} 1405) {IS}", f"{UNTIL} 25 {DEY} 1405 (= 15 {JAN} 2027) {IS}"):
        assert answer(text, INVOICE) == text


def test_without_a_gregorian_day_to_go_by_nothing_changes():
    # neither half is a day of the documents, the user or the prompt
    text = f"{UNTIL} 20 {JAN} 2027 (15 {BAHMAN} 1405) {IS}"
    assert answer(text, "Rechnung Nr. 4711\nBitte zahlen Sie 245,80 EUR.\n") == text
    # a Solar Hijri date alone
    assert answer(f"{UNTIL} 15 {BAHMAN} 1405 {IS}", INVOICE) == f"{UNTIL} 15 {BAHMAN} 1405 {IS}"


def test_a_gregorian_date_is_never_changed():
    """Neither half is a day of the documents or the user: the Gregorian date stays, also beside the DATE FACTS of the
    prompt."""
    prompt = weekday_calendar.prompt_part(TODAY, ASK, LETTER)
    text = f"{UNTIL} 15 {JAN} 2027 (15 {BAHMAN} 1405) {IS}"
    out = answer(text, "Rechnung Nr. 4711\nBitte zahlen Sie 245,80 EUR.\n", prompt=prompt)
    assert f"15 {JAN} 2027" in out


def test_afghan_month_names_are_left_as_they_are():
    """The Afghan names of the months (Hamal ... Hut) are not read as Solar Hijri dates yet: such a pair stays."""
    text = f"{UNTIL} 15 {JAN} 2027 (15 {JADI} 1405) {IS}"
    assert answer(text, INVOICE) == text


def test_a_letter_with_a_period_of_20_days():
    """"within 20 days of the letter": the day of the letter is in the document, the last day (4 February 2027) in the
    DATE FACTS of this turn; both get their true Solar half."""
    prompt = weekday_calendar.prompt_part(TODAY, ASK, LETTER)
    assert f"15 {BAHMAN} 1405 (= Thursday, 4 February 2027)" in prompt
    assert answer(f"\u0646\u0627\u0645\u0647 15 {JAN} 2027 (15 {BAHMAN} 1405) {IS}", LETTER, prompt=prompt) == (
        f"\u0646\u0627\u0645\u0647 15 {JAN} 2027 (25 {DEY} 1405) {IS}")
    assert answer(f"{UNTIL} 4 {FEB} 2027 (5 {BAHMAN} 1405) {IS}", LETTER, prompt=prompt) == (
        f"{UNTIL} 4 {FEB} 2027 (15 {BAHMAN} 1405) {IS}")
    assert answer(f"{UNTIL} 4 {FEB} 2027 (15 {BAHMAN} 1405) {IS}", LETTER, prompt=prompt) == f"{UNTIL} 4 {FEB} 2027 (15 {BAHMAN} 1405) {IS}"


def test_a_day_of_another_turn_is_no_day_to_go_by():
    """Without the DATE FACTS of this turn the last day of the period is no day to go by: the pair stays."""
    text = f"{UNTIL} 4 {FEB} 2027 (5 {BAHMAN} 1405) {IS}"
    assert answer(text, LETTER) == text


def test_a_worked_out_solar_day_never_takes_the_gregorian_date_away():
    """The Solar half is the last day of the DATE FACTS, the Gregorian half a day of nothing: both stay."""
    prompt = weekday_calendar.prompt_part(TODAY, ASK, LETTER)
    text = f"{UNTIL} 20 {JAN} 2027 (15 {BAHMAN} 1405) {IS}"
    assert answer(text, LETTER, prompt=prompt) == text


def test_the_sums_of_the_date_tool_count_too():
    line = "- within 20 days of Friday, 15 January 2027 (2027-01-15): the last day is Thursday, 4 February 2027 (2027-02-04)."
    assert answer(f"{UNTIL} 4 {FEB} 2027 (5 {BAHMAN} 1405) {IS}", LETTER, prompt=line) == (
        f"{UNTIL} 4 {FEB} 2027 (15 {BAHMAN} 1405) {IS}")
