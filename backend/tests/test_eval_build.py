"""The eval build (app/core/eval_build.py): steady answers and the passages of each answer, only for measurements.

Off unless the engine's own environment has STARKLLM_EVAL_BUILD=1. No setting, request field or header of the app turns
it on, a normal answer carries no trace, and the desktop app starts its engine with the variable empty
(desktop/test/native-engine.test.js)."""
import json
import urllib.parse

import pytest

from app.core import eval_build
from test_external_tools_chat import env  # noqa: F401  (the whole way of the chat with a made-up model)


@pytest.fixture
def off(monkeypatch):
    monkeypatch.delenv(eval_build.ENV, raising=False)


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setenv(eval_build.ENV, "1")


def test_off_by_default_nothing_changes(off):
    assert not eval_build.on()
    options = {"temperature": 0.7, "num_ctx": 4096}
    assert eval_build.model_options(options) is options and eval_build.model_options(None) is None
    assert eval_build.headers([{"id": "c0", "metadata": {"source": "a.txt"}, "score": 1.0}]) == {}


@pytest.mark.parametrize("value", ["", "0", "true", "yes", "on", " 1"])
def test_only_the_exact_value_turns_it_on(monkeypatch, value):
    monkeypatch.setenv(eval_build.ENV, value)
    assert not eval_build.on()


def test_on_every_call_has_temperature_0_and_the_fixed_seed(on):
    assert eval_build.model_options(None) == {"temperature": 0, "seed": eval_build.SEED}
    # a temperature of the user or of the request does not count in a measurement; the other options stay
    assert eval_build.model_options({"temperature": 0.9, "num_predict": 300}) == {
        "temperature": 0, "seed": eval_build.SEED, "num_predict": 300}


def test_on_the_header_lists_the_passages_in_their_order(on):
    results = [{"id": "c1", "metadata": {"source": "b.txt", "locator": "Page 2"}, "score": 0.81234},
               {"id": "c0", "metadata": {"source": "a.txt"}, "distance": 0.2}]
    shown = json.loads(urllib.parse.unquote(eval_build.headers(results)[eval_build.HEADER]))
    assert shown == [{"source": "b.txt", "id": "c1", "locator": "Page 2", "score": 0.8123, "rerank": None, "vector": None},
                     {"source": "a.txt", "id": "c0", "locator": "", "score": 0.2, "rerank": None, "vector": None}]
    assert eval_build.headers([object()]) == {eval_build.HEADER: "%5B%5D"}  # never raises


def _ollama_payload(monkeypatch, **options):
    """The payload generate_chat sends to Ollama, without sending it."""
    from app.services import llm_service as llm_module
    sent = {}
    monkeypatch.setattr(llm_module.netguard, "check_model", lambda model: None)
    monkeypatch.setattr(llm_module.ollama_first_token, "whole", lambda url, payload, once=None: sent.update(payload) or {})
    llm_module.llm_service.generate_chat("test-model", [{"role": "user", "content": "Hi"}], options=dict(options, num_ctx=2048),
                                         allow_cloud=True)
    return sent["options"]


def test_the_model_gets_the_options_of_the_user_when_off(off, monkeypatch):
    options = _ollama_payload(monkeypatch, temperature=0.9)
    assert options["temperature"] == 0.9 and "seed" not in options


def test_the_model_gets_temperature_0_and_the_seed_when_on(on, monkeypatch):
    options = _ollama_payload(monkeypatch, temperature=0.9)
    assert options["temperature"] == 0 and options["seed"] == eval_build.SEED


def test_no_setting_and_no_request_field_can_turn_it_on():
    from app.api.chat import ChatRequest
    from app.core.config import settings
    assert not [k for k in dir(settings) if "EVAL" in k.upper()]  # read from the environment of the process only
    fields = getattr(ChatRequest, "model_fields", None) or ChatRequest.__fields__
    assert not [k for k in fields if "eval" in k.lower()]


def test_a_normal_answer_carries_no_trace(env, off):  # noqa: F811
    ask, _, _ = env
    seen = {}
    ask("Wann ist die Rechnung f\u00e4llig?", tools=(), headers_out=seen)
    assert eval_build.HEADER not in seen and eval_build.HEADER.lower() not in {k.lower() for k in seen}


def test_the_eval_build_answer_names_its_passages(env, on):  # noqa: F811
    ask, _, _ = env
    seen = {}
    ask("Wann ist die Rechnung f\u00e4llig?", tools=(), headers_out=seen)
    trace = next(v for k, v in seen.items() if k.lower() == eval_build.HEADER.lower())
    assert [p["source"] for p in json.loads(urllib.parse.unquote(trace))] == ["Rechnung.txt"]


def test_the_header_never_carries_the_text_of_a_passage(on):
    secret_words = "Kontonummer DE00 1234 and the whole letter"
    results = [{"id": "c7", "document": secret_words, "text": secret_words, "content": secret_words,
                "metadata": {"source": "a.txt", "locator": "Page 1", "text": secret_words, "chunk": secret_words},
                "score": 0.5}]
    raw = urllib.parse.unquote(eval_build.headers(results)[eval_build.HEADER])
    assert secret_words not in raw and "Kontonummer" not in raw
    assert [set(p) for p in json.loads(raw)] == [{"source", "id", "locator", "score", "rerank", "vector"}]


def test_the_header_carries_the_scores_the_search_left_on_a_passage(on):
    """The search keeps its scores in _rerank_score and _vector_sim (rag_service.py); the header had none of them."""
    results = [{"id": "c1", "metadata": {"source": "b.txt"}, "_rerank_score": 0.91234, "_vector_sim": 0.61},
               {"id": "c2", "metadata": {"source": "a.txt"}, "_vector_sim": 0.55},  # not reranked (time budget)
               {"id": "c3", "metadata": {"source": "c.txt"}, "_rerank_score": 0.1}]  # found by its words only
    shown = json.loads(urllib.parse.unquote(eval_build.headers(results)[eval_build.HEADER]))
    assert [(p["score"], p["rerank"], p["vector"]) for p in shown] == [
        (0.9123, 0.9123, 0.61), (0.55, None, 0.55), (0.1, 0.1, None)]
