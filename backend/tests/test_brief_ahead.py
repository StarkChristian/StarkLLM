"""What the phone keeps when it syncs, so its reminders come while the computer is off (docs/design/proactive.md, 7.3):
the open deadlines of the next 30 days with the days to remind, and the day each hint starts. Read only."""
import json
from datetime import date, timedelta

from app.services import deadline_ids
from app.services.brief_service import DEFAULT_REMIND, PHONE_FIELDS, ahead as brief_ahead
from app.services.hints_service import MAX_SHOWN, ahead, hints, working_days_left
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


def _last_start(days, friday_off=False):
    """The day (from today) the last stage starts for a date `days` ahead: 3 calendar days or 3 working days before."""
    due = TODAY + timedelta(days=days)
    return next(k for k in range(days + 1)
                if days - k <= 3 or working_days_left(TODAY + timedelta(days=k), due, friday_off) <= 3)


def test_a_hint_is_listed_on_the_first_day_of_each_stage():
    assert _starts(ahead([_notice(40)], {}, 30)) == [(10, "notice_ahead", 30), (26, "notice_ahead", 14)]
    assert _starts(ahead([_notice(20)], {}, 30, friday_off=False)) == [
        (0, "notice_ahead", 30), (6, "notice_ahead", 14), (_last_start(20), "notice_ahead", 3), (21, "overdue", 0)], \
        "the stage it is in now starts today; a date not done becomes overdue the day after"
    assert ahead([_notice(80)], {}, 30) == [], "no stage reached within the days"


def _bill(due: str, today: str, **extra):
    """A bill on a fixed date as the deadline list gives it on a fixed day (the weekdays and holidays are known)."""
    key = f"ws:1:{due}:payment"
    return {"key": key, "keys": [key], "kind": "payment", "date": due,
            "days": (date.fromisoformat(due) - date.fromisoformat(today)).days, "scope": "ws", "document_id": 1,
            "workspace_id": 1, "filename": "bill.pdf", "sources": [], "done": False, **extra}


def test_the_last_stage_counts_working_days_as_the_hints_do():
    # 31 March 2027, a Wednesday after Easter: Good Friday to Easter Monday are days off, so the 3 working days left
    # start on Wednesday 24 March (7 days before), not on Sunday 28 March (3 days before)
    easter = _bill("2027-03-31", "2027-03-21")
    assert _starts(ahead([easter], {}, 30, friday_off=False)) == [(3, "payment_ahead", 3), (11, "overdue", 0)]
    shown = [k for k in range(11) if hints([{**easter, "days": 10 - k}], {}, friday_off=False)["hints"]]
    assert shown[0] == 3, "the phone reminds on the day the computer shows the hint"
    # Saturday 16 January 2027: with Friday off the 3 working days start on Tuesday 12, without on Wednesday 13
    saturday = _bill("2027-01-16", "2027-01-02")
    assert _starts(ahead([saturday], {}, 30, friday_off=True))[0] == (10, "payment_ahead", 3)
    assert _starts(ahead([saturday], {}, 30, friday_off=False))[0] == (11, "payment_ahead", 3)
    assert _starts(ahead([_bill("2027-01-16", "2027-01-02", text="\u062a\u0627 \u06f1\u06f4\u06f0\u06f5")],
                         {}, 30, friday_off=False))[0] == (10, "payment_ahead", 3), "a date line in Arabic script"


def test_the_app_language_decides_friday_for_the_phone_too(monkeypatch):
    from app.core import ui_language
    saturday = _bill("2027-01-16", "2027-01-02")
    for language, first in (("fa", 10), ("de", 11)):
        monkeypatch.setattr(ui_language, "saved", lambda language=language: language)
        assert ahead([saturday], {}, 30)[0]["in_days"] == first, language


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


# what a deadline may never carry to the phone: amounts, names, file names, letter text, the key that holds the amount
SECRETS = ("96,00", "96.00", "EUR", "412,00", "412.00", "Stadtwerke", "Harbour", "Finanzamt", "Steuer", ".pdf",
           "überweisen", "Kundennummer", "ws:")


