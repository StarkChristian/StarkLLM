"""Dictation and Talk: TinyASR's speech packs (services/speech_packs.py, 2.11). Everyone may look; the packs are shared
by every account of this computer, so its owner fetches and removes them, as with the voices."""
from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.api.system import admin_only, is_admin
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import speech_packs, tinyasr

router = APIRouter()
require_owner = admin_only("Only the owner of this computer (an administrator account) can download or remove speech packs.")


def _state(can_manage: bool) -> dict:
    return {"packs": speech_packs.overview(), "library": tinyasr.available(), "offline": netguard.is_offline(),
            "can_manage": can_manage, "source": speech_packs.CARD, "credits": speech_packs.CREDITS}


@router.get("")
def packs(current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    return _state(is_admin(current_user, db))


@router.post("/{pack}/install")
def install(pack: str, current_user: models.User = Depends(require_owner)):
    if netguard.is_offline():
        raise HTTPException(status_code=409, detail="Fully offline mode is on, so the speech pack cannot be fetched now.")
    if not tinyasr.available():
        raise HTTPException(status_code=409, detail="This version of StarkLLM cannot use speech packs.")
    try:
        speech_packs.start_download(pack)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _state(True)


@router.delete("/{pack}")
def remove(pack: str, current_user: models.User = Depends(require_owner)):
    try:
        speech_packs.remove(pack)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _state(True)
