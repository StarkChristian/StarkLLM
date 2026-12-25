"""The content of the morning brief (docs/design/proactive.md, section 6): overdue, due soon, hints and new letters,
each item with its source and no letter text; read only, for Line I's routine card."""
from datetime import datetime, timedelta, timezone

from app.services.brief_service import KINDS, MAX_ITEMS, brief, note_key
from test_deadlines import D, FMT, TODAY, _server_today_is_the_letters_today, client  # noqa: F401
from test_document_inbox import _drop, _user
from test_hints import BILL_LATER, BILL_SOON, _contract

BRIEF = "/api/v1/brief"
NOW = datetime(2027, 1, 1, 7, 0, tzinfo=timezone.utc)


def _d(key, days, kind="deadline", **extra):
    return {"key": key, "kind": kind, "date": (TODAY + timedelta(days=days)).isoformat(), "days": days, "scope": "ws",
            "document_id": 1, "workspace_id": 1, "filename": "a.pdf", "page": 1, "line": 4, "title": None,
            "sender": "Stadtwerke", "amount": "96,00 EUR", "text": "Bitte überweisen Sie 96,00 EUR", "done": False, **extra}


def test_sections_in_a_fixed_order_and_empty_ones_left_out():
    got = brief([_d("k1", -2), _d("k2", 3), _d("k3", 30)], None, [], TODAY.isoformat(), now=NOW)
    assert got["generated_at"] == "2027-01-01T07:00:00+00:00" and got["today"] == TODAY.isoformat()
    assert [s["kind"] for s in got["sections"]] == ["overdue", "due_soon"]
    assert [i["id"] for i in got["sections"][1]["items"]] == ["k2"], "30 days ahead is not due soon"
    assert all(s["kind"] in KINDS for s in got["sections"])


def test_an_item_has_its_source_and_fixed_words_never_the_letter_text():
    item = brief([_d("k1", 1)], None, [], TODAY.isoformat(), now=NOW)["sections"][0]["items"][0]
    assert item == {"id": "k1", "title": "Stadtwerke", "date": (TODAY + timedelta(days=1)).isoformat(), "days": 1,
                    "kind_of_date": "deadline", "amount": "96,00 EUR", "note_key": "Deadline",
                    "source": {"scope": "ws", "document_id": 1, "workspace_id": 1, "filename": "a.pdf", "page": 1, "line": 4},
                    "action": None}
    assert "überweisen" not in str(item)


def test_done_past_and_incoming_are_not_in_the_brief():
    got = brief([_d("a", 1, done=True), _d("b", 1, past=True), _d("c", 1, incoming=True)], None, [], TODAY.isoformat())
    assert got["sections"] == []


def test_a_section_shows_five_items_and_counts_all():
    got = brief([_d(f"k{i}", i % 7) for i in range(9)], None, [], TODAY.isoformat())
    soon = got["sections"][0]
    assert soon["count"] == 9 and len(soon["items"]) == MAX_ITEMS


def test_hints_and_new_letters():
    hints = {"hints": [{"key": "notice_ahead|k", "kind": "notice_ahead", "deadline_kind": "deadline", "date": "2027-01-31",
                        "days": 20, "title": None, "sender": "Harbour", "filename": "c.pdf", "amount": None,
                        "action": "cancel", "source": {"scope": "ws", "document_id": 2}}], "more": 2, "off": 0}
    docs = [{"scope": "ws", "id": 5, "filename": "new.pdf", "title": None, "status": "new", "added": "2027-01-01T06:00:00"},
            {"scope": "ws", "id": 6, "filename": "older.pdf", "title": None, "status": "new", "added": "2026-12-30T10:00:00"},
            {"scope": "ws", "id": 7, "filename": "seen.pdf", "title": None, "status": "done", "added": "2027-01-01T06:30:00"}]
    got = {s["kind"]: s for s in brief([], hints, docs, "2027-01-01", since="2026-12-31T07:00:00")["sections"]}
    assert got["hint"]["count"] == 3 and got["hint"]["items"][0]["action"] == "cancel"
    assert got["hint"]["items"][0]["note_key"] == "notice_ahead"
    assert [i["id"] for i in got["new_documents"]["items"]] == ["ws:5"], "only new letters since the last brief"
    assert len(brief([], None, docs, "2027-01-01")["sections"][0]["items"]) == 2, "without since: every new letter"


def test_note_keys_are_the_labels_of_the_app():
    assert note_key({"kind": "deadline", "notice": {"count": 30}}) == "Last day to give notice"
    assert note_key({"kind": "payment"}) == "Payment" and note_key({"kind": "objection"}) == "Objection deadline"


def test_api_brief_of_the_letters(tmp_path):
    ids, headers, _ = _user(tmp_path, [("contract.pdf", _contract(20)), ("Stadtwerke.pdf", BILL_SOON),
                                       ("Steuer.pdf", BILL_LATER)])
    try:
        body = client.get(BRIEF, headers=headers).json()
        sections = {s["kind"]: s for s in body["sections"]}
        assert set(sections) == {"due_soon", "hint", "new_documents"}
        assert [i["source"]["filename"] for i in sections["due_soon"]["items"]] == ["Stadtwerke.pdf"]
        assert {i["note_key"] for i in sections["hint"]["items"]} == {"payment_ahead", "notice_ahead"}
        assert sections["new_documents"]["count"] == 3
        other = client.get(BRIEF, params={"workspace_id": ids[1] + 999}, headers=headers).json()
        assert other["sections"] == [], "another workspace's letters are not in its brief"
        client.put("/api/v1/hints/settings", json={"on": False}, headers=headers)
        assert "hint" not in {s["kind"] for s in client.get(BRIEF, headers=headers).json()["sections"]}
        assert client.get(BRIEF).status_code == 401
    finally:
        _drop(ids)
