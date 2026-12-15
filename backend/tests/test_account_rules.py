"""Who may create an account and watch a folder on the engine without Docker, and what a new password ends (2.7.1)."""
import uuid

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.api import auth, system
from app.api.auth import ChangePasswordRequest, UserCreate, create_access_token, get_password_hash
from app.db import models
from app.db.session import SessionLocal
from app.main import app
from app_requests import app_request

client = TestClient(app)
REGISTER = "/api/v1/auth/register"


@pytest.fixture
def db(monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "c" * 64)
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def native(monkeypatch):
    monkeypatch.setenv("STARKLLM_NATIVE_ENGINE", "1")


def _by_app(path, body, headers=None):
    return app_request(client, "POST", path, body=body, headers=headers)


def _new():
    return {"username": f"acc_{uuid.uuid4().hex[:8]}", "password": "secret123"}


def _account(db, **kw):
    u = models.User(username=f"acc_{uuid.uuid4().hex[:8]}", hashed_password=get_password_hash("secret123"), **kw)
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_an_account_needs_the_app_or_the_administrator(db, native):
    body = _new()
    assert client.post(REGISTER, json=body).status_code == 403
    assert client.post(REGISTER, json=body, headers={"X-StarkLLM-App": f"{'0' * 64}.{'0' * 96}.{'0' * 64}"}).status_code == 403
    assert client.post(REGISTER, content=b'{"username":"x","password":"secret123"}', headers={"Origin": "null"}).status_code == 403
    assert db.query(models.User).filter(models.User.username == body["username"]).first() is None


def test_the_app_window_still_creates_accounts(db, native):
    r = _by_app(REGISTER, _new())
    assert r.status_code == 200, r.text


def test_the_public_fallback_secret_opens_nothing(db, native, monkeypatch):
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "starkllm_research_beta_secure_fallback_key_2026_change_in_production")
    assert client.post("/api/v1/engine/proof", json={"challenge": "a" * 64}).status_code == 403
    assert client.post(REGISTER, json=_new()).status_code == 403


def test_the_administrators_session_may_an_ordinary_one_and_a_phone_may_not(db, native, monkeypatch):
    admin, other = _account(db), _account(db)
    monkeypatch.setattr(system, "is_admin", lambda user, _db: user.id == admin.id)
    assert client.post(REGISTER, json=_new(), headers=_bearer(auth.session_token(other))).status_code == 403
    assert client.post(REGISTER, json=_new(), headers=_bearer(auth.session_token(admin, kind=auth.PHONE_KIND))).status_code == 403
    assert client.post(REGISTER, json=_new(), headers=_bearer("nonsense")).status_code == 401
    assert client.post(REGISTER, json=_new(), headers=_bearer(auth.session_token(admin))).status_code == 200


EXAMPLE = "starkllm_research_beta_secure_fallback_key_2026_change_in_production"


def test_in_docker_the_app_or_the_administrator_creates_accounts(db, monkeypatch):
    monkeypatch.delenv("STARKLLM_NATIVE_ENGINE", raising=False)
    admin = _account(db)
    r = client.post(REGISTER, json=_new())
    assert r.status_code == 403 and "python -m app.create_account" in r.json()["detail"]
    assert _by_app(REGISTER, _new()).status_code == 200
    monkeypatch.setattr(system, "is_admin", lambda user, _db: user.id == admin.id)
    assert client.post(REGISTER, json=_new(), headers=_bearer(auth.session_token(admin))).status_code == 200


def test_in_docker_with_the_example_key_the_web_ui_adds_accounts_but_not_the_first(db, monkeypatch):
    monkeypatch.delenv("STARKLLM_NATIVE_ENGINE", raising=False)
    _account(db)
    for key in (EXAMPLE, "dev_secret_key_please_change_in_production"):
        monkeypatch.setattr(auth.settings, "SECRET_KEY", key)
        assert client.get("/api/v1/version").json()["own_key"] is False
        assert client.post(REGISTER, json=_new()).status_code == 200
    monkeypatch.setattr(auth.settings, "SECRET_KEY", "c" * 64)
    assert client.get("/api/v1/version").json()["own_key"] is True


def _fresh(tmp_path, script, **env):
    """A start of its own: an empty data folder, nothing of the other tests."""
    import os
    import subprocess
    import sys
    tests = os.path.dirname(os.path.abspath(__file__))
    (tmp_path / "data").mkdir(exist_ok=True)
    e = {**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(tests), tests, os.environ.get("PYTHONPATH", "")]),
         "PYTEST_CURRENT_TEST": "x", **env}
    e.pop("STARKLLM_NATIVE_ENGINE", None)
    e.setdefault("PYTHONIOENCODING", "utf-8")   # Windows: the same encoding on both sides of the pipe
    r = subprocess.run([sys.executable, "-W", "ignore", "-c", script], cwd=tmp_path, env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=240)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-4000:]
    return r.stdout


FIRST = """
from fastapi.testclient import TestClient
from app.main import app
from app.db import models
from app.db.session import SessionLocal
from app_requests import app_request
c = TestClient(app)
body = {"username": "anna", "password": "secret123"}
r = c.post("/api/v1/auth/register", json=body)
print("without proof", r.status_code)
assert "python -m app.create_account" in r.json()["detail"]
s = SessionLocal(); assert s.query(models.User).count() == 0
from app.core import app_auth
if app_auth.available():
    print("own session", app_request(c, "POST", "/api/v1/auth/desktop-session").status_code)
    print("app", app_request(c, "POST", "/api/v1/auth/register", body=body).status_code)
    print("own session after", app_request(c, "POST", "/api/v1/auth/desktop-session").status_code)
"""


