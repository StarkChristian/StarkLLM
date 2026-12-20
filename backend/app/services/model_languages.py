"""Which local model writes which language well enough: core/model_languages.json, measured with eval/model-languages.

Grades: "good" (its letters can be sent as they are), "usable" (understands and explains, its letters need checking),
"poor" (many mistakes, another language mixed in, or it does not follow the request) and "unknown" (not measured, also
every model that is not in the file). Only "poor" changes anything: such a model is not recommended and not chosen by
itself while another one fits the PC. A model the user chose is never taken away. "unknown" is never treated as poor.
Reading a photographed page has grades of its own ("pictures"): a model can write a language and not read its print.

desktop/model-languages.js is the same rule for the first start of the app; tests/model_language_cases.json tests both.
"""
import json
from pathlib import Path
from typing import List, Optional

GRADES = ("poor", "unknown", "usable", "good")  # worst first
_FILE = Path(__file__).resolve().parent.parent / "core" / "model_languages.json"


def load(path: Path = _FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


_DATA = load()


def code_of(language: Optional[str]) -> str:
    """"fa-IR" -> "fa"."""
    return (language or "").strip().lower().replace("_", "-").split("-")[0]


def _entry(name: str, models: List[dict]) -> Optional[dict]:
    """The line of a model by Ollama's name: the family in front of the colon, the size at the start of the tag
    ("8b-q4_K_M" is "8b"). The longest one counts: "4b-instruct" is another model than "4b"."""
    family, _, tag = (name or "").strip().lower().partition(":")
    found, longest = None, 0
    for m in models:
        if m["family"] != family:
            continue
        if tag in ("", "latest") and m.get("latest"):
            return m
        for size in m["sizes"]:
            if f"{tag}-".startswith(f"{size}-") and len(size) > longest:
                found, longest = m, len(size)
    return found


def grade(name: str, language: Optional[str], data: dict = None, part: str = "grades") -> str:
    """How well this model writes the language ("fa", "de-AT"), or reads it in a picture (part="pictures"): one of GRADES."""
    entry = _entry(name, (data or _DATA)["models"])
    found = ((entry or {}).get(part) or {}).get(code_of(language))
    return found if found in GRADES else "unknown"


def tools(name: str, data: dict = None) -> Optional[bool]:
    """Whether Ollama gives this model tools, which tasks on websites and connections work best with; None: not known."""
    return (_entry(name, (data or _DATA)["models"]) or {}).get("tools")


def min_ollama(name: str, data: dict = None) -> Optional[str]:
    """The oldest Ollama that can load this model; None: not named."""
    return (_entry(name, (data or _DATA)["models"]) or {}).get("min_ollama")


def rank(name: str, language: Optional[str], data: dict = None, part: str = "grades") -> int:
    return GRADES.index(grade(name, language, data, part))


def best(names: List[str], language: Optional[str], data: dict = None, part: str = "grades") -> str:
    """The first of the names (the usual choice first) unless it is poor in the language: then the best of the others,
    the first of equals. All poor: the first one stays."""
    if grade(names[0], language, data, part) != "poor":
        return names[0]
    return max(names, key=lambda n: rank(n, language, data, part))  # max keeps the first of equals
