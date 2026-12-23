"""The help of the app (2.8.1): Lucy's short answer from the help text, on this PC only, and the support / suggestion
form, the one part of the help that sends something (services/help_support.py)."""
import asyncio
import logging
from typing import Dict, List, Literal, Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.core import netguard
from app.core.config import settings
from app.db import models
from app.services import about_facts, about_question, chat_settings, help_support
from app.services.answer_sanitizer import AnswerSanitizer
from app.services.llm_service import llm_service, LLMBackendError, ModelNotFoundError
from app.services.locale_rules import language_name

logger = logging.getLogger(__name__)
router = APIRouter()


class Passage(BaseModel):
    topic: str = Field("", max_length=100)
    title: str = Field("", max_length=300)
    text: str = Field("", max_length=help_support.MAX_PASSAGE)


class HelpQuestion(BaseModel):
    question: str = Field(..., min_length=1, max_length=help_support.MAX_QUESTION)
    passages: List[Passage] = Field(default_factory=list, max_length=help_support.MAX_PASSAGES)
    language: str = Field("en", max_length=20)


def _local_model(user: models.User) -> str:
    """The account's model, only when it runs on this PC: a help answer never goes to a model elsewhere."""
    name = user.default_model or settings.DEFAULT_TEXT_MODEL
    try:
        if netguard.model_host(name, ask_now=True):
            raise HTTPException(status_code=409, detail="not_local")
    except netguard.ModelHostUnknown:
        raise HTTPException(status_code=503, detail="no_model")
    return name


@router.post("/answer")
async def help_answer(req: HelpQuestion, current_user: models.User = Depends(get_current_user)):
    """Lucy's short answer, streamed as text: the local model of this PC, the given help passages as the only source.
    The answer is NO_ANSWER when the passages do not answer the question (the app then shows the passages).
    "Who made you?" is answered from the facts of the app (services/about_question.py), without the model."""
    about = about_question.turn(req.question, about_facts.model_info(current_user.default_model or settings.DEFAULT_TEXT_MODEL),
                                req.language.lower().split("-")[0])
    if about and about.found.pure and set(about.found.kinds) & {"maker", "who", "other", "model", "person", "languages"}:
        return StreamingResponse(iter([about.ready()]), media_type="text/plain; charset=utf-8")
    if not req.passages:
        return StreamingResponse(iter([help_support.NO_ANSWER]), media_type="text/plain; charset=utf-8")
    model_name = await asyncio.to_thread(_local_model, current_user)
    lang = language_name(req.language) or "English"
    messages = help_support.answer_messages(req.question, [p.model_dump() for p in req.passages], lang)
    prefs = chat_settings.read(current_user)

    def answer():
        clean = AnswerSanitizer("", lang)
        chat_settings.use_window(prefs, model_name)
        try:
            for chunk in llm_service.generate_chat(model_name, messages, stream=True, options={"temperature": 0.1},
                                                   provider="ollama"):
                out = clean.feed(chunk)
                if out:
                    yield out
            out = clean.finish()
            if out:
                yield out
        except (LLMBackendError, ModelNotFoundError) as e:
            logger.info(f"help answer: no local model ({type(e).__name__})")
            yield help_support.NO_ANSWER
        except Exception as e:
            logger.warning(f"help answer failed: {type(e).__name__}")
            yield help_support.NO_ANSWER

    return StreamingResponse(answer(), media_type="text/plain; charset=utf-8")


class SupportMessage(BaseModel):
    kind: Literal["question", "suggestion"]
    message: str = Field(..., max_length=help_support.MAX_MESSAGE + 100)
    email: Optional[str] = Field(None, max_length=help_support.MAX_EMAIL + 10)
    language: str = Field(..., max_length=20)
    diagnostics: Optional[Dict[str, Union[str, int, float, bool]]] = None


@router.post("/support")
def send_support(req: SupportMessage, current_user: models.User = Depends(get_current_user)):
    """Sends the question or suggestion exactly as the form showed it. Refused in Offline and Confidential (the network
    layer refuses it too), checked and limited to one message every 30 seconds on this PC."""
    if netguard.is_offline():
        raise HTTPException(status_code=409, detail=netguard.level())
    try:
        payload = help_support.support_payload(req.kind, req.message, req.email or "", req.language, req.diagnostics)
    except help_support.SupportInvalid as e:
        raise HTTPException(status_code=422, detail=f"invalid_{e}")
    wait = help_support.wait_seconds()
    if wait:
        raise HTTPException(status_code=429, detail="wait", headers={"Retry-After": str(wait)})
    try:
        resp = netguard.post(help_support.SUPPORT_URL, feature="support_request", json=payload, timeout=20,
                             allow_redirects=False, headers={"X-StarkLLM-Client": f"app/{settings.VERSION}"})
    except netguard.OfflineBlocked:
        help_support.release_slot()
        raise HTTPException(status_code=409, detail=netguard.level())
    except Exception as e:
        help_support.release_slot()
        logger.info(f"support message not sent: {type(e).__name__}")
        raise HTTPException(status_code=502, detail="unreachable")
    if resp.status_code == 429:
        raise HTTPException(status_code=429, detail="busy")
    if resp.status_code != 200:
        help_support.release_slot()
        logger.info(f"support message not accepted: HTTP {resp.status_code}")
        raise HTTPException(status_code=502, detail="failed")
    return {"sent": True}
