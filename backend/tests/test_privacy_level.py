"""The privacy switch of the app: Connected, Offline, Confidential. It is the fully offline switch with one more step
(one state in data/privacy.json), so everything "offline" blocks is blocked in "confidential" too. A more private level
is always allowed; a less private one is for the administrator, the account that left "connected", or the desktop app
on this PC. The level survives a restart of the engine."""
import json
import os
import sys

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import auth  # noqa: E402
from app.api.privacy import (LevelSwitch, OfflineSwitch, put_level, put_level_desktop, put_offline,  # noqa: E402
                             put_offline_desktop)
from app.core import netguard  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import Base  # noqa: E402


@pytest.fixture
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "a" * 64)
    netguard.reset_for_tests()
    yield netguard
    netguard.reset_for_tests()


@pytest.fixture
def users(tmp_path, net):
    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    made = []
    for name in ("admin", "bob", "carol"):
        u = User(username=name, hashed_password="x")
        db.add(u)
        db.commit()
        db.refresh(u)
        made.append(u)
    yield db, made
    db.close()


def switch(db, user, level):
    return put_level(LevelSwitch(level=level), current_user=user, db=db)


def refused(db, user, level):
    with pytest.raises(HTTPException) as e:
        switch(db, user, level)
    assert e.value.status_code == 403


def test_three_levels_one_switch(net):
    assert net.LEVELS == ("connected", "offline", "confidential")
    assert net.level() == "connected" and not net.is_offline()
    assert net.set_level("offline") == "offline" and net.is_offline()
    assert net.set_level("confidential") == "confidential" and net.is_offline()
    assert net.status()["level"] == "confidential" and net.status()["offline"] is True
    assert net.set_level("connected") == "connected" and not net.is_offline()
    with pytest.raises(ValueError):
        net.set_level("public")


def test_offline_and_confidential_block_what_leaves_this_pc(net):
    for level in ("offline", "confidential"):
        net.set_level(level)
        with pytest.raises(net.OfflineBlocked):
            net.get("https://example.com/x", feature="web_search")
        with pytest.raises(net.OfflineBlocked):
            net.check_model("gpt-oss:120b-cloud")
        blocked = [e for e in net.entries() if e["outcome"] == "blocked"]
        assert {e["host"] for e in blocked} >= {"example.com", "ollama.com"}, level
        net.clear_log()
    net.set_level("connected")
    net.check_model("gpt-oss:120b-cloud")   # allowed again


def test_the_level_survives_a_restart(net, tmp_path):
    net.set_level("confidential", set_by=2)
    assert json.loads((tmp_path / "privacy.json").read_text()) == {"offline": True, "set_by": 2, "confidential": True}
    net.reset_for_tests()
    assert net.level() == "confidential" and net.offline_set_by() == 2
    net.set_level("offline")
    net.reset_for_tests()
    assert net.level() == "offline"
    net.set_level("connected")
    assert json.loads((tmp_path / "privacy.json").read_text()) == {"offline": False}
    net.reset_for_tests()
    assert net.level() == "connected"


def test_the_old_switch_is_the_same_switch(net):
    net.set_offline(True)
    assert net.level() == "offline"
    net.set_level("confidential")
    net.set_offline(True)          # "go offline" never makes a confidential engine less private
    assert net.level() == "confidential"
    net.set_offline(False)
    assert net.level() == "connected"
    net.reset_for_tests()
    with open(os.path.join(net.DATA_DIR, "privacy.json"), "w", encoding="utf-8") as f:
        json.dump({"offline": True}, f)   # written by an earlier version
    assert net.level() == "offline"


def test_more_private_is_always_allowed_less_private_is_not(users):
    db, (admin, bob, carol) = users
    assert switch(db, bob, "offline")["level"] == "offline"
    assert switch(db, carol, "confidential")["level"] == "confidential"   # more private: anybody
    refused(db, carol, "offline")           # carol did not leave "connected"
    refused(db, carol, "connected")
    assert netguard.level() == "confidential"
    assert switch(db, bob, "offline")["level"] == "offline"             # bob did
    assert switch(db, bob, "connected")["level"] == "connected"
    assert switch(db, carol, "confidential")["set_by"] == carol.id
    assert switch(db, admin, "connected")["level"] == "connected"       # the administrator always may


def test_the_desktop_app_on_this_pc_sets_every_level(users):
    db, (admin, bob, carol) = users
    assert put_level_desktop(LevelSwitch(level="confidential"))["level"] == "confidential"
    refused(db, bob, "connected")           # set by the desktop app: not an account's to loosen
    with pytest.raises(HTTPException):
        put_offline(OfflineSwitch(enabled=False), current_user=bob, db=db)
    assert put_level_desktop(LevelSwitch(level="offline"))["level"] == "offline"
    assert put_offline_desktop(OfflineSwitch(enabled=False))["level"] == "connected"


def test_the_desktop_route_takes_requests_of_the_desktop_app_only(net):
    """Through the real app: /api/v1/privacy/level/desktop is authorised like /offline/desktop."""
    from fastapi.testclient import TestClient
    from app.main import app
    from app_requests import app_request
    client = TestClient(app)
    url = "/api/v1/privacy/level/desktop"
    assert client.put(url, json={"level": "connected"}).status_code == 403
    assert client.put(url, json={"level": "connected"}, headers={"X-StarkLLM-App": "wrong"}).status_code == 403
    assert client.put(url, json={"level": "connected"}, headers={"X-Desktop-Key": "a" * 64}).status_code == 403
    r = app_request(client, "PUT", url, {"level": "confidential"})
    assert r.status_code == 200 and r.json()["level"] == "confidential" and r.json()["offline"] is True
    assert app_request(client, "PUT", url, {"level": "connected"}).json()["level"] == "connected"


def test_only_the_three_levels_are_accepted():
    with pytest.raises(Exception):
        LevelSwitch(level="public")
