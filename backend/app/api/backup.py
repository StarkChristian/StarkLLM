"""Encrypted backup and restore (B7). See services/backup_service.py for the file format and the restore test.

Passphrases arrive in the request body over the local connection and are never stored or logged."""
import gc
import logging
import os
import re
import secrets
import shutil
import threading
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from app.core.user_error import UserError
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.api.system import require_admin
from app.core import netguard
from app.core.config import settings
from app.core.index_space import StoreBusy
from app.core.protection import protection
from app.db import models
from app.services import backup_service as backups
from app.services import protection_migration as migration
from app.services import vault

router = APIRouter()
logger = logging.getLogger(__name__)

STATUS_FOR_CODE = {"wrong_passphrase": 403, "weak_passphrase": 400, "not_a_backup": 400, "damaged": 400,
                   "mismatch": 400, "newer_version": 400, "busy": 409, "index_busy": 409, "index_not_whole": 409, "locked": 423, "locked_files": 409, "migration": 500,
                   "unreadable": 400, "restore_pending": 409, "restore_incomplete": 409}


def _fail(e: backups.BackupError):
    raise HTTPException(status_code=STATUS_FOR_CODE.get(e.code, 400), detail={"code": e.code, "message": e.message})


def _backup_dir() -> str:
    path = os.path.join(vault.temp_dir(), "backups")
    os.makedirs(path, exist_ok=True)
    return path


class CreateRequest(BaseModel):
    passphrase: str


@router.post("/create")
def create(req: CreateRequest, current_user: models.User = Depends(require_admin)):
    """Make an encrypted backup, test it (restore into a temporary folder and compare), and keep it ready to download."""
    from app.services.rag_service import rag_service
    token = secrets.token_hex(16)
    path = os.path.join(_backup_dir(), token + backups.EXTENSION)
    try:
        secure = None
        if protection.vector_mode() == "secure":
            from app.services.secure_index import secure_client
            secure = secure_client()
        report = backups.create_and_test(path, req.passphrase, chroma_client=rag_service.chroma_client, secure_client=secure,
                                         app_version=settings.VERSION, busy_check=lambda: migration._busy_documents(
                                             migration.default_targets()))
    except (backups.BackupError, StoreBusy) as e:
        _fail(e)
    return {"id": token, "filename": "starkllm-" + datetime.now().strftime("%Y-%m-%d_%H-%M")
            + ("-no-index" if report.get("index_left_out") else "") + backups.EXTENSION,    # desktop/backup-schedule.js reads it
            "report": report}


@router.get("/download/{token}")
def download(token: str, background: BackgroundTasks, filename: Optional[str] = None, keep: bool = False,
             current_user: models.User = Depends(require_admin)):
    """The file, once. keep: it stays until DELETE, so that a failed saving (full drive, stick pulled out) can be repeated."""
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        raise HTTPException(status_code=404, detail="No such backup.")
    path = os.path.join(_backup_dir(), token + backups.EXTENSION)
    if not os.path.exists(path):
        raise UserError("backup_gone", status_code=404, detail="The backup is no longer here. Make a new one.")
    if not keep:
        background.add_task(lambda: os.path.exists(path) and os.remove(path))
    name = re.sub(r"[^A-Za-z0-9._-]", "_", filename or "starkllm" + backups.EXTENSION)
    return FileResponse(path, media_type="application/octet-stream", filename=name, background=background)


@router.delete("/download/{token}")
def forget(token: str, current_user: models.User = Depends(require_admin)):
    """The backup was saved (download with keep): the engine's own copy goes."""
    if re.fullmatch(r"[0-9a-f]{32}", token):
        path = os.path.join(_backup_dir(), token + backups.EXTENSION)
        if os.path.exists(path):
            os.remove(path)
    return {"ok": True}


def _save_upload(file: UploadFile) -> str:
    folder = os.path.join(_backup_dir(), "uploads")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, secrets.token_hex(8) + backups.EXTENSION)
    with open(path, "wb") as out:
        shutil.copyfileobj(file.file, out)
    return path


@router.post("/verify")
def verify(file: UploadFile = File(...), passphrase: str = Form(...), current_user: models.User = Depends(require_admin)):
    """Restore test of an existing backup file: unpack into a temporary folder and compare. Changes nothing."""
    path = _save_upload(file)
    try:
        return backups.restore_test(path, passphrase)
    except backups.BackupError as e:
        _fail(e)
    finally:
        os.remove(path)


def _release_live_state():
    """Let go of the files that a restore replaces."""
    from app.db.session import engine
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    from app.services import secure_index
    engine.dispose()
    secure_index.release()
    rag_service.chroma_client = memory_service.chroma_client = memory_service.memory_collection = None
    gc.collect()
    # the stores in the data folder: _reopen_live_state opens the restored one again (others are left alone)
    backups.close_vector_stores(backups.default_paths().root)


