"""The action cards as data: one JSON file per card in cards/, plus texts.json (the words around every card).

A card file is data, not a prompt: what to do, the law it rests on (paragraph, link, the day it was checked), the
official page, who gives advice, which counting rule (rules.RULES) and which draft (drafts.DRAFTS) it uses, and its
texts in the fifteen languages of the app. Each file carries "text_hash", the SHA-256 of everything else in it: a card
whose text was changed without a new review (and a new hash) is not loaded. After a reviewed change:

    python -m app.services.action_cards.catalog --rehash     (from backend/)
"""
import hashlib
import json
import sys
from functools import lru_cache
from pathlib import Path
from typing import Dict

LANGS = ("en", "de", "es", "fr", "it", "pt", "tr", "zh", "ja", "ar", "fa", "ru", "uk", "hi", "id")
CARD_DIR = Path(__file__).with_name("cards")
TEXTS_FILE = Path(__file__).with_name("texts.json")
CARD_TEXT_FIELDS = ("title", "do", "why")


def card_hash(card: Dict) -> str:
    body = {k: v for k, v in card.items() if k != "text_hash"}
    raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def problems(card: Dict) -> list:
    """What is wrong with a card file: a wrong hash, a missing language or field, a source without link or date."""
    from app.services.action_cards import drafts, rules
    out = []
    if card.get("text_hash") != card_hash(card):
        out.append("text_hash does not match: review the change, then rehash")
    for lang in LANGS:
        for field in CARD_TEXT_FIELDS:
            if not ((card.get("texts") or {}).get(lang) or {}).get(field):
                out.append(f"missing text {lang}.{field}")
    if card.get("rule") not in rules.RULES:
        out.append(f"unknown rule {card.get('rule')!r}")
    if card.get("draft") and card["draft"] not in drafts.DRAFTS:
        out.append(f"unknown draft {card.get('draft')!r}")
    label = card.get("due_label")
    if label and not (label in texts()["en"] and label + "_today" in texts()["en"]):
        out.append(f"due_label {label!r} needs the texts {label} and {label}_today")
    if card.get("mode") not in ("act", "guide", "refer", "note"):
        out.append("mode must be act, guide, refer or note")
    for source in card.get("sources") or []:
        if not (source.get("cite") and str(source.get("url", "")).startswith("https://") and source.get("checked_on")):
            out.append(f"source without cite, https link or checked_on: {source}")
    if not card.get("sources"):
        out.append("no source")
    return out


@lru_cache(maxsize=1)
def cards() -> Dict[str, Dict]:
    """{card id: card} of every card file that passes problems(); a broken one is left out, never half shown."""
    out = {}
    for path in sorted(CARD_DIR.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        if not problems(card):
            out[card["id"]] = card
    return out


@lru_cache(maxsize=1)
def texts() -> Dict[str, Dict[str, str]]:
    return json.loads(TEXTS_FILE.read_text(encoding="utf-8"))


def text(lang: str, key: str, **values) -> str:
    """A word around the cards in the language (English when it lacks one), with {values} filled in."""
    table = texts()
    raw = (table.get(lang) or {}).get(key) or table["en"][key]
    return raw.format(**values) if values else raw


def rehash() -> None:
    for path in sorted(CARD_DIR.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        card["text_hash"] = card_hash(card)
        path.write_text(json.dumps(card, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__" and "--rehash" in sys.argv:
    rehash()
