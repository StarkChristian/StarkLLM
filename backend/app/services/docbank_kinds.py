"""The kinds of document the document bank knows: country packs, read from data files (docbank_packs/*.json), not code.

A pack names its kinds ("de.passport"), their names in every language of the app, their fields (with a pattern for
numbers such as the eleven digits of a German tax number), the field that holds the end of validity, the days before
that end on which the app reminds, and the words by which a kind is recognised in the text of a document.

Recognising a kind is done here by fixed rules over the text that was read on this PC. No model is asked and nothing
is sent anywhere. A kind is only named when exactly one kind fits (see `recognise`): the app asks "keep this in the
document bank?" only when it is sure, and stays silent otherwise.
"""
import json
import os
import re
from datetime import date
from functools import lru_cache
from typing import Dict, List, Optional

PACK_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docbank_packs")
COMMON = "common"
LANGUAGES = ("en", "de", "fa", "ar", "es", "fr", "it", "ja", "tr", "zh")
FIELD_TYPES = ("text", "number", "date")
SENSITIVITY = ("normal", "high")
DEFAULT_REMIND_DAYS = [90, 30]
HEAD_LINES = 14            # the title of a document stands in its first lines,
TITLE_WORDS = 8            # and is a short line: "Bitte bringen Sie Ihre Meldebescheinigung mit." is a sentence, no title
MAX_FIELD_CHARS = 400


class PackError(ValueError):
    """A pack file that does not have the expected shape."""


def _check_names(names, what: str):
    if not isinstance(names, dict) or any(not str(names.get(lang) or "").strip() for lang in LANGUAGES):
        raise PackError(f"{what}: a name is missing in one of the languages {', '.join(LANGUAGES)}")


def check_pack(pack: dict, field_names: Dict[str, dict]) -> dict:
    """Raise PackError unless the pack is complete: every kind has a name in every language, known field types,
    patterns that compile and an expiry field that exists."""
    code = pack.get("pack")
    if not isinstance(code, str) or not re.fullmatch(r"[a-z]{2,8}", code):
        raise PackError("a pack needs a short lower-case code")
    seen = set()
    for kind in pack.get("kinds") or []:
        kid = kind.get("id") or ""
        if not re.fullmatch(re.escape(code) + r"\.[a-z_]{2,40}", kid) or kid in seen:
            raise PackError(f"{code}: bad or repeated kind id {kid!r}")
        seen.add(kid)
        _check_names(kind.get("names"), kid)
        if kind.get("sensitivity", "normal") not in SENSITIVITY:
            raise PackError(f"{kid}: unknown sensitivity")
        ids = set()
        for field in kind.get("fields") or []:
            fid = field.get("id")
            if fid not in field_names or fid in ids:
                raise PackError(f"{kid}: unknown or repeated field {fid!r}")
            ids.add(fid)
            if field.get("type") not in FIELD_TYPES:
                raise PackError(f"{kid}.{fid}: unknown field type")
            for key in ("pattern", "find"):
                if field.get(key):
                    try:
                        compiled = re.compile(field[key])
                    except re.error as e:
                        raise PackError(f"{kid}.{fid}: {key} does not compile ({e})")
                    if key == "find" and compiled.groups < 1:
                        raise PackError(f"{kid}.{fid}: find needs a group")
        expires = kind.get("expires")
        if expires is not None and (expires not in ids or next(f for f in kind["fields"] if f["id"] == expires)["type"] != "date"):
            raise PackError(f"{kid}: the expiry field must be one of its date fields")
        days = kind.get("remind_days", DEFAULT_REMIND_DAYS if expires else [])
        if not all(isinstance(d, int) and 0 <= d <= 730 for d in days):
            raise PackError(f"{kid}: remind_days must be days between 0 and 730")
        for rule in (kind.get("detect") or {}).get("rules") or []:
            if not isinstance(rule, dict) or not any(rule.get(k) for k in ("all", "any", "top_any")):
                raise PackError(f"{kid}: an empty rule would fit every document")
            if set(rule) - {"all", "any", "top_any"}:
                raise PackError(f"{kid}: unknown key in a rule")
    if not seen:
        raise PackError(f"{code}: no kinds")
    return pack


