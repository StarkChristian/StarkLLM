"""The list of the Model Hub: core/model_list.json (one data file, no list in code).

Uncensored models (refusals removed by others) are in the same file with "uncensored": true. They are never recommended
and never chosen by the program itself: model_choice.py and every other function that picks a model leave them out (is_uncensored).
desktop/models.js has the same pattern; desktop/test/model-list.test.js compares both with the file.
"""
import json
import re
from pathlib import Path
from typing import List, Optional

FILE = Path(__file__).resolve().parent.parent / "core" / "model_list.json"
GPU_CLASSES = ("none", "8", "12", "24")  # no card or below 8 GB, 8 to 11, 12 to 23, 24 GB and more
CARD_SLACK_GB = 0.25  # cards report a little less than is written on the box (an "8 GB" card 8151 to 8188 MiB)
PURPOSES = ("chat", "pictures", "search")
# the names of community copies whose safety training was removed or changed (also models that are not in the list)
MODIFIED = re.compile(r"abliterat|uncensor|jailbreak|nsfw|unfiltered|unaligned", re.I)
# generators of pictures, video or sound: never accepted as uncensored entries (only text models are)
GENERATOR = re.compile(r"flux|diffusion|sdxl|\bsd3|\bwan\d|video|svd|animate|tts|whisper|audio|music|speech|voice|dall-?e|imagen|image-gen|text2img|txt2img", re.I)


def is_text_model(model: dict) -> bool:
    """A model that writes text (chat). Not a generator of pictures, video or sound."""
    return model.get("purpose") == "chat" and not GENERATOR.search(model.get("name") or "")


def check(models: List[dict]) -> List[dict]:
    """The rule of the list: an uncensored entry is a text model. Anything else is refused when the file is read."""
    for m in models:
        if m.get("uncensored") and not is_text_model(m):
            raise ValueError(f"{m.get('name')}: only text models may be uncensored entries (purpose chat, no picture, video or sound generator)")
    return models


def load(path: Path = FILE) -> List[dict]:
    return check(json.loads(path.read_text(encoding="utf-8"))["models"])


_ALL = load()


def _norm(name: str) -> str:
    n = (name or "").strip().lower()
    return n if ":" in n.split("/")[-1] else n + ":latest"


def all_models() -> List[dict]:
    return [dict(m) for m in _ALL]


def recommended() -> List[dict]:
    """The models the Model Hub may recommend (not the uncensored ones)."""
    return [dict(m) for m in _ALL if not m.get("uncensored")]


def uncensored() -> List[dict]:
    return [dict(m) for m in _ALL if m.get("uncensored")]


def entry(name: str) -> Optional[dict]:
    return next((m for m in _ALL if _norm(m["name"]) == _norm(name)), None)


def is_uncensored(name: str) -> bool:
    """Listed as uncensored, or named like a model whose refusals were removed."""
    found = entry(name)
    return bool(found.get("uncensored")) if found else bool(MODIFIED.search(name or ""))


def offered(name: str, pc_class: str) -> bool:
    """An uncensored model of the list is offered only to a PC with at least 8 GB of graphics memory: the small one we
    tested for weaker PCs gave answers that can endanger life. Every other model is always offered."""
    found = entry(name)
    return not (found and found.get("uncensored") and pc_class == "none")


def min_ollama(name: str) -> Optional[str]:
    return (entry(name) or {}).get("min_ollama")


def gpu_class(hw: dict) -> str:
    """The class of this PC's graphics card (a Mac: the memory the models may use)."""
    from app.services import model_fit  # late: model_fit reads the tiers, not this list
    shared = model_fit.unified_graphics(hw)
    if shared:
        gb = min(int(shared["vram_total"]), model_fit.ram_budget(int((hw or {}).get("ram_total") or 0))) / model_fit.GIB
    else:
        card = model_fit.graphics_card(hw or {})
        gb = (card["vram_total"] / model_fit.GIB + CARD_SLACK_GB) if card else 0
    return "24" if gb >= 24 else "12" if gb >= 12 else "8" if gb >= 8 else "none"
