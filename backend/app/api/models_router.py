"""
Model management routes (Ollama model hub).

Extracted from chat.py to keep chat.py focused on conversation logic.
Mounted at /api/v1/chat by the main router (same prefix as before).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from sqlalchemy import func

from app.api.auth import LOCAL_USERNAME, get_current_user
from app.api.system import is_admin
from app.db import models as db_models
from app.db.session import get_db
from app.services.llm_service import llm_service, RECOMMENDED_MODELS
from app.services import model_choice, model_fit, model_languages, ollama_version

# Every route here lists, downloads or deletes models on the PC's Ollama, so a logged-in user is required.
router = APIRouter(dependencies=[Depends(get_current_user)])
# they belong to the PC (other programs use them too), so one account must not remove or fill up what all use
MODELS_ADMIN_ONLY = "Only the administrator of this PC may download or delete models."
logger = logging.getLogger(__name__)


def can_manage_models(user, db) -> bool:
    """Whether this account may install and delete models: the administrator (the first account). On a PC that started
    without sign-up the first account is the local one, and it manages the models; the first named account after it does
    too, because the local one can no longer be signed in to once other accounts exist."""
    if is_admin(user, db):
        return True
    first = db.query(db_models.User.username).order_by(db_models.User.id).limit(1).scalar()
    if first != LOCAL_USERNAME:
        return False
    return user.id == db.query(func.min(db_models.User.id)).filter(db_models.User.username != LOCAL_USERNAME).scalar()


def models_admin(current_user: db_models.User = Depends(get_current_user), db=Depends(get_db)) -> db_models.User:
    """The dependency of the routes that download or delete models."""
    if not can_manage_models(current_user, db):
        raise HTTPException(status_code=403, detail=MODELS_ADMIN_ONLY)
    return current_user


class PullModelRequest(BaseModel):
    model_name: str


@router.get("/models")
def get_models():
    """Return available models from Ollama."""
    models = llm_service.get_available_models()
    return {"models": models}


def _catalog_sizes() -> dict:
    return {m["name"]: model_fit.parse_size(m.get("size")) for m in RECOMMENDED_MODELS}


@router.get("/models/detailed")
def get_detailed_models(language: Optional[str] = None):
    """Return detailed metadata for all installed Ollama models, each with whether it fits this PC and how well it writes
    the user's language."""
    models = llm_service.get_detailed_models()
    hw = model_fit.detect_hardware()
    for m in models:
        if isinstance(m, dict):
            m["fit"] = model_fit.assess(m.get("size") or 0, hw, installed=True, name=m.get("name") or "")
            m["language_grade"] = model_languages.grade(m.get("name") or "", language)
    # best_chat: the model used when the chosen one is not installed (one rule for the web UI and the chat)
    return {"models": models, "best_chat": model_choice.best_chat_model(models, hw, language)}


@router.get("/models/catalog")
def get_model_catalog(language: Optional[str] = None):
    """Return curated list of recommended models with installation status, size, whether each fits this PC and how well
    it writes the user's language."""
    catalog = llm_service.get_recommended_catalog()
    hw = model_fit.detect_hardware()
    rec = model_fit.recommendation(hw, _catalog_sizes(), language=language)
    for item in catalog:
        item["size_bytes"] = model_fit.parse_size(item.get("size"))
        item["fit"] = model_fit.assess(item["size_bytes"], hw, installed=bool(item.get("is_installed")), name=item["name"])
        item["language_grade"] = model_languages.grade(item["name"], language, part="pictures" if item["category"] == "Vision" else "grades")
        item["recommended"] = ("text" if item["name"] == rec["text"]["name"]
                               else "vision" if item["name"] == rec["vision"]["name"] else None)
    return {"catalog": catalog, "recommendation": rec}


@router.get("/models/hardware")
def get_hardware(language: Optional[str] = None, current_user: db_models.User = Depends(get_current_user), db=Depends(get_db)):
    """The hardware of this PC and the chat and image model recommended for it (the model picker). can_manage: whether
    this account may install and delete models (the Model Hub shows the buttons only then)."""
    hw = model_fit.detect_hardware()
    return {"hardware": hw, "recommendation": model_fit.recommendation(hw, _catalog_sizes(), language=language),
            "can_manage": can_manage_models(current_user, db)}


@router.get("/models/language")
def get_model_language(model: str, language: str):
    """How well a chat model writes a language, and a better one for this PC: an installed one first, else one of the
    Model Hub that fits (never downloaded by itself). better is null when the model is not poor or nothing is better."""
    grade = model_languages.grade(model, language)
    if grade != "poor":
        return {"grade": grade, "better": None}
    hw = model_fit.detect_hardware()
    installed = [m for m in llm_service.get_detailed_models() if isinstance(m, dict)]
    here = model_choice.best_chat_model(installed, hw, language)
    # no_tools: the better one cannot use tools and the chosen one can (the hint says which one is for web tasks)
    better = lambda name, here, size: {"grade": grade, "better": {
        "name": name, "installed": here, "size_bytes": size,
        "no_tools": model_languages.tools(name) is False and model_languages.tools(model) is True}}
    if here and model_languages.grade(here, language) in ("good", "usable"):
        return better(here, True, 0)
    rec = model_fit.recommendation(hw, _catalog_sizes(), language=language)["text"]
    if rec["grade"] in ("good", "usable") and rec["fit"] != "no":
        return better(rec["name"], False, rec["size_bytes"])
    if rec.get("for_chat"):
        return better(rec["for_chat"]["name"], False, rec["for_chat"]["size_bytes"])
    return {"grade": grade, "better": None}


def model_download(name: str):
    """The progress lines of a download, or one line that says this PC's Ollama is too old for the model."""
    refused = ollama_version.refusal(name)
    return iter([refused]) if refused else llm_service.pull_model_stream(name)


@router.post("/models/pull", dependencies=[Depends(models_admin)])
def pull_model(req: PullModelRequest):
    """Stream model download progress from Ollama."""
    return StreamingResponse(
        model_download(req.model_name),
        media_type="application/x-ndjson"
    )


@router.delete("/models/{model_name:path}", dependencies=[Depends(models_admin)])
def delete_model(model_name: str):
    """Delete an installed model from Ollama."""
    success = llm_service.delete_model(model_name)
    if not success:
        raise HTTPException(status_code=500, detail=f"Failed to delete model {model_name}")
    return {"status": "success", "message": f"Model {model_name} deleted successfully"}