def test_docker_first_start_with_a_key_of_its_own(tmp_path):
    out = _fresh(tmp_path, FIRST, SECRET_KEY="e" * 64)
    assert [x for x in out.splitlines() if x[:3] in ("wit", "own", "app")] == ["without proof 403", "own session 200", "app 200", "own session after 200"]


OLD_LOCAL = """
from app.main import app
from app.api import auth
from app.db import models
from app.db.session import SessionLocal
s = SessionLocal()
s.add(models.User(username="local", hashed_password=auth.get_password_hash("not known"), own_password=None)); s.commit()
"""
RUN = "import io, sys; sys.stdin = io.StringIO({!r}); from app.local_password import main; raise SystemExit(main({!r}))"


def test_an_old_local_account_without_the_desktop_app_gets_a_password_by_command(tmp_path):
    create = "import io, sys, contextlib; e = io.StringIO(); sys.stdin = io.StringIO('secret123\\n')\nfrom app.create_account import main\nwith contextlib.redirect_stderr(e): code = main(['x', 'anna'])\nprint(code, e.getvalue())"
    for key in ("e" * 64, EXAMPLE, "dev_secret_key_please_change_in_production"):
        d = tmp_path / key[:8]
        d.mkdir()
        _fresh(d, OLD_LOCAL, SECRET_KEY=key)
        out = _fresh(d, create, SECRET_KEY=key)
        assert out.startswith("1 ") and "python -m app.local_password" in out
        _fresh(d, "import sys, io; sys.stdin = io.StringIO('x\\n'); from app.local_password import main; assert main(['x', 'typed-password']) == 2", SECRET_KEY=key)
        _fresh(d, "import sys, io; sys.stdin = io.StringIO('short\\n'); from app.local_password import main; assert main(['x']) == 1", SECRET_KEY=key)
        assert "The password is saved" in _fresh(d, RUN.format("chosen123\n", ["x"]), SECRET_KEY=key)
        assert "Account created: anna" in _fresh(d, create, SECRET_KEY=key), "now the second account"
        check = ("from fastapi.testclient import TestClient; from app.main import app; c = TestClient(app); "
                 "print([c.post('/api/v1/auth/login', data={'username': u, 'password': p}).status_code for u, p in (('local', 'chosen123'), ('local', 'not known'), ('anna', 'secret123'))])")
        assert "[200, 401, 200]" in _fresh(d, check, SECRET_KEY=key)
        # a chosen password is not replaced by the command
        _fresh(d, "import sys, io; sys.stdin = io.StringIO('other1234\\n'); from app.local_password import main; assert main(['x']) == 1", SECRET_KEY=key)
        assert "[200, 401, 200]" in _fresh(d, check, SECRET_KEY=key)


def test_a_new_key_leaves_what_is_stored_readable(tmp_path):
    import base64
    data_key = base64.b64encode(b"k" * 32).decode()
    write = """
from app.main import app
from app.api import auth
from app.core import crypto
from app.core.protection import protection
from app.db import models
from app.db.session import SessionLocal
import base64, os
from app.services import vault
protection.save_state(enabled=True, key_id=crypto.key_id(base64.b64decode(os.environ["STARKLLM_DATA_KEY"])))
s = SessionLocal()
u = models.User(username="anna", hashed_password=auth.get_password_hash("secret123"), own_password=1, profile_context="my private profile")
s.add(u); s.commit()
w = models.Workspace(name="Letters", user_id=u.id); s.add(w); s.commit()
vault.write_text("data/x.txt", "text of a document")
print(auth.session_token(u))
"""
    read = """
import sys, sqlite3
from fastapi.testclient import TestClient
from app.main import app
from app.services import vault
c = TestClient(app)
raw = open("data/starkllm.db", "rb").read() + open("data/x.txt", "rb").read()
assert b"my private profile" not in raw and b"text of a document" not in raw
old = {"Authorization": "Bearer " + OLD}
print("old session", c.get("/api/v1/auth/me", headers=old).status_code)
t = c.post("/api/v1/auth/login", data={"username": "anna", "password": "secret123"}).json()["access_token"]
h = {"Authorization": "Bearer " + t}
print(c.get("/api/v1/auth/me", headers=h).json()["profile_context"], [w["name"] for w in c.get("/api/v1/workspaces/", headers=h).json()], vault.read_text("data/x.txt", encoding="utf-8"))
"""
    token = _fresh(tmp_path, write, SECRET_KEY="dev_secret_key_please_change_in_production", STARKLLM_DATA_KEY=data_key).strip().splitlines()[-1]
    out = _fresh(tmp_path, f"OLD = {token!r}\n" + read, SECRET_KEY="n" * 64, STARKLLM_DATA_KEY=data_key)
    assert "old session 401" in out and "my private profile ['Letters'] text of a document" in out


def test_docker_first_start_with_the_example_key_in_development(tmp_path):
    dev = {"SECRET_KEY": EXAMPLE, "STARKLLM_ENV": "development"}
    assert "without proof 403" in _fresh(tmp_path, FIRST, **dev)
    cli = "import io, sys; sys.stdin = io.StringIO('secret123\\n'); from app.create_account import main; raise SystemExit(main(['x', 'anna']))"
    assert "Account created: anna" in _fresh(tmp_path, cli, **dev)
    again = "import io, sys; sys.stdin = io.StringIO('short\\n'); from app.create_account import main; assert main(['x', 'bob']) == 1; sys.stdin = io.StringIO('secret123\\n'); assert main(['x', 'Anna']) == 1"
    _fresh(tmp_path, again, **dev)
    assert not (tmp_path / "data" / "engine-secret.key").exists()


