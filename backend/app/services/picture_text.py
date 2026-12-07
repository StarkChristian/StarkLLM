"""What is known about text that came from a picture: who read it, and whether its script could be read at all.

A picture without readable text goes to the vision model (ocr_service). What the model writes is its own reading, not
the letter's words: for a Persian letter on a PC with only English and German reading files it was an English
description, another one with every import, and the letter's date was right in 2 of 5 imports. So this text is marked
in the index (metadata "type": one of VISION_TYPES):

* the rules read no dates, amounts, deadlines, senders or bank accounts from it (Pages.model is kept apart from the
  page texts), exactly as they read none from a log or from "The image shows ...". The document is shown with a note;
* signs of a scam in it still count as a warning, which says that a model read it;
* the chat's model is told with every such passage that it is a description by an AI model;
* a citation says "(Vision)", which the app shows as "described by the image model".

Tesseract names the script of a picture without its reading file (osd). When no installed language is written in that
script, it is kept with the passages ("picture_script"), and reading_hint() says which languages to add.
"""
import re
from typing import Dict, Iterable, List, Optional

from app.services import ocr_languages

VISION_TYPES = frozenset({"vision_fallback", "image_description"})
# knowledge-base passages written before they got a type are known by their id ("kb_doc_7_ab12cd34_p0_vis")
_VISION_ID = re.compile(r"_vis(?:ion)?(?:_\d+)?$")

# Tesseract's scripts (osd) and the languages of the catalog that are written in them
LATIN = ("Latin", "Fraktur")
_CJK = ("chi_sim", "chi_tra", "jpn")
SCRIPT_LANGUAGES: Dict[str, tuple] = {
    "Arabic": ("ara", "fas", "urd"),
    "Cyrillic": ("rus", "ukr", "bul", "srp"),
    "Greek": ("ell",),
    "Hebrew": ("heb",),
    "Devanagari": ("hin",),
    "Bengali": ("ben",),
    "Thai": ("tha",),
    "Han": _CJK, "HanS": _CJK, "HanT": _CJK,
    "Japanese": ("jpn",), "Hiragana": ("jpn",), "Katakana": ("jpn",),
    "Korean": ("kor",), "Hangul": ("kor",),
}

# in front of such a passage in the chat's prompt
MODEL_NOTE = ("(NOT THE LETTER'S OWN WORDS: an AI model wrote this passage after looking at a picture of the page. Names, "
              "dates, amounts and deadlines in it may be wrong or missing. If you use it, say that it was read from a "
              "picture by an AI model and has to be checked against the letter; never state a date, an amount or a "
              "deadline from it as certain.)")


def read_by_model(meta: Optional[Dict], passage_id: Optional[str] = "") -> bool:
    """True for a passage a vision model wrote about a picture."""
    meta = meta or {}
    if meta.get("type"):
        return meta["type"] in VISION_TYPES
    return bool(_VISION_ID.search(str(passage_id or "")))


class Pages(dict):
    """The text of a document per page ({1: text}) in its own words; model: the pages a vision model described, whose
    text is kept apart; metas: the metadata of the document's passages from pictures."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.model: Dict[int, str] = {}
        self.metas: List[Dict] = []


def _page(meta: Dict) -> int:
    try:
        return int(meta["page"]) + 1 if meta.get("page") is not None else 1
    except (TypeError, ValueError):
        return 1


def group_pages(texts, metas, ids, key) -> Dict:
    """{key(meta): Pages} of these passages; key gives the document a passage belongs to, or None."""
    own: Dict = {}
    for i, (text, meta) in enumerate(zip(texts or [], metas or [])):
        meta = meta or {}
        doc = key(meta)
        if doc is None:
            continue
        entry = (meta.get("chunk") or meta.get("chunk_index") or 0, text or "")
        parts = own.setdefault(doc, ({}, {}, []))
        model = read_by_model(meta, (ids or [])[i] if i < len(ids or []) else "")
        parts[1 if model else 0].setdefault(_page(meta), []).append(entry)
        if model or meta.get("picture_script"):
            parts[2].append(meta)

    def join(pages):
        return {p: "\n\n".join(t for _, t in sorted(items, key=lambda x: x[0])) for p, items in pages.items()}
    out = {}
    for doc, (words, model, kept) in own.items():
        out[doc] = Pages(join(words))
        out[doc].model = join(model)
        out[doc].metas = kept
    return out


def describe(pages: Dict) -> Dict:
    """What the app shows about a document's pictures: {"read_by_model": {"pages", "all"}, "reading_hint": {...}}, each
    only when there is something to say."""
    out: Dict = {}
    model = getattr(pages, "model", None)
    if model:
        out["read_by_model"] = {"pages": sorted(model), "all": not any((t or "").strip() for t in pages.values())}
    hint = reading_hint(getattr(pages, "metas", None) or [])
    if hint:
        out["reading_hint"] = hint
    return out


def uncovered_script(script: Optional[str], reading: Iterable[str]) -> Optional[str]:
    """The script when no language that is read here is written in it (and the catalog has one), else None."""
    languages = SCRIPT_LANGUAGES.get(script or "")
    return script if languages and not set(languages) & set(reading or []) else None


def reading_hint(metas: Iterable[Dict], status: Optional[Dict] = None) -> Optional[Dict]:
    """Which languages to add for a document whose picture is in a script that could not be read when it was added:
    {"script", "languages", "state"}. state: "missing" (no reading file) or "read_again" (it is read now: the document
    has to be read again). A page in a script is read with the installed languages of that script also when they are
    not chosen (ocr_service.script_languages), so an installed reading file is enough; the state "off" (installed but
    not chosen) is no longer given."""
    script = next((m.get("picture_script") for m in metas or [] if (m or {}).get("picture_script") in SCRIPT_LANGUAGES), None)
    if not script:
        return None
    if status is None:
        from app.services.ocr_service import ocr_service
        status = ocr_service.status()
    languages = [c for c in SCRIPT_LANGUAGES[script] if c in ocr_languages.CATALOG]
    have = set(status.get("languages") or []) | set(status.get("installed") or [])
    ready = [c for c in languages if c in have]
    if ready:
        return {"script": script, "languages": ready, "state": "read_again"}
    return {"script": script, "languages": languages, "state": "missing"}
