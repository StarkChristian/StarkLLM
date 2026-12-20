"""Models that think before every answer, also when the app asks them not to ("think": false).

Ollama's name "qwen3:4b", which StarkLLM up to 2.8.3 recommended for PCs without a large graphics card, is the
thinking-only version of the model. Its prompt template opens a thought in front of every answer and has no switch for
it. Asked with "think": false, Ollama hands the thought over as the answer itself: the user read the model's English
notes to itself, and two German sentences took 442 seconds on a processor (20 Dec 2026, eval/first-answer).

The thought is given to the model ready-made and ended, with the sentence Qwen itself names for a limited thought; the
model then writes its answer at once (the same two sentences: 7 seconds). An empty thought does not do it: the model
then thinks in the answer. "think": true makes Ollama read this thought, and keep any other one apart.

Which models these are is read from their template, not from their name. A request with a schema for the answer ("format")
stays as it is: there Ollama keeps the thought out by itself, and with a given thought it forgot the schema. Web tasks
(desktop/webtask.js) do not come through here: their tool calls and schemas work with such a model, a tool call after 17
to 41 seconds on that processor, and the thought is taken out of a reply without one. New PCs get "qwen3:4b-instruct" (core/model_tiers.json); who has "qwen3:4b" keeps it.
"""
import re
import time

from app.services import context_budget

ENDED = ("The question is clear.\n\nConsidering the limited time by the user, I have to give the solution based on the "
         "thinking directly now.\n")
_seen: dict = {}  # model -> (always thinks, until when this counts)


def opens_a_thought(template) -> bool:
    """Does the template begin every answer with an open thought, whatever "think" says, and can it read a given one?"""
    if not isinstance(template, str) or ".Thinking" not in template:
        return False
    start = template[template.rfind("assistant"):]  # what stands in front of the answer
    return "<think>" in start and "</think>" not in start and not re.search(r"\.(?:IsThinkSet|Think)\b", start)


def template_of(model: str):
    """The model's prompt template, from the local Ollama."""
    return context_budget._show(model).get("template")


def always_thinks(model: str) -> bool:
    known = _seen.get(model)
    if known and time.monotonic() < known[1]:
        return known[0]
    try:
        found, keep = opens_a_thought(template_of(model)), context_budget.CACHE_SECONDS
    except Exception:  # Ollama does not answer: the request itself says so
        found, keep = False, context_budget.FAILED_CACHE_SECONDS
    _seen[model] = (found, time.monotonic() + keep)
    return found


def without_thought(payload: dict) -> dict:
    """The request to Ollama's /api/chat, with an ended thought as its last message when the model would think although
    it should not; every other request as it is."""
    if payload.get("think") or payload.get("format") or not payload.get("messages") or not always_thinks(payload.get("model")):
        return payload
    asked = [m for m in payload["messages"] if m.get("thinking") != ENDED]  # a second request: only once, at the end
    return dict(payload, think=True, messages=[*asked, {"role": "assistant", "content": "", "thinking": ENDED}])
