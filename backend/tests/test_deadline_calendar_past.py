"""The calendar's look back (docs/design/proactive.md, 3.2): /deadlines?past_days=N keeps passed deadlines up to N days
old, marked past, with their done marks; without the parameter the list and its counts are the same as before."""
from types import SimpleNamespace

from app.services.deadlines_service import MAX_PAST_DAYS, add_reminders, build_deadlines, summary
from test_deadlines import API, BILL, OLD, _deadlines, _doc, client
from test_deadlines import _server_today_is_the_letters_today  # noqa: F401  (autouse: the server's today is the letters' today)
from test_document_inbox import _drop, _user

TODAY = "2026-11-15"


def _inbox(*docs):
    return {"documents": list(docs)}


def test_without_past_days_a_seen_passed_deadline_is_left_out_as_before():
    inbox = _inbox(_doc(1, "old.pdf", "2026-11-05", added="1", status="done"), _doc(2, "new.pdf", "2026-12-01", added="2",
                                                                                   refs=("R-2",), case="other"))
    assert [d["filename"] for d in build_deadlines(inbox, TODAY)] == ["new.pdf"]
    assert [d["filename"] for d in build_deadlines(inbox, TODAY, 0)] == ["new.pdf"]
    assert all("past" not in d for d in build_deadlines(inbox, TODAY)), "the list without the look back is unchanged"


def test_past_days_keeps_passed_deadlines_up_to_that_age_marked_past():
    inbox = _inbox(_doc(1, "ten.pdf", "2026-11-05", added="1", status="done"),
                   _doc(2, "forty.pdf", "2026-10-06", added="2", status="done", refs=("R-2",), case="other"))
    got = {d["filename"]: d for d in build_deadlines(inbox, TODAY, 10)}
    assert set(got) == {"ten.pdf"} and got["ten.pdf"]["past"] is True and got["ten.pdf"]["state"] == "overdue"
    assert {d["filename"] for d in build_deadlines(inbox, TODAY, 40)} == {"ten.pdf", "forty.pdf"}
    assert {d["filename"] for d in build_deadlines(inbox, TODAY, 9)} == set()


def test_past_days_is_kept_within_two_months():
    inbox = _inbox(_doc(1, "old.pdf", "2026-08-01", added="1", status="done"))
    assert MAX_PAST_DAYS == 62
    assert build_deadlines(inbox, TODAY, 1000) == [], "106 days is older than the limit, whatever is asked"
    assert build_deadlines(inbox, TODAY, -5) == []


def test_an_unseen_overdue_deadline_is_not_marked_past():
    inbox = _inbox(_doc(1, "new.pdf", "2026-11-10", added="1", status="new"))
    d = build_deadlines(inbox, TODAY, 30)[0]
    assert d["state"] == "overdue" and "past" not in d, "it is in the normal list and counted"


def test_past_entries_are_not_counted_and_ring_no_reminder():
    inbox = _inbox(_doc(1, "seen.pdf", "2026-11-10", added="1", status="done"),
                   _doc(2, "next.pdf", "2026-11-20", added="2", refs=("R-2",), case="other"))
    deadlines = build_deadlines(inbox, TODAY, 30)
    rows = [SimpleNamespace(scope="ws", document_id=1, due_date="2026-11-10", kind="deadline", days_before=3, acknowledged=False)]
    deadlines = add_reminders(deadlines, rows, TODAY)
    for d in deadlines:
        d["done"] = False
    seen = next(d for d in deadlines if d["filename"] == "seen.pdf")
    assert seen["reminders"] == [3] and seen["reminder_active"] is False
    assert summary(deadlines) == {"counts": {"overdue": 0, "today": 0, "soon": 1, "upcoming": 0, "done": 0}, "reminders_due": 0}


def test_summary_counts_done_and_open_as_before():
    deadlines = [{"state": "overdue", "done": False, "reminder_active": True},
                 {"state": "soon", "done": True, "reminder_active": False},
                 {"state": "upcoming", "done": False, "reminder_active": False}]
    assert summary(deadlines) == {"counts": {"overdue": 1, "today": 0, "soon": 0, "upcoming": 1, "done": 1}, "reminders_due": 1}


def test_api_past_days_brings_back_a_paid_bill_for_the_calendar(tmp_path):
    ids, headers, doc_ids = _user(tmp_path, [("Alt.pdf", OLD), ("Stadtwerke.pdf", BILL)])
    try:
        client.post(f"{API}/inbox/ws/{doc_ids[0]}", json={"status": "done"}, headers=headers)
        plain = _deadlines(headers)
        back = client.get(f"{API}/deadlines?past_days=10", headers=headers).json()
        short = client.get(f"{API}/deadlines?past_days=3", headers=headers).json()
        too_far = client.get(f"{API}/deadlines?past_days=63", headers=headers)
    finally:
        _drop(ids)
    assert [d["filename"] for d in plain["deadlines"]] == ["Stadtwerke.pdf"]
    assert [(d["filename"], d.get("past", False)) for d in back["deadlines"]] == [("Alt.pdf", True), ("Stadtwerke.pdf", False)]
    assert back["counts"] == plain["counts"] == {"overdue": 0, "today": 0, "soon": 0, "upcoming": 1, "done": 0}
    assert back["deadlines"][0]["page"] and back["deadlines"][0]["line"], "the source stays with every entry"
    assert [d["filename"] for d in short["deadlines"]] == ["Stadtwerke.pdf"], "the bill was due 5 days ago"
    assert too_far.status_code == 422
