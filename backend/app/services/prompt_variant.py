"""A variant of the chat's system prompt for answer-quality tests only (docs/RULES.md R4: changes to how answers are
made are measured with scenarios before and after).

Off unless the engine process is started with STARKLLM_PROMPT_VARIANT_FILE, the path of a JSON file such as

    {"name": "facts-first",
     "replace": [["- You are knowledgeable, precise, and articulate.", "- You are precise. Give exact figures first."]],
     "append": "Start with the figure or date the user asks for, then one short sentence of explanation."}

"replace" pairs are applied in order, each only where its first text stands in the prompt; "append" goes at the very
end of the system prompt. The desktop app never sets the variable, and no setting or request can, so a user's engine
always uses the built-in prompt. A test copy sets it to compare a variant with the built-in prompt on the same
questions (the scenario lab's runner, `--prompt-variant`).

A missing or broken file leaves the prompt as it is and is logged once; the engine never fails because of it.
"""
import json
import logging
import os
from typing import Optional

logger = logging.getLogger(__name__)

ENV = "STARKLLM_PROMPT_VARIANT_FILE"
MAX_FILE = 64_000  # a variant is a few instructions, never a document

_cache: dict = {"path": None, "variant": None}


def _load(path: str) -> Optional[dict]:
    try:
        if os.path.getsize(path) > MAX_FILE:
            raise ValueError(f"larger than {MAX_FILE} bytes")
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        pairs = [(str(a), str(b)) for a, b in data.get("replace", [])]
        variant = {"name": str(data.get("name") or os.path.basename(path))[:80], "replace": pairs,
                   "append": str(data.get("append") or "")}
        logger.warning("prompt variant %r is active (test only, from %s)", variant["name"], ENV)
        return variant
    except (OSError, ValueError, TypeError, AttributeError) as e:
        logger.warning("prompt variant file not used (%s): %s", ENV, e)
        return None


def active() -> Optional[dict]:
    """The variant named by the environment, read once per path; None when the variable is not set."""
    path = os.environ.get(ENV, "").strip()
    if not path:
        return None
    if _cache["path"] != path:
        _cache.update(path=path, variant=_load(path))
    return _cache["variant"]


def apply(system_prompt: str) -> str:
    """The system prompt with the test variant applied; unchanged when no variant is active."""
    variant = active()
    if not variant:
        return system_prompt
    for old, new in variant["replace"]:
        if old and old in system_prompt:
            system_prompt = system_prompt.replace(old, new)
    if variant["append"]:
        system_prompt = system_prompt.rstrip("\n") + "\n" + variant["append"].strip() + "\n"
    return system_prompt


def name() -> Optional[str]:
    variant = active()
    return variant["name"] if variant else None
