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

What a vision model wrote is not indexed at all when it described the page instead of copying it
(described_not_copied): on Windows 2.8.0 a Persian water bill came back as "The image provided is of a document ... the
text is in Arabic ... not clearly legible" with runs of "[unreadable]"; that blurb was the document's only text, so the
bill (751,000 rial) was not even found for a Persian question. Such a page counts as unread: the document says which
reading language would help (garbled_ocr.UnreadPicture, shown with a download button), and no passage is written.

Tesseract names the script of a picture without its reading file (osd). When no installed language is written in that
script, it is kept with the passages ("picture_script"), and reading_hint() says which languages to add.
"""
import re
from typing import Dict, Iterable, List, Optional

from app.services import ocr_languages, ocr_numbers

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

# osd takes many Chinese pages for Japanese (the same characters), and the Japanese data alone reads simplified Chinese
# badly: whole lines come out as Latin letters, 元 as "7¢". A Japanese page always has kana between its kanji; a page
# read with the Japanese data that has hardly any is read again with the Chinese data (eval/poor-scans, 26 Dec 2026:
# facts of the Chinese letters read right 58% -> 69%, Japanese pages unchanged).
JAPANESE_SCRIPTS = ("Japanese", "Hiragana", "Katakana")
_HAN = re.compile("[\u3400-\u4dbf\u4e00-\u9fff]")
_KANA = re.compile("[\u3041-\u3096\u30a1-\u30fa]")
MIN_HAN = 20             # fewer characters say nothing
MAX_KANA_SHARE = 0.05    # Japanese letters have about a third kana


def chinese_not_japanese(text: Optional[str]) -> bool:
    """True when a page read as Japanese has many Han characters and hardly any kana."""
    han = len(_HAN.findall(text or ""))
    kana = len(_KANA.findall(text or ""))
    return han >= MIN_HAN and kana < MAX_KANA_SHARE * (han + kana)

# the letters of the scripts the vision model is asked to copy: a copy of a Persian page is in Arabic letters
SCRIPT_LETTERS: Dict[str, "re.Pattern"] = {
    "Arabic": re.compile(r"[\u0600-\u06ff\u0750-\u077f\u08a0-\u08ff\ufb50-\ufdff\ufe70-\ufeff]"),
    "Cyrillic": re.compile(r"[\u0400-\u04ff]"),
    "Greek": re.compile(r"[\u0370-\u03ff]"),
    "Hebrew": re.compile(r"[\u0590-\u05ff]"),
    "Devanagari": re.compile(r"[\u0900-\u097f]"),
    "Bengali": re.compile(r"[\u0980-\u09ff]"),
    "Thai": re.compile(r"[\u0e00-\u0e7f]"),
    "Han": re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\u3040-\u30ff]"),
    "Korean": re.compile(r"[\uac00-\ud7af\u1100-\u11ff\u3130-\u318f]"),
}
for _name, _same in (("HanS", "Han"), ("HanT", "Han"), ("Japanese", "Han"), ("Hiragana", "Han"), ("Katakana", "Han"),
                     ("Hangul", "Korean")):
    SCRIPT_LETTERS[_name] = SCRIPT_LETTERS[_same]

# sentences about a picture, not on it (the models answer in English, now and then in German)
_DESCRIBING = re.compile(
    r"\b(?:the|this|that)\s+(?:provided\s+|given\s+|attached\s+|uploaded\s+)?(?:image|picture|photo(?:graph)?|"
    r"screenshot)\s+(?:you\s+(?:provided|sent|shared)\s+|provided\s+|shown\s+)?(?:shows?|is|contains|"
    r"appears|seems|depicts|features|displays|consists|presents|includes)\b"
    r"|\b(?:the\s+)?(?:text|writing|script)\s+(?:is|appears\s+to\s+be|seems\s+to\s+be)\s+(?:written\s+)?in\s+"
    r"(?:the\s+)?(?:Arabic|Persian|Farsi|Chinese|Japanese|Cyrillic|Hebrew|Greek|Korean|Hindi|Devanagari|Thai|Bengali|"
    r"Urdu|Russian|a\s+(?:foreign|non-Latin)\s+(?:language|script))\b"
    r"|\b(?:written|printed)\s+in\s+(?:the\s+)?(?:Arabic|Persian|Farsi|Chinese|Japanese|Cyrillic|Hebrew|Greek|Korean|"
    r"Hindi|Devanagari|Thai|Bengali|Urdu)\b"
    r"|\b(?:das|dieses)\s+(?:bild|foto)\s+(?:zeigt|ist|enthält)\b",
    re.IGNORECASE)
# that its writing could not be read
_ILLEGIBLE = re.compile(
    r"\bnot\s+(?:clearly\s+|fully\s+|easily\s+|very\s+)?(?:legible|readable|discernible)\b|\billegible\b"
    r"|\b(?:I|we)\s+(?:cannot|can't|can\s+not|am\s+unable\s+to|am\s+not\s+able\s+to|could\s+not|couldn't)\s+"
    r"(?:read|transcribe|make\s+out|decipher)\b|\bnicht\s+(?:klar\s+|gut\s+)?lesbar\b|\bunleserlich\b",
    re.IGNORECASE)
_UNREADABLE_MARK = re.compile(r"\[unreadable\]", re.IGNORECASE)
_DIGIT = re.compile(r"\d")
UNREADABLE_SHARE = 0.4     # of the words: when so many of them are "[unreadable]", nothing was copied
SCRIPT_SHARE = 0.2         # a copy of a page in a script has more of its letters than this
MIN_LETTERS = 20           # fewer letters say nothing about the script
MIN_DIGITS = 3             # a copy of a bill, a letter or a form has at least so many figures


def _script_share(text: str, script: Optional[str]) -> Optional[float]:
    """The share of the letters that are of this script (None: the script is not known here, or too few letters)."""
    pattern = SCRIPT_LETTERS.get(script or "")
    letters = [c for c in text if c.isalpha()]
    if pattern is None or len(letters) < MIN_LETTERS:
        return None
    return sum(1 for c in letters if pattern.match(c)) / len(letters)


def described_not_copied(text: Optional[str], script: Optional[str] = None, transcribe: bool = True) -> bool:
    """True when what a vision model answered is no copy of the page's writing: sentences about the picture ("The image
    provided is of a document", "the text is in Arabic", "not clearly legible"), mostly "[unreadable]", or, for a page
    in a script Tesseract named, hardly a letter of that script and no figures.

    transcribe: the model was asked for the words of a page. Otherwise (a picture that may have no writing) it may say
    what the picture shows, and only a description that says its writing cannot be read counts."""
    text = (text or "").strip()
    if not text:
        return False
    marks = len(_UNREADABLE_MARK.findall(text))
    if marks and marks >= UNREADABLE_SHARE * len(text.split()):
        return True
    describing, illegible = bool(_DESCRIBING.search(text)), bool(_ILLEGIBLE.search(text))
    if not transcribe:
        return describing and illegible
    share = _script_share(_UNREADABLE_MARK.sub(" ", text), script)
    figures = len(_DIGIT.findall(text))
    copied = share is not None and share >= 0.5 and figures >= MIN_DIGITS
    if (describing or illegible) and not copied:
        return True
    return share is not None and share < SCRIPT_SHARE and figures < MIN_DIGITS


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
        if meta.get("type") == "table":
            continue  # the cells of a PDF table once more (pdf_tables.py), already in the text of the page
        doc = key(meta)
        if doc is None:
            continue
        entry = (meta.get("chunk") or meta.get("chunk_index") or 0, text or "")
        parts = own.setdefault(doc, ({}, {}, []))
        model = read_by_model(meta, (ids or [])[i] if i < len(ids or []) else "")
        parts[1 if model else 0].setdefault(_page(meta), []).append(entry)
        if model or meta.get("picture_script") or meta.get("type") == "ocr":
            parts[2].append(meta)

    def join(pages):
        return {p: "\n\n".join(t for _, t in sorted(items, key=lambda x: x[0])) for p, items in pages.items()}
    out = {}
    for doc, (words, model, kept) in own.items():
        out[doc] = Pages(join(words))
        out[doc].model = join(model)
        out[doc].metas = kept
    return out


def hard_scan(metas: Iterable[Dict]) -> bool:
    """True for a scan that was hard to read: the mean word confidence of its OCR passages is below the limit under which
    a number is read unsurely (ocr_numbers.UNSURE), or numbers in it were marked unsure. A text PDF has no OCR passages
    and a vision model's text has no confidence, so neither counts. Dates and amounts of such a scan may be missing."""
    ocr = [m or {} for m in metas or [] if (m or {}).get("type") == "ocr"]
    sure = [float(m["ocr_confidence"]) for m in ocr if isinstance(m.get("ocr_confidence"), (int, float))]
    return bool(sure and sum(sure) / len(sure) < ocr_numbers.UNSURE) or any(ocr_numbers.of_meta(m) for m in ocr)


