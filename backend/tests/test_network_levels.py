"""The connection levels (connected, home, confidential) of the engine: what each lets through, how older states are
read, who may open, and that the engine and the desktop app have the same rules (tests/network-levels.json)."""
import json
import os
import socket
import sys

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api import auth  # noqa: E402
from app.api.privacy import (DesktopLevelSwitch, LevelSwitch, OfflineSwitch, put_level, put_level_desktop,  # noqa: E402
                             put_offline, put_offline_desktop)
from app.core import netguard, netlevel  # noqa: E402
from app.db.models import User  # noqa: E402
from app.db.session import Base  # noqa: E402

TABLE = json.load(open(os.path.join(os.path.dirname(__file__), "..", "..", "tests", "network-levels.json"), encoding="utf-8"))
HOSTS = {"this_pc": "127.0.0.1", "lan": "192.168.1.20", "home": "192.168.1.20", "internet": "example.org"}


@pytest.fixture
def net(tmp_path, monkeypatch):
    monkeypatch.setattr(netguard, "DATA_DIR", str(tmp_path))
    monkeypatch.delenv("STARKLLM_OFFLINE", raising=False)
    monkeypatch.delenv("STARKLLM_NETWORK", raising=False)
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


def expected(level, zone, feature):
    rule = TABLE["allowed"][level][zone]
    return rule == "all" or (rule != "none" and feature in rule)


ALL = [(lv, z, f) for lv in netlevel.LEVELS for z in HOSTS for f in [*netguard.FEATURES, "phone_link", "something_new"]]


@pytest.mark.parametrize("level,zone,feature", ALL)
def test_the_table(level, zone, feature):
    assert netlevel.allows(level, zone, feature) is expected(level, zone, feature)


def test_the_table_is_complete():
    assert list(TABLE["allowed"]) == list(netlevel.LEVELS)
    assert all(set(zones) == set(HOSTS) for zones in TABLE["allowed"].values())
    assert set(TABLE["allowed"]["home"]["home"]) == netlevel.HOME_FEATURES


@pytest.mark.parametrize("level", netlevel.LEVELS)
@pytest.mark.parametrize("zone", list(HOSTS))
@pytest.mark.parametrize("feature", ["cloud_llm", "web_search", "mail_import"])
def test_every_way_out_follows_the_level(net, monkeypatch, level, zone, feature):
    """The wrapper for requests, the one for libraries, mail and the socket layer: none of them knows its own rule."""
    monkeypatch.setattr(netguard, "_at_home", lambda host: zone == "home")
    sent = []
    monkeypatch.setattr(netguard.requests, "get", lambda url, **k: sent.append(url) or type("R", (), {"status_code": 200, "headers": {}, "content": b"", "history": []})())
    monkeypatch.setattr(netguard.imaplib, "IMAP4_SSL", lambda *a, **k: sent.append(a) or type("C", (), {"logout": lambda self: None})())
    netguard.set_level(level)
    host, ok = HOSTS[zone], expected(level, zone, feature)

    def wrapped():
        netguard.get(f"http://{host}/x", feature=feature)

    def library():
        with netguard.external(feature, host):
            sent.append("library")

    def mail():
        with netguard.imap(host, 993, security="ssl", feature=feature):
            pass

    def raw():
        token = netguard._ctx.set((feature, host))
        try:
            netguard._guard_address(socket.socket(), (host, 443))
            sent.append("socket")
        finally:
            netguard._ctx.reset(token)

    for way in (wrapped, library, mail, raw):
        sent.clear()
        if ok:
            way()
            assert sent, way.__name__
        else:
            with pytest.raises(netguard.OfflineBlocked):
                way()
            assert sent == [], f"{way.__name__}: nothing was sent"


