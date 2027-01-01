import os
import tempfile
import logging
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.api.auth import get_current_user
from app.db.session import get_db
from app.db import models
from app.services import dictation, dictation_names, speech_engine, speech_models
from app.services.dictation_candidates import candidates
from app.core import netguard
from app.services import vault
from app.services.voice_service import voice_service, mark_ai_generated, AI_MARK, available_voices, voice_for_language, NoVoice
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
        logger.error(f"Failed to delete a temporary file: {e}")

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
    asked: Optional[bool] = None    # the question "Which languages do you speak?" was skipped: it is not asked again


class ProposalIn(BaseModel):
    language: str
    accept: bool
    ui_language: Optional[str] = None


_STATUS = {"too_large": 413, "unreadable": 422, "gone": 410, "no_model": 503}


# how far the dictation of an account is: {"stage": loading | writing, "done": seconds written, "seconds": all}
_progress: dict = {}


def _speech_model(name: str):
    return voice_service.model if name == "base" else speech_models.get(name)


def _listen(user_id, data, languages, recent=None, fixed=None, name="base", names=""):
    """dictation.listen with the errors a client can show: {"detail": "unreadable" | "too_large" | "no_model" | "failed"}."""
    missing = False

    def model():
        nonlocal missing
        try:
            return _speech_model(name)
        except Exception:
            missing = True      # the speech model itself could not be loaded (offline, blocked)
            raise

    def tell(stage, done, seconds):
        _progress[user_id] = {"stage": stage, "done": round(done, 1), "seconds": round(seconds, 1)}
    try:
        if name == speech_engine.ENGINE:
            try:      # TinyASR with the pack of the language (2.11); when it cannot write this one, whisper as before
                result = speech_engine.listen(data, languages, recent, fixed=fixed, names=names, tell=tell)
                result["model"] = name
                return result
            except speech_engine.NoPack as e:
                logger.info("Dictation: TinyASR not used (%s)", e)
                name = speech_models.pick("auto", languages)
        result = dictation.listen(data, languages, recent, fixed=fixed, model=model, names=names, tell=tell)
        result["model"] = name
        result["pack_offer"] = speech_engine.offer(result.get("language"))
        return result
    except dictation.DictationError as e:
        raise HTTPException(status_code=_STATUS.get(e.code, 422), detail=e.code)
    except Exception:
        logger.error("Voice transcription error:", exc_info=True)
        raise HTTPException(status_code=503 if missing else 500, detail="no_model" if missing else "failed")
    finally:
        _progress.pop(user_id, None)


