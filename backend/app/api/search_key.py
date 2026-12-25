"""The user's own key of a search service (docs/search-key.md): handed over by the desktop app like the key of an online
AI service (api/cloud_key.py), kept in memory, never given out. The page can only ask for a test."""
import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.cloud_key import AccountsIn, ForgetIn, KeyIn, _is_account, internal_accounts
from app.core import netguard
from app.core.app_auth import AppCall, SealedBody, require_app
from app.db import models
from app.db.session import get_db
from app.services import search_keys, search_service

router = APIRouter()
TEST_WORD = "test"


@router.post("/internal/set")
def internal_set(sealed: SealedBody, db: Session = Depends(get_db), call: AppCall = Depends(require_app)):
    """address: the service. known false: there is no such account (any more), its key can go."""
    try:
        req = KeyIn(**json.loads(call.open(sealed)))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="The content is not valid.") from None
    if not _is_account(db, req.user, req.name):
        return {"known": False, "taken": False}
    return {"known": True, "taken": search_keys.remember(req.user, req.address, req.key)}


@router.post("/internal/forget")
def internal_forget(req: ForgetIn, _app=Depends(require_app)):
    search_keys.forget(req.user)
    return {"ok": True}


@router.post("/internal/accounts")
def accounts(req: AccountsIn, db: Session = Depends(get_db), app_call=Depends(require_app)):
    return internal_accounts(req, db, app_call)


@router.post("/test")
def test(current_user: models.User = Depends(get_current_user)):
    """One search with the saved key, only when the user presses "Test". reason: search_service.REASONS, "none" (no key
    here) or "offline"."""
    service, key = search_keys.of(current_user.id)
    if not service:
        return {"ok": False, "reason": "none"}
    try:
        search_service.search(service, key, TEST_WORD, "en")
    except netguard.OfflineBlocked:
        return {"ok": False, "reason": "offline"}
    except search_service.SearchError as e:
        return {"ok": False, "reason": e.reason}
    return {"ok": True, "reason": ""}