def test_home_lets_only_the_confirmed_range_through_and_forgets_it(net, monkeypatch):
    netguard.set_level("home")
    netguard.set_home(["192.168.1.0/24", "8.8.8.0/24", "10.0.0.0/8", "nonsense", "192.168.5.1/24"])
    assert netguard.at_home() and netguard.status()["at_home"]
    for host, ok in (("192.168.1.20", True), ("192.168.2.20", False), ("8.8.8.8", False), ("10.1.1.1", False), ("192.168.5.7", False),
                     ("nas.local", False), ("192.168.1.20.example.org", False), ("example.org", False), ("127.0.0.1", True)):
        assert netguard.refused(host, "cloud_llm") is not ok, host
    for feature in ("web_import", "web_search", "mail_import", "market_prices", "", "unattributed"):
        assert netguard.refused("192.168.1.20", feature), feature
    netguard.set_level("confidential")
    assert netguard.refused("192.168.1.20", "cloud_llm")
    netguard.set_level("home")
    now = netguard.time.monotonic()
    monkeypatch.setattr(netguard.time, "monotonic", lambda: now + netguard.HOME_KEPT_S + 1)
    assert netguard.refused("192.168.1.20", "cloud_llm") and not netguard.at_home()


def test_only_the_desktop_app_says_where_home_is(net):
    from fastapi.testclient import TestClient
    from app.main import app
    client, url = TestClient(app), "/api/v1/privacy/home-network/desktop"
    assert client.put(url, json={"subnets": ["192.168.1.0/24"]}).status_code == 403
    assert not netguard.at_home()
    key = {"X-Desktop-Key": auth.desktop_key(auth.settings.SECRET_KEY)}
    assert client.put(url, json={"subnets": ["192.168.1.0/24"]}, headers=key).json() == {"at_home": True}
    assert client.put(url, json={"subnets": []}, headers=key).json() == {"at_home": False}


def test_home_refuses_every_other_device_until_a_home_network_is_confirmed(net):
    netguard.set_level("home")
    assert netguard.refused("192.168.1.20", "cloud_llm") and netguard.refused("nas.local", "mail_import")
    assert not netguard.refused("127.0.0.1", "cloud_llm")


def test_a_name_is_not_looked_up_when_the_level_refuses_it(net, monkeypatch):
    asked = []
    monkeypatch.setattr(netguard, "_real_getaddrinfo", lambda host, *a, **k: asked.append(host) or [])
    for level in ("home", "confidential"):
        netguard.set_level(level)
        with pytest.raises(netguard.OfflineBlocked):
            netguard._guarded_getaddrinfo("example.org", 443)
    assert "example.org" not in asked


@pytest.mark.parametrize("case", TABLE["states"], ids=lambda c: c["why"] + " " + str(c["file"]))
def test_saved_states(net, tmp_path, case):
    if case["file"] is not None:
        (tmp_path / "privacy.json").write_text(case["file"], encoding="utf-8")
    assert netguard.level() == case["level"]
    assert netguard.is_offline() is (case["level"] != "connected")


def test_a_state_that_cannot_be_opened_is_closed(net, tmp_path):
    (tmp_path / "privacy.json").mkdir()
    assert netguard.level() == "confidential"
    (tmp_path / "privacy.json").rmdir()
    (tmp_path / "privacy.json").write_bytes(b"\xff\xfe\x00{")
    netguard.reset_for_tests()
    assert netguard.level() == "confidential"


@pytest.mark.parametrize("level", netlevel.LEVELS)
def test_a_level_survives_a_restart_and_an_older_version_reads_it_as_closed(net, tmp_path, level):
    netguard.set_level(level, set_by=2)
    netguard.reset_for_tests()
    assert netguard.level() == level
    saved = json.loads((tmp_path / "privacy.json").read_text())
    assert saved["offline"] is (level != "connected"), "an older version reads only this"


@pytest.mark.parametrize("case", TABLE["env"], ids=str)
def test_environment(net, monkeypatch, case):
    for name in ("STARKLLM_OFFLINE", "STARKLLM_NETWORK"):
        monkeypatch.setenv(name, case[name])
    assert netguard.level() == case["level"]


def test_the_stricter_of_the_environment_and_the_saved_level_is_used_and_kept(net, tmp_path, monkeypatch):
    netguard.set_level("confidential", set_by=2)
    monkeypatch.setenv("STARKLLM_NETWORK", "home")
    netguard.reset_for_tests()
    assert netguard.level() == "confidential" and netguard.offline_set_by() == 2
    netguard.set_level("home", set_by=2)
    monkeypatch.setenv("STARKLLM_NETWORK", "confidential")
    netguard.reset_for_tests()
    assert netguard.level() == "confidential"
    monkeypatch.delenv("STARKLLM_NETWORK")
    netguard.reset_for_tests()
    assert netguard.level() == "confidential", "it sticks"
    assert not netguard.may_open("home", 2), "nobody signed in closed this step"


