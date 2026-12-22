"""A backup is possible also when the search index is damaged and could not be repaired: without the index, which is built
anew after the restore (services/backup_without_index.py)."""
import json
import os
import sqlite3
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from app.core import index_repair, index_space
from app.core.chroma_store import open_chroma
from app.services import backup_service as bk
from app.services import backup_without_index
from test_encrypted_backup import LIGHT, PASS, make, world  # noqa: F401  (fixture and helper)
from test_index_check_next_start import break_page, close, fill, note
from test_index_repair_budget import database, start


def give_up(world, found=True):  # noqa: F811
    with open(note(world), "w", encoding="utf-8") as f:
        json.dump({"tries": index_repair.MAX_TRIES, "found": found}, f)


def with_all_tables(world):  # noqa: F811
    from sqlalchemy import create_engine
    from app.db import models
    con = sqlite3.connect(world.paths.database)
    con.execute("drop table users")
    con.execute("drop table messages")
    con.commit()
    con.close()
    engine = create_engine(f"sqlite:///{world.paths.database}")
    models.Base.metadata.create_all(engine)
    engine.dispose()


def test_a_backup_without_the_index_when_it_cannot_be_repaired(world, tmp_path):  # noqa: F811
    fill(world)
    with_all_tables(world)
    letter = world.add_document("1_letter.txt", b"Dear Mr Azari")
    close(world)
    break_page(database(world))
    world.client = open_chroma(world.paths.chroma)
    out = str(tmp_path / "a.starkbackup")

    def backup():
        return bk.create_and_test(out, PASS, paths=world.paths, chroma_client=world.client, kdf=LIGHT)
    with pytest.raises(index_space.StoreNotWhole) as e:
        backup()
    assert "open it again" in e.value.message and not os.path.exists(out)
    del e                                                     # its frames hold the engine, and Windows its files
    give_up(world)
    with open(world.paths.database, "rb") as f:
        live = f.read()
    report = backup()
    assert report["index_left_out"] and report["documents"] == 1 and report["collections"] == 0 and report["tables"] > 5
    assert bk.restore_test(out, PASS)["index_left_out"], "also told when the file is tested later"
    with open(world.paths.database, "rb") as f:
        assert f.read() == live
    with pytest.raises(index_space.StoreNotWhole) as e:       # the plain .zip
        index_space.snapshot(database(world), str(tmp_path / "x.sqlite3"))
    assert "encrypted backup (Settings > Backup & Restore)" in e.value.message and index_repair.given_up(world.paths.chroma)
    del e
    bk.stage_restore(out, PASS, world.paths)
    world.client = None
    assert bk.apply_pending_restore(world.paths)["applied"] and not index_repair.given_up(world.paths.chroma)
    assert os.listdir(world.paths.chroma) == [] and os.path.getsize(letter) == 13
    assert start(world) == "ok" and not os.path.exists(note(world))


def test_an_index_that_is_only_too_big_to_be_checked_stays_in_the_backup(world, tmp_path):  # noqa: F811
    fill(world)
    give_up(world, found=False)
    assert start(world) == "given_up"
    report = bk.create_and_test(str(tmp_path / "a.starkbackup"), PASS, paths=world.paths, chroma_client=world.client, kdf=LIGHT)
    assert report["collections"] == 1 and not report["index_left_out"]


def test_an_ordinary_backup_is_made_once_and_with_the_index(world):  # noqa: F811
    fill(world)
    calls = []
    report = backup_without_index.create(lambda *a, **k: calls.append(k) or {}, "x", PASS, paths=world.paths, chroma_client=1)
    assert report == {} and len(calls) == 1 and calls[0]["paths"] is world.paths
    assert bk.restore_test(make(world), PASS)["index_left_out"] is False


