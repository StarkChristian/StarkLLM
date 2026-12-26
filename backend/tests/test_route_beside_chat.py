"""Requests beside a chat use the model that answers the chat (services/model_route.py, of_chat).

When a chat's model was chosen by the language of the message (gemma3:4b for Persian on a PC with German menus), a side
question or a summary made by hand still named the account's model. On a small PC Ollama holds one model at a time, so
that request pushed the chat's model out and the next question waited for it to load again (Topol Job C, 26 Dec 2026)."""
import pytest

from app.services import chat_compaction, model_route
from tests.test_model_route import GEMMA, QWEN, SMALL_PC
from tests.test_side_question import chat, env, side  # noqa: F401 (fixture)


@pytest.fixture(autouse=True)
def no_chats():
    model_route._chats.clear()
    yield
    model_route._chats.clear()


def _routed(chat_id, model="model-b", asked="model-a"):
    model_route._chats[chat_id] = {"model": model, "asked": asked, "code": "fa", "other": None, "count": 0}


def test_a_routed_chat_lends_its_model_to_requests_beside_it():
    assert model_route.choose("qwen3:4b-instruct", [QWEN, GEMMA], SMALL_PC, "fa", chat_id=7) == "gemma3:4b"
    assert model_route.of_chat(7, "qwen3:4b-instruct") == "gemma3:4b"
    model_route._chats[12] = {"model": "gemma3:4b", "asked": "mistral", "code": "fa", "other": None, "count": 0}
    assert model_route.of_chat(12, "mistral:latest") == "gemma3:4b"               # the same model by another name


def test_otherwise_the_asked_model_stays():
    assert model_route.choose("qwen3:4b-instruct", [QWEN, GEMMA], SMALL_PC, "de", chat_id=8) == "qwen3:4b-instruct"
    assert model_route.of_chat(8, "qwen3:4b-instruct") == "qwen3:4b-instruct"     # not routed
    _routed(9, "gemma3:4b", "qwen3:4b-instruct")
    assert model_route.of_chat(9, "llama3.1:8b") == "llama3.1:8b"                 # another model than the chat's
    assert model_route.of_chat(9, "qwen3:4b-instruct", enabled=False) == "qwen3:4b-instruct"   # the switch is off
    assert model_route.of_chat(10, "qwen3:4b-instruct") == "qwen3:4b-instruct"    # a chat not seen since the start
    assert model_route.of_chat(None, "qwen3:4b-instruct") == "qwen3:4b-instruct"


def test_a_side_question_in_a_routed_chat_asks_the_chats_model(env):  # noqa: F811
    client, headers, ws_id, seen, _ = env
    chat_id = chat(client, headers, ws_id)
    _routed(chat_id)
    assert side(client, headers, ws_id, chat_id=chat_id).status_code == 200
    assert seen[-1]["model"] == "model-b"
    assert side(client, headers, ws_id).status_code == 200                       # no chat: the asked model
    assert seen[-1]["model"] == "model-a"
    client.put("/api/v1/chat/settings", headers=headers, json={"route_by_language": False})
    assert side(client, headers, ws_id, chat_id=chat_id).status_code == 200
    assert seen[-1]["model"] == "model-a"


def test_a_summary_made_by_hand_in_a_routed_chat_uses_the_chats_model(env, monkeypatch):  # noqa: F811
    client, headers, ws_id, _, _ = env
    used = []
    monkeypatch.setattr(chat_compaction, "compact", lambda chat_id, model, provider, *a, **k: (used.append((model, provider)), {"ok": True})[1])
    chat_id = chat(client, headers, ws_id)
    _routed(chat_id)
    assert client.post(f"/api/v1/chat/{chat_id}/summary", headers=headers, json={"model": "model-a"}).status_code == 200
    assert used[-1] == ("model-b", "ollama")
    client.post(f"/api/v1/chat/{chat_id}/summary", headers=headers,
                json={"model": "model-a", "provider": "openai_compatible", "base_url": "https://example.org/v1"})
    assert used[-1][0] == "model-a"                                              # another provider: never changed
