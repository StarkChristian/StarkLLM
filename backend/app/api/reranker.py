"""Settings > Document search: the optional multilingual reranker (services/reranker.py).

Everyone may look; downloading or removing it is for the instance administrator, because the model is shared by all
accounts of this installation (like the OCR language packs). The download starts only with this request, which the
Settings page sends after the user clicked the button that shows the size."""
import logging

from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError

from app.api.auth import get_current_user
from app.api.system import is_admin
from app.db.session import get_db
from app.core import netguard
from app.db import models
from app.services import reranker

router = APIRouter()
logger = logging.getLogger(__name__)

OWNER_ONLY = "Only the PC owner (an administrator account) can download or remove the reranker."


def require_owner(current_user: models.User = Depends(get_current_user), db=Depends(get_db)) -> models.User:
    """Like system.require_admin, with a reason that fits here (that one speaks of backup/restore)."""
    if not is_admin(current_user, db):
        raise HTTPException(status_code=403, detail=OWNER_ONLY)
    return current_user


@router.get("")
def get_status(current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    # can_manage: the Settings page shows the download button only to the PC owner, others read whom to ask (2.7.0 rc1:
    # a non-admin got a button that answered 403 and showed nothing)
    return {**reranker.status(), "offline": netguard.is_offline(), "can_manage": is_admin(current_user, db)}


@router.post("/install")
def install(current_user: models.User = Depends(require_owner)):
    if reranker.installed():
        return {**reranker.status(), "offline": netguard.is_offline()}
    if netguard.is_offline():
        raise UserError("offline_model", status_code=409, detail="Fully offline mode is on: turn it off in Settings > Privacy and permissions to download the model.")
    reranker.start_download()
    return {**reranker.status(), "offline": False}


@router.delete("")
def remove(current_user: models.User = Depends(require_owner)):
    try:
        reranker.remove()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {**reranker.status(), "offline": netguard.is_offline()}
