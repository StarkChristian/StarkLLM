"""A small PC keeps the chat model loaded between questions (services/small_cpu.hold, fix F3 of
docs/design/speed-and-routing-2.10.md): the answer request itself asks Ollama for CHAT_HOLD, and the "chat is open" ping
of model_stay does not ask for less."""
import pytest

from app.core import netguard
from app.services import context_budget, model_stay, model_window, ollama_first_token, small_cpu
from app.services.llm_service import llm_service

GIB = context_budget.GIB


@pytest.fixture
def sent(monkeypatch):
    payloads = []
    monkeypatch.setattr(ollama_first_token, "whole", lambda url, payload, once=None: payloads.append(payload) or
                        {"message": {"content": "ok"}, "done": True})
    monkeypatch.setattr(llm_service, "base_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(netguard, "check_model", lambda model: None)
    kept = dict(model_window._smallest)
    model_window._smallest.clear()
    model_window.choose_window("qwen3:4b-instruct", None, 8192)        # the model of a chat
    yield payloads
    model_window._smallest.clear()
    model_window._smallest.update(kept)


def ask(model="qwen3:4b-instruct"):
    llm_service.generate_chat(model, [{"role": "user", "content": "Hallo"}], stream=False, options={"num_ctx": 8192})


def test_on_a_small_pc_the_answer_asks_ollama_to_keep_the_chat_model(sent, monkeypatch):
    monkeypatch.setenv(small_cpu.ENV, "1")
    ask()
    assert sent[-1]["keep_alive"] == small_cpu.CHAT_HOLD == "30m"


def test_other_pcs_keep_ollamas_own_time(sent, monkeypatch):
    monkeypatch.setenv(small_cpu.ENV, "0")
    ask()
    assert "keep_alive" not in sent[-1]


def test_only_models_of_the_chats_on_this_pc_are_held(sent, monkeypatch):
    monkeypatch.setenv(small_cpu.ENV, "1")
    ask("qwen2.5vl:7b")                                   # a picture model the chats never chose a window for
    assert "keep_alive" not in sent[-1]
    assert small_cpu.hold("gpt-oss:120b-cloud") == {}     # a model that runs online
    monkeypatch.setattr(llm_service, "base_url", "http://192.168.1.20:11434")
    assert small_cpu.hold("qwen3:4b-instruct") == {}      # an Ollama on another device


def test_the_open_chat_ping_does_not_shorten_the_hold(monkeypatch):
    class R:
        def json(self):
            return {"models": [{"name": "m:latest", "size": 3 * GIB, "size_vram": 0, "context_length": 8192}]}

        def close(self):
            pass
    asked = []
    monkeypatch.setattr(netguard, "get", lambda url, **k: R())
    monkeypatch.setattr(netguard, "post", lambda url, **k: asked.append(k["json"]) or R())
    monkeypatch.setattr(llm_service, "base_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(model_stay, "memory_is_short", lambda hw, free, loaded: False)
    monkeypatch.setattr(model_window, "_last_chat", {})
    model_window.choose_window("m", None, 8192)
    model_window.note_call({"model": "m", "options": {"num_ctx": 8192}}, {})
    monkeypatch.setenv(small_cpu.ENV, "1")
    assert model_stay.keep() and asked[-1]["keep_alive"] == small_cpu.CHAT_HOLD
    monkeypatch.setenv(small_cpu.ENV, "0")
    assert model_stay.keep() and asked[-1]["keep_alive"] == model_stay.HOLD
