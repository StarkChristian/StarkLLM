"""Models that think before every answer, also when the app asks them not to ("think": false).

December 2026: Ollama's name "qwen3:4b", which StarkLLM recommended for PCs without a large graphics card, had become
the thinking-only version of the model. Its prompt template opens a thought in front of every answer and has no switch
for it. Asked with "think": false, Ollama hands the thought over as the answer itself: the user read the model's English
notes to itself for minutes ("Okay, the user is asking..."), measured on 20 Dec 2026 with eval/first-answer. An empty
thought put in front of the answer does not help: the model thinks behind it.

Asked with "think": true, Ollama keeps the thought apart ("message.thinking"), and only the answer is shown. The wait
stays; the page says why and names the version that answers at once. New PCs get that version (core/model_tiers.json),
and scripts/check-model-names.py looks every week whether a recommended name behaves as noted.
"""
import re
from typing import Optional

# the names of Ollama's library whose template always opens a thought
_ALWAYS = re.compile(r"^qwen3:(?:4b|30b|30b-a3b|thinking|.*-thinking(?:-.*)?)$", re.I)

FASTER = {"qwen3:4b": "qwen3:4b-instruct"}  # the same model, answering at once


def always_thinks(model: str) -> bool:
    return bool(_ALWAYS.match((model or "").strip()))


def think(model: str, wanted: bool) -> bool:
    """What to send as "think": true also for a model that thinks anyway, so that Ollama keeps the thought apart."""
    return bool(wanted) or always_thinks(model)


def faster(model: str) -> Optional[str]:
    return FASTER.get((model or "").strip().lower())
