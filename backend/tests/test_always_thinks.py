"""A model that thinks before every answer ("qwen3:4b") answers at once all the same (services/always_thinks.py), and no
such model is recommended (scripts/model-names.json)."""
import importlib.util
import json
from pathlib import Path

import pytest

from app.services import always_thinks, context_budget, model_fit, ollama_first_token
from app.services import llm_service as L

ROOT = Path(__file__).resolve().parents[2]
USER = [{"role": "user", "content": "hi"}]
LIBRARY = json.loads((Path(__file__).parent / "always_thinks_templates.json").read_text(encoding="utf-8"))
MODELS = LIBRARY["models"]
TEMPLATE_OF = always_thinks.template_of  # conftest.py puts another in its place


@pytest.fixture(autouse=True)
def ollama_shows_its_templates(monkeypatch):
    monkeypatch.setattr(always_thinks, "template_of", TEMPLATE_OF)
    monkeypatch.setattr(context_budget, "_show", lambda m: {"template": LIBRARY["templates"][MODELS[m]["template"]]})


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
ENDED = {"role": "assistant", "content": "", "thinking": always_thinks.ENDED}


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize("model", [m for m in MODELS if MODELS[m]["always_thinks"]])
def test_the_thought_of_a_model_that_always_thinks_is_given_to_it_ended(monkeypatch, model, stream):
    seen, _ = _ask(monkeypatch, model, [HELLO], stream)
    assert seen[0]["messages"] == [*USER, ENDED] and seen[0]["think"] is True
    assert USER == [{"role": "user", "content": "hi"}]  # the list of the caller stays as it was


@pytest.mark.parametrize("model", [m for m in MODELS if not MODELS[m]["always_thinks"]])
def test_every_other_model_is_asked_as_before(monkeypatch, model):
    seen, _ = _ask(monkeypatch, model, [HELLO], True)
    assert seen[0]["messages"] == USER and seen[0]["think"] is False


def test_without_an_answer_about_the_template_the_model_is_asked_as_before(monkeypatch):
    def gone(model):
        raise ValueError("Ollama is busy")
    monkeypatch.setattr(context_budget, "_show", gone)
    seen, _ = _ask(monkeypatch, "qwen3:4b", [HELLO], True)
    assert seen[0]["messages"] == USER and seen[0]["think"] is False


def test_the_template_is_asked_for_once(monkeypatch):
    asked = []
    monkeypatch.setattr(context_budget, "_show", lambda m: asked.append(m) or {})
    _ask(monkeypatch, "qwen3:8b", [HELLO], True)
    _ask(monkeypatch, "qwen3:8b", [HELLO], True)
    assert asked == ["qwen3:8b"]


def test_thinking_that_is_wanted_is_left_alone(monkeypatch):
    monkeypatch.setattr(L.settings, "OLLAMA_THINK", True)
    seen, _ = _ask(monkeypatch, "qwen3:4b", [HELLO], True)
    assert seen[0]["messages"] == USER and seen[0]["think"] is True


def test_a_request_with_a_schema_stays_as_it_is():
    asked = {"model": "qwen3:4b", "messages": USER, "think": False, "format": {"type": "object"}}
    assert always_thinks.without_thought(asked) is asked


@pytest.mark.parametrize("stream", [True, False])
def test_only_a_thought_is_asked_once_more_with_one_ended_thought_at_the_end(monkeypatch, stream):
    only = [{"message": {"thinking": "Okay, the user says hi."}, "done": True}]
    seen, _ = _ask(monkeypatch, "qwen3:4b", [only, HELLO], stream)
    assert seen[1]["messages"] == [*USER, {"role": "system", "content": ollama_first_token.ANSWER_NOW}, ENDED]
    assert seen[1]["think"] is True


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


def test_the_chosen_new_model_is_not_there_yet_the_installed_one_answers():
    from app.services import model_choice
    old = {"name": "qwen3:4b", "size": 2497293931, "details": {"family": "qwen3", "parameter_size": "4.0B"}}
    pc = {"ram_total": 16 * 1024 ** 3, "gpus": []}
    assert model_choice.for_request("qwen3:4b-instruct", [old], pc) == "qwen3:4b"
    assert model_choice.for_request("qwen3:4b", [old], pc) == "qwen3:4b"