def test_docker_first_start_with_the_example_key_makes_a_key_of_its_own(tmp_path):
    # #576: outside development the example key is never used; the engine starts with a key of its own, as with one set
    out = _fresh(tmp_path, FIRST, SECRET_KEY=EXAMPLE)
    assert [x for x in out.splitlines() if x[:3] in ("wit", "own", "app")] == ["without proof 403", "own session 200", "app 200", "own session after 200"]
    import re
    key = (tmp_path / "data" / "engine-secret.key").read_text(encoding="utf-8")
    assert re.fullmatch(r"[0-9a-f]{64}", key)
    # the next start and a command in the same container use the same key: a session of before still counts
    token = _fresh(tmp_path, "from app.api import auth; from app.db.session import SessionLocal; from app.db import models\n"
                   "print(auth.session_token(SessionLocal().query(models.User).first()))", SECRET_KEY=EXAMPLE).strip().splitlines()[-1]
    me = ("from fastapi.testclient import TestClient; from app.main import app; from app.core import config\n"
          f"print(TestClient(app).get('/api/v1/auth/me', headers={{'Authorization': 'Bearer {token}'}}).status_code, config.SECRET_KEY_SOURCE)")
    assert "200 stored" in _fresh(tmp_path, me, SECRET_KEY="dev_secret_key_please_change_in_production")
    assert (tmp_path / "data" / "engine-secret.key").read_text(encoding="utf-8") == key
    # a key set in .env is used as it is, and the stored one is left alone
    assert "401 set" in _fresh(tmp_path, me, SECRET_KEY="f" * 64)


def test_serve_native_says_that_there_is_no_container():
    import os
    src = open(os.path.join(os.path.dirname(__file__), "..", "serve_native.py"), encoding="utf-8").read()
    assert 'os.environ["STARKLLM_NATIVE_ENGINE"] = "1"' in src
    # the server is started as uvicorn.Server (not uvicorn.run), so that the desktop app can end it between two writes
    # to the search index (watch_stop_file)
    assert src.index("STARKLLM_NATIVE_ENGINE") < src.index("uvicorn.Server(") < src.index("server.run()")


def test_a_folder_is_watched_only_when_the_desktop_app_asks(db, native, tmp_path):
    u = _account(db)
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    body = {"folder_path": str(tmp_path), "workspace_id": ws.id}
    h = _bearer(auth.session_token(u))
    for path in ("/api/v1/watch-folders/", "/api/v1/watch-folders"):
        assert client.post(path, json=body, headers=h).status_code == 403
    assert _by_app("/api/v1/watch-folders/", body, h).status_code == 200
    # looking at the list and removing needs no more than the account
    folders = client.get("/api/v1/watch-folders/", headers=h).json()
    assert client.delete(f"/api/v1/watch-folders/{folders[0]['id']}", headers=h).status_code == 200


def _only(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.session import Base
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)()


def test_the_account_of_the_pc_still_opens_with_a_second_account(db, tmp_path):
    own = _only(tmp_path)
    auth.desktop_session(db=own)
    auth.register(UserCreate(username="anna", password="secret123"), db=own)
    t = auth.desktop_session(db=own)["access_token"]
    local = auth.get_current_user(token=t, db=own)
    assert local.username == "local"
    # with a password of its own the normal login is used
    auth.change_password(ChangePasswordRequest(new_password="chosen123"), current_user=local, db=own)
    with pytest.raises(HTTPException) as e:
        auth.desktop_session(db=own)
    assert e.value.status_code == 409
    own.close()


def test_a_local_account_of_an_older_version_gets_a_password_before_there_is_a_second_account(db, tmp_path):
    own = _only(tmp_path)
    auth.desktop_session(db=own)
    own.query(models.User).update({"own_password": None})
    own.commit()
    assert auth.desktop_session(db=own)["access_token"]      # alone: as before
    with pytest.raises(HTTPException) as e:
        auth.register(UserCreate(username="anna", password="secret123"), db=own)
    assert e.value.status_code == 409 and e.value.detail == auth.LOCAL_FIRST_DOCKER
    assert [(u.username, u.own_password) for u in own.query(models.User)] == [("local", None)], "nothing changed by itself"
    t = auth.desktop_session(db=own)["access_token"]         # not locked out
    local = auth.get_current_user(token=t, db=own)
    auth.change_password(ChangePasswordRequest(new_password="chosen123"), current_user=local, db=own)
    auth.register(UserCreate(username="anna", password="secret123"), db=own)
    with pytest.raises(HTTPException) as e:                  # two accounts and a password: the login page
        auth.desktop_session(db=own)
    assert e.value.status_code == 409
    own.refresh(local)
    assert auth.verify_password("chosen123", local.hashed_password)
    own.close()


def test_a_phone_neither_sets_nor_changes_a_password(db):
    for own in (None, 0, 1):
        u = db.query(models.User).filter(models.User.username == "local").first() or models.User(username="local")
        u.hashed_password, u.own_password = get_password_hash("secret123"), own
        db.add(u)
        db.commit()
        change = lambda h: client.post("/api/v1/auth/change-password", json={"new_password": "another456", "current_password": "secret123"}, headers=h)
        assert change(_bearer(auth.session_token(u, kind=auth.PHONE_KIND))).status_code == 403
        assert change({**_bearer(auth.session_token(u)), "x-starkllm-phone": "1"}).status_code == 403
        db.refresh(u)
        assert auth.verify_password("secret123", u.hashed_password) and u.own_password == own
        assert change(_bearer(auth.session_token(u))).status_code == 200
    db.query(models.User).filter(models.User.username == "local").delete()
    db.commit()


def test_names_are_unique_whatever_their_case(db, native):
    name = f"Ägnes_{uuid.uuid4().hex[:6]}"
    assert _by_app(REGISTER, {"username": name, "password": "secret123"}).status_code == 200
    for other in (name.lower(), name.upper(), f" {name} "):
        assert _by_app(REGISTER, {"username": other, "password": "secret123"}).status_code == 400, other


