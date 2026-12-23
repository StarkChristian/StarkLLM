"""S15 (MSI, 2.7.1-t1): a Persian request in the question field of the Executive Briefing was ignored."""
import uuid

import pytest

FA = "\u0641\u0642\u0637 \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0645\u0647\u0644\u062a\u200c\u0647\u0627\u06cc \u067e\u0631\u062f\u0627\u062e\u062a \u0628\u0646\u0648\u06cc\u0633."
AR = "\u0627\u0643\u062a\u0628 \u0641\u0642\u0637 \u0639\u0646 \u0645\u0648\u0627\u0639\u064a\u062f \u0627\u0644\u062f\u0641\u0639 \u0645\u0646 \u0641\u0636\u0644\u0643."


@pytest.fixture
def make(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import studio
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    name = f"st_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(u)
    db.commit()
    ws = models.Workspace(name="W", user_id=u.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()
    seen = {}

    def model(model, messages, stream=False, options=None, **k):
        seen["messages"] = messages
        return {"message": {"content": "text"}}
    monkeypatch.setattr(studio, "_extract_workspace_context", lambda *a, **k: "=== Document: a.pdf ===\n" + "Letter text. " * 300)
    monkeypatch.setattr(studio.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def call(kind="briefing", **body):
        r = client.post(f"/api/v1/studio/{ws_id}/synthesize", headers=headers, json={"type": kind, "model": "m", **body})
        assert r.status_code == 200, r.text
        return seen["messages"][0]["content"], seen["messages"][1]["content"]
    return call


@pytest.mark.parametrize("kind", ["briefing", "podcast", "study_guide", "comparison"])
@pytest.mark.parametrize("focus, lang", [(FA, "Persian"), (AR, "Arabic"), ("Bitte nur \u00fcber die Fristen schreiben.", "German")])
def test_the_request_is_read_last_and_in_its_language(make, kind, focus, lang):
    system, user = make(kind, focus=focus, language="en")
    assert focus in user and user.index(focus) > user.index("Letter text.")     # behind the documents
    assert f"in {lang}" in system and "in English" not in system
    assert len(user) - user.index(focus) < 400                                  # near the end


def test_without_a_request_nothing_changes(make):
    system, user = make(language="de")
    assert "in German" in system and "REQUEST" not in user and "# Zusammenfassung" in system


def test_an_unclear_request_keeps_the_interface_language(make):
    system, user = make(focus="2026", language="tr")
    assert "in Turkish" in system and "2026" in user


def test_the_headings_follow_the_request(make):
    system, _ = make(focus="Bitte nur \u00fcber die Fristen und die Betr\u00e4ge schreiben.", language="en")
    assert "# Zusammenfassung" in system


def test_a_long_request_is_cut_and_stays_one_line(make):
    _, user = make(focus="fristen\n" * 2000, language="de")
    assert len(user) < 4000 + 2500
