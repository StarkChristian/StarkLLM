"""What the phone keeps when it syncs, so its reminders come while the computer is off (docs/design/proactive.md, 7.3):
the open deadlines of the next 30 days with the days to remind, and the day each hint starts. Read only."""
from datetime import timedelta

from app.services.brief_service import DEFAULT_REMIND, PHONE_FIELDS, ahead as brief_ahead
from app.services.hints_service import MAX_SHOWN, ahead
from test_deadlines import TODAY, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user
from test_hints import BILL_LATER, BILL_SOON, _contract, _entry

AHEAD = "/api/v1/brief/ahead"
T = TODAY.isoformat()


def _iso(days):
    return (TODAY + timedelta(days=days)).isoformat()


def _starts(found):
    return [(h["in_days"], h["kind"], h["stage"]) for h in found]


def _notice(days, key="ws:1:n:deadline", **extra):
    return _entry(key=key, days=days, notice={"count": 30}, **extra)


def test_a_hint_is_listed_on_the_first_day_of_each_stage():
    assert _starts(ahead([_notice(40)], {}, 30)) == [(10, "notice_ahead", 30), (26, "notice_ahead", 14)]
    assert _starts(ahead([_notice(20)], {}, 30)) == [(0, "notice_ahead", 30), (6, "notice_ahead", 14),
                                                     (17, "notice_ahead", 3), (21, "overdue", 0)], \
        "the stage it is in now starts today; a date not done becomes overdue the day after"
    assert ahead([_notice(80)], {}, 30) == [], "no stage reached within the days"


def test_an_entry_carries_no_names_or_amounts():
    h = ahead([_entry(key="ws:1:p:deadline", days=2, amount="96,00 EUR", sender="Stadtwerke", title="Mahnung")], {}, 30)[0]
    assert set(h) == {"in_days", "key", "kind", "stage", "deadline_key", "date", "action"}
    assert "Stadtwerke" not in str(h) and "96" not in str(h["key"])


def test_not_now_hides_only_its_stage_and_not_for_this_letter_hides_all():
    key = "ws:1:n:deadline"
    later = {("notice_ahead", key): {"state": "later", "stage": 30}}
    assert _starts(ahead([_notice(20)], later, 30))[0] == (6, "notice_ahead", 14)
    assert ahead([_notice(20)], {("*", key): {"state": "never", "stage": None}}, 30) == []


def test_done_incoming_and_scam_letters():
    assert ahead([_notice(20, done=True), _entry(days=2, amount="5 EUR", incoming=True)], {}, 30) == []
    assert ahead([_notice(20, suspicious=True)], {}, 30)[0]["action"] is None
    assert ahead([_notice(20)], {}, 30)[0]["action"] == "cancel"


def test_at_most_three_start_on_one_day_the_nearest_first():
    bills = [_entry(key=f"ws:1:b{i}:deadline", days=i % 3, amount="5 EUR", filename=f"{i}.pdf") for i in range(5)]
    today = [h for h in ahead(bills, {}, 30) if h["in_days"] == 0]
    assert len(today) == MAX_SHOWN
    assert [h["date"] for h in today] == sorted(h["date"] for h in today)


def test_the_phone_gets_the_days_to_remind_and_the_fields_it_reads():
    mine = _entry(key="ws:1:a:deadline", days=10, amount="5 EUR", reminders=[7, 1], text="Bitte überweisen Sie")
    plain = _entry(key="ws:1:b:deadline", days=2)
    got = brief_ahead([mine, plain], True, {}, T)
    assert got["today"] == T and got["until"] == _iso(30) and got["days"] == 30
    a, b = sorted(got["deadlines"], key=lambda d: d["key"])
    assert a["remind_on"] == [_iso(3), _iso(9)]
    assert b["remind_on"] == [_iso(2)], \
        f"the default {DEFAULT_REMIND}: 3 days before already passed, on the day is left"
    assert set(a) == set(PHONE_FIELDS) | {"remind_on"} and "überweisen" not in str(got), "no letter text"
    assert all(h["on"] == _iso(h["in_days"]) for h in got["hints"])


def test_the_window_keeps_what_has_a_hint_in_it_and_hints_off_lists_none():
    far, later = _notice(40, key="ws:1:far:deadline"), _entry(key="ws:1:late:deadline", days=50)
    got = brief_ahead([far, later, _entry(key="ws:1:done:deadline", days=3, done=True)], True, {}, T)
    assert [d["key"] for d in got["deadlines"]] == ["ws:1:far:deadline"], "a hint in 10 days, the deadline in 40"
    off = brief_ahead([far, _entry(key="ws:1:soon:deadline", days=5)], False, {}, T)
    assert off["hints"] == [] and off["hints_on"] is False
    assert [d["key"] for d in off["deadlines"]] == ["ws:1:soon:deadline"]


def test_api_the_next_30_days_of_the_letters(tmp_path):
    ids, headers, _ = _user(tmp_path, [("contract.pdf", _contract(20)), ("Stadtwerke.pdf", BILL_SOON),
                                       ("Steuer.pdf", BILL_LATER)])
    try:
        r = client.get(AHEAD, headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert {d["filename"] for d in body["deadlines"]} == {"contract.pdf", "Stadtwerke.pdf", "Steuer.pdf"}
        starts = {(h["kind"], h["stage"], h["in_days"]) for h in body["hints"]}
        assert {("payment_ahead", 3, 0), ("payment_ahead", 3, 27), ("notice_ahead", 30, 0), ("notice_ahead", 14, 6),
                ("overdue", 0, 3)} <= starts
        assert "überweisen" not in r.text and "Kundennummer" not in r.text, "no letter text leaves for the phone"
        assert client.get(AHEAD, params={"days": 7}, headers=headers).json()["until"] == _iso(7)
        assert client.get(AHEAD, params={"days": 400}, headers=headers).status_code == 422
        assert client.get(AHEAD, params={"workspace_id": ids[1] + 999}, headers=headers).json()["deadlines"] == []
        client.put("/api/v1/hints/settings", json={"on": False}, headers=headers)
        assert client.get(AHEAD, headers=headers).json()["hints"] == []
        assert client.get(AHEAD).status_code == 401
    finally:
        _drop(ids)