def _login(name, pw="secret123"):
    return client.post("/api/v1/auth/login", data={"username": name, "password": pw}).status_code


@pytest.mark.parametrize("name", ["Özgür", "İlker", "ışıl", "Straße", "ΣΊΣΥΦΟΣ", "José", "Иван", "张三"])
def test_a_name_signs_in_the_way_it_is_compared_at_the_start(db, native, name):
    import unicodedata
    name = f"{name}{uuid.uuid4().hex[:6]}"
    assert _by_app(REGISTER, {"username": name, "password": "secret123"}).status_code == 200
    forms = {name, f" {name} ", name.casefold(), unicodedata.normalize("NFD", name), unicodedata.normalize("NFC", name)}
    for form in forms:
        assert _login(form) == 200, form
        assert _by_app(REGISTER, {"username": form, "password": "secret123"}).status_code == 400, form
    assert _login(name, "wrong") == 401 and _login(name + "x") == 401


def test_a_new_name_has_one_form_and_nothing_invisible(db, native):
    tail = uuid.uuid4().hex[:6]
    assert _by_app(REGISTER, {"username": f"Ｍax{tail}", "password": "secret123"}).status_code == 200
    assert db.query(models.User).filter(models.User.username == f"Max{tail}").count() == 1, "stored in one form"
    for form in (f"Max{tail}", f"Ｍａｘ{tail}", f"max{tail}", f"max{tail}\u200b"):
        assert _login(form) == 200, form
        assert _by_app(REGISTER, {"username": form, "password": "secret123"}).status_code == 400, form
    for bad in (f"a{tail}\u200b", f"a\u202e{tail}", f"a\u00ad{tail}", f"a\u200c{tail}", f"a\u200cb{tail}", f"a\u0007{tail}", f"a\u2028{tail}", "\u200b\u200d", "\u2060"):
        r = _by_app(REGISTER, {"username": bad, "password": "secret123"})
        assert r.status_code == 400 and "cannot be seen" in r.json()["detail"], repr(bad)
    assert _by_app(REGISTER, {"username": "lo\u200bcal", "password": "secret123"}).status_code == 400
    assert _by_app(REGISTER, {"username": "ｌｏｃａｌ", "password": "secret123"}).status_code == 400


def test_an_older_name_with_such_characters_keeps_signing_in(db):
    tail = uuid.uuid4().hex[:6]
    for i, n in enumerate((f"Ali\u200cReza{tail}", f"ﬁn{tail}", f"AliReza{tail}")):
        db.add(models.User(username=n, hashed_password=get_password_hash(f"secret{i}")))
    db.commit()
    assert _login(f"Ali\u200cReza{tail}", "secret0") == 200 and _login(f"ali\u200creza{tail}", "secret0") == 200
    assert _login(f"ﬁn{tail}", "secret1") == 200 and _login(f"fin{tail}", "secret1") == 200
    assert _login(f"AliReza{tail}", "secret2") == 200 and _login(f"alireza{tail}", "secret2") == 200
    assert _login(f"AliReza{tail}", "secret0") == 401


ALI = "\u0639\u0644\u06cc\u200c\u0631\u0636\u0627"


def _fa():
    """A part of a name in Persian letters, different each time."""
    return "".join("\u0627\u0628\u067e\u062a\u062b\u062c\u0686\u062d\u062e\u062f\u0630\u0631\u0632\u0698\u0633\u0634"[int(c, 16)] for c in uuid.uuid4().hex[:8])


Z = "\u200c"


def test_a_half_space_between_two_arabic_letters_is_allowed_in_a_new_name():
    from app.core.names import may_be_new, stored_form
    z = "\u200c"
    good = [ALI, f"\u0645\u06cc{z}\u062e\u0648\u0627\u0647\u0645", f"\u0639\u0644\u06cc{z}\u0631\u0636\u0627 \u0627\u062d\u0645\u062f\u06cc", f"\u0643{z}\u0628", f"\u0646\u0633\u0631\u06cc\u0646{z}\u0627\u0644\u0633\u0627\u062f\u0627\u062a{z}\u0645\u0648\u0633\u0648\u06cc", f"\u067e{z}\u06af", f"\u06be{z}\u06d2", f"Anna \u0639\u0644\u06cc{z}\u0631\u0636\u0627"]
    for n in good:
        assert may_be_new(stored_form(n)), n
    bad = [f"{z}\u0639\u0644\u06cc", f"\u0639\u0644\u06cc{z}", f"\u0639\u0644\u06cc{z}{z}\u0631\u0636\u0627", f"\u0639\u0644\u06cc {z}\u0631\u0636\u0627", f"\u0639\u0644\u06cc{z} \u0631\u0636\u0627", f"a{z}b", f"\u0639\u0644\u06cc{z}a", f"a{z}\u0639", f"\u06f1{z}\u06f2", f"\u0639{z}\u06f2", f"\u0639\u0644\u06cc{z}-\u0631\u0636\u0627", f"\u0639\u0640{z}\u0639", f"\u0639\u064e{z}\u0639",
           f"\u0639{z}\u060c", z, f"{z}{z}", f"\u0639\u200d\u0639", f"\u0639\u200b\u0639", f"\u0639\u200f\u0639", f"\u0639\u200e\u0639", f"\u0639\u061c\u0639", f"\u0639\u2060\u0639", f"\u0639\ufeff\u0639", f"\u0639\u00ad\u0639", f"\u0639{z}\u200d\u0639", f"\u0639\u202b\u0639", "\u0915\u200c\u0915"]
    for n in bad:
        assert not may_be_new(stored_form(n)), repr(n)
    assert stored_form(f" {ALI} ") == ALI and ALI.encode("utf-8") == "\u0639\u0644\u06cc".encode() + b"\xe2\x80\x8c" + "\u0631\u0636\u0627".encode()


