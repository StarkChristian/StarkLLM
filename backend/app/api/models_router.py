"""
Model management routes (Ollama model hub).

Extracted from chat.py to keep chat.py focused on conversation logic.
Mounted at /api/v1/chat by the main router (same prefix as before).
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from sqlalchemy import func

from app.api.auth import LOCAL_USERNAME, get_current_user
from app.api.system import is_admin
from app.core import model_place
from app.db import models as db_models
from app.db.session import get_db
from app.services.llm_service import llm_service, RECOMMENDED_MODELS
from app.services import model_choice, model_fit, model_languages, model_list, ollama_version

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
    # the user pressed "I have read this" before an uncensored model (the app asks once more; the engine insists on it)
    acknowledged_uncensored: bool = False


@router.get("/models")
def get_models():
    """Return available models from Ollama. places: where each one runs ("local", "cloud" or "unknown",
    core/model_place.py), for the mark "Cloud" next to a model that runs on Ollama's servers."""
    models = llm_service.get_available_models()
    known = model_place.places(llm_service.get_detailed_models())
    return {"models": models, "places": {m: known.get(m, "unknown") for m in models}}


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
            m["fit"] = model_fit.assess(m.get("size") or 0, hw, installed=True)
            m["language_grade"] = model_languages.grade(m.get("name") or "", language)
            m["place"] = model_place.place(m)   # "cloud": it runs on Ollama's servers, the app marks it
    # best_chat: the model used when the chosen one is not installed (one rule for the web UI and the chat)
    return {"models": models, "best_chat": model_choice.best_chat_model(models, hw, language)}


@router.get("/models/catalog")
def get_model_catalog(language: Optional[str] = None):
    """Return curated list of recommended models with installation status, size, whether each fits this PC and how well
    it writes the user's language."""
    catalog = llm_service.get_recommended_catalog()
    hw = model_fit.detect_hardware()
    rec = model_fit.recommendation(hw, _catalog_sizes(), language=language)
    pc_class = model_list.gpu_class(hw)
    have = ollama_version.installed() if any(i.get("min_ollama") for i in catalog) else ""
    for item in catalog:
        item["size_bytes"] = model_fit.parse_size(item.get("size"))
        item["fit"] = model_fit.assess(item["size_bytes"], hw, installed=bool(item.get("is_installed")))
        item["language_grade"] = model_languages.grade(item["name"], language, part="pictures" if item["category"] == "Vision" and item["name"] != rec["text"]["name"] else "grades")
        item["recommended"] = ("text" if item["name"] == rec["text"]["name"]
                               else "vision" if item["name"] == rec["vision"]["name"] else None)
        if item.get("uncensored"):
            item["recommended"] = None  # never called recommended, whatever the tiers say
            item["fits_this_pc"] = item.get("gpu_class") == pc_class
            item["offered"] = model_list.offered(item["name"], pc_class)
        # an Ollama that is too old cannot load the model: the app shows "needs Ollama ... or newer" and no install button
        item["needs_ollama"] = item["min_ollama"] if item.get("min_ollama") and ollama_version.older(have, item["min_ollama"]) else None
    return {"catalog": catalog, "recommendation": rec, "gpu_class": pc_class, "ollama_version": have or None}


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
    return {"grade": grade, "better": None}


@router.get("/models/tools")
def get_tool_model(model: str):
    """For a chat model that cannot use tools (web tasks, project folders and connections need them): the model of this PC
    that can, an installed one first, else the usual one for this hardware (never downloaded by itself). tool_model is
    null when the chosen model has tools or nothing is known about it."""
    if model_languages.tools(model) is not False:
        return {"tool_model": None}
    hw = model_fit.detect_hardware()
    able = [m for m in llm_service.get_detailed_models() if isinstance(m, dict) and model_languages.tools(m.get("name") or "")
            and model_fit.assess(m.get("size") or 0, hw, installed=True)["fit"] != "no"]
    here = model_choice.best_chat_model(able, hw)
    if here:
        return {"tool_model": {"name": here, "installed": True, "size_bytes": 0}}
    usual = model_fit.recommendation(hw, _catalog_sizes())["text"]
    if usual["fit"] == "no" or not model_languages.tools(usual["name"]):
        return {"tool_model": None}
    return {"tool_model": {"name": usual["name"], "installed": False, "size_bytes": usual["size_bytes"]}}


@router.post("/models/pull", dependencies=[Depends(models_admin)])
def pull_model(req: PullModelRequest):
    """Stream model download progress from Ollama."""
    if model_list.is_uncensored(req.model_name) and not req.acknowledged_uncensored:
        raise HTTPException(status_code=400, detail={"code": "uncensored_not_acknowledged",
                                                     "message": "This model needs a confirmation before it is installed."})
    if model_list.is_uncensored(req.model_name) and not model_list.offered(
            req.model_name, model_list.gpu_class(model_fit.detect_hardware())):
        raise HTTPException(status_code=400, detail={"code": "uncensored_needs_card",
                                                     "message": "This model is only offered to PCs with at least 8 GB of graphics memory."})
    too_old = ollama_version.refusal(req.model_name)
    if too_old:  # nothing is downloaded: the line says which Ollama is needed
        return StreamingResponse(iter([too_old]), media_type="application/x-ndjson")
    return StreamingResponse(
        llm_service.pull_model_stream(req.model_name),
        media_type="application/x-ndjson"
    )


@router.delete("/models/{model_name:path}", dependencies=[Depends(models_admin)])
def delete_model(model_name: str):
    """Delete an installed model from Ollama."""
    success = llm_service.delete_model(model_name)
    if not success:
        raise UserError("model_delete_failed", status_code=500, detail=f"Failed to delete model {model_name}", params={"model": f'{model_name}'})
    return {"status": "success", "message": f"Model {model_name} deleted successfully"}
