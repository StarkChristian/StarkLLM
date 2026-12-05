import os
import shutil
import tempfile
import traceback
import logging
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.db import models
from app.services import dictation
from app.services import vault
from app.services.voice_service import voice_service, mark_ai_generated, AI_MARK, available_voices, voice_for_language
from pydantic import BaseModel
from typing import Optional
from fastapi.responses import FileResponse

# Speech-to-text and text-to-speech use the CPU of this PC, so they need a logged-in user like every other data route.
router = APIRouter(dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)

class SynthesizeRequest(BaseModel):
    text: str
    voice: Optional[str] = None
    language: Optional[str] = None  # "fr": the voice for this language when no voice is named

def remove_file(path: str):
    try:
        if os.path.exists(path):
            os.unlink(path)
    except Exception as e:
        logger.error(f"Failed to delete temp file {path}: {e}")

@router.get("/voices")
def voices():
    """The voices that can be spoken here, each with the language it speaks."""
    return {"voices": available_voices()}


class AgainIn(BaseModel):
    id: str
    language: str


class DoneIn(BaseModel):
    id: str
    kept: bool = True


class LanguagesIn(BaseModel):
    languages: Optional[list] = None
    model: Optional[str] = None


class ProposalIn(BaseModel):
    language: str
    accept: bool
    ui_language: Optional[str] = None


_STATUS = {"too_large": 413, "unreadable": 422, "gone": 410, "no_model": 503}


def _listen(data, languages, recent=None, fixed=None, large=False):
    """dictation.listen with the errors a client can show: {"detail": "unreadable" | "too_large" | "no_model" | "failed"}."""
    try:
        model = dictation.large_model() if large else None
        result = dictation.listen(data, languages, recent, fixed=fixed, model=model)
        result["model"] = "large" if model is not None else "base"
        return result
    except dictation.DictationError as e:
        raise HTTPException(status_code=_STATUS.get(e.code, 422), detail=e.code)
    except Exception:
        logger.error("Voice transcription error:", exc_info=True)
        missing = voice_service._model is None  # the speech model itself could not be loaded (offline, blocked)
        raise HTTPException(status_code=503 if missing else 500, detail="no_model" if missing else "failed")


# not "async": the speech model works for seconds, and the engine must answer its other calls meanwhile
@router.post("/transcribe")
def transcribe(file: UploadFile = File(...), language: Optional[str] = Form(None), languages: Optional[str] = Form(None),
               ui_language: Optional[str] = Form(None), model: Optional[str] = Form(None),
               db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Dictation (services/dictation.py). The recording is read in memory, never written to disk.

    languages: "auto" (the user's languages as stored here) or codes like "de,fa"; ui_language: the language of the
    app, the user's only language until a choice was made. An app from before this change sends only `language`:
    that language is used as given, as before. The answer always has "text"; the other fields are new."""
    data = file.file.read(dictation.MAX_BYTES + 1)
    profile = dictation.read_profile(db, current_user.id)
    fixed = None
    if languages is None and dictation.code_of(language):
        fixed = dictation.code_of(language)
        mine = [fixed]
    else:
        sent = [] if (languages or "").strip().lower() in ("", "auto") else dictation.codes_of(languages)
        mine = sent or dictation.languages_of(profile, ui_language or language)
    large = (model if model in dictation.MODELS else profile["model"]) == "large"
    result = _listen(data, mine, profile["used"], fixed=fixed, large=large)
    if not result["empty"]:
        result["id"] = dictation.hold(current_user.id, data, result, mine, large)
        result["hold_seconds"] = dictation.HOLD_SECONDS
    return result


@router.post("/again")
def again(body: AgainIn, current_user: models.User = Depends(get_current_user)):
    """The same recording written down in another of the user's languages, while it is still in memory."""
    entry = dictation.held(current_user.id, body.id)
    if not entry or entry["audio"] is None:
        raise HTTPException(status_code=410, detail="gone")
    code = dictation.code_of(body.language)
    if not code or code not in entry["languages"] + [entry["language"]]:
        raise HTTPException(status_code=422, detail="language")
    result = _listen(entry["audio"], entry["languages"], fixed=code, large=entry["large"])
    if not result["empty"]:
        entry["outside"] = entry["outside"] and code == entry["language"]
        entry["language"] = code
    result["id"] = body.id
    return result


@router.post("/done")
def done(body: DoneIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The dictated text was sent (kept) or thrown away: the recording leaves memory now. A kept text counts for the
    user's languages; {"propose": "fa"} when a language the user did not name was now heard often enough."""
    entry = dictation.release(current_user.id, body.id)
    if not entry or not body.kept or not entry["language"]:
        return {"propose": None}
    profile = dictation.read_profile(db, current_user.id)
    propose = dictation.note_kept(profile, entry["language"], entry["outside"], entry["languages"])
    dictation.write_profile(db, current_user.id, profile)
    return {"propose": propose}


@router.get("/languages")
def get_languages(ui_language: Optional[str] = None, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    """"Languages I speak": the user's languages for dictation, what is proposed, and the speech models here."""
    return dictation.summary(dictation.read_profile(db, current_user.id), ui_language)


@router.put("/languages")
def put_languages(body: LanguagesIn, ui_language: Optional[str] = None, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    profile = dictation.read_profile(db, current_user.id)
    if body.languages is not None:
        chosen = dictation.codes_of([str(c) for c in body.languages])[:12]
        if not chosen:
            raise HTTPException(status_code=422, detail="language")
        profile["chosen"] = chosen
        profile["proposed"] = [c for c in profile["proposed"] if c not in chosen]
    if body.model is not None:
        if body.model not in dictation.MODELS or (body.model == "large" and not dictation.large_available()):
            raise HTTPException(status_code=422, detail="model")
        profile["model"] = body.model
    dictation.write_profile(db, current_user.id, profile)
    return dictation.summary(profile, ui_language)


@router.post("/languages/proposal")
def answer_proposal(body: ProposalIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Add a proposed language, or decline it (it is not proposed again)."""
    code = dictation.code_of(body.language)
    profile = dictation.read_profile(db, current_user.id)
    if not code or code not in profile["proposed"]:
        raise HTTPException(status_code=404, detail="language")
    dictation.answer_proposal(profile, code, body.accept, body.ui_language)
    dictation.write_profile(db, current_user.id, profile)
    return dictation.summary(profile, body.ui_language)


@router.delete("/languages")
def forget_languages(ui_language: Optional[str] = None, db: Session = Depends(get_db),
                     current_user: models.User = Depends(get_current_user)):
    """Forget everything about the user's languages: the choice, the counters, what was declined."""
    dictation.forget(db, current_user.id)
    return dictation.summary(dictation.read_profile(db, current_user.id), ui_language)

@router.post("/synthesize")
def synthesize(req: SynthesizeRequest, background_tasks: BackgroundTasks):
    fd, temp_audio_path = tempfile.mkstemp(suffix=".wav", dir=vault.temp_dir())
    os.close(fd)
    try:
        voice_service.synthesize(req.text, temp_audio_path, req.voice or (voice_for_language(req.language) if req.language else None))
        mark_ai_generated(temp_audio_path)
        background_tasks.add_task(remove_file, temp_audio_path)
        return FileResponse(temp_audio_path, media_type="audio/wav", filename="tts.wav",
                            headers={"X-AI-Generated": AI_MARK})
    except Exception as e:
        logger.error("Voice synthesis error:", exc_info=True)
        # Clean up temp file on error
        if os.path.exists(temp_audio_path):
            os.unlink(temp_audio_path)
        raise HTTPException(status_code=500, detail=str(e))