APP = r'''
import hashlib, io, json, os, sys, time
from app.core import index_repair as R
from fastapi.testclient import TestClient
from app.main import app
from app.api import backup as live
from app.core.config import settings
from app.db import models
from app.db.session import SessionLocal
from app.services import backup_service as bk
from app.services.llm_service import llm_service
from app.services.rag_service import rag_service
from app_requests import app_request
from test_index_check_next_start import pages

def vec(text):
    return [b / 255 for b in hashlib.sha256(text.encode()).digest()[:16]]
llm_service.generate_embeddings_batch = lambda model, prompts, *a, **k: [vec(p) for p in prompts]
llm_service.generate_embeddings = lambda model, prompt, *a, **k: vec(prompt)
PASS = "a long passphrase 123"
c = TestClient(app)
h = {"Authorization": "Bearer " + app_request(c, "POST", "/api/v1/auth/desktop-session").json()["access_token"]}
ws = c.post("/api/v1/workspaces/", json={"name": "Letters"}, headers=h).json()["id"]

def upload(name, text):
    return c.post(f"/api/v1/documents/{ws}/upload", headers=h, files={"file": (name, io.BytesIO(text.encode()), "text/plain")})

def states():
    with SessionLocal() as db:
        return {d.id: str(d.status) for d in db.query(models.Document)}

def wait(n):
    end = time.time() + 60
    while time.time() < end:
        s = states()
        if len(s) == n and set(s.values()) == {"indexed"}:
            return s
        time.sleep(0.2)
    raise AssertionError(states())

def found(word):
    try:
        col = rag_service.chroma_client.get_collection(f"user_1_workspace_{ws}")
        got = col.get(where_document={"$contains": word}, include=["documents", "embeddings"])
        near = col.query(query_embeddings=[got["embeddings"][0]], n_results=10)["ids"][0] if got["ids"] else []
        return len(near) == 10                             # which ones: the search is approximate
    except Exception as e:
        print("SEARCH", type(e).__name__, str(e)[:100])
        return False

for i in range(12):
    r = upload(f"brief-{i}.txt", "\n\n".join(f"Brief {i} Absatz {k} Zauberwort{i}x " + "Wort " * 150 for k in range(12)))
    assert r.status_code == 200, r.text
wait(12)
assert all(found(f"Zauberwort{i}x") for i in range(12))
chroma = os.path.abspath(settings.CHROMA_PERSIST_DIRECTORY)
live._release_live_state()
name = os.path.join(chroma, "chroma.sqlite3")
raw, size, at = pages(name, 0x0D, b"Zauberwort")
raw = bytearray(raw)
for p in at[len(at) // 3:]:
    raw[p:p + size] = b"\xff" * size
with open(name, "wb") as f:
    f.write(raw)
with open(chroma + R.CHECK, "w") as f:
    json.dump({"tries": 2, "found": True}, f)
assert R.repair_at_start(chroma)["state"] == "given_up"
live._reopen_live_state(None)
if sys.argv[1] == "other ways":
    print("NEW", upload("neu.txt", "Nachricht Neuwort " * 50).status_code)
    time.sleep(8)
    print("NEW IS", list(states().values())[-1], "found", found("Neuwort"))
    for i in list(states())[:12]:
        print("REINDEX", i, c.post(f"/api/v1/documents/{ws}/documents/{i}/reindex", headers=h).status_code)
    time.sleep(15)
    print(states()); print("FOUND", [found(f"Zauberwort{i}x") for i in range(12)])
    print("DELETE", [c.delete(f"/api/v1/documents/{ws}/documents/{i}", headers=h).status_code for i in list(states())])
    from app.core.index_space import faults
    print("FAULTS", faults(name))
    sys.exit(0)
# what the user may try first fails, and changes the state of the document: it is read again after the restore all the same
assert c.post(f"/api/v1/documents/{ws}/documents/1/reindex", headers=h).status_code == 200
end = time.time() + 30
while states()[1] != "failed":
    assert time.time() < end, states()
    time.sleep(0.2)
before = states()
r = c.get("/api/v1/system/backup", headers=h)
assert r.status_code == 500 and "Please make an encrypted backup" in r.text, r.text
made = c.post("/api/v1/system/backup/create", json={"passphrase": PASS}, headers=h)
assert made.status_code == 200 and made.json()["report"]["index_left_out"] and made.json()["report"]["documents"] == 12, made.text
assert made.json()["filename"].endswith("-no-index.starkbackup"), "the rotation of the desktop app reads it"
data = c.get("/api/v1/system/backup/download/" + made.json()["id"], headers=h).content
assert states() == before, "nothing is changed on this PC"
r = c.post("/api/v1/system/backup/restore", headers=h, data={"passphrase": PASS}, files={"file": ("a.starkbackup", io.BytesIO(data))})
assert r.status_code == 200 and r.json()["report"]["index_left_out"], r.text
if r.json()["pending"]:                                   # Windows, files in use: what the next start does
    assert os.name == "nt"
    live._release_live_state()
    live._reopen_live_state(bk.apply_pending_restore()["data_key"])
    live._read_documents()
wait(12)
now = [found(f"Zauberwort{i}x") for i in range(12)]
assert all(now), now
live._release_live_state()
assert R.repair_at_start(chroma)["state"] == "ok" and not os.path.exists(chroma + R.CHECK)
live._reopen_live_state(None)
again = c.post("/api/v1/system/backup/create", json={"passphrase": PASS}, headers=h).json()["report"]
assert again["index_left_out"] is False and again["collections"] >= 1
print("WORKS")
'''


def run_app(tmp_path, what):
    tests = os.path.dirname(os.path.abspath(__file__))
    (tmp_path / "data").mkdir()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([os.path.dirname(tests), tests, os.environ.get("PYTHONPATH", "")]),
           "SECRET_KEY": "d" * 64, "PYTEST_CURRENT_TEST": "x"}
    env.pop("SQLITE_URL", None)
    return subprocess.run([sys.executable, "-W", "ignore", "-c", APP, what], cwd=tmp_path, env=env, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=280)


def test_backup_and_restore_in_the_app_bring_the_index_back(tmp_path):
    r = run_app(tmp_path, "backup")
    assert r.returncode == 0 and "WORKS" in r.stdout, r.stdout[-2000:] + r.stderr[-4000:]
