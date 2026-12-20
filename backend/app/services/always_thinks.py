"""Models that think before every answer, also when the app asks them not to ("think": false).

Ollama's name "qwen3:4b", which StarkLLM up to 2.8.3 recommended for PCs without a large graphics card, is the
thinking-only version of the model. Its prompt template opens a thought in front of every answer and has no switch for
it. Asked with "think": false, Ollama hands the thought over as the answer itself: the user read the model's English
notes to itself, and two German sentences took 442 seconds on a processor (20 Dec 2026, eval/first-answer).

The thought is given to the model ready-made and ended, with the sentence Qwen itself names for a limited thought; the
model then writes its answer at once (the same two sentences: 8 seconds). An empty thought does not do it: the model
then thinks in the answer. "think": true makes Ollama read this thought, and keep any other one apart.

New PCs get "qwen3:4b-instruct" (core/model_tiers.json); who has "qwen3:4b" keeps it. scripts/check-model-names.py looks
every week whether the recommended names behave as noted.
"""
import re

ENDED = ("The question is clear.\n\nConsidering the limited time by the user, I have to give the solution based on the "
         "thinking directly now.\n")

# the names of Ollama's library whose template always opens a thought
_ALWAYS = re.compile(r"^qwen3:(?:4b|30b|30b-a3b|thinking|.*-thinking(?:-.*)?)$", re.I)


def always_thinks(model: str) -> bool:
    return bool(_ALWAYS.match((model or "").strip()))


def without_thought(payload: dict) -> dict:
    """The request to Ollama's /api/chat, with an ended thought as its last message when the model would think although
    it should not; every other request as it is."""
    if payload.get("think") or not always_thinks(payload.get("model")) or not payload.get("messages"):
        return payload
    ended = {"role": "assistant", "content": "", "thinking": ENDED}
    return dict(payload, think=True, messages=[*(m for m in payload["messages"] if m != ended), ended])
