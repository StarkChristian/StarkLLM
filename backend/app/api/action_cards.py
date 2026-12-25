"""Action cards for the inbox letters (services/action_cards): OFF unless STARKLLM_ACTION_CARDS=on.

GET  /action-cards/inbox                         {enabled, labels, cards: {"ws-12": [card, ...]}} for every letter
GET  /action-cards/{scope}/{document_id}          the cards of one letter; dates the user typed in as query values
POST /action-cards/{scope}/{document_id}/model    the same, after the local model picked a situation of the closed list

With the switch off every route answers {"enabled": false} and reads nothing. A letter with signs of a scam gets no
card: its "deadline" is nothing to act on.
"""
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.config import settings
from app.db import models
from app.db.session import get_db
from app.services import action_cards

router = APIRouter()

LAND = "^(BW|BY|BE|BB|HB|HH|HE|MV|NI|NW|RP|SL|SN|ST|SH|TH)$"
DAY = r"^\d{4}-\d{2}-\d{2}$"


def _off() -> dict:
    return {"enabled": False}


def _text(pages: dict) -> str:
    return "\n".join(pages[p] or "" for p in sorted(pages))


def _usable(item: dict, facts: dict) -> bool:
    warnings = facts.get("warnings") or []
    return bool(facts.get("letter")) and "scam_signs" not in warnings and not item.get("suspicious")


def _one(db: Session, user, scope: str, document_id: int, lang: str, land: Optional[str], overrides: dict,
         ask_model: bool = False) -> dict:
    from app.api.letters import _letter, profile_of
    item, pages, facts = _letter(db, user.id, scope, document_id)
    if not _usable(item, facts):
        return {"enabled": True, "labels": action_cards.labels(lang), "cards": []}
    text = _text(pages)
    answer = None
    if ask_model and not action_cards.matcher.situations(text):
        from app.services.action_cards import model_check
        from app.services.llm_service import llm_service
        model = model_check.local_model(user.default_model, settings.DEFAULT_TEXT_MODEL)
        answer = model_check.ask(text, llm_service.generate_chat, model)
    cards = action_cards.build(text, facts, lang, date.today(), land=land, overrides=overrides,
                               model_answer=answer, profile=profile_of(db, user.id))
    return {"enabled": True, "labels": action_cards.labels(lang), "cards": cards,
            "asked_model": answer is not None}


@router.get("/inbox")
def inbox_cards(lang: str = Query("en", max_length=10), land: Optional[str] = Query(None, pattern=LAND),
                db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if not action_cards.enabled():
        return _off()
    from app.api.dashboard import documents_with_pages
    from app.api.letters import profile_of
    from app.services.facts_service import document_facts_cached
    profile = profile_of(db, current_user.id)
    items, pages_of = documents_with_pages(db, current_user.id)
    out = {}
    for item, pages in zip(items, pages_of):
        facts = document_facts_cached(pages, item["filename"], item.get("day"))
        if not _usable(item, facts):
            continue
        cards = action_cards.build(_text(pages), facts, lang, date.today(), land=land, profile=profile)
        if cards:
            out[f"{item['scope']}-{item['id']}"] = cards
    return {"enabled": True, "labels": action_cards.labels(lang), "cards": out}


def _overrides(**values) -> dict:
    return {k: v for k, v in values.items() if v}


@router.get("/{scope}/{document_id}")
def letter_cards(scope: str, document_id: int, lang: str = Query("en", max_length=10),
                 land: Optional[str] = Query(None, pattern=LAND),
                 end: Optional[str] = Query(None, pattern=DAY), received: Optional[str] = Query(None, pattern=DAY),
                 goods: Optional[str] = Query(None, pattern=DAY), contract: Optional[str] = Query(None, pattern=DAY),
                 birth: Optional[str] = Query(None, pattern=DAY), moved_in: Optional[str] = Query(None, pattern=DAY),
                 expiry: Optional[str] = Query(None, pattern=DAY), period_end: Optional[str] = Query(None, pattern=DAY),
                 db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if not action_cards.enabled():
        return _off()
    if scope not in ("ws", "kb"):
        raise HTTPException(status_code=404, detail="Document not found")
    return _one(db, current_user, scope, document_id, lang, land,
                _overrides(end=end, received=received, goods=goods, contract=contract, birth=birth, moved_in=moved_in, expiry=expiry,
                           period_end=period_end))


@router.post("/{scope}/{document_id}/model")
def letter_cards_by_model(scope: str, document_id: int, lang: str = Query("en", max_length=10),
                          land: Optional[str] = Query(None, pattern=LAND),
                          db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if not action_cards.enabled():
        return _off()
    if scope not in ("ws", "kb"):
        raise HTTPException(status_code=404, detail="Document not found")
    return _one(db, current_user, scope, document_id, lang, land, {}, ask_model=True)
