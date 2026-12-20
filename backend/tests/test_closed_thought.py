"""A model whose template always opens a thought answers at once (services/closed_thought.py), and no such model is
recommended (scripts/model-names.json)."""
import importlib.util
import json
from pathlib import Path

import pytest

from app.services import closed_thought, model_fit, ollama_first_token
from app.services import llm_service as L

ROOT = Path(__file__).resolve().parents[2]
USER = [{"role": "user", "content": "hi"}]


def _sent(monkeypatch, model, messages=USER, **kw):
    seen = []

    class Answer:
        status_code = 200

        def json(self):
            return {"message": {"content": "Hello."}, "done": True}

        def raise_for_status(self):
            pass

    monkeypatch.setattr(L.requests, "post", lambda url, json=None, **k: seen.append(json) or Answer())
    L.LLMService().generate_chat(model, messages, stream=False, **kw)
    return seen[0]


def test_the_thought_of_qwen3_4b_is_closed(monkeypatch):
    sent = _sent(monkeypatch, "qwen3:4b")
    assert sent["messages"] == [*USER, {"role": "assistant", "content": "<think>\n\n</think>\n\n"}]
    assert USER == [{"role": "user", "content": "hi"}]  # the list of the caller stays as it was


@pytest.mark.parametrize("model", ["qwen3:4b-instruct", "qwen3:8b", "qwen3:14b", "gemma3:4b", "hf.co/someone/qwen3:4b"])
def test_other_models_get_the_question_as_it_is(monkeypatch, model):
    assert _sent(monkeypatch, model)["messages"] == USER


def test_thinking_that_is_wanted_stays(monkeypatch):
    monkeypatch.setattr(L.settings, "OLLAMA_THINK", True)
    assert _sent(monkeypatch, "qwen3:4b")["messages"] == USER


def test_the_second_request_keeps_the_closed_thought_at_its_end():
    again = ollama_first_token.without_thinking({"messages": closed_thought.close("qwen3:4b", USER)})
    assert [m["role"] for m in again["messages"]] == ["user", "system", "assistant"]
    plain = ollama_first_token.without_thinking({"messages": USER})
    assert [m["role"] for m in plain["messages"]] == ["user", "system"]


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
