"""Every call to a model uses one window: a different num_ctx makes Ollama reload the model (MSI, 10 Dec 2026)."""
from app.services import llm_service


def _reset():
    llm_service._context_used.clear()
    llm_service._context_pinned.clear()


def test_pinned_window_is_used_by_other_calls():
    _reset()
    llm_service._context_pinned["m"] = llm_service._context_used["m"] = 32768
    small = [{"role": "user", "content": "Title for this chat?"}]
    assert llm_service._window_for("m", small) == 32768
    assert llm_service._window_for("m", small, llm_service.ANSWER_TOKENS) == 32768


def test_without_a_pin_the_window_only_grows():
    _reset()
    big = [{"role": "user", "content": "word " * 6000}]
    small = [{"role": "user", "content": "hi"}]
    first = llm_service._window_for("m", big)
    assert first > llm_service.CONTEXT_MIN
    assert llm_service._window_for("m", small) == first


def test_models_are_separate():
    _reset()
    llm_service._context_pinned["a"] = 8192
    assert llm_service._window_for("b", [{"role": "user", "content": "hi"}]) == llm_service.CONTEXT_MIN
