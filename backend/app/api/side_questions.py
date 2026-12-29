"""Side questions (services/side_question.py): asked beside a chat about a selected piece of text, answered by the
local model in a call of their own, kept with the chat."""
import asyncio
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.chat import _chat_model
from app.api.deps import get_chat_or_404
from app.db import models
from app.db.session import get_db
from app.services import about_facts, about_question, chat_settings, household, model_route, side_question
from app.services.answer_sanitizer import AnswerSanitizer
from app.services.language_detect import language_of
from app.services.llm_service import llm_service, local_or_default, LLMBackendError, ModelNotFoundError
from app.services.locale_rules import language_name

logger = logging.getLogger(__name__)
router = APIRouter()


class Turn(BaseModel):
    role: str = Field(..., max_length=20)
    content: str = Field("", max_length=100_000)


class SideQuestionRequest(BaseModel):
    workspace_id: int
    chat_id: Optional[int] = None          # without a chat (a document opened from the list) nothing is kept
    selection: str = Field("", max_length=side_question.MAX_SELECTION)
    question: str = Field(..., max_length=side_question.MAX_QUESTION)
    source: str = Field("", max_length=side_question.MAX_SOURCE)
    context: list[Turn] = Field(default_factory=list, max_length=40)
    model: Optional[str] = Field(None, max_length=200)
    language: Optional[str] = Field(None, max_length=20)
    provider: str = "ollama"               # always the Ollama of this PC: a side question takes no online provider

    @field_validator("question")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("The question must not be empty")
        return v

    @field_validator("provider")
    @classmethod
    def _local_only(cls, v: str) -> str:
        return "ollama"


def _row(r: models.SideQuestion) -> dict:
    return {"id": r.id, "chat_id": r.chat_id, "selection": r.selection or "", "source": r.source or "",
            "question": r.question or "", "answer": r.answer or "",
            "created_at": r.created_at.isoformat() if r.created_at else None}


@router.post("/side-question")
async def ask_side_question(
    req: SideQuestionRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The answer streams back as text. Nothing of the chat changes: no message is added, no document is searched."""
    ws = (db.query(models.Workspace)
          .filter(models.Workspace.id == req.workspace_id, household.ws_visible(current_user.id)).first())
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    chat_id = None
    if req.chat_id:
        chat_obj = get_chat_or_404(db, req.chat_id, current_user.id)
        if chat_obj.workspace_id != ws.id:
            raise HTTPException(status_code=404, detail="Chat not found")
        chat_id = chat_obj.id
    # only a model of this PC: the selection may be a document's text, and the panel shows no model
    prefs = chat_settings.read(current_user)
    asked = await asyncio.to_thread(_chat_model, req, current_user.default_model)
    asked = model_route.of_chat(chat_id, asked, prefs["route_by_language"])   # the model that answers the chat
    try:
        model_name, refused = await asyncio.to_thread(local_or_default, asked), None
    except LLMBackendError as e:   # said in the answer, as the other errors of the model
        model_name, refused = asked, e
    answer_language = language_of(req.question) or language_name(req.language)
    messages, rules = side_question.messages_for(req.selection, req.question, req.context, req.source, answer_language)
    # "Who made you?" beside the chat: the facts of the app and the same check as in the chat (about_question.py)
    about = about_question.turn(req.question, about_facts.model_info(model_name),
                                (req.language or "").lower().split("-")[0], docs=req.selection)
    if about:
        messages[0]["content"] += about.section()
    options = {"temperature": 0.2}
    if current_user.max_tokens is not None:
        options["num_predict"] = current_user.max_tokens

    selection = side_question.clip(req.selection, side_question.MAX_SELECTION, one_line=False)
    source, question = req.source.strip(), req.question.strip()

    def answer():
        parts = []
        clean = AnswerSanitizer(rules, answer_language)
        clean = about_question.Stream(clean, about) if about else clean
        chat_settings.use_window(prefs, model_name)
        try:
            if refused is not None:
                raise refused
            for chunk in llm_service.generate_chat(model_name, messages, stream=True, options=options):
                out = clean.feed(chunk)
                if out:
                    parts.append(out)
                    yield out
            out = clean.finish()
            if out:
                parts.append(out)
                yield out
        except (LLMBackendError, ModelNotFoundError) as e:
            yield f"\n\n⚠️ {e}"
        except Exception as e:
            logger.warning(f"side question not answered: {e}")
            yield "\n\n⚠️ The side question could not be answered."
        finally:
            text = "".join(parts).strip()
            if chat_id and text:      # kept with the chat; a question without an answer is not kept
                from app.db.session import SessionLocal
                s = SessionLocal()
                try:
                    s.add(models.SideQuestion(chat_id=chat_id, selection=selection, source=source, question=question,
                                              answer=text))
                    s.commit()
                except Exception as save_err:
                    logger.error(f"side question not saved: {save_err}")
                finally:
                    s.close()

    return StreamingResponse(answer(), media_type="text/plain; charset=utf-8")


@router.get("/session/{chat_id}/side-questions")
def list_side_questions(chat_id: int, db: Session = Depends(get_db),
                        current_user: models.User = Depends(get_current_user)):
    chat_obj = get_chat_or_404(db, chat_id, current_user.id)
    rows = (db.query(models.SideQuestion).filter(models.SideQuestion.chat_id == chat_obj.id)
            .order_by(models.SideQuestion.created_at.asc(), models.SideQuestion.id.asc()).all())
    return [_row(r) for r in rows if (r.answer or "").strip()]


@router.delete("/side-question/{side_id}")
def delete_side_question(side_id: int, db: Session = Depends(get_db),
                         current_user: models.User = Depends(get_current_user)):
    row = db.query(models.SideQuestion).filter(models.SideQuestion.id == side_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Side question not found")
    get_chat_or_404(db, row.chat_id, current_user.id)
    db.delete(row)
    db.commit()
    return {"status": "deleted"}