# not "async": the speech model works for seconds, and the engine must answer its other calls meanwhile
@router.post("/transcribe")
def transcribe(file: UploadFile = File(...), language: Optional[str] = Form(None), languages: Optional[str] = Form(None),
               ui_language: Optional[str] = Form(None), phone_languages: Optional[str] = Form(None), model: Optional[str] = Form(None), workspace_id: Optional[int] = Form(None),
               db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Dictation (services/dictation.py). The recording is read in memory, never written to disk.

    languages: "auto" (the user's languages as stored here) or codes like "de,fa"; ui_language: the language of the
    app; phone_languages: the languages set on the phone, "fa,de,en" (both count until a choice was made,
    dictation_candidates.py). An app from before this change sends only `language`:
    that language is used as given, as before. workspace_id: the open workspace; its names help the speech model
    (dictation_names.py). The answer always has "text"; the other fields are new."""
    data = file.file.read(dictation.MAX_BYTES + 1)
    profile = dictation.read_profile(db, current_user.id)
    fixed = None
    if languages is None and dictation.code_of(language):
        fixed = dictation.code_of(language)
        mine = [fixed]
    else:
        sent = [] if (languages or "").strip().lower() in ("", "auto") else dictation.codes_of(languages)
        mine = sent or candidates(db, current_user.id, profile, ui_language or language, phone_languages)
    choice = model if model in dictation.MODELS else profile["model"]
    name = speech_engine.pick(choice, mine, fixed)
    names = dictation_names.hint(dictation_names.workspace_names(db, current_user.id, workspace_id))
    result = _listen(current_user.id, data, mine, profile["used"], fixed=fixed, name=name, names=names)
    if not result["empty"]:
        result["id"] = dictation.hold(current_user.id, data, result, mine, name, names=names)
        result["hold_seconds"] = dictation.HOLD_SECONDS
        # better speech models for this PC and these languages, with their size: the app asks, nothing is fetched by itself
        result["offers"] = speech_models.offers(choice, mine)
    return result


@router.post("/prepare")
def prepare(ui_language: Optional[str] = None, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """The microphone button was pressed: the speech model is loaded while the user still speaks."""
    profile = dictation.read_profile(db, current_user.id)
    mine = candidates(db, current_user.id, profile, ui_language)
    name = speech_engine.pick(profile["model"], mine)
    if name == speech_engine.ENGINE:
        return {"model": name, "state": speech_engine.prepare(mine), "here": True, "size_mb": 0,
                "download": speech_models.downloading()}
    state = "ready" if name == "base" and voice_service._model is not None else speech_models.prepare(name)
    return {"model": name, "state": state, "here": state == "ready" or speech_models.here(name), "size_mb": speech_models.CATALOG[name]["size_mb"],
            "download": speech_models.downloading()}


@router.get("/progress")
def progress(current_user: models.User = Depends(get_current_user)):
    """How far the dictation of this account is, and a download of a speech model."""
    return {"dictation": _progress.get(current_user.id), "download": speech_models.downloading()}


class ModelIn(BaseModel):
    model: str


@router.post("/model/download")
def download_model(body: ModelIn, current_user: models.User = Depends(get_current_user)):
    """Fetch a speech model, because the user said yes to its size. `GET /progress` follows it."""
    if body.model not in speech_models.CATALOG or not speech_models.whisper_name(body.model):
        raise HTTPException(status_code=422, detail="model")
    if netguard.is_offline():
        raise HTTPException(status_code=409, detail="offline")
    return {"download": speech_models.download(body.model)}


@router.post("/again")
def again(body: AgainIn, current_user: models.User = Depends(get_current_user)):
    """The same recording written down in another of the user's languages, while it is still in memory."""
    entry = dictation.held(current_user.id, body.id)
    if not entry or entry["audio"] is None:
        raise HTTPException(status_code=410, detail="gone")
    code = dictation.code_of(body.language)
    if not code or code not in entry["languages"] + [entry["language"]]:
        raise HTTPException(status_code=422, detail="language")
    result = _listen(current_user.id, entry["audio"], entry["languages"], fixed=code, name=entry["model"], names=entry["names"])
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


def _languages(db, user_id, ui_language) -> dict:
    profile = dictation.read_profile(db, user_id)
    return dictation.summary(profile, candidates(db, user_id, profile, ui_language))


@router.get("/languages")
def get_languages(ui_language: Optional[str] = None, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    """"Languages I speak": the user's languages for dictation, what is proposed, and the speech models here."""
    return _languages(db, current_user.id, ui_language)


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
    if body.languages is not None or body.asked:
        profile["asked"] = True
    if body.model is not None:
        if body.model not in dictation.MODELS or (body.model in speech_models.CATALOG and body.model != "base" and not speech_models.here(body.model)):
            raise HTTPException(status_code=422, detail="model")
        profile["model"] = body.model
    dictation.write_profile(db, current_user.id, profile)
    return _languages(db, current_user.id, ui_language)


@router.post("/languages/proposal")
def answer_proposal(body: ProposalIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Add a proposed language, or decline it (it is not proposed again)."""
    code = dictation.code_of(body.language)
    profile = dictation.read_profile(db, current_user.id)
    if not code or code not in profile["proposed"]:
        raise HTTPException(status_code=404, detail="language")
    dictation.answer_proposal(profile, code, body.accept, candidates(db, current_user.id, profile, body.ui_language))
    dictation.write_profile(db, current_user.id, profile)
    return _languages(db, current_user.id, body.ui_language)


@router.delete("/languages")
def forget_languages(ui_language: Optional[str] = None, db: Session = Depends(get_db),
                     current_user: models.User = Depends(get_current_user)):
    """Forget everything about the user's languages: the choice, the counters, what was declined. Only that
    the question was asked stays: it comes once."""
    asked = dictation.read_profile(db, current_user.id)["asked"]
    dictation.forget(db, current_user.id)
    if asked:
        dictation.write_profile(db, current_user.id, {**dictation.read_profile(db, current_user.id), "asked": True})
    return _languages(db, current_user.id, ui_language)

@router.post("/synthesize")
def synthesize(req: SynthesizeRequest, background_tasks: BackgroundTasks):
    fd, temp_audio_path = tempfile.mkstemp(suffix=".wav", dir=vault.temp_dir())
    os.close(fd)
    try:
        voice = req.voice or (voice_for_language(req.language) if req.language else None)
        if req.language and not voice:
            raise NoVoice("There is no voice for this language on this computer.")
        voice_service.synthesize(req.text, temp_audio_path, voice)
        mark_ai_generated(temp_audio_path)
        background_tasks.add_task(remove_file, temp_audio_path)
        return FileResponse(temp_audio_path, media_type="audio/wav", filename="tts.wav",
                            headers={"X-AI-Generated": AI_MARK})
    except NoVoice as e:
        os.unlink(temp_audio_path)
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Voice synthesis error:", exc_info=True)
        # Clean up temp file on error
        if os.path.exists(temp_audio_path):
            os.unlink(temp_audio_path)
        raise HTTPException(status_code=500, detail=str(e))

