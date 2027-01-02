"""What the three model steps share: reading the JSON answer and the lines every prompt has."""
import json
import re
from typing import Optional

from app.services import untrusted
from app.services.locale_rules import language_name

_FENCE = re.compile(r"^\s*```(?:json)?\s*|\s*```\s*$", re.I)


def parse(text: str, key: str) -> Optional[list]:
    """The list under key in the model's JSON answer; None when the answer is not that JSON. A fence around it (```json)
    is allowed, nothing else."""
    try:
        data = json.loads(_FENCE.sub("", text or ""))
    except (ValueError, TypeError, RecursionError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        return None
    return data[key]


def text(value, limit: int) -> str:
    """A string field of the answer, one line, or "" (another type never becomes text)."""
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    return value if 0 < len(value) <= limit else ""


def language(code: Optional[str]) -> str:
    return language_name(code) or "English"


def system(task: str, example: str) -> str:
    """The system prompt of a step: the task, the rule about data and the form of the answer."""
    return (f"{task}\n{untrusted.UNTRUSTED_RULE}\n"
            f"Answer with JSON only, in exactly this form, and nothing before or after it:\n{example}")