def test_an_opaque_id_is_stable_per_account_and_leads_back_to_its_key():
    key, older = "ws:3:2027-01-03:deadline:96.00EUR", "ws:4:2027-01-03:deadline"
    a = deadline_ids.opaque(7, key)
    assert a == deadline_ids.opaque(7, key) and deadline_ids.is_opaque(a) and len(a) == 34
    assert a != deadline_ids.opaque(8, key), "another account, another id"
    assert "96" not in a.split(":")[0] and "EUR" not in a and "ws" not in a
    entries = [{"key": key, "keys": [key, older]}]
    assert deadline_ids.internal(7, a, entries) == key
    assert deadline_ids.internal(7, deadline_ids.opaque(7, older), entries) == older
    assert deadline_ids.internal(8, a, entries) == a, "the id of another account leads nowhere"
    assert deadline_ids.internal(7, key, entries) == key, "a key stays a key"


def test_no_amount_name_or_key_reaches_the_phone():
    bill = _entry(key="ws:1:2027-01-03:deadline:96.00EUR", days=2, amount="96,00 EUR", sender="Stadtwerke Rheinstadt",
                  title="Stadtwerke Mahnung", filename="Stadtwerke.pdf", text="Bitte überweisen Sie 96,00 EUR")
    bill["keys"] = [bill["key"]]
    notice = _notice(20, sender="Harbour Services", filename="Harbour.pdf", title="Harbour contract")
    got = brief_ahead([bill, notice], True, {}, T, ids=lambda k: deadline_ids.opaque(7, k))
    text = json.dumps(got, ensure_ascii=False)
    assert not [w for w in SECRETS if w in text], text
    assert all(deadline_ids.is_opaque(d["key"]) for d in got["deadlines"])
    assert all(deadline_ids.is_opaque(h["deadline_key"]) and h["key"].endswith(h["deadline_key"]) for h in got["hints"])
    assert {h["deadline_key"] for h in got["hints"]} <= {d["key"] for d in got["deadlines"]}, "a hint joins its deadline"


def test_api_the_next_30_days_of_the_letters(tmp_path, monkeypatch):
    from app.core import ui_language
    monkeypatch.setattr(ui_language, "saved", lambda: "de")
    ids, headers, _ = _user(tmp_path, [("contract.pdf", _contract(20)), ("Stadtwerke.pdf", BILL_SOON),
                                       ("Steuer.pdf", BILL_LATER)])
    try:
        r = client.get(AHEAD, headers=headers)
        assert r.status_code == 200
        body = r.json()
        assert {_iso(2), _iso(20), _iso(30)} <= {d["date"] for d in body["deadlines"]}
        assert not [w for w in SECRETS if w in r.text], r.text
        starts = {(h["kind"], h["stage"], h["in_days"]) for h in body["hints"]}
        assert {("payment_ahead", 3, 0), ("payment_ahead", 3, _last_start(30)), ("notice_ahead", 30, 0), ("notice_ahead", 14, 6),
                ("overdue", 0, 3)} <= starts
        # "mark done" on the phone sends the id it has; the computer finds the deadline behind it
        bill = next(d for d in body["deadlines"] if d["date"] == _iso(2))
        done = lambda key, on=True: client.put("/api/v1/dashboard/deadlines/done", json={"key": key, "done": on}, headers=headers)
        assert done(bill["key"]).status_code == 200
        assert bill["key"] not in {d["key"] for d in client.get(AHEAD, headers=headers).json()["deadlines"]}
        listed = client.get("/api/v1/dashboard/deadlines", headers=headers).json()["deadlines"]
        own = next(d for d in listed if d["date"] == _iso(2))
        assert own["done"] is True
        assert done(own["key"], False).status_code == 200, "the key of the computer's own list still works"
        assert bill["key"] in {d["key"] for d in client.get(AHEAD, headers=headers).json()["deadlines"]}
        assert done("d:" + "0" * 32).status_code == 422, "an id of no deadline is refused"
        assert client.get(AHEAD, params={"days": 7}, headers=headers).json()["until"] == _iso(7)
        assert client.get(AHEAD, params={"days": 400}, headers=headers).status_code == 422
        assert client.get(AHEAD, params={"workspace_id": ids[1] + 999}, headers=headers).json()["deadlines"] == []
        client.put("/api/v1/hints/settings", json={"on": False}, headers=headers)
        assert client.get(AHEAD, headers=headers).json()["hints"] == []
        assert client.get(AHEAD).status_code == 401
    finally:
        _drop(ids)
