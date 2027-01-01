"""The fields of a PDF form, the explanation of one field, proposed values and the filled copy (services/pdf_form.py,
form_explain.py, pdf_form_fill.py, pdf_form_write.py). Everything happens on this PC and nothing is sent anywhere.
The original file is never changed: a filled copy is a new document of the workspace. The explanation is made by the
model of this PC only; proposals come from the user's own memories, without a model."""
import asyncio
import logging
import os
from typing import Dict, Optional, Union

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.protection import ProtectionLocked
from app.db import models
from app.db.session import get_db
from app.services import chat_settings, form_explain, household, vault
from app.services.answer_sanitizer import AnswerSanitizer
from app.services.language_detect import language_of
from app.services.locale_rules import language_name

router = APIRouter()
logger = logging.getLogger(__name__)


def _document(workspace_id: int, document_id: int, db: Session, user):
    """A document of a workspace the user may see, when forms are on."""
    if not form_explain.enabled():
        raise HTTPException(status_code=404, detail="Not found")
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id, household.ws_visible(user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = db.query(models.Document).filter(
        models.Document.id == document_id, models.Document.workspace_id == workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def _form(workspace_id: int, document_id: int, db: Session, user) -> dict:
    """The form of a PDF document of a workspace the user may see."""
    from app.services import pdf_form, pdf_reader
    doc = _document(workspace_id, document_id, db, user)
    empty = {"fields": [], "pages": 0, "left_out": False, "unsupported": None, "title": ""}
    if (doc.file_type or "").lower().strip(".") != "pdf":
        return empty
    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")
    try:
        with vault.plain_path(doc.filepath) as readable:
            return pdf_form.read(readable)
    except ProtectionLocked:
        raise
    except pdf_reader.PdfBusy:
        raise HTTPException(status_code=503, detail="Another PDF file is being read. Please try again in a moment.")
    except Exception as e:
        logger.warning(f"Form fields of document {document_id} could not be read: {e}")
        return empty


@router.get("/{workspace_id}/documents/{document_id}/form")
def get_form_fields(workspace_id: int, document_id: int, db: Session = Depends(get_db),
                    current_user: models.User = Depends(get_current_user)):
    """The fields of the form, for the list beside the page. A PDF without fields has an empty list; `unsupported` is
    "xfa" or "password" for forms that cannot be read here."""
    form = _form(workspace_id, document_id, db, current_user)
    return {**form, "fields": [form_explain.public(f) for f in form["fields"]]}


class ExplainRequest(BaseModel):
    field_id: str = Field(..., max_length=40)
    question: str = Field("", max_length=form_explain.MAX_QUESTION)
    model: Optional[str] = Field(None, max_length=200)
    language: Optional[str] = Field(None, max_length=20)
    provider: str = "ollama"     # always the Ollama of this PC

    @field_validator("provider")
    @classmethod
    def _local_only(cls, v: str) -> str:
        return "ollama"


@router.post("/{workspace_id}/documents/{document_id}/form/explain")
async def explain_form_field(workspace_id: int, document_id: int, req: ExplainRequest, db: Session = Depends(get_db),
                             current_user: models.User = Depends(get_current_user)):
    """What one field asks for, in plain words; the answer streams back as text."""
    from app.services.llm_service import llm_service, local_or_default, LLMBackendError, ModelNotFoundError
    form = await asyncio.to_thread(_form, workspace_id, document_id, db, current_user)
    field = next((f for f in form["fields"] if f["id"] == req.field_id), None)
    if field is None:
        raise HTTPException(status_code=404, detail="Field not found")
    try:   # always a model of this computer: one that runs elsewhere is never asked, the engine's own model instead
        model_name = await asyncio.to_thread(local_or_default, req.model or current_user.default_model)
    except (LLMBackendError, ModelNotFoundError) as e:
        return StreamingResponse(iter([f"\u26a0\ufe0f {e}"]), media_type="text/plain; charset=utf-8")
    answer_language = language_of(req.question) or language_name(req.language)
    messages, rules = form_explain.messages_for(field, form.get("title", ""), req.question, answer_language)
    options = {"temperature": 0.2}
    if current_user.max_tokens is not None:
        options["num_predict"] = current_user.max_tokens
    prefs = chat_settings.read(current_user)

    def answer():
        clean = AnswerSanitizer(rules, answer_language)
        chat_settings.use_window(prefs, model_name)
        try:
            for chunk in llm_service.generate_chat(model_name, messages, stream=True, options=options):
                out = clean.feed(chunk)
                if out:
                    yield out
            out = clean.finish()
            if out:
                yield out
        except (LLMBackendError, ModelNotFoundError) as e:
            yield f"\n\n⚠️ {e}"
        except Exception as e:
            logger.warning(f"form field not explained: {e}")
            yield "\n\n⚠️ The field could not be explained."

    return StreamingResponse(answer(), media_type="text/plain; charset=utf-8")


def _my_memories(workspace_id: int, db: Session, user) -> Optional[list]:
    """The user's own memories for this workspace (in a shared workspace: this account's) and for all workspaces,
    the same ones the memory panel shows and "Remember" adds to. None when memory is turned off here."""
    from app.services import chat_recall
    if not chat_recall.settings_for(user, workspace_id)["memory"]:
        return None
    try:
        from app.api.memory_router import _both
        from app.services.memory_service import memory_service
        ws = db.query(models.Workspace).filter(models.Workspace.id == workspace_id).first()
        return [m for scope in _both(ws, user) for m in memory_service.get_memories(scope)]
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning(f"memories for a form not read: {e}")
        return []


@router.get("/{workspace_id}/documents/{document_id}/form/proposals")
def form_proposals(workspace_id: int, document_id: int, guess: bool = False, db: Session = Depends(get_db),
                   current_user: models.User = Depends(get_current_user)):
    """A proposed value for each box the rules know, from the user's own memories, with the memory as its source.
    Nothing when memory is turned off for the workspace; `memory` says whether it is on. guess=true: the model of this
    computer is also asked what the boxes ask for that the rules do not know (only when there are memories to take a
    value from); `guessed` says how many it named."""
    from app.services import pdf_form_fill
    form = _form(workspace_id, document_id, db, current_user)
    memories = _my_memories(workspace_id, db, current_user)
    lines = pdf_form_fill.proposals(form["fields"], memories or [])
    guessed = _guessed(form["fields"], lines, current_user) if guess and memories else {}
    if guessed:
        lines = pdf_form_fill.proposals(form["fields"], memories, guessed)
    return {"proposals": lines, "memory": memories is not None, "guessed": len(guessed)}


def _guessed(fields: list, lines: list, user) -> Dict[str, str]:
    """{box id: kind} from the model of this computer (pdf_form_kinds); nothing when no local model answers."""
    from app.services import pdf_form_kinds
    from app.services.llm_service import llm_service, local_or_default

    def ask(messages):
        model = local_or_default(user.default_model)
        answer = llm_service.generate_chat(model, messages, stream=False, options={"temperature": 0})
        return (answer.get("message") or {}).get("content") or ""
    try:
        return pdf_form_kinds.guess(fields, lines, ask)
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning(f"form boxes not sorted by the model: {type(e).__name__}")
        return {}


class FillRequest(BaseModel):
    values: Dict[str, Union[str, bool]] = Field(default_factory=dict)

    @field_validator("values")
    @classmethod
    def _small(cls, v: Dict) -> Dict:
        if len(v) > 1000 or any(len(k) > 40 for k in v):
            raise ValueError("too many values")
        return v


@router.post("/{workspace_id}/documents/{document_id}/form/fill")
def fill_form(workspace_id: int, document_id: int, req: FillRequest, db: Session = Depends(get_db),
              current_user: models.User = Depends(get_current_user)):
    """Writes the values the user confirmed into a copy of the form; the copy becomes a new document of the workspace.
    Boxes that could not take their value come back in `skipped` with the reason."""
    from app.api.scanner import save_pdf
    from app.services import pdf_form_write, pdf_reader
    doc = _document(workspace_id, document_id, db, current_user)
    if (doc.file_type or "").lower().strip(".") != "pdf" or not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")
    try:
        with vault.plain_path(doc.filepath) as readable:
            data, skipped = pdf_form_write.fill(readable, req.values)
    except ProtectionLocked:
        raise
    except pdf_reader.PdfBusy:
        raise HTTPException(status_code=503, detail="Another PDF file is being read. Please try again in a moment.")
    except ValueError:
        raise HTTPException(status_code=422, detail="This form cannot be filled in here.")
    # saved like a scan: the copy is read in the background, so the answer with its document id comes at once
    copy, _ = save_pdf(db, workspace_id, current_user.id, pdf_form_write.filled_name(doc.filename), data)
    return {"document_id": copy.id, "filename": copy.filename, "skipped": skipped,
            "remember": _remember(workspace_id, document_id, req.values, db, current_user)}


def _remember(workspace_id: int, document_id: int, values: Dict, db: Session, user) -> list:
    """The lines the app offers to remember for the next form (pdf_form_fill.remember_lines); none when memory is off.
    Nothing is saved here."""
    from app.services import pdf_form_fill
    memories = _my_memories(workspace_id, db, user)
    if memories is None:
        return []
    try:
        fields = _form(workspace_id, document_id, db, user)["fields"]
        return pdf_form_fill.remember_lines(fields, values, pdf_form_fill.proposals(fields, memories))
    except HTTPException:
        return []


class PreviewRequest(FillRequest):
    page: int = Field(default=1, ge=1, le=10_000)
    for_print: bool = False    # a sharper picture, for paper (the app prints the pages the user filled in)


@router.post("/{workspace_id}/documents/{document_id}/form/preview")
def preview_form(workspace_id: int, document_id: int, req: PreviewRequest, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    """A picture of one page with the values in place, before anything is saved; for_print: sharp enough for paper.
    Nothing is written to disk."""
    from app.services import pdf_form_preview, pdf_reader
    doc = _document(workspace_id, document_id, db, current_user)
    if (doc.file_type or "").lower().strip(".") != "pdf" or not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")
    try:
        with vault.plain_path(doc.filepath) as readable:
            longest = pdf_form_preview.PRINT_LONGEST if req.for_print else pdf_form_preview.LONGEST
            picture = pdf_form_preview.preview(readable, req.values, req.page, longest)
    except ProtectionLocked:
        raise
    except pdf_reader.PdfBusy:
        raise HTTPException(status_code=503, detail="Another PDF file is being read. Please try again in a moment.")
    except (ValueError, pdf_reader.PdfError):
        raise HTTPException(status_code=422, detail="This page cannot be shown.")
    return Response(content=picture, media_type="image/png", headers={"Cache-Control": "no-store"})