def list_notes(documents: List[Dict]) -> Dict:
    """What the list of deadlines says about its letters (inbox documents): "read_by_model": letters only a vision model has
    read, whose dates are not in the list; "hard_scan": letters scanned badly, whose dates may be missing or wrong."""
    notes = {"read_by_model": [d["filename"] for d in documents if d.get("model_letter") and d["status"] == "new" and not d["replaced"]],
             "hard_scan": [d["filename"] for d in documents if d.get("hard_scan") and d["facts"].get("letter")
                           and not (d["replaced"] or d["suspicious"])]}
    return {k: v for k, v in notes.items() if v}


def describe(pages: Dict) -> Dict:
    """What the app shows about a document's pictures: {"read_by_model": {"pages", "all"}, "reading_hint": {...},
    "hard_scan": True (a scan that was hard to read), "picture_model": {"name", "better"}}, each only when there is something to say. picture_model: the model that reads
    pictures here hardly reads writing (picture_model.py)."""
    out: Dict = {}
    model = getattr(pages, "model", None)
    if model:
        out["read_by_model"] = {"pages": sorted(model), "all": not any((t or "").strip() for t in pages.values())}
        from app.core.config import settings
        from app.services import picture_model
        weak = picture_model.weak_here(settings.DEFAULT_VISION_MODEL)
        if weak:
            out["picture_model"] = weak
    metas = getattr(pages, "metas", None) or []
    hint = reading_hint(metas)
    if hint:
        out["reading_hint"] = hint
    if hard_scan(metas):
        out["hard_scan"] = True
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
