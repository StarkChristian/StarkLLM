"""A question about a file that is not added to a workspace (services/file_question.py). Answered by the local model;
neither the file nor the question is kept."""
import json
import logging
import os
from types import SimpleNamespace
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from app.api.auth import get_current_user
from app.api.chat import _chat_model, answer_language_code
from app.db import models
from app.services import document_checks, file_question, source_weekdays
from app.services.answer_sanitizer import AnswerSanitizer
from app.services.language_detect import language_of
from app.services.llm_service import llm_service, local_or_default, LLMBackendError, ModelNotFoundError
from app.services.locale_rules import language_name

logger = logging.getLogger(__name__)
router = APIRouter()


def _refuse(status: int, code: str, message: str):
    raise HTTPException(status_code=status, detail={"code": code, "message": message})


@router.post("/file-question")
def ask_about_file(
    question: str = Form(..., max_length=file_question.MAX_QUESTION),
    model: Optional[str] = Form(None, max_length=200),
    language: Optional[str] = Form(None, max_length=20),
    previous_question: str = Form("", max_length=file_question.MAX_QUESTION),
    previous_answer: str = Form("", max_length=20000),
    file: UploadFile = File(...),
    current_user: models.User = Depends(get_current_user),
):
    """The answer streams back as text. X-File-Whole: 0 when only parts of a long file went to the model;
    X-File-Warnings: what the checks of every document found (JSON, as in the answers of the chat)."""
    if not question.strip():
        _refuse(400, "no-question", "The question must not be empty")
    name = os.path.basename((file.filename or "").replace("\\", "/")) or "file"
    ext = file_question.extension(name)
    if ext not in file_question.EXTENSIONS:
        _refuse(400, "unsupported", "This kind of file is not supported here.")
    if (file.size or 0) > file_question.MAX_BYTES:
        _refuse(413, "too-large", "The file is larger than 100 MB.")
    if not file.size:
        _refuse(400, "empty", "The file is empty.")
    try:
        passages = file_question.read_passages(file.file, ext)
    except Exception as e:      # damaged, protected with a password, no text in it
        logger.info(f"file question: the file could not be read ({type(e).__name__})")
        _refuse(422, "unreadable", "No text could be read from this file.")
    text, whole = file_question.choose(passages, question)
    try:
        warnings = document_checks.findings([{"file": name, "text": "\n".join(passages)[:200_000]}])
    except Exception as e:
        logger.warning(f"file question: checks failed: {e}")
        warnings = []
    # always a model of this PC: the file goes to no online provider, and to no Ollama cloud model either (the panel
    # shows no model, and the account's model may be one the user picked in the chat that runs online)
    asked = _chat_model(SimpleNamespace(model=model, provider="ollama"), current_user.default_model)
    try:
        model_name, refused = local_or_default(asked), None
    except LLMBackendError as e:   # said in the answer, as the other errors of the model
        model_name, refused = asked, e
    answer_language = language_of(question) or language_name(language)
    text = source_weekdays.named(text, source_weekdays.answer_code(question, answer_language_code(question, language)))  # for a Persian answer; the file stays
    messages, rules = file_question.messages_for(text, whole, name, question, (previous_question, previous_answer),
                                                 answer_language)
    options = {"temperature": 0.2}
    if current_user.max_tokens is not None:
        options["num_predict"] = current_user.max_tokens

    def answer():
        clean = AnswerSanitizer(rules, answer_language)
        try:
            if refused is not None:
                raise refused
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
            logger.warning(f"file question not answered: {e}")
            yield "\n\n⚠️ The question could not be answered."

    return StreamingResponse(answer(), media_type="text/plain; charset=utf-8", headers={
        "X-File-Whole": "1" if whole else "0", "X-File-Warnings": json.dumps(warnings)})
