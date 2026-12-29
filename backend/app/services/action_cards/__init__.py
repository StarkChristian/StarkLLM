"""Action cards for official letters (law & services, phase 1): what to do, by when, on which legal basis.

OFF by default: shown only with the environment switch STARKLLM_ACTION_CARDS=on, until a lawyer has reviewed the
cards (owner's decision, 23 Dec 2026). No browser and no MCP: a card only explains, counts a date and offers a draft.

Who decides what:
* which situation a letter is about: fixed word rules (matcher.py); only when none matched, the local model may pick
  one of the same closed list (model_check.py), and the card then says so;
* the dates: written in the letter (or typed by the user), never invented;
* the card, its deadline and its draft: code and the card files (catalog.py, rules.py, drafts.py);
* whether the user's case is right or wrong, or will win: nobody. Such cases get a card that names advice services.
"""
import os
from datetime import date
from typing import Dict, List, Optional

from app.services.action_cards import catalog, drafts, matcher, rules
from app.services.reply_letters import AI_NOTE  # the same visible line as on reply letters (EU AI Act, Article 50)

SWITCH = "STARKLLM_ACTION_CARDS"


def enabled() -> bool:
    return os.environ.get(SWITCH, "").strip().lower() == "on"


def _day(value) -> Optional[date]:
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None


def _lang(lang: Optional[str]) -> str:
    code = (lang or "en").lower().split("-")[0]
    return code if code in catalog.LANGS else "en"


def labels(lang: str) -> Dict[str, str]:
    """Every word the card view needs, in the language."""
    return {k: catalog.text(_lang(lang), k) for k in catalog.texts()["en"]}


def _inputs(text: str, facts: Dict, overrides: Dict, model_dates: Dict) -> Dict[str, Optional[date]]:
    letter_date = _day(((facts or {}).get("date") or {}).get("value"))
    found = matcher.inputs(text, letter_date)
    for name, day in (model_dates or {}).items():
        if found.get(name) is None:
            found[name] = day
    found["received"] = found["goods"] = found["contract"] = None
    for name, value in (overrides or {}).items():
        day = _day(value)
        if name in matcher.INPUTS and day:
            found[name] = day
    if found.get("received"):  # the day the letter (or the goods) arrived is when the user knew and when 14 days start
        found["known"] = found["start"] = found["received"]
    # withdrawal: for goods the 14 days start on the day they arrived (§ 356 Abs. 2 Nr. 1 BGB), for services on the day
    # the contract was made (§ 355 Abs. 2 BGB); a service sold with a device is still a service, so with both days
    # typed the earlier one counts
    typed = [found[k] for k in ("goods", "contract") if found.get(k)]
    if typed:
        found["start"] = min(typed)
    return found


def _draft(card: Dict, facts: Dict, profile: Dict, today: date, lang: str, dates: Dict) -> Optional[Dict]:
    make = drafts.DRAFTS.get(card.get("draft") or "")
    if not make:
        return None
    recipient = ((facts or {}).get("sender") or {}).get("value")
    refs = [r.get("value") for r in (facts or {}).get("references") or [] if r.get("value")]
    # the mark travels with the copied text itself, not only in the note on the screen
    text = f"{make(profile or {}, recipient, refs, today, dates=dates).rstrip()}\n\n{AI_NOTE['de']}"
    return {"language": "de", "text": text,
            "note": catalog.text(lang, "draft_note")}


def _basis_text(lang: str, basis: Optional[str], values: Dict) -> Optional[str]:
    """How the day was counted; once the user typed in the day the letter or the goods arrived, or the day the
    contract was made, the text says so (the day _inputs counts from: the earlier of goods and contract)."""
    if not basis:
        return None
    key = "basis_" + basis
    goods, contract = values.get("goods"), values.get("contract")
    order = ("contract", "goods") if contract and (not goods or contract <= goods) else ("goods", "contract")
    for typed in order + ("received",):
        if values.get(typed) and key + "_" + typed in catalog.texts()["en"]:
            return catalog.text(lang, key + "_" + typed)
    return catalog.text(lang, key)


def _card_values(card: Dict, values: Dict) -> Dict:
    """The withdrawal card counts from the letter date or a typed goods or contract day, never from the day the letter
    arrived: that day can only be later than the contract, so it would give a late day."""
    if card["rule"] != "withdrawal" or not values.get("received"):
        return values
    typed = [values[k] for k in ("goods", "contract") if values.get(k)]
    return {**values, "received": None, "start": min(typed) if typed else values.get("letter_date")}


def build(text: str, facts: Dict, lang: str, today: date, land: Optional[str] = None,
          overrides: Optional[Dict] = None, model_answer: Optional[Dict] = None,
          profile: Optional[Dict] = None) -> List[Dict]:
    """The cards for one letter, ready to show: [] when the letter fits no situation of the closed list."""
    lang = _lang(lang)
    found, found_by = matcher.situations(text), "rules"
    if not found and model_answer and model_answer.get("situation"):
        found, found_by = [model_answer["situation"]], "model"
    values = _inputs(text, facts, overrides or {}, (model_answer or {}).get("dates") or {})
    out = []
    for card_id in matcher.card_ids(found, text):
        card = catalog.cards().get(card_id)
        if not card:
            continue
        card_values = _card_values(card, values)
        deadline = rules.RULES[card["rule"]](land=land, **card_values)
        last = deadline.get("legal_due") or deadline.get("last_day") or deadline.get("due")
        deadline["past"] = bool(last and last < today.isoformat())  # the card must not look like there is still time
        deadline["today"] = last == today.isoformat()               # nor like it is too late on the last day itself
        if deadline["today"] and deadline.get("last_day"):
            deadline["due"], deadline["last_day"] = deadline["last_day"], None  # one day on screen, not yesterday too
        needs = card.get("needs")
        texts = card["texts"][lang]
        out.append({
            "id": card["id"], "version": card["version"], "checked_on": card["checked_on"], "mode": card["mode"],
            "found_by": found_by, "title": texts["title"], "do": texts["do"], "why": texts["why"],
            "deadline": deadline,
            # the name of the day on screen when the card has its own ("last day for an objection, if you want to")
            "due_label": card.get("due_label"),
            "deadline_text": _basis_text(lang, deadline.get("basis"), card_values),
            # which days the card's date box asks for (None: the day the letter arrived)
            "asks": ["goods", "contract"] if card["rule"] == "withdrawal" else None,
            "missing": needs if needs and not deadline.get("due") else None,
            "sources": card["sources"], "official": card.get("official"), "refer_to": card.get("refer_to") or [],
            "draft": _draft(card, facts, profile, today, lang, card_values),
            "text_hash": card["text_hash"],
        })
    return out
