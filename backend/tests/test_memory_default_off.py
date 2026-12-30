"""Memory is off by default (owner's decision; docs/design/proactive.md 5.1): a new workspace starts with "Use memory"
off, a workspace that existed before keeps it on where the account never chose, and the user's own choice always wins."""
import json

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.db import models
from app.db.schema import ensure_schema
from app.db.session import Base, SessionLocal
from app.services import chat_recall, memory_card
from app.services.memory_service import memory_service
from tests.test_memory_safety import api, store  # noqa: F401  (the fixtures)


def _settings(api, ws, who="me"):
    u = getattr(api, who)
    r = api.client.get(f"/api/v1/chat/memory/{ws}/settings", headers=u["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _new_workspace(api, name="New place"):
    r = api.client.post("/api/v1/workspaces/", headers=api.me["headers"], json={"name": name})
    assert r.status_code in (200, 201), r.text
    return r.json()["id"]


def test_a_new_workspace_starts_with_memory_off(api):
    ws = _new_workspace(api)
    assert _settings(api, ws)["memory"] is False
    assert _settings(api, ws)["recall"] is False
    db = SessionLocal()
    try:
        assert db.get(models.Workspace, ws).memory_on_by_default == 0
    finally:
        db.close()


def test_a_workspace_of_before_keeps_memory_on(api):
    assert _settings(api, api.me["ws"])["memory"] is True, "the fixture's workspaces are of before the change"


def test_the_users_choice_wins_both_ways(api):
    new_ws = _new_workspace(api)
    on = api.client.put(f"/api/v1/chat/memory/{new_ws}/settings", headers=api.me["headers"], json={"memory": True})
    assert on.json()["memory"] is True and _settings(api, new_ws)["memory"] is True
    off = api.client.put(f"/api/v1/chat/memory/{api.me['ws']}/settings", headers=api.me["headers"], json={"memory": False})
    assert off.json()["memory"] is False and _settings(api, api.me["ws"])["memory"] is False
    # turning only "Look into earlier chats" on does not switch memory on in a new workspace
    other_ws = _new_workspace(api, "Third")
    assert api.client.put(f"/api/v1/chat/memory/{other_ws}/settings", headers=api.me["headers"],
                          json={"recall": True}).json()["memory"] is False


def test_remember_this_keeps_the_fact_while_memory_is_off_and_does_not_turn_it_on(api):
    """The dialog says the fact is kept and used by no answer until memory is on (RememberThis.jsx, rememberPlan)."""
    ws = _new_workspace(api, "Kept while off")
    saved = api.client.post(f"/api/v1/chat/memory/{ws}", headers=api.me["headers"], json={"content": "I am a vegetarian."})
    assert saved.status_code == 200, saved.text
    listed = api.client.get(f"/api/v1/chat/memory/{ws}", headers=api.me["headers"]).json()
    entries = listed if isinstance(listed, list) else listed.get("memories", listed.get("items", []))
    assert any(e.get("content") == "I am a vegetarian." for e in entries)
    assert _settings(api, ws)["memory"] is False, "saving a fact never switches memory on"
    # the dialog's offer, when ticked: the switch first, then the fact
    on = api.client.put(f"/api/v1/chat/memory/{ws}/settings", headers=api.me["headers"], json={"memory": True})
    assert on.status_code == 200 and on.json()["memory"] is True


def test_off_by_default_also_stops_suggestions_and_the_end_of_chat_card(api):
    ws = _new_workspace(api)
    db = SessionLocal()
    try:
        uid = db.query(models.User.id).filter(models.User.username == api.me["name"]).scalar()
        assert memory_service._memory_is_on(uid, ws) is False
        assert memory_service._memory_is_on(uid, api.me["ws"]) is True
        user = db.get(models.User, uid)
        assert memory_card.build(db, user, ws, (ws, None), 12345) == {"items": [], "total": 0}
    finally:
        db.close()


def test_settings_without_a_session_or_workspace_are_off():
    class Loose:
        memory_settings = None
    assert chat_recall.settings_for(Loose(), 5)["memory"] is False
    assert chat_recall.settings_for(None, 0)["memory"] is False
    assert chat_recall.settings_for(type("U", (), {"memory_settings": json.dumps({"5": {"memory": True}})})(), 5)["memory"] is True


def test_the_column_is_added_with_on_for_workspaces_that_exist_and_off_for_new_ones(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'old.db'}")
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (id, username, hashed_password) VALUES (1, 'old', 'x')"))
        conn.execute(text("INSERT INTO workspaces (id, user_id, name, shared, memory_on_by_default) VALUES (1, 1, 'Home', 0, 0)"))
        conn.execute(text("ALTER TABLE workspaces DROP COLUMN memory_on_by_default"))   # a database of the version before
    assert "workspaces.memory_on_by_default" in ensure_schema(engine, tries=1)
    session = sessionmaker(bind=engine)()
    try:
        assert session.get(models.Workspace, 1).memory_on_by_default == 1
        new = models.Workspace(user_id=1, name="New")
        session.add(new)
        session.commit()
        assert new.memory_on_by_default == 0
        user = session.get(models.User, 1)
        assert chat_recall.settings_for(user, 1)["memory"] is True
        assert chat_recall.settings_for(user, new.id)["memory"] is False
    finally:
        session.close()
        engine.dispose()


def test_the_one_time_step_runs_once_and_the_later_choice_wins(tmp_path):
    """design 10: the step runs once; a second start neither adds the column again nor sets a workspace back on, and
    what the account chose after the step stays chosen."""
    engine = create_engine(f"sqlite:///{tmp_path / 'twice.db'}")
    Base.metadata.create_all(bind=engine)
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (id, username, hashed_password) VALUES (1, 'old', 'x')"))
        conn.execute(text("INSERT INTO workspaces (id, user_id, name, shared, memory_on_by_default) VALUES (1, 1, 'Home', 0, 0)"))
        conn.execute(text("ALTER TABLE workspaces DROP COLUMN memory_on_by_default"))
    assert "workspaces.memory_on_by_default" in ensure_schema(engine, tries=1)
    session = sessionmaker(bind=engine)()
    try:
        new = models.Workspace(user_id=1, name="New")
        session.add(new)
        session.commit()
        new_id = new.id
        user = session.get(models.User, 1)
        chat_recall.save(session, user, 1, {"memory": False})      # the account turns the old workspace off
        chat_recall.save(session, user, new_id, {"memory": True})  # and the new one on
    finally:
        session.close()
    assert "workspaces.memory_on_by_default" not in ensure_schema(engine, tries=1), "the step does not run again"
    session = sessionmaker(bind=engine)()
    try:
        assert session.get(models.Workspace, 1).memory_on_by_default == 1
        assert session.get(models.Workspace, new_id).memory_on_by_default == 0, "a second start sets nothing back on"
        user = session.get(models.User, 1)
        assert chat_recall.settings_for(user, 1)["memory"] is False
        assert chat_recall.settings_for(user, new_id)["memory"] is True
    finally:
        session.close()
        engine.dispose()
