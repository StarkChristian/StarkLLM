"""The routes around an answer that are not the answer itself: a web task kept in the history, the Word export, a
question about a picture, keeping one of two compared answers, keeping the part of an answer that was stopped, and the
Stop button. Moved from api/chat.py unchanged (split plan for 2.11, step 2); served under /chat, before the answer route."""
import json
import os
import re
import time
import urllib.parse
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.web_task_schema import WebTaskRecord, web_task_sources
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import about_question, answer_runs, chat_settings, engine_error, household
from app.services.chat_pipeline.answer_text import notice_language
from app.services.chat_title import chat_title
from app.services.language_detect import language_of
from app.services.llm_service import LLMBackendError, answer_host, llm_service
from app.services.locale_rules import language_name

router = APIRouter()


class SavePartialRequest(BaseModel):
    chat_id: int
    content: str
    question_id: Optional[int] = None  # X-Question-ID of the answer; without it, the newest question of the chat
    reason: Optional[str] = Field(None, max_length=20)  # "slow": the page ended it as too slow (answer_runs.SLOW)


class StopRequest(BaseModel):
    request_id: str = Field(..., min_length=1, max_length=80)


@router.post("/web-task")
def record_web_task(
    req: WebTaskRecord,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Keep a web task in the chat history: the user's task and the answer, with the page it came from. The web
    task itself runs in the desktop app (its browser window and the local AI model); the engine only stores it."""
    ws = (
        db.query(models.Workspace)
        .filter(models.Workspace.id == req.workspace_id, household.ws_visible(current_user.id))
        .first()
    )
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    if req.chat_id:
        chat_obj = (
            db.query(models.Chat)
            .filter(models.Chat.id == req.chat_id, models.Chat.workspace_id == ws.id, household.chat_owned(ws, current_user.id))
            .first()
        )
        if not chat_obj:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not chat_obj.title or chat_obj.title in ("New Chat", "Untitled Chat"):
            chat_obj.title = chat_title(req.task)
    else:
        chat_obj = models.Chat(workspace_id=ws.id, user_id=current_user.id, title=chat_title(req.task))
        db.add(chat_obj)
        db.commit()
        db.refresh(chat_obj)
    answer = req.answer.strip()
    url = (req.url or "").strip()
    # only a web address becomes a link; the title is plain text (no Markdown or HTML from a web page)
    if re.match(r"^https?://\S+$", url):
        title = re.sub(r"[\[\]()<>*_`]", "", (req.title or "").strip())[:120] or url
        answer += f"\n\n[{title}]({url})"
    db.add(models.Message(chat_id=chat_obj.id, role="user", content=req.task.strip()))
    # marked as a web task: a follow-up continues it also after the chat was loaded again (MSI 2.5.0 round 5), with its notes
    db.add(models.Message(chat_id=chat_obj.id, role="assistant", content=answer, sources=web_task_sources(req)))
    db.commit()
    return {"chat_id": chat_obj.id}


class ExportMessage(BaseModel):
    role: str = Field(..., max_length=20)
    content: str = Field("", max_length=400000)
    time: Optional[str] = Field(None, max_length=40)
    sources: list[str] = Field(default_factory=list, max_length=100)


class ExportDocxRequest(BaseModel):
    title: str = Field("StarkLLM", max_length=300)
    messages: list[ExportMessage] = Field(..., max_length=5000)
    labels: dict[str, str] = Field(default_factory=dict)
    date_text: str = Field("", max_length=60)
    letter: bool = False   # a reply letter: only its text (services/docx_export.chat_to_docx)
    lang: str = Field("", max_length=12)


@router.post("/export/docx")
def export_docx(req: ExportDocxRequest, current_user: models.User = Depends(get_current_user)):
    """A chat or one answer as a Word document (docs/roadmap-2026-12.md, R1), written on this PC."""
    from app.services.docx_export import chat_to_docx
    data = chat_to_docx(req.title, [m.model_dump() for m in req.messages],
                        labels={k: str(v)[:80] for k, v in list(req.labels.items())[:10]}, date_text=req.date_text,
                        letter=req.letter, lang=req.lang)
    return Response(content=data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document")


def _ollama_show(model: str) -> dict:
    """Ollama's information about an installed model (its capabilities: "vision", "tools", ...)."""
    r = netguard.post(f"{llm_service.base_url}/api/show", feature="ollama", json={"model": model}, timeout=15)
    r.raise_for_status()
    return r.json()


@router.post("/image")
async def image_question(
    request: Request,
    workspace_id: int = Form(...),
    message: str = Form("", max_length=20000),
    chat_id: Optional[int] = Form(None),
    model: Optional[str] = Form(None, max_length=200),
    language: Optional[str] = Form(None, max_length=20),
    # a follow-up question about the same image: the question and answer just before it (2.5.0 acceptance test: a
    # second question about an image was answered from a web page saved in the workspace)
    previous_question: str = Form("", max_length=4000),
    previous_answer: str = Form("", max_length=20000),
    request_id: Optional[str] = Form(None, max_length=80),
    image: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """A question about an image (docs/roadmap-2026-12.md, R2): the image goes to a vision model of the local Ollama,
    the answer streams back as text. The image is not stored; the history keeps the question with a note."""
    from app.services import image_question as iq, photo_check, picture_model
    ws = db.query(models.Workspace).filter(models.Workspace.id == workspace_id, household.ws_visible(current_user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    from starlette.concurrency import run_in_threadpool
    data = await image.read(iq.MAX_BYTES + 1)
    try:
        image_b64, _info = await run_in_threadpool(iq.prepare_image, data)
    except iq.ImageError as e:
        raise HTTPException(status_code=400, detail={"code": e.code, "message": str(e)})
    installed = await run_in_threadpool(llm_service.get_available_models)
    chosen = await run_in_threadpool(lambda: iq.choose_model((model or "").strip() or None, installed, _ollama_show,
                                                             llm_service.get_detailed_models(), language))
    if not chosen or picture_model.hardly_reads(chosen):
        better = await run_in_threadpool(picture_model.recommended, language)
    if not chosen:
        raise HTTPException(status_code=409, detail={"code": "no-vision-model", "suggest": better["name"], "size_bytes": better["size_bytes"]})
    await run_in_threadpool(chat_settings.use_window, chat_settings.read(current_user), chosen)
    if chat_id:
        chat_obj = db.query(models.Chat).filter(models.Chat.id == chat_id, models.Chat.workspace_id == ws.id, household.chat_owned(ws, current_user.id)).first()
        if not chat_obj:
            raise HTTPException(status_code=404, detail="Chat not found")
        if not chat_obj.title or chat_obj.title in ("New Chat", "Untitled Chat"):
            chat_obj.title = chat_title(message) or "Image"
    question = message.strip() or "Describe this image."
    if not chat_id:
        chat_obj = models.Chat(workspace_id=ws.id, user_id=current_user.id, title=chat_title(question))
        db.add(chat_obj)
        db.commit()
        db.refresh(chat_obj)
    name = re.sub(r"[\[\]()<>*_`\r\n]", "", os.path.basename(image.filename or "image"))[:80] or "image"
    await run_in_threadpool(answer_runs.wait_for_stopped, chat_obj.id)
    user_msg = models.Message(chat_id=chat_obj.id, role="user", content=f"{question}\n\n🖼 {name}")
    db.add(user_msg)
    db.commit()
    the_chat = chat_obj.id
    question_id, question_at = user_msg.id, user_msg.created_at
    # the language of the question, as every other answer (2.8: a Persian question in the Arabic interface was answered
    # in Arabic); without a clear one, the app's language. The polite form goes with either.
    answer_code = notice_language(message, language)
    answer_language = ((language_of(message) if message.strip() else None) or language_name(language)
                       or "the language of the question")
    previous = (previous_question, previous_answer) if previous_question.strip() and previous_answer.strip() else None
    msgs = iq.messages_for(question, image_b64, answer_language, previous, rule=iq.rule_for(chosen))
    cloud = "" if about_question.beside_image(message, chosen) else await run_in_threadpool(answer_host, "ollama", None, chosen) or ""   # a cloud model of Ollama reads it: the answer says so

    run = answer_runs.register(answer_runs.AnswerRun(the_chat, current_user.id, question_id, question_at,
                                                     request_id=request_id))

    def answer(run):
        ready = about_question.beside_image(message, chosen)  # an answer of the app: nothing was read from the picture
        try:
            if not ready and picture_model.hardly_reads(chosen):
                run.emit(picture_model.notice(chosen, better["name"], answer_code))
            for chunk in run.read(lambda: ready or llm_service.generate_chat(chosen, msgs, stream=True, options={"temperature": 0.2}, allow_cloud=True)):
                run.emit(chunk)
        except LLMBackendError as e:
            if not run.stopped:
                run.failed = True
                run.emit(f"\n\n⚠️ {engine_error.note(e, answer_code) or e}")
        finally:
            answer_runs.save(run, run.text.strip(), json.dumps({
                "language": answer_code, **({"cloud": cloud} if cloud and not ready and not run.failed else {}), "photo_check": [] if ready or run.failed else photo_check.of_image(picture_model.strip(run.text), image_b64, name)}))

    if run.stopped:
        answer_runs.save(run, "")
        run.finish()
    else:
        run.start(answer)
    return StreamingResponse(run.relay(request), media_type="text/plain; charset=utf-8",
                             headers={"X-Chat-ID": str(the_chat), "X-Question-ID": str(question_id),
                                      "X-Image-Model": urllib.parse.quote(chosen), "X-Answer-Language": answer_code, "X-Cloud-Provider": cloud})


class KeepAnswerRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=400000)
    # the question the compared answers belong to: only the answer to it is replaced (not a newer one)
    question: str = Field(..., min_length=1, max_length=100_000)


@router.post("/session/{chat_id}/keep-answer")
def keep_compared_answer(
    chat_id: int,
    req: KeepAnswerRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """"Keep this answer" of a comparison (docs/roadmap-2026-12.md, R4): the newest answer of the chat becomes the
    second model's answer."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(models.Chat.id == chat_id, household.chat_visible(current_user.id))
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")
    last = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id)
        .order_by(models.Message.created_at.desc(), models.Message.id.desc())
        .first()
    )
    if not last or last.role != "assistant":
        raise HTTPException(status_code=409, detail="The newest message of the chat is not an answer")
    asked = (
        db.query(models.Message)
        .filter(models.Message.chat_id == chat_id, models.Message.role == "user",
                models.Message.created_at <= last.created_at, models.Message.id < last.id)
        .order_by(models.Message.created_at.desc(), models.Message.id.desc())
        .first()
    )
    if not asked or asked.content != req.question:
        raise HTTPException(status_code=409, detail="The compared answer belongs to an earlier question")
    last.content = req.content
    db.commit()
    return {"ok": True, "message_id": last.id}


@router.post("/save-partial")
def save_partial_message(
    req: SavePartialRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Save a partial assistant message when generation is stopped by the user."""
    chat_obj = (
        db.query(models.Chat)
        .join(models.Workspace, models.Chat.workspace_id == models.Workspace.id)
        .filter(
            models.Chat.id == req.chat_id,
            household.chat_visible(current_user.id),
        )
        .first()
    )
    if not chat_obj:
        raise HTTPException(status_code=404, detail="Chat not found")

    content = (req.content or "").strip() or answer_runs.STOPPED_MARK

    asked = db.query(models.Message).filter(models.Message.chat_id == chat_obj.id, models.Message.role == "user")
    if req.question_id is not None:
        question = asked.filter(models.Message.id == req.question_id).first()
        if not question:
            raise HTTPException(status_code=404, detail="Question not found")
    else:
        question = asked.order_by(models.Message.created_at.desc(), models.Message.id.desc()).first()
    if question is not None:
        # the answer still being written to this question ends now, and is saved by its own writer
        for run in answer_runs.of_chat(chat_obj.id):
            if run.question_id == question.id and not run.compare:
                run.stop("user")
                run.wait()
        db.expire_all()
        saved = answer_runs.answer_of(db, question)
        if saved is not None:
            # the same text with a note of the page behind it ("Response timed out")
            if saved.content == answer_runs.STOPPED_MARK or content.startswith(saved.content):
                saved.content = content
                saved.status = answer_runs.ended_as(req.reason, saved.status)
                db.commit()
            return {"status": "saved", "message_id": saved.id}

    ast_msg = models.Message(
        chat_id=chat_obj.id,
        role="assistant",
        content=content,
        question_id=question.id if question is not None else None,
        status=answer_runs.ended_as(req.reason),
        created_at=answer_runs.place_after(db, question) if question is not None else datetime.utcnow(),
    )
    db.add(ast_msg)
    db.commit()
    db.refresh(ast_msg)
    return {"status": "saved", "message_id": ast_msg.id}


@router.post("/stop")
def stop_answer(
    req: StopRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Stop: ends the model's request of one answer (named by the request_id of its question) and returns the answer
    as it was saved under its question. One that has not arrived yet is stopped when it does; stopping an answer that
    is complete already is no error."""
    runs = answer_runs.stop_request(current_user.id, req.request_id)
    deadline = time.monotonic() + answer_runs.STOP_WAIT_SECONDS
    for run in runs:
        run.wait(max(0.0, deadline - time.monotonic()))
    run = runs[-1] if runs else None
    saved = db.get(models.Message, run.message_id) if run is not None and run.message_id is not None else None
    return {
        "stopped": any(r.stopped for r in runs),
        "ended": all(r.done for r in runs),
        "chat_id": run.chat_id if run else None,
        "question_id": run.question_id if run else None,
        "message_id": saved.id if saved else None,
        "content": saved.content if saved else None,
    }