def _reopen_live_state(data_key_b64: Optional[str]):
    import base64
    from app.core.chroma_store import open_chroma
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    # Somebody else (a background thread, another request) may have opened the old files again while they were replaced.
    # On macOS and Linux the replacement succeeds all the same, and such a connection stays on the replaced file: what is
    # read from it is old, and what is written through it is lost. So nothing opened before this point is used again.
    from app.db.session import engine as live_engine
    from app.services import secure_index
    live_engine.dispose()
    secure_index.release()
    protection._state_cache = None
    protection.clear_key()
    if data_key_b64:
        protection.set_key(base64.b64decode(data_key_b64))
    failed = None
    if os.path.exists(backups.default_paths().database):
        # a backup of an older version has an older database: add what this version needs, as at every start
        from app.db.schema import SchemaFailed, ensure_schema
        from app.db.session import engine
        try:
            ensure_schema(engine)
            try:                                              # as at every start (main.py)
                from sqlalchemy.orm import Session
                from app.db.models import fill_missing_days
                with Session(engine) as db:
                    fill_missing_days(db)
            except Exception as e:
                logger.warning("Could not fill the day of documents without one: %s", e)
        except SchemaFailed as e:
            logger.error("Restore: %s", e)
            failed = e
    client = open_chroma(settings.CHROMA_PERSIST_DIRECTORY)
    rag_service.chroma_client = memory_service.chroma_client = client
    memory_service.refresh()
    if failed:
        raise HTTPException(status_code=500, detail="The database could not be brought to this version. Restart StarkLLM.")


def _read_documents() -> None:
    """After the restore of a backup without the search index into the running engine, in the background: what the next start would do."""
    from app.api.documents import resume_interrupted_indexing
    from app.db.session import SessionLocal
    from app.services.kb_service import kb_service
    resume_interrupted_indexing()
    with SessionLocal() as db:
        kb_service.index_pending_documents(db)


@router.post("/restore")
def restore(file: UploadFile = File(...), passphrase: str = Form(...), current_user: models.User = Depends(require_admin)):
    """Test the backup, then put it in place. A backup that fails the test is refused and nothing changes.
    The current data is kept in data/restore-undo until the user discards it."""
    path = _save_upload(file)
    try:
        report = backups.stage_restore(path, passphrase)
    except backups.BackupError as e:
        _fail(e)
    finally:
        os.remove(path)
    staged_key = backups.staged_data_key()
    backups.waiting_key = staged_key
    _release_live_state()
    applied, failed = None, None
    try:
        applied = backups.apply_pending_restore()
    except Exception as e:
        if getattr(e, "code", "") not in ("locked_files", "restore_incomplete"):     # both: the next start finishes it
            failed = e
    try:
        _reopen_live_state(applied.get("data_key") if applied else None)
    except Exception as e:
        if failed is None:
            raise
        logger.error("Restore: the data could not be opened again: %s", e)   # what went wrong first is told
    if failed is not None:
        raise failed
    if applied is None:
        return {"restored": False, "pending": True, "report": report, "data_key": staged_key,
                "message": "Close StarkLLM completely and open it again to finish the restore."}
    if report.get("index_left_out"):                              # a backup without the search index: it is built again now
        threading.Thread(target=_read_documents, name="read-documents-again", daemon=True).start()
    return {"restored": True, "pending": False, "report": report, "data_key": staged_key,
            "protected": protection.enabled}


@router.get("/status")
def status(current_user: models.User = Depends(require_admin)):
    paths = backups.default_paths()
    return {"key_waiting": backups.waiting_key is not None, "pending_restore": backups.pending_restore(paths), "undo_available": os.path.isdir(paths.undo) and not backups.pending_restore(paths)}


@router.post("/restored-key")
def restored_key(current_user: models.User = Depends(require_admin)):
    """The key of a restore whose answer did not arrive; the desktop app stores it like the one in the answer."""
    if netguard.is_phone_request():
        raise HTTPException(status_code=403, detail="This can only be done in the StarkLLM window on this PC.")
    if backups.waiting_key is None:
        raise HTTPException(status_code=404, detail="No key is waiting.")
    return {"data_key": backups.waiting_key}


@router.post("/key-stored")
def key_stored(current_user: models.User = Depends(require_admin)):
    """The desktop app has stored the key: the engine forgets it here (it keeps working with it)."""
    backups.key_arrived()
    return {"ok": True}


@router.post("/discard-undo")
def discard_undo(current_user: models.User = Depends(require_admin)):
    """Delete the copy of the data that a restore replaced (after the user checked the restored data)."""
    try:
        return {"removed": backups.discard_undo()}
    except backups.BackupError as e:
        _fail(e)
