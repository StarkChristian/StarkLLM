"""Settings of the OCR: which languages photos and scans are read in, and language packs on request.

Everyone may look; changing the languages or downloading a pack is for the instance administrator (the OCR is shared
by all accounts of this installation)."""
import logging

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.api.system import admin_only, is_admin
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import ocr_languages
from app.services.ocr_service import ocr_service

router = APIRouter()
logger = logging.getLogger(__name__)

ADMIN_ONLY = "Only the administrator of this StarkLLM can add languages."
require_admin = admin_only(ADMIN_ONLY)


class LanguagesRequest(BaseModel):
    languages: list[str]


class AppLanguageRequest(BaseModel):
    language: str = Field(max_length=10)


def _overview(can_manage: bool = True) -> dict:
    status = ocr_service.status()
    installed = set(status.get("installed", [])) if status["available"] else set()
    downloaded = set(ocr_languages.downloaded())
    return {
        "available": status["available"],
        "version": status.get("version"),
        "languages": status["languages"],          # what is read with now
        "wanted": ocr_service.wanted,              # what the user chose (a missing one is listed in "missing")
        "missing": status.get("missing", []),
        "max_languages": ocr_languages.MAX_LANGUAGES,
        # the page shows the others whom to ask instead of buttons that answer 403
        "can_manage": can_manage,
        "offline": netguard.is_offline(),
        "catalog": [{"code": code, "name": name, "installed": code in installed,
                     "bundled": code in ocr_languages.BUNDLED, "downloaded": code in downloaded}
                    for code, name in ocr_languages.CATALOG.items()],
    }


@router.get("/languages")
def get_languages(current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    return _overview(can_manage=is_admin(current_user, db))


@router.put("/languages")
def set_languages(req: LanguagesRequest, current_user: models.User = Depends(require_admin)):
    codes = ocr_languages.clean(req.languages)
    if not codes:
        raise HTTPException(status_code=400, detail="Choose at least one language.")
    if len(codes) > ocr_languages.MAX_LANGUAGES:
        raise HTTPException(status_code=400, detail=f"Choose at most {ocr_languages.MAX_LANGUAGES} languages.")
    not_installed = [c for c in codes if c not in set(ocr_service.status().get("installed", []))]
    if not_installed:
        raise HTTPException(status_code=409, detail=f"Not installed yet: {', '.join(not_installed)}. Download the language first.")
    ocr_languages.save(codes)
    ocr_service.reset()
    return _overview()


@router.put("/app-language")
def set_app_language(req: AppLanguageRequest, current_user: models.User = Depends(require_admin)):
    """The app tells its language: until the user chooses, photos are read in it too, beside English and German."""
    if ocr_languages.follow_app(req.language):
        ocr_service.reset()
    return {"wanted": ocr_service.wanted}


@router.post("/languages/{code}/install")
def install_language(code: str, current_user: models.User = Depends(require_admin)):
    if not ocr_languages.valid_code(code):
        raise HTTPException(status_code=404, detail="This language is not offered.")
    if not ocr_service.available:
        raise HTTPException(status_code=409, detail="Text recognition (Tesseract) is not available on this installation.")
    if code in set(ocr_service.status().get("installed", [])):
        return _overview()  # it came with StarkLLM (or is here already): nothing to download
    offline = HTTPException(status_code=409, detail="Fully offline mode is on: turn it off in Settings > Privacy and permissions to download the language.")
    if netguard.is_offline():
        raise offline
    try:
        ocr_languages.install(code)
    except netguard.OfflineBlocked:   # the switch closed during the download: nothing of it was kept
        raise offline
    except Exception as e:
        logger.warning(f"OCR: language pack {code} could not be downloaded: {e}")
        raise HTTPException(status_code=502, detail=f"The language pack could not be downloaded ({e}). Check the internet connection and try again.")
    ocr_service.reset()
    return _overview()


@router.delete("/languages/{code}")
def remove_language(code: str, current_user: models.User = Depends(require_admin)):
    try:
        ocr_languages.remove(code)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    ocr_service.reset()
    return _overview()
