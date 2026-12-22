"""The date of "tomorrow" in a chat's running summary (services/relative_days.py)."""
from datetime import date

import pytest

from app.services import relative_days as rd
from app.services import summary_check as sc
from app.services import summary_sections as sec
from tests.test_long_chat_rounds import chat, forgetful, use_model  # noqa: F401

DAY = date(2026, 12, 19)


@pytest.mark.parametrize("text, want", [
    ("The dentist is tomorrow at 9:30.", "tomorrow (2026-12-20)"),
    ("We meet the day after tomorrow.", "day after tomorrow (2026-12-21)"),
    ("She called yesterday.", "yesterday (2026-12-18)"),
    ("Der Termin ist morgen um 9 Uhr.", "morgen (2026-12-20)"),
    ("\u00dcbermorgen kommt der Maler.", "\u00dcbermorgen (2026-12-21)"),
    ("Le rendez-vous est apr\u00e8s-demain.", "demain (2026-12-21)"),
    ("La cita es ma\u00f1ana a las 9.", "ma\u00f1ana (2026-12-20)"),
    ("La cita es pasado ma\u00f1ana.", "pasado ma\u00f1ana (2026-12-21)"),
    ("L'appuntamento \u00e8 domani.", "domani (2026-12-20)"),
    ("Randevu yar\u0131n saat 9'da.", "yar\u0131n (2026-12-20)"),
    ("\u6211\u660e\u5929\u53bb\u770b\u533b\u751f\u3002", "\u660e\u5929 (2026-12-20)"),
    ("\u660e\u5f8c\u65e5\u306b\u6b6f\u533b\u8005\u3078\u884c\u304d\u307e\u3059\u3002", "\u660e\u5f8c\u65e5 (2026-12-21)"),
    ("\u0645\u0648\u0639\u062f\u064a \u063a\u062f\u0627 \u0641\u064a \u0627\u0644\u062a\u0627\u0633\u0639\u0629.", "\u063a\u062f\u0627 (2026-12-20)"),
    ("\u0641\u0631\u062f\u0627 \u0646\u0648\u0628\u062a \u062f\u06a9\u062a\u0631 \u062f\u0627\u0631\u0645.", "\u0641\u0631\u062f\u0627 (2026-12-20)"),
    ("\u067e\u0633\u200c\u0641\u0631\u062f\u0627 \u0645\u06cc\u200c\u0622\u06cc\u062f.", "\u0641\u0631\u062f\u0627 (2026-12-21)"),
])
def test_the_date_stands_behind_the_word(text, want):
    assert want in rd.dated(text, DAY)


@pytest.mark.parametrize("text", [
    "Guten Morgen!", "Ich arbeite am Morgen.", "Trabajo por la ma\u00f1ana.", "Buenos d\u00edas, esta ma\u00f1ana llueve.",
    "I paid it today, 8 March 2027.", "Is the letter hier richtig, und bitte kurz?", "What does this mean?\nPlease come tomorrow.",
    "\u0645\u0631\u062a\u064a\u0646 \u0641\u064a \u0627\u0644\u064a\u0648\u0645."])
def test_nothing_is_written_where_no_day_is_meant_or_known(text):
    assert rd.dated(text, DAY) == text


def test_a_summary_that_lost_the_date_gets_it_back():
    said = [sc.Turn(rd.dated("My dentist appointment is tomorrow at 9:30.", DAY), True), sc.Turn("ok", False)]
    facts = sec.read(sc.checked(f"{sec.FACTS}:\n- dentist appointment tomorrow at 9:30", "", said, 8192))[sec.FACTS]
    assert facts == ["dentist appointment tomorrow (2026-12-20) at 9:30"]
    # and "today" alone is no fact of the user
    said = [sc.Turn(rd.dated("Today I am tired.", DAY), True), sc.Turn("ok", False)]
    assert not sec.read(sc.checked(f"{sec.FACTS}:\n- none", "", said, 8192))[sec.FACTS]


def test_in_a_chat_of_yesterday(chat, monkeypatch):  # noqa: F811
    """The messages of the fixture are one day old: their "tomorrow" is today."""
    from app.services import chat_compaction as cc
    from tests.test_long_chat_rounds import stored
    from datetime import datetime, timedelta
    chat_id, say = chat
    calls = use_model(monkeypatch, forgetful)
    say("The dentist is tomorrow.")
    [say("Go on.") for _ in range(4)]
    assert cc.compact(chat_id, "m")["ok"]
    day = (datetime.now() - timedelta(days=1)).date() + timedelta(days=1)
    assert f"tomorrow ({day.isoformat()})" in calls[0] and f"tomorrow ({day.isoformat()})" in stored(chat_id)[0]
