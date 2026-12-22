"""The key of an online AI service (docs/cloud-key.md): handed over by the desktop app, kept in memory, never given out.

All of this only the desktop app of this PC may call (core/app_auth.py); the page has no endpoint for the key."""
import json
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.app_auth import AppCall, SealedBody, require_app
from app.db import models
from app.db.session import get_db
from app.services import cloud_keys

router = APIRouter()


class KeyIn(BaseModel):
    user: int
    name: str = Field(max_length=200)
    address: str = Field("", max_length=2000)
    key: str = Field(max_length=4096, repr=False)


class ForgetIn(BaseModel):
    user: Optional[int] = None     # None: every account (the app quits)


class AccountsIn(BaseModel):
    accounts: Dict[int, str]       # account number -> its name


def _is_account(db: Session, user_id: int, name: str) -> bool:
    user = db.query(models.User).filter(models.User.id == user_id).first()
    return user is not None and user.username == name


@router.post("/internal/set")
def internal_set(sealed: SealedBody, db: Session = Depends(get_db), call: AppCall = Depends(require_app)):
    """known false: there is no such account (any more), its key can go."""
    try:
        req = KeyIn(**json.loads(call.open(sealed)))
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="The content is not valid.") from None
    if not _is_account(db, req.user, req.name):
        return {"known": False, "taken": False}
    return {"known": True, "taken": cloud_keys.remember(req.user, req.address, req.key)}


@router.post("/internal/forget")
def internal_forget(req: ForgetIn, _app=Depends(require_app)):
    cloud_keys.forget(req.user)
    return {"ok": True}


@router.post("/internal/accounts")
def internal_accounts(req: AccountsIn, db: Session = Depends(get_db), _app=Depends(require_app)):
    """Which of these accounts do not exist any more: the desktop app removes their keys."""
    return {"unknown": [i for i, name in req.accounts.items() if not _is_account(db, i, name)]}
