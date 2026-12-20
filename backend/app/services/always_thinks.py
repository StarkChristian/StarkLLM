"""Models that think before every answer, also when the app asks them not to ("think": false).

Ollama's name "qwen3:4b", which StarkLLM up to 2.8.3 recommended for PCs without a large graphics card, is the
thinking-only version of the model. Its prompt template opens a thought in front of every answer and has no switch
for it. Asked with "think": false, Ollama hands the thought over as the answer itself: the user read the model's English
notes to itself for minutes ("Okay, the user is asking..."), measured on 20 Dec 2026 with eval/first-answer. An empty
thought put in front of the answer does not help: the model thinks behind it.

Asked with "think": true, Ollama keeps the thought apart ("message.thinking"), and only the answer is shown. After
THOUGHT_SECONDS the thought is ended: the request goes out once more with the thought so far and END, the sentence Qwen
itself names for a limited thought, and the model writes its answer. Meanwhile the page says why it takes long and names
the version that answers at once. New PCs get that version (core/model_tiers.json); who has qwen3:4b keeps it.
scripts/check-model-names.py looks every week whether a recommended name behaves as noted.
"""
import re
from typing import Optional

THOUGHT_SECONDS = 20
END = "Considering the limited time by the user, I have to give the solution based on the thinking directly now."

# the names of Ollama's library whose template always opens a thought
_ALWAYS = re.compile(r"^qwen3:(?:4b|30b|30b-a3b|thinking|.*-thinking(?:-.*)?)$", re.I)

FASTER = {"qwen3:4b": "qwen3:4b-instruct"}  # the same model, answering at once


def always_thinks(model: str) -> bool:
    return bool(_ALWAYS.match((model or "").strip()))


def think(model: str, wanted: bool) -> bool:
    """What to send as "think": true also for a model that thinks anyway, so that Ollama keeps the thought apart."""
    return bool(wanted) or always_thinks(model)


def ended_thought(payload: dict, thought: str) -> Optional[dict]:
    """The same request with the thought so far, ended: the model goes on with its answer. None for other models."""
    if not always_thinks(payload.get("model")):
        return None
    ended = {"role": "assistant", "content": "", "thinking": f"{thought.strip()}\n\n{END}\n"}
    return dict(payload, messages=[*(payload.get("messages") or []), ended])


def too_long(payload: dict, seconds: float) -> bool:
    """A thought of a model that always thinks is to be ended now; only once, not in the request of ended_thought."""
    return (seconds >= THOUGHT_SECONDS and always_thinks(payload.get("model"))
            and (payload.get("messages") or [{}])[-1].get("role") != "assistant")


def faster(model: str) -> Optional[str]:
    return FASTER.get((model or "").strip().lower())
