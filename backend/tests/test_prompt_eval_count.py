"""#561: the engine's real prompt size (Ollama's prompt_eval_count) is recorded per answer and corrects the estimate."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import chat_compaction, context_budget, llm_service as L

# Persian text lives in a fixture file (scripts/check-languages.py: no Arabic script in code)
FA = json.loads((Path(__file__).parent / "fixtures" / "context_fa" / "prompt_eval_count.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(context_budget, "_calibration", {})
    monkeypatch.setattr(context_budget, "_last_count", {})


PERSIAN = [{"role": "system", "content": FA["letter_text"] * 200},
           {"role": "user", "content": FA["rent_question"]}]
ENGLISH = [{"role": "system", "content": "The rent of the flat is due on the first day of the month. " * 60},
           {"role": "user", "content": "How much is the rent?"}]


def test_the_count_corrects_the_estimate_per_model_and_script():
    est = context_budget.estimate_messages(PERSIAN)
    assert context_budget.main_script(PERSIAN) == "arabic" and context_budget.main_script(ENGLISH) == "latin"
    got = context_budget.note_engine_count("qwen3:14b", PERSIAN, int(est * 1.3), window=16384)
    assert got == {"prompt_tokens": int(est * 1.3), "estimated": est, "script": "arabic"}
    assert context_budget.last_engine_count("qwen3:14b") == got
    assert context_budget.correction("qwen3:14b", PERSIAN) == pytest.approx(1.3, abs=0.01)
    # another script and another model keep the plain estimate
    assert context_budget.correction("qwen3:14b", ENGLISH) == 1.0
    assert context_budget.correction("gemma3:12b", PERSIAN) == 1.0
    assert context_budget.calibrated_messages(PERSIAN, "qwen3:14b") >= int(est * 1.29)
    assert context_budget.needed_window(PERSIAN, model="qwen3:14b") > context_budget.needed_window(PERSIAN)
    # a running mean: one more answer moves it only part of the way
    context_budget.note_engine_count("qwen3:14b", PERSIAN, est, window=16384)
    assert 1.0 < context_budget.correction("qwen3:14b", PERSIAN) < 1.3


def test_counts_that_say_nothing_about_the_estimate_are_only_kept_as_the_last_count():
    est = context_budget.estimate_messages(ENGLISH)
    context_budget.note_engine_count("m", ENGLISH, 4096, window=4096)               # cut at the window
    context_budget.note_engine_count("m", ENGLISH, est // 3, window=16384)          # only the part read anew
    context_budget.note_engine_count("m", ENGLISH[1:], 9, window=16384)             # too short
    assert context_budget.correction("m", ENGLISH) == 1.0
    assert context_budget.last_engine_count("m")["prompt_tokens"] == 9
    for bad in (None, 0, -5, True, "x"):
        assert context_budget.note_engine_count("m", ENGLISH, bad) is None


def test_the_correction_is_bounded():
    est = context_budget.estimate_messages(ENGLISH)
    context_budget.note_engine_count("m", ENGLISH, est * 5, window=10 ** 6)
    assert context_budget.correction("m", ENGLISH) == context_budget.MAX_FACTOR
    context_budget._calibration.clear()
    context_budget.note_engine_count("m", ENGLISH, int(est * 0.6), window=10 ** 6)
    assert context_budget.correction("m", ENGLISH) == context_budget.MIN_FACTOR


def test_the_chat_fit_leaves_more_room_when_the_engine_counts_more():
    history = []
    for i in range(30):
        history += [{"role": "user", "content": f"{FA['question']} {i} " + FA["word"] * 80},
                    {"role": "assistant", "content": f"{FA['answer']} {i} " + FA["word"] * 80}]
    msgs = [{"role": "system", "content": "rules"}] + history + [{"role": "user", "content": FA["question"]}]
    req = SimpleNamespace(provider="ollama", base_url=None)
    plain = chat_compaction.fit(msgs, "m", req, {"num_ctx": 8192})
    context_budget._calibration[("m", "arabic")] = 1.5
    corrected = chat_compaction.fit(msgs, "m", req, {"num_ctx": 8192})
    assert len(corrected) < len(plain) and corrected[-1] == msgs[-1]


class _Response:
    status_code = 200

    def __init__(self, lines):
        self._lines = [json.dumps(x).encode() for x in lines]

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def iter_lines(self):
        return iter(self._lines)


def test_a_streamed_answer_records_the_count_with_its_speed(monkeypatch):
    from app.services import ollama_first_token as F
    from app.services.chat_pipeline import answer_text
    lines = [{"message": {"content": "Paris"}},
             {"done": True, "eval_count": 5, "eval_duration": 10 ** 9, "prompt_eval_count": 1234}]
    response = _Response(lines)
    it = response.iter_lines()
    monkeypatch.setattr(F, "first_line", lambda url, payload, on_status=None: (response, it, next(it)))
    payload = {"model": "m", "messages": ENGLISH, "options": {"num_ctx": 16384}}
    speed = {"tokens": 0, "seconds": 0.0}
    assert list(answer_text._measured(F.stream("http://x/api/chat", payload), speed)) == ["Paris"]
    assert speed["prompt_tokens"] == 1234 and speed["tokens"] == 5
    assert context_budget.last_engine_count("m")["prompt_tokens"] == 1234
    saved = json.loads(answer_text._with_speed(json.dumps({"mode": "none"}), speed))
    assert saved["prompt_tokens"] == 1234 and saved["speed"]["tokens"] == 5
    # only the count (an answer of the JSON path): saved too; nothing said: unchanged
    assert json.loads(answer_text._with_speed('{"mode": "none"}', {"prompt_tokens": 77}))["prompt_tokens"] == 77
    assert answer_text._with_speed('{"mode": "none"}', {"prompt_tokens": None}) == '{"mode": "none"}'


def test_a_whole_answer_records_the_count(monkeypatch):
    class Resp:
        status_code = 200

        def iter_lines(self):
            yield json.dumps({"message": {"content": "Paris"}, "prompt_eval_count": 999, "done": True}).encode()

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(L.netguard, "check_model", lambda model: None)
    monkeypatch.setattr(L.netguard, "post", lambda *a, **k: Resp())
    out = L.llm_service.generate_chat("m2", ENGLISH, False, {"num_ctx": 8192})
    assert out["prompt_eval_count"] == 999
    assert context_budget.last_engine_count("m2")["prompt_tokens"] == 999
