"""The numbers of every model request that the test programs read (eval/long-chat, docs/design/speed-and-routing-2.10.md):
what a request was for, how much of its prompt came from Ollama's cache, and how often an embedding model was asked."""
import pytest

from app.services import model_window
from app.services.llm_service import llm_service


@pytest.fixture(autouse=True)
def fresh_log():
    kept = list(model_window._calls)
    model_window._calls.clear()
    yield
    model_window._calls.clear()
    model_window._calls.extend(kept)


DONE = {"done": True, "load_duration": 2_500_000_000, "prompt_eval_count": 6000, "prompt_eval_cached_count": 5800,
        "prompt_eval_duration": 10_000_000_000, "eval_count": 120, "eval_duration": 8_000_000_000}


def test_an_answer_is_counted_with_its_cache_and_times():
    model_window.note_call({"model": "m", "options": {"num_ctx": 8192}}, DONE)
    (call,) = model_window.calls_since(0)
    assert call["kind"] == "chat" and call["window"] == 8192
    assert call["load_seconds"] == 2.5 and call["prompt_tokens"] == 6000 and call["cached_tokens"] == 5800
    assert call["prompt_seconds"] == 10.0 and call["answer_tokens"] == 120 and call["answer_seconds"] == 8.0


def test_side_requests_are_counted_apart_and_the_kind_ends_with_its_block():
    with model_window.request_kind("summary"):
        model_window.note_call({"model": "m", "options": {}}, {"done": True})
        with model_window.request_kind("bridge"):
            model_window.note_call({"model": "m", "options": {}}, {"done": True})
        model_window.note_call({"model": "m", "options": {}}, {"done": True})
    model_window.note_call({"model": "m", "options": {}}, {"done": True})
    assert [c["kind"] for c in model_window.calls_since(0)] == ["summary", "bridge", "summary", "chat"]


def test_an_ollama_that_reports_no_cache_count_leaves_it_empty():
    model_window.note_call({"model": "m", "options": {}}, {"done": True, "prompt_eval_count": 10})
    (call,) = model_window.calls_since(0)
    assert call["cached_tokens"] is None and call["prompt_seconds"] == 0.0


def test_embeddings_are_counted_and_the_answer_passes_through():
    data = {"embedding": [0.1], "load_duration": 1_200_000_000}
    assert model_window.note_embed("nomic-embed-text", 1, data) is data
    assert model_window.note_embed("nomic-embed-text", 3, None, "embed_batch") == {}
    first, second = model_window.calls_since(0)
    assert first == {**first, "kind": "embed", "texts": 1, "load_seconds": 1.2, "window": None}
    assert second["kind"] == "embed_batch" and second["texts"] == 3 and second["load_seconds"] == 0.0


class _Answer:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_a_question_embedding_and_a_batch_are_counted(monkeypatch):
    from app.core import netguard
    asked = []

    def post(url, **kw):
        asked.append(url)
        if url.endswith("/api/embeddings"):
            return _Answer({"embedding": [0.5, 0.5]})
        return _Answer({"embeddings": [[0.1]] * len(kw["json"]["input"]), "load_duration": 3_000_000_000})
    monkeypatch.setattr(netguard, "post", post)
    monkeypatch.setattr(llm_service, "_check_embedding_model", lambda model: None)
    assert llm_service.generate_embeddings("nomic-embed-text", "Wann endet mein Vertrag?") == [0.5, 0.5]
    assert len(llm_service.generate_embeddings_batch("nomic-embed-text", ["a", "b"])) == 2
    kinds = [(c["kind"], c["texts"]) for c in model_window.calls_since(0)]
    assert kinds == [("embed", 1), ("embed_batch", 2)]


def _runner():
    import importlib.util
    import pathlib
    import sys
    folder = pathlib.Path(__file__).resolve().parents[2] / "eval" / "long-chat"
    sys.path.insert(0, str(folder))
    spec = importlib.util.spec_from_file_location("long_chat_run_speed", folder / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_long_chat_runner_finds_the_answer_its_first_word_and_a_full_re_read():
    run = _runner()
    calls = [{"kind": "embed", "texts": 1, "load_seconds": 4.0, "window": None},
             {"kind": "bridge", "load_seconds": 0.0, "prompt_tokens": 200, "cached_tokens": 0, "prompt_seconds": 9.0},
             {"kind": "chat", "load_seconds": 6.0, "prompt_tokens": 6000, "cached_tokens": 1000, "prompt_seconds": 250.0},
             {"kind": "chat", "load_seconds": 0.0, "prompt_tokens": 300, "cached_tokens": 0, "prompt_seconds": 2.0},
             {"kind": "summary", "load_seconds": 0.0, "prompt_tokens": 4000, "cached_tokens": 0, "prompt_seconds": 200.0}]
    assert run.speed(calls) == {"first_word": 256.0, "reread": True, "embeds": 1, "embed_loads": 1, "side": 2}
    calls[2]["cached_tokens"] = 5900
    assert run.speed(calls)["reread"] is False
    calls[2]["cached_tokens"] = None
    assert run.speed(calls)["reread"] is None
    assert run.speed(None) == {}


def test_the_speed_table_has_a_line_per_chat_and_says_when_it_was_not_measured():
    run = _runner()
    turns = [{"lang": "ar", "id": "L01", "first_word": s, "reread": r, "reloaded": 0, "embeds": 1, "embed_loads": 0, "side": 0}
             for s, r in ((10.0, False), (200.0, True), (30.0, False))]
    turns.append({"lang": "de", "id": "L02", "reloaded": 2})
    rows = run.speed_rows(turns)
    assert "| ar L01 | 30.0 | 200.0 | 1 of 3 | 0 | 0 | 1.0 | 0 |" in rows
    assert any(r.startswith("| de L02 | not measured") for r in rows)
