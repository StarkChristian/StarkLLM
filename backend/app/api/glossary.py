"""My words: the personal glossary of the account (services/glossary.py).

GET    /glossary            the pairs
POST   /glossary            add a pair, or give a word a new translation (a click of the user)
DELETE /glossary/{pair_id}  delete one pair;  DELETE /glossary  delete all
GET    /glossary/export     the pairs as a JSON file;  POST /glossary/import  add the pairs of such a file
POST   /glossary/offer      what a chat message asks to keep ("always translate X as Y"): nothing is saved here

Every write is an action of the user in the app. Stored on this PC only.
"""
from typing import Any, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import models
from app.db.session import get_db
from app.services import glossary

router = APIRouter()


class PairIn(BaseModel):
    source: str = Field(..., max_length=400)
    target: str = Field(..., max_length=400)


class OfferIn(BaseModel):
    message: str = Field("", max_length=8000)


class ImportIn(BaseModel):
    format: Optional[str] = Field(None, max_length=60)
    version: Optional[int] = None
    pairs: List[Any] = Field(default_factory=list, max_length=glossary.MAX_PAIRS * 2)


def _rejected(e: glossary.GlossaryRejected):
    raise HTTPException(status_code=422, detail={"code": e.code})


@router.get("")
def list_pairs(current_user: models.User = Depends(get_current_user)):
    return {"pairs": glossary.load(current_user), "max": glossary.MAX_PAIRS, "max_chars": glossary.MAX_WORD}


@router.post("")
def add_pair(req: PairIn, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return glossary.add(db, current_user, req.source, req.target)
    except glossary.GlossaryRejected as e:
        _rejected(e)


@router.delete("/{pair_id}")
def delete_pair(pair_id: str, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not glossary.delete(db, current_user, pair_id):
        raise HTTPException(status_code=404, detail="not_found")
    return {"ok": True}


@router.delete("")
def delete_all(current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    return {"deleted": glossary.delete_all(db, current_user)}


@router.get("/export")
def export_pairs(current_user: models.User = Depends(get_current_user)):
    return glossary.export(current_user)


@router.post("/import")
def import_pairs(req: ImportIn, current_user: models.User = Depends(get_current_user), db: Session = Depends(get_db)):
    try:
        return glossary.import_pairs(db, current_user, req.model_dump())
    except glossary.GlossaryRejected as e:
        _rejected(e)


@router.post("/offer")
def offer(req: OfferIn, current_user: models.User = Depends(get_current_user)):
    return {"offers": glossary.offers(req.message, current_user)}
