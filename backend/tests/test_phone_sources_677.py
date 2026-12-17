"""A question from a paired phone gets its sources like one from the PC's own page (#677): the streamed answer is saved
with them, and GET /chat/session/{id}, which the Android and iOS apps read once the stream ends, returns them."""
from tests.test_chat_pipeline_characterization import env  # noqa: F401 (the fixture)


def test_a_phone_question_about_the_documents_gets_its_sources(env, monkeypatch):
    from fastapi.testclient import TestClient
    from app.api.auth import create_access_token
    from app.core import netguard
    from app.main import app

    monkeypatch.setattr(netguard, "model_host", lambda name: None)  # the test model runs "on this PC"
    client = TestClient(app)
    # what desktop/phonelink.js sends on for a phone: the phone's mark and only the fields the apps set
    headers = {"Authorization": f"Bearer {create_access_token({'sub': env['name']})}", "x-starkllm-phone": "1"}
    r = client.post("/api/v1/chat/", headers=headers, json={
        "workspace_id": env["ids"]["letters"], "message": "What does the invoice say about the amount?",
        "language": "de", "model": "test-model"})
    assert r.status_code == 200, r.text
    chat_id = int(r.headers["X-Chat-ID"])
    assert "4711" in r.text

    r2 = client.post("/api/v1/chat/", headers=headers, json={
        "workspace_id": env["ids"]["letters"], "chat_id": chat_id, "message": "Warum?", "language": "de", "model": "test-model"})
    assert r2.status_code == 200, r2.text

    session = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    answers = [m for m in session["messages"] if m["role"] == "assistant"]
    assert len(answers) == 2
    for m in answers:
        assert m["sources"]["used"] is True
        assert m["sources"]["ws"] == ["Rechnung.txt (Page 1)"]