def load_packs(directory: str = PACK_DIR) -> Dict[str, dict]:
    """Every pack in the folder, checked. The common pack carries the names of the fields for all packs."""
    packs = {}
    for name in sorted(os.listdir(directory)):
        if name.endswith(".json"):
            with open(os.path.join(directory, name), "r", encoding="utf-8") as f:
                pack = json.load(f)
            if pack.get("pack") != name[:-5]:
                raise PackError(f"{name}: the file name and the pack code differ")
            packs[pack["pack"]] = pack
    if COMMON not in packs:
        raise PackError("the common pack is missing")
    field_names = packs[COMMON].get("fields") or {}
    for fid, names in field_names.items():
        _check_names(names, f"field {fid}")
    for pack in packs.values():
        check_pack(pack, field_names)
    return packs


@lru_cache(maxsize=1)
def packs() -> Dict[str, dict]:
    return load_packs()


def pack_codes() -> List[str]:
    return list(packs())


def kind(kind_id: str) -> Optional[dict]:
    pack = packs().get((kind_id or "").split(".", 1)[0])
    return next((k for k in (pack or {}).get("kinds", []) if k["id"] == kind_id), None)


def remind_days(k: dict) -> List[int]:
    return sorted(k.get("remind_days", DEFAULT_REMIND_DAYS if k.get("expires") else []), reverse=True)


def _name(names: dict, lang: str) -> str:
    return names.get(lang) or names["en"]


def catalogue(lang: str = "en", enabled: Optional[List[str]] = None) -> List[dict]:
    """The packs with the names in one language, for the page: what can be chosen and which fields a kind has."""
    lang = lang if lang in LANGUAGES else "en"
    field_names = packs()[COMMON]["fields"]
    out = []
    for code, pack in packs().items():
        out.append({
            "pack": code, "country": pack.get("country"), "calendar": pack.get("calendar") or "gregorian",
            "enabled": enabled is None or code == COMMON or code in enabled,
            "kinds": [{
                "id": k["id"], "name": _name(k["names"], lang), "sensitivity": k.get("sensitivity", "normal"),
                "expires": k.get("expires"), "remind_days": remind_days(k),
                "fields": [{"id": f["id"], "name": _name(field_names[f["id"]], lang), "type": f["type"],
                            "pattern": f.get("pattern"), "required": bool(f.get("required")), "copy": bool(f.get("copy"))}
                           for f in k["fields"]],
            } for k in pack["kinds"]],
        })
    return out


# --- text ------------------------------------------------------------------------------------------------------------

_DIGITS = str.maketrans("\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669", "01234567890123456789")
_LETTERS = str.maketrans({"\u064a": "\u06cc", "\u0643": "\u06a9", "\u0623": "\u0627", "\u0625": "\u0627", "‌": " ", " ": " ", "’": "'", "‘": "'", "`": "'"})
_MARKS = re.compile("[\u064b-\u065f\u0670\u0640]")     # Arabic vowel marks and the lengthening stroke


def normalise(text: str) -> str:
    """Lower case, Latin digits, one spelling of the Persian letters, single spaces. Lines are kept."""
    text = _MARKS.sub("", (text or "").translate(_DIGITS).translate(_LETTERS)).lower()
    return "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())


def _head(text: str) -> str:
    """The short lines among the first lines: where a title stands."""
    return "\n".join(line for line in text.splitlines()[:HEAD_LINES] if len(line.split()) <= TITLE_WORDS)


def _fits(rule: dict, text: str, head: str) -> bool:
    top = [normalise(p) for p in rule.get("top_any") or []]
    every = [normalise(p) for p in rule.get("all") or []]
    some = [normalise(p) for p in rule.get("any") or []]
    return ((not top or any(p in head for p in top)) and all(p in text for p in every)
            and (not some or any(p in text for p in some)))


def recognise(text: str, enabled: Optional[List[str]] = None, muted: Optional[List[str]] = None) -> Optional[dict]:
    """The kind of a document, or None. Named only when the app is sure: a rule of exactly one kind fits and none of
    that kind's "not" words stands in the text. Two kinds that fit, or a kind the user said not to ask about, give
    None. `enabled`: the country packs that are switched on (None: all)."""
    norm = normalise(text)
    if len(norm) < 8:
        return None
    head = _head(norm)
    hits = []
    for code, pack in packs().items():
        if enabled is not None and code != COMMON and code not in enabled:
            continue
        for k in pack["kinds"]:
            detect = k.get("detect") or {}
            if any(normalise(w) in norm for w in detect.get("not") or []):
                continue
            if any(_fits(rule, norm, head) for rule in detect.get("rules") or []):
                hits.append((pack, k))
    if len(hits) != 1:
        return None
    pack, k = hits[0]
    if muted and k["id"] in muted:
        return None
    return {"kind": k["id"], "pack": pack["pack"], "country": pack.get("country"), "fields": prefill(k, text)}


