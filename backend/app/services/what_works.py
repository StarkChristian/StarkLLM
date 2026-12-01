"""What works at a connection level, and which parts are missing on this PC ("What works now" in Settings > Privacy &
network). One table for the whole app: the page only adds the words.

A row says what it needs on this PC (without it: "missing"), what makes it better (without it: "partly"), and its state
at each level: w = works, p = partly, t = waits (goes on by itself when the level is opened), o = not now. The levels
are the ones of core/netlevel.py; a row that depends on a rule there is kept equal to it by a test.
"""
import glob
import logging
import os
from typing import Dict, List, Optional

from app.core import netguard, netlevel
from app.core.config import settings
from app.services import ocr_languages, reranker
from app.services.ocr_service import ocr_service

logger = logging.getLogger(__name__)

# key, needs (one of a tuple is enough), better with, state at connected / home / confidential
ROWS = (
    ("ask", ("chat_model",), ("search_model",), "www"),
    ("documents", (), ("search_model",), "www"),
    ("scans", ("ocr",), ("ocr_language",), "www"),
    ("pictures", ("image_model",), (), "www"),
    ("dates", (), (), "www"),
    ("dictation", ("speech_small",), (), "www"),
    ("meetings", (("speech_small", "speech_large"),), ("speech_large",), "www"),
    ("backup", (), (), "www"),
    ("terminal", (), (), "wpp"),
    ("phone_home", (), (), "woo"),
    ("phone_away", (), (), "woo"),
    ("tools", (), (), "wtt"),
    ("other_apps", (), (), "www"),
    ("mail", (), (), "wtt"),
    ("web_schedule", (), (), "wtt"),
    ("links", (), (), "woo"),
    ("downloads", (), (), "woo"),
    ("web", (), (), "woo"),
)
DESKTOP_ONLY = ("terminal", "phone_home", "phone_away", "tools", "web_schedule")
STATES = {"w": "works", "p": "partly", "t": "waits", "o": "off"}

# the language of the interface -> Tesseract's code
SCAN_LANGUAGE = {"en": "eng", "de": "deu", "fr": "fra", "es": "spa", "it": "ita", "tr": "tur", "ar": "ara", "fa": "fas",
                 "zh": "chi_sim", "ja": "jpn"}

SPEECH = {"speech_small": ("base", 145_000_000), "speech_large": ("large-v3-turbo", 1_620_000_000)}


def _speech_folder() -> str:
    """Where faster-whisper keeps its models (the cache of huggingface_hub), without importing either."""
    if os.getenv("HF_HUB_CACHE"):
        return os.environ["HF_HUB_CACHE"]
    home = os.getenv("HF_HOME") or os.path.join(os.getenv("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "huggingface")
    return os.path.join(home, "hub")


def speech_model_here(name: str) -> bool:
    return bool(glob.glob(os.path.join(glob.escape(_speech_folder()), f"models--*--faster-whisper-{name}", "snapshots", "*", "model.bin")))


def _is_search_model(model: Dict) -> bool:
    families = (model.get("details") or {}).get("families") or []
    return "embed" in model["name"].lower() or any("bert" in str(f).lower() for f in families)


def _is_image_model(model: Dict) -> bool:
    n = model["name"].lower()
    families = [str(f).lower() for f in (model.get("details") or {}).get("families") or []]
    return "vision" in (model.get("capabilities") or []) or any(f in ("clip", "mllama") for f in families) \
        or any(x in n for x in ("llava", "vl:", "-vl", "vision", "gemma3:4b", "gemma3:12b", "gemma3:27b", "moondream", "minicpm-v"))


def ollama_models() -> Optional[List[Dict]]:
    """The models on this PC; None when Ollama does not answer. A cloud model is not on this PC."""
    try:
        r = netguard.get(f"{settings.OLLAMA_BASE_URL}/api/tags", feature="ollama", timeout=4)
        r.raise_for_status()
        return [m for m in r.json().get("models", []) if m.get("name") and not netguard.is_cloud_model(m["name"])]
    except Exception as e:
        logger.info(f"what works: the models could not be listed ({type(e).__name__})")
        return None


def parts(language: str = "en", models: Optional[List[Dict]] = None, ask_ollama: bool = True) -> Dict[str, Dict]:
    """The parts a row can need: {name: {"present": True | False | None (not known), ...}}."""
    if models is None and ask_ollama:
        models = ollama_models()

    def model(test) -> Optional[bool]:
        return None if models is None else any(test(m) for m in models)

    ocr = ocr_service.status()
    code = SCAN_LANGUAGE.get((language or "").lower().split("-")[0], "eng")
    here = set(ocr.get("installed") or [])
    return {
        "chat_model": {"present": model(lambda m: not _is_search_model(m))},
        "search_model": {"present": model(_is_search_model), "name": settings.DEFAULT_EMBEDDING_MODEL, "bytes": 274_000_000},
        "image_model": {"present": model(_is_image_model)},
        "ocr": {"present": bool(ocr.get("available"))},
        "ocr_language": {"present": code in here, "code": code, "name": ocr_languages.CATALOG.get(code, code), "bytes": 4_000_000},
        **{k: {"present": speech_model_here(name), "name": name, "bytes": size} for k, (name, size) in SPEECH.items()},
        "reranker": {"present": reranker.installed(), "bytes": reranker.DOWNLOAD_BYTES},
    }


def rows(level: str, have: Dict[str, Dict], desktop: bool = True, home: bool = False) -> List[Dict]:
    """[{"key", "state", "missing": [parts], "better": [parts], "unknown": bool}]"""
    out = []
    at = netlevel.rank(level)

    def is_here(part) -> Optional[bool]:
        found = [have[p]["present"] for p in (part if isinstance(part, tuple) else (part,))]
        return True if True in found else None if None in found else False

    for key, needs, better, states in ROWS:
        if key in DESKTOP_ONLY and not desktop:
            continue
        state = STATES[states[at]]
        if level == "home" and home:
            state = {"phone_home": "works", "tools": "partly"}.get(key, state)
        missing = [n[0] if isinstance(n, tuple) else n for n in needs if is_here(n) is False]
        wish = [b for b in better if is_here(b) is False and b not in missing]
        unknown = any(is_here(n) is None for n in needs)
        if state == "works" and missing:
            state = "missing"
        elif state == "works" and unknown:
            state = "unknown"
        elif state == "works" and wish:
            state = "partly"
        out.append({"key": key, "state": state, "missing": missing, "better": wish})
    return out


def overview(level: Optional[str] = None, language: str = "en", desktop: bool = True) -> Dict:
    now = netguard.level()
    wanted = netlevel.known(level) if level else now
    have = parts(language)
    return {"level": now, "shown": wanted, "rows": rows(wanted, have, desktop, home=netguard.at_home()), "parts": have,
            "ollama": have["chat_model"]["present"] is not None, "plan": plan(have)}


def plan(have: Dict[str, Dict]) -> Dict:
    """For "Prepare": which models are recommended for this PC, and how much room there is."""
    from app.services import model_fit
    from app.services.llm_service import RECOMMENDED_MODELS
    sizes = {m["name"]: model_fit.parse_size(m.get("size")) for m in RECOMMENDED_MODELS}
    hw = model_fit.detect_hardware()
    rec = model_fit.recommendation(hw, sizes)
    item = lambda name: {"name": name, "bytes": sizes.get(name, 0)}  # noqa: E731
    return {"chat_model": item(rec["text"]["name"]), "image_model": item(rec["vision"]["name"]), "disk_free": hw.get("disk_free")}
