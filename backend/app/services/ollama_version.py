"""Whether the Ollama on this PC is new enough for a model ("min_ollama" in core/model_list.json).

An older Ollama cannot load such a model. Asked before the download, so nobody loads 8 GB for nothing. Ollama itself
answers 412 "requires a newer version" when it is too old: the same code is given then (llm_service.pull_model_stream).
"""
import json
from typing import Optional

from app.core import netguard
from app.core.config import settings
from app.services import model_list

TOO_OLD = "ollama_too_old"  # frontend/src/utils/modelPull.js says it in the user's language


def parse(version) -> Optional[tuple]:
    """"0.30.9" -> (0, 30, 9); None for an unknown or a development version."""
    try:
        parts = tuple(int(p) for p in str(version).lstrip("v").split("-")[0].split(".")[:3])
        return parts if len(parts) == 3 and parts != (0, 0, 0) else None
    except ValueError:
        return None


def older(have, need) -> bool:
    """True only for two real versions, the first below the second."""
    a, b = parse(have), parse(need)
    return bool(a and b) and a < b


def installed() -> str:
    """The version of the running Ollama, "" when it does not say."""
    try:
        return str(netguard.get(f"{settings.OLLAMA_BASE_URL}/api/version", feature="ollama", timeout=4.0).json().get("version") or "")
    except Exception:
        return ""


def is_too_old_message(text: str) -> bool:
    """Ollama's own sentence when it cannot load a model: "this model requires a newer version of Ollama"."""
    return "requires a newer version" in (text or "").lower()


def mark_too_old(line: str) -> str:
    """A progress line of the download; one that carries Ollama's error about its version gets the code."""
    try:
        data = json.loads(line)
    except ValueError:
        return line
    if isinstance(data, dict) and data.get("error") and is_too_old_message(str(data["error"])):
        return json.dumps({**data, "code": TOO_OLD})
    return line


def refusal(model: str, have: Optional[str] = None) -> Optional[str]:
    """The line that ends a download before it starts, None when nothing speaks against it."""
    need = model_list.min_ollama(model)
    have = (installed() if have is None else have) if need else ""
    if not older(have, need):
        return None
    return json.dumps({"error": f"This model needs Ollama {need} or newer. This PC has Ollama {have}.",
                       "code": TOO_OLD, "have": have, "need": need}) + "\n"
