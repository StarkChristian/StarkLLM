"""A bill that is still due is never hidden because a later letter looks like its correction (services/corrections.py).

fixtures/replaced_letters: invented pairs (an unpaid bill, a later letter of the same sender) in ten languages.
written_before.json was written before the rule, by its author; blind_1.json and blind_2.json by someone who had not seen
it. look_alikes must stay visible and due in every list. Not every wording of a real correction is recognised, on purpose:
then both letters stay visible. The numbers below only guard against losing more of them."""
import json
import os
from datetime import date, datetime

import pytest

from app.services.corrections import correction, replaced_flags

FOLDER = os.path.join(os.path.dirname(__file__), "fixtures", "replaced_letters")
SETS = {n: json.load(open(os.path.join(FOLDER, f"{n}.json"), encoding="ascii")) for n in ("written_before", "blind_1", "blind_2")}
RECOGNISED = {"written_before": 15, "blind_1": 9, "blind_2": 4}  # of 15, 20 and 20
LOOK_ALIKES = [(n, i) for n, s in SETS.items() for i in range(len(s["look_alikes"]))]


@pytest.mark.parametrize("name, i", LOOK_ALIKES, ids=[f"{n}-{SETS[n]['look_alikes'][i]['lang']}-{i}" for n, i in LOOK_ALIKES])
def test_a_bill_that_is_still_due_is_not_replaced(name, i):
    pair = SETS[name]["look_alikes"][i]
    assert replaced_flags([pair["old"], pair["new"]]) == [False, False], pair["kind"]
    assert replaced_flags([pair["new"], pair["old"]]) == [False, False], pair["kind"]


@pytest.mark.parametrize("name", SETS)
def test_real_corrections_are_recognised(name):
    pairs = SETS[name]["corrections"]
    flags = [replaced_flags([p["old"], p["new"]]) for p in pairs]
    assert not any(f[1] for f in flags)  # the correction itself always stays
    assert sum(f[0] for f in flags) >= RECOGNISED[name]


def test_the_two_forms_that_were_missed():
    old = "Lindhof Wasser GmbH\nDatum: 05.11.2026\nRechnungsnummer: LW-2026-40317\n118,40 Euro bis zum 15.12.2026."
    head = "Lindhof Wasser GmbH\nDatum: 20.11.2026\nRechnungsnummer: LW-2026-40902\n"
    for text in ("Die Rechnung LW-2026-40317 wird durch diese berichtigte Rechnung ersetzt. Zu zahlen sind 98,40 Euro.",
                 "Korrektur der Rechnung LW-2026-40317: der richtige Betrag ist 98,40 Euro."):
        assert replaced_flags([old, head + text]) == [True, False], text


def test_a_letter_without_a_number_or_amount_of_its_own_hides_no_bill():
    # else the bill would leave the lists and nothing would stand in its place
    old = "Lindhof Wasser GmbH\nDatum: 05.11.2026\nRechnungsnummer: LW-2026-40317\n118,40 Euro bis zum 15.12.2026."
    new = "Lindhof Wasser GmbH\nDatum: 20.11.2026\nDie Rechnung LW-2026-40317 wird durch die beiliegende Rechnung ersetzt."
    assert correction(new) and replaced_flags([old, new]) == [False, False]


@pytest.fixture
def lists(monkeypatch):
    """the old bill of a pair in the inbox, the deadlines, the payments and the tax package"""
    from app.api import dashboard, tax_pack
    from app.db import models
    from app.db.session import Base, SessionLocal, engine
    from app.services import deadlines_service, payments_overview
    import app.main  # noqa: F401  (the tables)
    import uuid
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    user = models.User(username=f"rep_{uuid.uuid4().hex[:8]}", hashed_password="x")
    db.add(user)
    db.commit()
    ws = models.Workspace(name="t", user_id=user.id)
    db.add(ws)
    db.commit()

    def look(old, new):
        items = [{"scope": "ws", "id": n, "filename": f, "workspace_id": ws.id, "workspace": "t", "file_type": "pdf",
                  "added": datetime(2026, 11, d).isoformat(), "day": date(2026, 11, d)}
                 for n, f, d in ((2, "new.pdf", 21), (1, "old.pdf", 6))]
        monkeypatch.setattr(dashboard, "documents_with_pages",
                            lambda *a, **k: ([dict(i) for i in items], [{1: new}, {1: old}]))
        inbox = dashboard.document_inbox(db, user.id)
        doc = next(d for d in inbox["documents"] if d["filename"] == "old.pdf")
        deadlines = json.dumps(deadlines_service.build_deadlines(inbox, "2026-11-25"), default=str)
        _, its, dates = dashboard.document_dates(db, user.id, with_overdue=True)
        rows = payments_overview.letter_rows(its, dates)
        tax = tax_pack._rows(db, user.id, tax_pack.PackIn(workspaces=[ws.id], year=2026, lang="en"))[0]
        return {"inbox": not doc["replaced"], "deadlines": "old.pdf" in deadlines,
                "payments": any(r["filename"] == "old.pdf" for r in rows) and not payments_overview.replaced_rows(its),
                "tax": next(r for r in tax if r["key"] == "ws-1")["excluded_reason"] != "replaced"}
    yield look
    db.close()


def test_every_list_still_shows_the_bills_main_had_hidden(lists):
    for pair in SETS["written_before"]["look_alikes"]:
        assert lists(pair["old"], pair["new"]) == {"inbox": True, "deadlines": True, "payments": True, "tax": True}, pair["kind"]


def test_every_list_leaves_out_a_bill_that_is_replaced(lists):
    for pair in SETS["written_before"]["corrections"]:
        assert lists(pair["old"], pair["new"]) == {"inbox": False, "deadlines": False, "payments": False, "tax": False}, pair["kind"]
