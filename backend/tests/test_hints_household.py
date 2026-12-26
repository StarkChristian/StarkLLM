"""Hints in a shared household workspace (docs/design/proactive.md, 4.3): a hint is for each account that sees the
letter, never for another account's private letter; "Not now" is the account's own; a deadline one member marks done
is done for all, so its hints end for every member."""
from datetime import date, timedelta

from app.db import models
from app.db.session import SessionLocal
from test_household import API, _account, _deadline, _join, _letter, _private_workspace, _shared, client

NEAR = (date.today() + timedelta(days=2)).strftime("%d.%m.%Y")

BILL = f"""Stadtwerke Rheinstadt
Datum: 06.11.2026
Kundennummer: 4400-118-27
Zahlungserinnerung
Bitte überweisen Sie 96,00 EUR bis zum {NEAR}."""

PRIVATE = f"""Praxis Dr. Sommer
Datum: 04.11.2026
Ihr Befund vom 02.11.2026
Bitte zahlen Sie 48,00 EUR bis zum {NEAR}. Diagnose: vertraulich."""


def _hints(acc):
    r = client.get(f"{API}/hints", headers=acc.h)
    assert r.status_code == 200, r.text
    return r.json()["hints"]


def _files(acc):
    return sorted(h["filename"] for h in _hints(acc))


def test_hints_in_a_shared_workspace(tmp_path):
    anna, ben = _account("anna"), _account("ben")
    ws = _shared(anna)
    _join(ws, anna, ben)
    _letter(tmp_path, ws, anna, "Stadtwerke.pdf", BILL)
    _letter(tmp_path, _private_workspace(anna), anna, "Praxis.pdf", PRIVATE)

    assert _files(anna) == ["Praxis.pdf", "Stadtwerke.pdf"]
    assert _files(ben) == ["Stadtwerke.pdf"], "a member never gets a hint of another account's private letter"

    mine = _hints(ben)[0]
    choose = lambda acc, state: client.put(f"{API}/hints/state", headers=acc.h, json={
        "deadline_key": mine["deadline_key"], "kind": mine["kind"], "stage": mine["stage"], "state": state})
    assert choose(ben, "later").status_code == 200
    assert _files(ben) == [] and _files(anna) == ["Praxis.pdf", "Stadtwerke.pdf"], "Not now is the account's own"
    assert choose(ben, "never").status_code == 200
    assert "Stadtwerke.pdf" in _files(anna), "Not for this letter too"
    assert choose(ben, "clear").status_code == 200
    assert _files(ben) == ["Stadtwerke.pdf"]

    shared = _deadline(ben, "Stadtwerke.pdf")
    assert client.put(f"{API}/dashboard/deadlines/done", json={"key": shared["key"], "done": True},
                      headers=ben.h).status_code == 200
    assert _files(ben) == [] and _files(anna) == ["Praxis.pdf"], "done by one member is done for all"
    assert client.put(f"{API}/dashboard/deadlines/done", json={"key": shared["key"], "done": False},
                      headers=anna.h).status_code == 200
    assert _files(ben) == ["Stadtwerke.pdf"], "and the undo too"


def _choose(acc, hint, state):
    return client.put(f"{API}/hints/state", headers=acc.h, json={
        "deadline_key": hint["deadline_key"], "kind": hint["kind"], "stage": hint["stage"], "state": state})


def _choices(*accounts):
    db = SessionLocal()
    try:
        return {a.name: sorted(r.state for r in db.query(models.HintState).filter(models.HintState.user_id == a.id))
                for a in accounts}
    finally:
        db.close()


def test_a_member_who_leaves_takes_no_hint_choice_along_and_finds_none_on_return(tmp_path):
    anna, ben = _account("anna"), _account("ben")
    ws = _shared(anna)
    _join(ws, anna, ben)
    _letter(tmp_path, ws, anna, "Stadtwerke.pdf", BILL)
    _letter(tmp_path, _private_workspace(ben), ben, "Praxis.pdf", PRIVATE)
    by_file = lambda acc: {h["filename"]: h for h in _hints(acc)}
    assert _choose(ben, by_file(ben)["Stadtwerke.pdf"], "never").status_code == 200
    assert _choose(ben, by_file(ben)["Praxis.pdf"], "later").status_code == 200
    assert _choose(anna, by_file(anna)["Stadtwerke.pdf"], "later").status_code == 200

    assert client.post(f"{API}/household/workspaces/{ws}/leave", headers=ben.h).status_code == 200
    assert _choices(anna, ben) == {anna.name: ["later"], ben.name: ["later"]}, \
        "the choice about the shared letter goes with the member; his own letter and the owner's choice stay"

    _join(ws, anna, ben)
    assert "Stadtwerke.pdf" in by_file(ben), "back in the household, the letter has its hints again"


def test_deleting_a_workspace_deletes_the_hint_choices_of_its_letters(tmp_path):
    anna, ben = _account("anna"), _account("ben")
    ws = _shared(anna)
    _join(ws, anna, ben)
    _letter(tmp_path, ws, anna, "Stadtwerke.pdf", BILL)
    _letter(tmp_path, _private_workspace(anna), anna, "Praxis.pdf", PRIVATE)
    for acc in (anna, ben):
        for h in _hints(acc):
            assert _choose(acc, h, "never").status_code == 200
    assert _choices(anna, ben) == {anna.name: ["never", "never"], ben.name: ["never"]}

    assert client.delete(f"{API}/workspaces/{ws}", headers=anna.h).status_code == 200
    assert _choices(anna, ben) == {anna.name: ["never"], ben.name: []}, \
        "a later letter with the same number starts with its hints; the private letter keeps its choice"