def test_names_that_differ_in_half_spaces_are_one_account(db, native):
    from urllib.parse import quote
    f = _fa()
    name, without, spaced = f"{f}\u200c\u0631\u0636\u0627", f"{f}\u0631\u0636\u0627", f"{f} \u0631\u0636\u0627"
    assert _by_app(REGISTER, {"username": name, "password": "secret123"}).status_code == 200
    row = db.query(models.User).filter(models.User.username == name).one()
    assert (row.username, row.name_key) == (name, without), "stored as typed, with the key beside it"
    for other in (without, name, f" {name} ", f"{f[:2]}\u200c{f[2:]}\u0631\u0636\u0627"):
        r = _by_app(REGISTER, {"username": other, "password": "secret123"})
        assert r.status_code == 400 and r.json()["detail"] == "Username already registered", repr(other)
    # signing in: with it, without it, at another place; not with a space
    for form in (name, without, f"{f[:2]}\u200c{f[2:]}\u0631\u0636\u0627", f"{name}\u200c", f" {name} "):
        assert _login(form) == 200, repr(form)
    assert _login(spaced) == 401 and _login(name, "wrong") == 401
    # the other way round: without first
    g = _fa()
    assert _by_app(REGISTER, {"username": f"{g}\u0631\u0636\u0627", "password": "secret123"}).status_code == 200
    assert _by_app(REGISTER, {"username": f"{g}\u200c\u0631\u0636\u0627", "password": "secret123"}).status_code == 400
    assert _login(f"{g}\u200c\u0631\u0636\u0627") == 200
    # with a space it is another name, as it reads
    assert _by_app(REGISTER, {"username": spaced, "password": "other1234"}).status_code == 200
    assert _login(spaced, "other1234") == 200 and _login(spaced) == 401 and _login(without) == 200
    # as bytes: JSON with and without escapes, the form of the login page, the session (JWT)
    import json as j
    for ascii_only in (True, False):
        body = j.dumps({"username": name, "password": "secret123"}, ensure_ascii=ascii_only).encode()
        from app_requests import signed
        r = client.post(REGISTER, content=body, headers=signed(client, "POST", REGISTER, body))
        assert r.json()["detail"] == "Username already registered"
    r = client.post("/api/v1/auth/login", content=f"username={quote(name)}&password=secret123", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert "%E2%80%8C" in quote(name) and r.status_code == 200
    h = _bearer(r.json()["access_token"])
    assert r.json()["access_token"].isascii()
    me = client.get("/api/v1/auth/me", headers=h)
    assert me.json()["username"] == name and "\u200c".encode() in me.content
    phone = app_request(client, "POST", "/api/v1/auth/phone-session", headers=h)
    assert client.get("/api/v1/auth/me", headers=_bearer(phone.json()["access_token"])).json()["username"] == name
    r = client.post("/api/v1/auth/change-password", json={"new_password": "another456", "current_password": "secret123"}, headers=h)
    assert r.status_code == 200 and _login(without, "another456") == 200
    # sharing a workspace: invited by the name in any of the forms
    owner = _account(db)
    ws = client.post("/api/v1/household/workspaces", json={"name": f"W{f}"}, headers=_bearer(auth.session_token(owner))).json()["id"]
    invite = lambda n: client.post(f"/api/v1/household/workspaces/{ws}/invite", json={"username": n}, headers=_bearer(auth.session_token(owner)))
    assert invite(without).json()["user_id"] == row.id
    assert invite(name).status_code == 409 and invite(f"{f}  \u0631\u0636\u0627").status_code == 404
    listed = client.get("/api/v1/household", headers=_bearer(auth.session_token(owner)))
    if listed.status_code == 200:
        assert name in listed.text or j.dumps(name)[1:-1] in listed.text
    # nothing is named after the account: the folders and collections carry its number
    from app.services.rag_service import rag_service
    assert name not in rag_service.get_or_create_kb_collection(row.id).name


def test_the_key_of_a_name_is_unique_in_the_database_itself(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import sessionmaker
    from app.core.names import name_key
    from app.db.schema import ensure_schema
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}")
    ensure_schema(engine)
    make = sessionmaker(bind=engine)
    one = make()
    one.add(models.User(username=ALI, name_key=name_key(ALI), hashed_password="x"))
    one.commit()
    with engine.begin() as c:
        # what SQLite's own lower() would say: two different names
        assert c.exec_driver_sql("SELECT lower(?) = lower(?)", (ALI, ALI.replace("\u200c", ""))).scalar() == 0
        assert c.exec_driver_sql("SELECT lower('Ö') = 'ö'").scalar() == 0
        assert c.exec_driver_sql("SELECT hex(username), hex(name_key) FROM users").one() == (ALI.encode().hex().upper(), "\u0639\u0644\u06cc\u0631\u0636\u0627".encode().hex().upper())
    # another program (the command in the container) at the same moment, past every check in Python
    two = make()
    two.add(models.User(username="\u0639\u0644\u06cc\u0631\u0636\u0627", name_key=name_key("\u0639\u0644\u06cc\u0631\u0636\u0627"), hashed_password="x"))
    with pytest.raises(IntegrityError):
        two.commit()
    two.rollback()
    with pytest.raises(HTTPException) as e:
        auth.register(UserCreate(username="\u0639\u0644\u06cc\u0631\u0636\u0627", password="secret123"), db=two)
    assert e.value.status_code == 400
    auth.register(UserCreate(username="\u0639\u0644\u06cc \u0631\u0636\u0627", password="secret123"), db=two)
    assert [u.name_key for u in two.query(models.User).order_by(models.User.id)] == ["\u0639\u0644\u06cc\u0631\u0636\u0627", "\u0639\u0644\u06cc \u0631\u0636\u0627"]


def test_older_names_with_half_spaces_and_other_invisible_characters_keep_working(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from fastapi.security import OAuth2PasswordRequestForm
    from app.db.schema import ensure_schema
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}")
    ensure_schema(engine)
    old = [ALI, "\u0639\u0644\u06cc\u0631\u0636\u0627", "\u200c\u0639\u0644\u06cc", "\u0631\u0636\u0627\u200c\u200c\u0627\u062d\u0645\u062f", "Ali\u200dReza", "Ben\u200b", "\u200b", "Ben"]
    with engine.begin() as c:
        for i, n in enumerate(old):
            c.exec_driver_sql("INSERT INTO users (username, hashed_password) VALUES (?, ?)", (n, get_password_hash(f"secret{i}")))
    for _ in range(2):   # every start
        ensure_schema(engine)
    db = sessionmaker(bind=engine)()
    assert [u.name_key for u in db.query(models.User).order_by(models.User.id)] == ["\u0639\u0644\u06cc\u0631\u0636\u0627", None, "\u0639\u0644\u06cc", "\u0631\u0636\u0627\u0627\u062d\u0645\u062f", "alireza", "ben", None, None]
    for i, n in enumerate(old):
        form = OAuth2PasswordRequestForm(username=n, password=f"secret{i}")
        token = auth.login(form, db=db)["access_token"]
        assert auth.get_current_user(token=token, db=db).username == n, repr(n)
        with pytest.raises(HTTPException):
            auth.login(OAuth2PasswordRequestForm(username=n, password=f"secret{i + 1}"), db=db)
    for taken in ("\u0639\u0644\u06cc\u0631\u0636\u0627", ALI, "ben", "AliReza", "\u0631\u0636\u0627\u200c\u0627\u062d\u0645\u062f"):
        with pytest.raises(HTTPException) as e:
            auth.register(UserCreate(username=taken, password="secret123"), db=db)
        assert e.value.status_code == 400, repr(taken)


def test_persian_and_arabic_yeh_kaf_and_digits_are_the_same_in_a_name(db, native):
    from app.core.names import name_key
    yeh, alef_maksura, arabic_yeh, kaf, arabic_kaf = "\u06cc", "\u0649", "\u064a", "\u06a9", "\u0643"
    assert name_key("\u0639\u0644" + yeh) == name_key("\u0639\u0644" + arabic_yeh) == name_key("\u0639\u0644" + alef_maksura) == "\u0639\u0644\u06cc"
    assert name_key(arabic_kaf + "\u0631" + arabic_yeh + "\u0645") == name_key(kaf + "\u0631" + yeh + "\u0645")
    assert name_key("a\u06f1\u06f2\u06f3") == name_key("a\u0661\u0662\u0663") == name_key("a123") == name_key("ａ１２３") == "a123"
    # nothing else is joined
    apart = ["\u0639\u0644\u06cc", "\u0639\u0644\u0647", "\u0639\u0644\u0626", "\u0639\u0644\u0627", "\u0639\u0644\u06d2", "\u0639\u0644\u0629", "Anna", "Аnnа", "о", "o", "\u06391", "\u0639I", "\u0647", "\u0629", "\u0627", "\u0623", "\u0648", "\u0624"]
    assert len({name_key(n) for n in apart}) == len(apart)
    f = _fa()
    for first, others in (("\u0639\u0644" + yeh, ("\u0639\u0644" + arabic_yeh, "\u0639\u0644" + alef_maksura)), (arabic_kaf + "\u0631" + arabic_yeh + "\u0645", (kaf + "\u0631" + yeh + "\u0645", arabic_kaf + "\u0631" + yeh + "\u0645")),
                          ("\u0631\u0636\u0627\u06f1\u06f2", ("\u0631\u0636\u0627\u0661\u0662", "\u0631\u0636\u062712")), ("Reza12", ("reza\u06f1\u06f2", "REZA\u0661\u0662")), ("\u0628" + arabic_yeh + Z + "\u0643", ("\u0628" + yeh + kaf, "\u0628" + yeh + Z + kaf))):
        first = f + first
        assert _by_app(REGISTER, {"username": first, "password": "secret123"}).status_code == 200, first
        row = db.query(models.User).filter(models.User.username == first).one()
        assert row.username == first and row.name_key == name_key(first), "stored as it was typed"
        h = _bearer(client.post("/api/v1/auth/login", data={"username": first, "password": "secret123"}).json()["access_token"])
        assert client.get("/api/v1/auth/me", headers=h).json()["username"] == first
        for other in others:
            other = f + other
            r = _by_app(REGISTER, {"username": other, "password": "secret123"})
            assert r.status_code == 400 and r.json()["detail"] == "Username already registered", other
            assert _login(other) == 200 and _login(other, "wrong") == 401, other
            t = client.post("/api/v1/auth/login", data={"username": other, "password": "secret123"}).json()["access_token"]
            assert client.get("/api/v1/auth/me", headers=_bearer(t)).json()["username"] == first
    owner = _account(db)
    ws = client.post("/api/v1/household/workspaces", json={"name": f"W{f}"}, headers=_bearer(auth.session_token(owner))).json()["id"]
    r = client.post(f"/api/v1/household/workspaces/{ws}/invite", json={"username": f + "\u0639\u0644" + arabic_yeh}, headers=_bearer(auth.session_token(owner)))
    assert r.json()["user_id"] == db.query(models.User).filter(models.User.username == f + "\u0639\u0644" + yeh).one().id
    # each digit of both sets, each alone
    for d in range(10):
        assert name_key(chr(0x660 + d)) == name_key(chr(0x6f0 + d)) == str(d)


def test_older_accounts_that_differ_in_yeh_kaf_or_digits_keep_working(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import sessionmaker
    from fastapi.security import OAuth2PasswordRequestForm
    from app.core.names import name_key
    from app.db.schema import ensure_schema
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}")
    ensure_schema(engine)
    old = ["\u0639\u0644\u064a", "\u0639\u0644\u06cc", "\u0639\u0644\u0649", "\u0631\u0636\u0627\u06f1", "\u0631\u0636\u06271", "\u0643\u0631\u064a\u0645"]
    with engine.begin() as c:
        for i, n in enumerate(old):
            # with the keys of a version that did not join them
            c.exec_driver_sql("INSERT INTO users (username, hashed_password, name_key) VALUES (?, ?, ?)", (n, get_password_hash(f"secret{i}"), n))
    for _ in range(2):
        ensure_schema(engine)
    db = sessionmaker(bind=engine)()
    assert [u.name_key for u in db.query(models.User).order_by(models.User.id)] == ["\u0639\u0644\u06cc", None, None, "\u0631\u0636\u06271", None, "\u06a9\u0631\u06cc\u0645"]
    assert [u.username for u in db.query(models.User).order_by(models.User.id)] == old
    sign_in = lambda n, p: auth.get_current_user(token=auth.login(OAuth2PasswordRequestForm(username=n, password=p), db=db)["access_token"], db=db).username
    for i, n in enumerate(old):
        assert sign_in(n, f"secret{i}") == n
        with pytest.raises(HTTPException):
            sign_in(n, f"secret{(i + 1) % len(old)}")
    assert sign_in("\u06a9\u0631\u06cc\u0645", "secret5") == "\u0643\u0631\u064a\u0645", "the only one of its kind: either keyboard"
    with pytest.raises(HTTPException):
        sign_in("\u0631\u0636\u0627\u0661", "secret3")      # not clear which of the two is meant
    for taken in ("\u0639\u0644\u0649", "\u0631\u0636\u0627\u0661", "\u06a9\u0631\u06cc\u0645"):
        with pytest.raises(HTTPException) as e:
            auth.register(UserCreate(username=taken, password="secret123"), db=db)
        assert e.value.status_code == 400
    db.add(models.User(username="\u06a9\u0631\u064a\u0645", name_key=name_key("\u06a9\u0631\u064a\u0645"), hashed_password="x"))
    with pytest.raises(IntegrityError):     # another program at the same moment
        db.commit()


def test_the_command_takes_a_name_with_a_half_space(tmp_path):
    cli = f"import io, sys; sys.stdin = io.StringIO('secret123\\n'); from app.create_account import main; raise SystemExit(main(['x', {ALI!r}]))"
    assert f"Account created: {ALI}" in _fresh(tmp_path, cli, SECRET_KEY="e" * 64, PYTHONIOENCODING="utf-8")
    again = "import io, sys; sys.stdin = io.StringIO('secret123\\n'); from app.create_account import main; assert main(['x', '\u0639\u0644\u06cc\u0631\u0636\u0627']) == 1; sys.stdin = io.StringIO('secret123\\n'); assert main(['x', 'a\u200cb']) == 1"
    _fresh(tmp_path, again, SECRET_KEY="e" * 64, PYTHONIOENCODING="utf-8")
    import json as j
    import subprocess
    import sys
    # the file that names the last signed-in account
    data = (tmp_path / "data" / "active_session.json").read_text(encoding="utf-8")
    assert j.loads(data)["username"] == ALI


def test_old_accounts_that_differ_in_case_only_both_keep_working(db):
    tail = uuid.uuid4().hex[:6]
    one, two = f"Özgür{tail}", f"özgür{tail}"      # an older version let both be created
    for i, n in enumerate((one, two)):
        db.add(models.User(username=n, hashed_password=get_password_hash(f"secret{i}")))
    db.commit()
    assert (_login(one, "secret0"), _login(two, "secret1")) == (200, 200)
    assert (_login(one, "secret1"), _login(two, "secret0")) == (401, 401)
    assert _login(f"ÖZGÜR{tail}", "secret0") == 401, "not clear which one is meant"
    # only one such account: any case
    alone = models.User(username=f"Ünal{tail}", hashed_password=get_password_hash("secret123"))
    db.add(alone)
    db.commit()
    assert _login(f"ünal{tail}") == 200 and _login(f"ÜNAL{tail}".replace(tail.upper(), tail)) == 200


def test_the_commands_say_it_in_a_sentence_when_the_database_cannot_be_completed(tmp_path):
    run = "import io, sys, contextlib, app.db.schema as s\ndef no(*a, **k): raise s.SchemaFailed('The database could not be brought up to date (x).')\nimport app.api.auth\ns.ensure_schema = no\ne = io.StringIO(); sys.stdin = io.StringIO('secret123\\n')\nfrom app.{0} import main\nwith contextlib.redirect_stderr(e): code = main({1!r})\nprint(code, e.getvalue())"
    for module, argv in (("create_account", ["x", "anna"]), ("local_password", ["x"])):
        out = _fresh(tmp_path, run.format(module, argv), SECRET_KEY="e" * 64)
        assert out.startswith("1 The database could not be brought up to date") and "Traceback" not in out


def test_two_accounts_at_the_same_moment_are_one(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.db.schema import ensure_schema
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}", connect_args={"check_same_thread": False, "timeout": 30})
    ensure_schema(engine)
    make = sessionmaker(bind=engine)

    def one(i):
        s = make()
        try:
            auth.register(UserCreate(username="Anna" if i % 2 else "anna", password="secret123"), db=s)
            return 200
        except HTTPException as e:
            return e.status_code
        finally:
            s.close()
    with ThreadPoolExecutor(8) as ex:
        assert sorted(ex.map(one, range(8))) == [200] + [400] * 7
    # another process (the lock does not hold there): the index of the database does
    from sqlalchemy.exc import IntegrityError
    s = make()
    from app.core.names import name_key
    s.add(models.User(username="ANNA", name_key=name_key("ANNA"), hashed_password="x"))
    with pytest.raises(IntegrityError):
        s.commit()
    s.close()


def test_a_database_that_has_such_names_already_is_kept(tmp_path):
    from sqlalchemy import create_engine
    from app.db.schema import ensure_schema
    engine = create_engine(f"sqlite:///{tmp_path / 'own.db'}")
    ensure_schema(engine)
    with engine.begin() as c:
        c.exec_driver_sql("INSERT INTO users (username, hashed_password) VALUES ('Anna','x'), ('anna','x'), ('Ben','x')")
    for _ in range(2):
        ensure_schema(engine)
        with engine.begin() as c:
            assert c.exec_driver_sql("SELECT username, name_key FROM users ORDER BY id").all() == [("Anna", "anna"), ("anna", None), ("Ben", "ben")]


def test_with_two_accounts_already_there_nothing_changes(db, tmp_path):
    own = _only(tmp_path)
    auth.desktop_session(db=own)
    auth.register(UserCreate(username="anna", password="secret123"), db=own)
    own.query(models.User).update({"own_password": None})    # both made by an older version
    own.commit()
    with pytest.raises(HTTPException) as e:
        auth.desktop_session(db=own)
    assert e.value.status_code == 409
    auth.register(UserCreate(username="bob", password="secret123"), db=own)
    own.close()


def test_a_new_password_needs_the_old_one_and_ends_every_session(db):
    body = _new()
    _by_app(REGISTER, body)
    login = lambda pw: client.post("/api/v1/auth/login", data={"username": body["username"], "password": pw})
    first, second = login("secret123").json()["access_token"], login("secret123").json()["access_token"]
    change = lambda token, **kw: client.post("/api/v1/auth/change-password", json=kw, headers=_bearer(token))
    me = lambda token: client.get("/api/v1/auth/me", headers=_bearer(token))
    assert me(first).json()["has_password"] is True
    assert change(first, new_password="another456").status_code == 403
    assert change(first, new_password="another456", current_password="wrong-one").status_code == 403
    r = change(first, new_password="another456", current_password="secret123")
    assert r.status_code == 200
    assert me(first).status_code == 401 and me(second).status_code == 401
    assert me(r.json()["access_token"]).status_code == 200
    assert login("secret123").status_code == 401 and login("another456").status_code == 200


def test_sessions_of_an_older_version_run_on_until_the_password_is_changed(db):
    u = _account(db)                     # made by an older version: own_password is empty
    old = create_access_token({"sub": u.username})
    assert client.get("/api/v1/auth/me", headers=_bearer(old)).status_code == 200
    client.post("/api/v1/auth/change-password", json={"new_password": "another456", "current_password": "secret123"}, headers=_bearer(old))
    assert client.get("/api/v1/auth/me", headers=_bearer(old)).status_code == 401


def test_a_password_chosen_in_an_older_version_is_not_bypassed_when_this_version_comes_back(db, tmp_path):
    own = _only(tmp_path)
    old_session = create_access_token({"sub": "local"})
    auth.desktop_session(db=own)
    auth.register(UserCreate(username="anna", password="secret123"), db=own)
    local = own.query(models.User).filter(models.User.username == "local").first()
    assert auth.desktop_session(db=own)["access_token"]
    # the older version changes the password and knows nothing else
    local.hashed_password = get_password_hash("chosen-in-2.7.0")
    own.commit()
    with pytest.raises(HTTPException) as e:
        auth.desktop_session(db=own)
    assert e.value.status_code == 409
    assert auth.password_state(local) == 1
    with pytest.raises(HTTPException):
        auth.get_current_user(token=old_session, db=own)
    with pytest.raises(HTTPException) as e:
        auth.change_password(ChangePasswordRequest(new_password="other123"), current_user=local, db=own)
    assert e.value.status_code == 403
    # the real user signs in and can change it
    assert auth.verify_password("chosen-in-2.7.0", local.hashed_password)
    t = auth.session_token(local)
    assert auth.get_current_user(token=t, db=own).username == "local"
    auth.change_password(ChangePasswordRequest(new_password="other123", current_password="chosen-in-2.7.0"), current_user=local, db=own)
    assert (local.own_password, auth.password_state(local)) == (1, 1)
    own.close()


def test_alone_on_the_pc_the_account_still_opens_and_a_password_of_an_older_version_is_asked_for_a_new_one(db, tmp_path):
    own = _only(tmp_path)
    auth.desktop_session(db=own)
    local = own.query(models.User).first()
    local.hashed_password = get_password_hash("chosen-in-2.7.0")
    own.commit()
    t = auth.desktop_session(db=own)["access_token"]            # one account, the app of this PC: as in every version
    me = auth.get_current_user(token=t, db=own)
    with pytest.raises(HTTPException):
        auth.change_password(ChangePasswordRequest(new_password="other123"), current_user=me, db=own)
    auth.register(UserCreate(username="anna", password="secret123"), db=own)     # it has a password: no other one is asked for
    own.close()


def test_none_yet_without_the_password_it_stands_for_is_not_known(db, tmp_path):
    own = _only(tmp_path)
    auth.desktop_session(db=own)
    own.query(models.User).update({"own_password_for": None})
    own.commit()
    local = own.query(models.User).first()
    assert auth.password_state(local) is None
    assert auth.desktop_session(db=own)["access_token"]
    auth.change_password(ChangePasswordRequest(new_password="chosen123"), current_user=local, db=own)
    assert auth.password_state(local) == 1
    own.close()
