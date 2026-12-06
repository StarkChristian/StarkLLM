"""The dialog "Add folder" of the Windows app got answers about /kb_data, containers and start.exe (MSI, 2.7.1-t1)."""
import uuid

import pytest


@pytest.fixture
def add(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import knowledge_base as kb
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"kbw_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
    db.commit()
    db.close()
    root = tmp_path / "StarkLLM knowledge"
    (root / "Bank").mkdir(parents=True)
    monkeypatch.setattr(kb.settings, "KB_DATA_DIR", str(root))
    # folders that other tests registered for their accounts are not this test's concern
    monkeypatch.setattr(kb, "_folders_of_others", lambda db, user_id: [])
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def call(path, docker):
        monkeypatch.setattr(kb, "in_docker", lambda: docker, raising=False)
        r = client.post("/api/v1/knowledge-base/folders", headers=headers, json={"folder_path": str(path)})
        return r.status_code, str(r.json().get("detail") or "")
    return call, root, tmp_path


@pytest.mark.parametrize("which", ["outside", "missing"])
def test_without_docker_no_word_of_a_container(add, which):
    call, root, tmp = add
    status, detail = call(tmp if which == "outside" else root / "Nothing", docker=False)
    assert status in (400, 403)
    for word in ("container", "start.exe", "knowledge_base_data", "/kb_data/"):
        assert word not in detail, detail
    assert str(tmp) in detail


def test_in_docker_the_help_stays(add):
    call, root, _ = add
    assert "container" in call(root / "Nothing", docker=True)[1]


def test_a_folder_inside_is_still_added_and_outside_still_refused(add):
    call, root, tmp = add
    assert call(root / "Bank", docker=False)[0] == 201
    assert call(root / ".." / "x", docker=False)[0] == 403
