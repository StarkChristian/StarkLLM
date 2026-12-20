"""A model that thinks before every answer ("qwen3:4b"): its thought is never shown as the answer, the
page names the version that answers at once (services/always_thinks.py), and no such model is recommended
(scripts/model-names.json)."""
import importlib.util
import json
from pathlib import Path

import pytest

from app.services import always_thinks, model_fit, ollama_first_token
from app.services import llm_service as L
from app.services.llm_service import RECOMMENDED_MODELS

ROOT = Path(__file__).resolve().parents[2]
USER = [{"role": "user", "content": "hi"}]


class Answer:
    """Ollama's answer, whole or line by line."""
    status_code = 200

    def __init__(self, lines):
        self.lines = lines

    def json(self):
        return self.lines[-1]

    def iter_lines(self):
        return iter(json.dumps(x).encode() for x in self.lines)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass


def _ask(monkeypatch, model, lines, stream, **kw):
    """(what was sent, the answer)"""
    seen, given = [], list(lines)
    monkeypatch.setattr(L.requests, "post", lambda url, json=None, **k: seen.append(json) or Answer(given.pop(0)))
    out = L.LLMService().generate_chat(model, USER, stream=stream, **kw)
    return seen, "".join(out) if stream else out


HELLO = [{"message": {"content": "Hello."}, "done": True}]
THOUGHT = [{"message": {"thinking": "Okay, the user "}}, {"message": {"thinking": "says hi."}}, *HELLO]


@pytest.mark.parametrize("model,think", [("qwen3:4b", True), ("qwen3:30b", True), ("qwen3:4b-thinking-2507-q4_K_M", True),
                                         ("qwen3:4b-instruct", False), ("qwen3:8b", False), ("qwen3:14b", False), ("gemma3:4b", False)])
def test_a_model_that_always_thinks_is_asked_to_so_that_ollama_keeps_the_thought_apart(monkeypatch, model, think):
    assert _ask(monkeypatch, model, [HELLO], False)[0][0]["think"] is think
    assert _ask(monkeypatch, model, [HELLO], True)[0][0]["think"] is think


def test_the_page_hears_once_that_another_model_answers_at_once(monkeypatch):
    statuses = []
    _, text = _ask(monkeypatch, "qwen3:4b", [THOUGHT], True, on_status=statuses.append)
    assert text == "Hello." and statuses == ["faster_model:qwen3:4b-instruct"]
    statuses.clear()
    _ask(monkeypatch, "qwen3:8b", [THOUGHT], True, on_status=statuses.append)  # no other version to name
    assert statuses == []


def test_a_thought_that_takes_too_long_is_ended_and_the_answer_comes(monkeypatch):
    """Two German sentences cost 442 seconds and 4,284 tokens on a processor (20 Dec 2026)."""
    monkeypatch.setattr(always_thinks, "THOUGHT_SECONDS", 0)
    endless = [{"message": {"thinking": "Okay, the user says hi."}}, {"message": {"thinking": " Let me think again."}}]
    statuses = []
    seen, text = _ask(monkeypatch, "qwen3:4b", [endless, HELLO], True, on_status=statuses.append)
    assert text == "Hello." and statuses == ["faster_model:qwen3:4b-instruct"]
    assert seen[1]["messages"] == [*USER, {"role": "assistant", "content": "", "thinking":
                                           f"Okay, the user says hi.\n\n{always_thinks.END}\n"}]
    assert seen[1]["think"] is True and USER == [{"role": "user", "content": "hi"}]


def test_the_thought_of_another_model_is_never_cut(monkeypatch):
    monkeypatch.setattr(always_thinks, "THOUGHT_SECONDS", 0)
    seen, text = _ask(monkeypatch, "deepseek-r1:8b", [THOUGHT], True)
    assert text == "Hello." and len(seen) == 1


@pytest.mark.parametrize("stream", [True, False])
def test_an_answer_that_was_only_a_thought_goes_on_from_it(monkeypatch, stream):
    only = [{"message": {"thinking": "Hi means hello."}, "done": True}]
    seen, _ = _ask(monkeypatch, "qwen3:4b", [only, HELLO], stream)
    assert seen[1]["messages"][-1]["thinking"].startswith("Hi means hello.")
    seen, _ = _ask(monkeypatch, "qwen3:8b", [only, HELLO], stream)  # as before
    assert seen[1]["messages"][-1]["content"] == ollama_first_token.ANSWER_NOW


def test_the_faster_model_can_be_installed_from_the_model_hub():
    assert set(always_thinks.FASTER.values()) <= {m["name"] for m in RECOMMENDED_MODELS}
    assert not any(always_thinks.always_thinks(m["name"]) for m in RECOMMENDED_MODELS)


# ---- the names

def _checker():
    spec = importlib.util.spec_from_file_location("check_model_names", ROOT / "scripts" / "check-model-names.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_every_name_the_app_uses_is_noted_and_none_always_thinks():
    noted = json.loads((ROOT / "scripts" / "model-names.json").read_text(encoding="utf-8"))
    names = _checker().names()
    assert set(names) == set(noted), "run python scripts/check-model-names.py --write"
    assert [n for n in names if not noted[n]] == []
    assert [n for n in names if noted[n]["thinks"] == "always"] == []


def test_the_check_tells_a_switch_from_a_thought_that_is_always_open():
    thinks = _checker().thinks
    assert thinks("{{ .Prompt }}") == "no"
    assert thinks("<|im_start|>assistant\n<think>\n") == "always"
    assert thinks("{{ if and $.IsThinkSet (not $.Think) }}<think>\n\n</think>{{ end }}") == "optional"


def test_the_small_tiers_recommend_the_version_that_answers_directly():
    small = {t["id"]: t["text"] for t in model_fit.load_tiers() if t["id"] in ("cpu", "gpu_8", "unified")}
    assert small == dict.fromkeys(("cpu", "gpu_8", "unified"), "qwen3:4b-instruct")
