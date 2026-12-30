"""A document translated side by side (services/doc_translate.py). The app window sends the text it shows; the answer
streams back as one JSON line per piece, so the window shows the progress, and stops when the window closes the
connection (the "Stop" button). Only a model on this PC translates; nothing is kept."""
import asyncio
import json
import logging
import threading

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.core import netguard
from app.core.config import settings
from app.db import models
from app.services import doc_translate
from app.services.answer_runs import client_left
from app.services.llm_service import LLMBackendError, ModelNotFoundError, llm_service, on_this_pc
from app.services.locale_rules import language_name

logger = logging.getLogger(__name__)
router = APIRouter()


class TranslateRequest(BaseModel):
    text: str = Field(..., max_length=doc_translate.MAX_TEXT)
    language: str = Field("en", max_length=20)


def local_model(default_model: str):
    """The user's model if it runs on this PC, else the app's default if that does; None when neither does."""
    if not on_this_pc(llm_service.base_url):
        return None
    for name in dict.fromkeys(n for n in (default_model, settings.DEFAULT_TEXT_MODEL) if n):
        try:
            if not netguard.model_host(name):
                return name
        except netguard.ModelHostUnknown:
            continue
    return None


def _line(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False) + "\n"


@router.post("/document")
async def translate_document(req: TranslateRequest, request: Request,
                             current_user: models.User = Depends(get_current_user)):
    """Lines: {"total", "pieces"} first, then per piece {"done", "paragraphs": [{index, original, translation, missing,
    added, failed}]}, at the end {"finished": true}, or {"error": "..."}."""
    if not doc_translate.enabled():
        raise HTTPException(status_code=403, detail={"code": "off"})
    texts = doc_translate.paragraphs(req.text)
    if not texts:
        raise HTTPException(status_code=400, detail={"code": "empty"})
    model = await asyncio.to_thread(local_model, current_user.default_model)
    if not model:
        raise HTTPException(status_code=409, detail={"code": "no-local-model"})
    language = language_name(req.language) or "English"
    groups = doc_translate.pieces(texts)
    stop = threading.Event()

    async def watch():
        if await client_left(request):
            stop.set()

    async def lines():
        watcher = asyncio.ensure_future(watch())
        ask = doc_translate.model_ask(model, stop.is_set)
        try:
            yield _line({"total": len(texts), "pieces": len(groups)})
            done = 0
            for group in groups:
                rows = await asyncio.to_thread(doc_translate.translate_piece, [texts[i] for i in group], language, ask)
                done += len(group)
                yield _line({"done": done, "paragraphs": [{"index": i, **r} for i, r in zip(group, rows)]})
            yield _line({"finished": True})
        except doc_translate.Cancelled:
            return
        except (LLMBackendError, ModelNotFoundError) as e:
            yield _line({"error": str(e)})
        except Exception as e:
            logger.warning(f"translation stopped: {type(e).__name__}")
            yield _line({"error": "The translation stopped."})
        finally:
            stop.set()
            watcher.cancel()

    return StreamingResponse(lines(), media_type="application/x-ndjson")
