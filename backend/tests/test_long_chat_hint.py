"""Lucy suggests a new chat with a summary when a chat gets long (services/long_chat.py, api/chat_context.py).

The 16384-token chat of test_long_chat_context.py (a fake model, no Ollama): the chat counts as long only once it has a
summary and older messages no longer fit word for word; the new chat starts with the summary as it stands (the user's
corrections included) and links back to the old chat while that can still be opened."""
from test_long_chat_context import env, question  # noqa: F401  (the fixture: the real chat route with a fake model)

from app.services import long_chat


def test_long_needs_a_summary_and_messages_left_out():
    assert long_chat.is_long({"summary": "GOALS:\n- x", "left_out": 3})
    assert not long_chat.is_long({"summary": "GOALS:\n- x", "left_out": 0})
    assert not long_chat.is_long({"summary": "  ", "left_out": 9})     # no summary: nothing to start a new chat with
    assert not long_chat.is_long({})


def _ask(env, chat_id, turn):
    client, headers, ws_id, state = env
    state["turn"] = turn
    body = {"workspace_id": ws_id, "message": question(turn), "stream": False, "model": "m", "language": "en"}
    if chat_id:
        body["chat_id"] = chat_id
    r = client.post("/api/v1/chat/", headers=headers, json=body)
    assert r.status_code == 200, r.text
    return chat_id or int(r.headers["X-Chat-ID"])


def test_a_long_chat_is_marked_and_the_new_chat_links_back(env):
    client, headers, ws_id, state = env
    chat_id, seen_short_with_summary, ctx = None, False, {}
    for turn in range(1, 41):
        chat_id = _ask(env, chat_id, turn)
        ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
        if ctx["summary"] and not ctx["left_out"]:
            seen_short_with_summary = True
            assert ctx["long"] is False         # a first summary alone (about turn 6) is not "long" yet
        if ctx["long"]:
            break
    assert seen_short_with_summary and ctx["long"] is True and ctx["left_out"] > 0, ctx
    assert ctx["continued_from"] is None

    # the user corrects the summary; the new chat starts with the user's words
    edited = ctx["summary"] + "\n- My new car's plate is B-XY 99."
    assert client.put(f"/api/v1/chat/{chat_id}/summary", headers=headers, json={"summary": edited}).status_code == 200
    r = client.post(f"/api/v1/chat/{chat_id}/summary/new-chat", headers=headers, json={})
    assert r.status_code == 200, r.text
    new_id = r.json()["id"]
    new = client.get(f"/api/v1/chat/{new_id}/context", headers=headers).json()
    assert "B-XY 99" in new["summary"] and "K-SL 4711" in new["summary"]
    assert new["continued_from"]["id"] == chat_id and new["long"] is False
    # the old chat stays as it was
    assert client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()["long"] is True

    # the old chat deleted: no link back to it
    assert client.delete(f"/api/v1/chat/session/{chat_id}", headers=headers).status_code in (200, 204)
    assert client.get(f"/api/v1/chat/{new_id}/context", headers=headers).json()["continued_from"] is None
