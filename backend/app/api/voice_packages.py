"""Reading aloud: the voice package of each language (services/voice_packages.py). Everyone may look; the voices are
shared by every account of this PC, so the PC owner fetches and removes them, as with the other optional parts."""
from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError

from app.api.auth import get_current_user
from app.api.system import admin_only, is_admin
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import voice_packages

router = APIRouter()
require_owner = admin_only("Only the PC owner (an administrator account) can download or remove voices.")


def _state(can_manage: bool) -> dict:
    return {"packages": voice_packages.overview(), "offline": netguard.is_offline(), "can_manage": can_manage}


@router.get("")
def packages(current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    return _state(is_admin(current_user, db))


@router.post("/{language}/install")
def install(language: str, current_user: models.User = Depends(require_owner)):
    if netguard.is_offline():
        raise UserError("offline_voice", status_code=409, detail="Fully offline mode is on, so the voice cannot be fetched now.")
    try:
        voice_packages.start_download(language)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _state(True)


@router.delete("/{language}")
def remove(language: str, current_user: models.User = Depends(require_owner)):
    try:
        voice_packages.remove(language)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _state(True)