# --- fields ------------------------------------------------------------------------------------------------------------

_DATE_DMY = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{4})$")
_DATE_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_DATE_SH = re.compile(r"^sh:(1[34]\d\d)-(\d{1,2})-(\d{1,2})$")


def parse_date(value: str) -> Optional[str]:
    """ISO day of a date as the page sends it or a document writes it: 2031-04-09, 09.04.2031 (day first), or a day of
    the Solar Hijri calendar sent as "sh:1410-01-20". None for anything else, and for a day that does not exist."""
    value = (value or "").strip().translate(_DIGITS)
    try:
        m = _DATE_SH.match(value)
        if m:
            from app.services.locale_rules import jalali_month_length, jalali_to_gregorian
            y, mo, d = (int(g) for g in m.groups())
            if not (1 <= mo <= 12 and 1 <= d <= jalali_month_length(y, mo)):
                return None
            return jalali_to_gregorian(y, mo, d).isoformat()
        m = _DATE_ISO.match(value)
        if m:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat()
        m = _DATE_DMY.match(value)
        if m:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1))).isoformat()
    except (ValueError, OverflowError):
        return None
    return None


def _clean_number(field: dict, value: str) -> str:
    """A number as its pattern wants it: "12 345 678 901" is the eleven digits 12345678901."""
    value = value.strip().translate(_DIGITS)
    pattern = field.get("pattern")
    if pattern and not re.fullmatch(pattern, value):
        packed = re.sub(r"[\s./-]", "", value)
        for candidate in (packed, packed.upper()):
            if re.fullmatch(pattern, candidate):
                return candidate
    return value


def prefill(k: dict, text: str) -> Dict[str, str]:
    """Values the app can read out of the text by the pack's patterns. The user checks every one before saving."""
    flat = (text or "").translate(_DIGITS).translate(_LETTERS)
    out = {}
    for field in k["fields"]:
        if not field.get("find"):
            continue
        m = re.search(field["find"], flat, re.IGNORECASE)
        if not m:
            continue
        value = " ".join(m.group(1).split())
        if field["type"] == "date":
            value = parse_date(value)
        else:
            value = _clean_number(field, value)
            if field.get("pattern") and not re.fullmatch(field["pattern"], value):
                value = None
        if value:
            out[field["id"]] = value
    return out


def clean_fields(k: dict, values: dict) -> Dict[str, str]:
    """The fields of a kind as they are stored. Raises ValueError with the field id for a value that does not fit its
    pattern, a date that is none, or a missing required value. Unknown fields are dropped."""
    out = {}
    for field in k["fields"]:
        raw = (values or {}).get(field["id"])
        value = str(raw).strip() if raw is not None else ""
        if not value:
            if field.get("required"):
                raise ValueError(field["id"])
            continue
        if len(value) > MAX_FIELD_CHARS:
            raise ValueError(field["id"])
        if field["type"] == "date":
            value = parse_date(value)
            if not value:
                raise ValueError(field["id"])
        else:
            value = _clean_number(field, value) if field.get("pattern") or field["type"] == "number" else value
            if field.get("pattern") and not re.fullmatch(field["pattern"], value):
                raise ValueError(field["id"])
        out[field["id"]] = value
    return out


def expiry(k: dict, fields: dict) -> Optional[str]:
    return (fields or {}).get(k["expires"]) if k.get("expires") else None


def expiry_state(k: dict, expires: Optional[str], today: Optional[date] = None) -> Optional[dict]:
    """{"days_left", "state"} for a document with an end of validity: "expired", "soon" (inside the first reminder of
    its kind, 90 days unless the pack says otherwise) or "valid"."""
    if not expires:
        return None
    try:
        days = (date.fromisoformat(expires) - (today or date.today())).days
    except ValueError:
        return None
    first = max(remind_days(k) or DEFAULT_REMIND_DAYS)
    return {"days_left": days, "state": "expired" if days < 0 else "soon" if days <= first else "valid"}