def level_by(db, user, level):
    return put_level(LevelSwitch(level=level), current_user=user, db=db)


def refused(db, user, level):
    with pytest.raises(HTTPException) as e:
        level_by(db, user, level)
    assert e.value.status_code == 403
    return True


def test_closing_is_for_everyone_opening_for_the_administrator_and_who_closed_it(users):
    db, (admin, bob, carol) = users
    assert level_by(db, bob, "home")["level"] == "home"
    assert refused(db, carol, "connected")
    assert level_by(db, carol, "confidential")["level"] == "confidential"
    assert refused(db, carol, "connected"), "bob closed the first step"
    assert refused(db, bob, "home"), "carol closed the second step"
    with pytest.raises(HTTPException):
        put_offline(OfflineSwitch(enabled=False), current_user=carol, db=db)
    assert level_by(db, carol, "home")["level"] == "home"
    assert refused(db, carol, "connected")
    assert level_by(db, bob, "connected")["offline"] is False
    level_by(db, bob, "confidential")
    assert level_by(db, bob, "home")["level"] == "home"
    level_by(db, carol, "confidential")
    assert level_by(db, admin, "connected")["level"] == "connected"


def test_closing_again_does_not_take_it_over(users):
    db, (admin, bob, carol) = users
    level_by(db, bob, "confidential")
    level_by(db, carol, "confidential")
    assert refused(db, carol, "home") and refused(db, carol, "connected")
    assert level_by(db, bob, "connected")["level"] == "connected"


def test_who_closed_each_step_survives_a_restart(users):
    db, (admin, bob, carol) = users
    level_by(db, bob, "home")
    level_by(db, carol, "confidential")
    netguard.reset_for_tests()
    assert netguard.may_open("home", carol.id) and not netguard.may_open("home", bob.id)
    assert not netguard.may_open("connected", carol.id)


def test_the_old_switch_means_confidential(users):
    db, (admin, bob, carol) = users
    level_by(db, bob, "home")
    assert put_offline(OfflineSwitch(enabled=True), current_user=carol, db=db)["level"] == "confidential"
    key = auth.desktop_key(auth.settings.SECRET_KEY)
    assert put_offline_desktop(OfflineSwitch(enabled=False), x_desktop_key=key)["level"] == "connected"
    assert put_offline_desktop(OfflineSwitch(enabled=True), x_desktop_key=key)["level"] == "confidential"


def test_the_desktop_app_can_only_tighten_when_it_says_so(net):
    key = auth.desktop_key(auth.settings.SECRET_KEY)
    put = lambda level, tighten: put_level_desktop(DesktopLevelSwitch(level=level, tighten=tighten), x_desktop_key=key)["level"]  # noqa: E731
    assert put("confidential", False) == "confidential"
    assert put("home", True) == "confidential"
    assert put("home", False) == "home"
    assert put("connected", False) == "connected"
    assert put("home", True) == "home"
    with pytest.raises(HTTPException) as e:
        put_level_desktop(DesktopLevelSwitch(level="connected"), x_desktop_key="nope")
    assert e.value.status_code == 403 and netguard.level() == "home"


def test_the_routes(net):
    from fastapi.testclient import TestClient
    from app.main import app
    client = TestClient(app)
    key = {"X-Desktop-Key": auth.desktop_key(auth.settings.SECRET_KEY)}
    assert client.put("/api/v1/privacy/level", json={"level": "home"}).status_code == 401
    assert client.put("/api/v1/privacy/level/desktop", json={"level": "home"}).status_code == 403
    assert client.put("/api/v1/privacy/level/desktop", json={"level": "open"}, headers=key).status_code == 422
    r = client.put("/api/v1/privacy/level/desktop", json={"level": "home"}, headers=key)
    assert r.status_code == 200 and r.json()["level"] == "home" and r.json()["offline"] is True
    client.put("/api/v1/privacy/level/desktop", json={"level": "connected"}, headers=key)


def test_an_unknown_level_is_refused(net):
    with pytest.raises(ValueError):
        netguard.set_level("open")
    assert netguard.level() == "connected"
