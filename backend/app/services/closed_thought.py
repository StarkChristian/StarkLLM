"""Models that think before every answer although the app asks them not to ("think": false).

December 2026: Ollama's name "qwen3:4b", which StarkLLM recommended for PCs without a large graphics card, had become
the thinking-only version of the model. Its prompt template opens a thought in front of every answer and has no switch
for it: a question as short as "What is the capital of Japan?" cost hundreds of tokens of hidden reasoning, and the user
waited for them. (scripts/check-model-names.py now looks every week whether a recommended name behaves as noted.)

The thought is closed for the model: the request ends with the beginning of the answer, an empty thought, and the model
goes on behind it. For the older file under the same name, which has the switch, this is what its own template writes.
"""
import re

CLOSED = "<think>\n\n</think>\n\n"

# the names of Ollama's library whose template always opens a thought
_ALWAYS = re.compile(r"^qwen3:(?:4b|30b|30b-a3b|.*-thinking(?:-.*)?|thinking)$", re.I)


def always_thinks(model: str) -> bool:
    return bool(_ALWAYS.match((model or "").strip()))


def close(model: str, messages: list, think: bool = False) -> list:
    """The messages, with the closed thought as their end when the model would think although it should not."""
    if think or not messages or not always_thinks(model) or messages[-1].get("role") == "assistant":
        return messages
    return [*messages, {"role": "assistant", "content": CLOSED}]


def add_before(messages: list, message: dict) -> list:
    """One more message at the end, but in front of the closed thought: that one must stay the last."""
    if messages and messages[-1].get("content") == CLOSED:
        return [*messages[:-1], message, messages[-1]]
    return [*messages, message]
