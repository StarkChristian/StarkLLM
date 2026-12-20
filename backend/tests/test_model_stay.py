"""A chat keeps its model: the window is large enough from the first question on (context_budget.start_window), and the
model is not unloaded while the chat is open (services/model_stay.py). From Ollama's log on a Mac (2.8.1, qwen3:8b): web
search changed the window from 4096 to 8192 (4.9 s), and after 5 minutes without a question the model was loaded again (7.9 s)."""
import pytest

from app.core import netguard
from app.services import context_budget as cb
from app.services import model_fit, model_stay, model_window
from app.services.llm_service import llm_service

GIB = cb.GIB
Q8, Q8_KV = 5.2 * GIB, 36 * 8 * 256 * 2          # qwen3:8b: its file, and the bytes of cache for one token


def pc(ram, vram=None):
    return {"ram_total": ram * GIB, "gpus": [{"kind": "dedicated", "vram_total": vram * GIB}] if vram else []}


@pytest.mark.parametrize("hw,top,window", [
    (pc(16), 16384, 16384),            # a Mac or a PC without a card: memory for the large one
    (pc(8), 16384, 8192),              # not enough for it
    (pc(32, 12), 16384, 16384),        # all of it on the card
    (pc(32, 24), 32768, 32768),
    (pc(32, 9), 16384, 8192),          # with the large one a part of the model would leave the card: slower for every answer
    (pc(32, 4), 16384, 16384),         # it is not on the card either way
    ({}, 16384, 8192),
])
def test_a_chat_starts_with_the_largest_window_the_pc_has_room_for(hw, top, window):
    assert cb.start_window(hw, Q8, Q8_KV, top) == window


@pytest.fixture
def engine(monkeypatch):
    class R:
        status_code = 200

        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

        def raise_for_status(self):
            pass

        def close(self):
            pass
    state = {"asked": [], "loaded": [{"name": "m:latest", "size": 6 * GIB, "size_vram": 0, "context_length": 16384}]}
    monkeypatch.setattr(netguard, "get", lambda url, **k: R({"models": state["loaded"]}))
    monkeypatch.setattr(netguard, "post", lambda url, **k: state["asked"].append((url.rsplit("/", 2)[-2:], k["json"])) or R({}))
    monkeypatch.setattr(llm_service, "base_url", "http://127.0.0.1:11434")
    monkeypatch.setattr(cb, "_hardware", lambda: state.get("hw", pc(16)))
    monkeypatch.setattr(model_fit, "_memory", lambda: (0, state.get("free", 6 * GIB)))
    stores = (model_window._context_used, model_window._chosen, model_window._loaded, model_window._smallest, model_window._last_chat)
    kept = [dict(s) for s in stores]
    [s.clear() for s in stores]
    yield state
    [(s.clear(), s.update(k)) for s, k in zip(stores, kept)]


def asked_a_question(model="m"):
    model_window.choose_window(model, None, 16384)
    model_window.note_call({"model": model, "options": {"num_ctx": 16384}}, {})


def test_the_model_of_an_open_chat_is_kept_with_the_window_it_has(engine):
    asked_a_question()
    assert model_stay.keep()
    (path, body), = engine["asked"]
    assert path == ["api", "generate"] and body["model"] == "m" and "prompt" not in body and "messages" not in body
    assert body["options"] == {"num_ctx": 16384}                # another one would load it again
    assert int(body["keep_alive"].rstrip("m")) > 5


@pytest.mark.parametrize("change", [
    {"free": 1 * GIB}, {"loaded": []}, {"loaded": [{"name": "other:latest", "size": 1}]}, {"hw": {}},
    {"free": None, "loaded": [{"name": "m:latest", "size": 9 * GIB}]},
])
def test_not_when_memory_is_short_or_it_is_not_loaded(engine, change):
    asked_a_question()
    engine.update(change)
    assert not model_stay.keep() and engine["asked"] == []


def test_a_model_on_the_graphics_card_waits_there_and_a_mac_with_room_keeps_it_too(engine):
    asked_a_question()
    engine.update(hw=pc(16, 12), free=1 * GIB, loaded=[{"name": "m:latest", "size": 6 * GIB, "size_vram": 6 * GIB}])
    assert model_stay.keep()
    engine.update(hw=pc(16), free=None, loaded=[{"name": "m:latest", "size": 6 * GIB}])
    assert model_stay.keep()


@pytest.mark.parametrize("ram,kept", [(16, False), (32, True)])
def test_a_mac_goes_by_the_file_when_ollama_names_a_far_too_small_size(engine, monkeypatch, ram, kept):
    """gemma4:12b: /api/ps said 903 MB, the model took 8.7 GB."""
    asked_a_question()
    monkeypatch.setattr(llm_service, "get_detailed_models", lambda: [{"name": "m:latest", "size": 8 * GIB}])
    engine.update(hw=pc(ram), free=None, loaded=[{"name": "m:latest", "size": 903 * 1024 ** 2, "size_vram": 903 * 1024 ** 2}])
    assert model_stay.keep() is kept


def test_not_for_ever_and_not_without_a_question(engine):
    assert not model_stay.keep()
    asked_a_question()
    assert not model_stay.keep(now=model_window.last_chat_call()["at"] + model_stay.IDLE_SECONDS + 1)
    model_window.note_call({"model": "nomic-embed-text", "options": {}}, {})          # no model of a chat
    assert model_window.last_chat_call()["model"] == "m"
