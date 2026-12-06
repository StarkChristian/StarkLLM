"""The document bank (services/docbank_store.py): the page's own interface, and nothing else's.

Only the signed-in account in the app's own window may come here. A paired phone's session is refused (the phone
wallet is a later step with its own permission per phone), the interface for other programs and the tool servers have
no route to it, and the chat never reads it. Reading and changing documents needs an open bank session
(`X-Docbank-Session`, from `POST /open`); with the lock "confirmation by this PC" that session is only given for a
ticket the desktop app made after Windows confirmed the user.

A file is shown from memory and never written readable to disk by the engine; a readable copy outside the bank is
made only by `export`, one file at a time, after the user said yes to the warning.
"""
import json
import logging
import os
import shutil
import tempfile
from typing import List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, UploadFile
from fastapi.responses import Response
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import PHONE_KIND, get_current_user, oauth2_scheme
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.db.session import get_db
from app.services import docbank_kinds as kinds
from app.services import docbank_store as store

router = APIRouter()
logger = logging.getLogger(__name__)

NO_STORE = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"}


def bank_user(token: str = Depends(oauth2_scheme), current_user: models.User = Depends(get_current_user)) -> models.User:
    """The account, signed in on this PC itself. A phone's session never opens the bank."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except JWTError:
        raise HTTPException(status_code=401, detail="Could not validate credentials")
    if payload.get("kind") == PHONE_KIND:
        raise HTTPException(status_code=403, detail="The document bank is not available from a phone.")
    return current_user


def _ready():
    """Protection is on (423 from the app-wide handler while the app is locked)."""
    if not store.available():
        raise HTTPException(status_code=409, detail={"code": "protection_off",
                                                     "message": "Turn on protection first: the document bank only stores protected data."})
    protection.sub_key(store.KEY_PURPOSE)


def open_bank(x_docbank_session: Optional[str] = Header(None), user: models.User = Depends(bank_user)) -> models.User:
    _ready()
    if not store.session_open(user.id, x_docbank_session):
        raise HTTPException(status_code=423, detail={"code": "docbank_locked", "message": "The document bank is locked."})
    return user


def _bad(e: store.BankError):
    return HTTPException(status_code=400, detail={"code": e.code, "field": e.field})


# --- state, kinds, settings ------------------------------------------------------------------------------------------

@router.get("/status")
def status(x_docbank_session: Optional[str] = Header(None), db: Session = Depends(get_db),
           user: models.User = Depends(bank_user)):
    """What the page needs before the bank is open. The reminders name a kind and a number of days, nothing more."""
    ready = store.available() and not protection.locked
    return {"protection": {"enabled": protection.enabled, "locked": protection.locked},
            "available": ready,
            "open": ready and store.session_open(user.id, x_docbank_session, touch=False),
            "count": store.count(db, user.id),
            "reminders": store.reminders(db, user.id) if ready else [],
            **store.get_settings(db, user.id)}


@router.get("/kinds")
def kind_list(lang: str = Query("en"), db: Session = Depends(get_db), user: models.User = Depends(bank_user)):
    return {"packs": kinds.catalogue(lang, store.get_settings(db, user.id)["packs"])}


class SettingsRequest(BaseModel):
    lock_mode: Optional[str] = None
    packs: Optional[List[str]] = None
    mute_kind: Optional[str] = None
    unmute_kind: Optional[str] = None


@router.put("/settings")
def put_settings(req: SettingsRequest, x_docbank_session: Optional[str] = Header(None), db: Session = Depends(get_db),
                 user: models.User = Depends(bank_user)):
    """The lock can be chosen freely the first time; after that only while the bank is open (so nobody who finds the
    app open makes the lock weaker without passing it)."""
    try:
        if req.lock_mode is not None:
            current = store.get_settings(db, user.id)["lock_mode"]
            if current and current != req.lock_mode and not store.session_open(user.id, x_docbank_session):
                raise HTTPException(status_code=423, detail={"code": "docbank_locked", "message": "Open the document bank first."})
            store.set_lock_mode(db, user.id, req.lock_mode)
        if req.packs is not None:
            store.set_packs(db, user.id, req.packs)
        if req.mute_kind:
            store.set_muted(db, user.id, req.mute_kind, True)
        if req.unmute_kind:
            store.set_muted(db, user.id, req.unmute_kind, False)
    except store.BankError as e:
        raise _bad(e)
    return store.get_settings(db, user.id)


# --- opening and closing ---------------------------------------------------------------------------------------------

class OpenRequest(BaseModel):
    ticket: Optional[str] = None


@router.post("/open")
def open_(req: OpenRequest, db: Session = Depends(get_db), user: models.User = Depends(bank_user)):
    _ready()
    mode = store.get_settings(db, user.id)["lock_mode"]
    if mode == "device":
        # only a confirmation by this PC opens it; without one the user chooses the protection of the app as the lock
        if store.ticket_method(req.ticket or "") != "device":
            raise HTTPException(status_code=403, detail={"code": "confirmation_needed",
                                                         "message": "Confirm with this PC to open the document bank."})
    return {"session": store.open_session(user.id), "idle_seconds": store.IDLE_SECONDS}


@router.post("/lock")
def lock(user: models.User = Depends(bank_user)):
    store.close_sessions(user.id)
    return {"open": False}


# --- recognising a kind ----------------------------------------------------------------------------------------------

def _text_of(name: str, data: bytes) -> str:
    """The text of a file the user chose, read on this PC: the text layer of a PDF, else OCR. A PDF needs a real file
    for the reader; that scratch copy lives in the engine's temporary folder for the length of this call."""
    from app.services import vault
    from app.services.ocr_service import ocr_service
    mime = store.file_type(name)
    try:
        if mime == "application/pdf":
            from app.services import pdf_reader
            folder = tempfile.mkdtemp(dir=vault.temp_dir())
            try:
                path = os.path.join(folder, "document.pdf")
                with open(path, "wb") as f:
                    f.write(data)
                parts = []
                with pdf_reader.open(path) as doc:
                    for number in range(min(len(doc), 3)):
                        page = doc[number]
                        text = (page.text() or "").strip()
                        if len(text) < 40 and ocr_service.available:
                            text = ocr_service.read_image(page.image(200)).text
                        parts.append(text)
                return "\n".join(parts)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
        if mime and ocr_service.available:
            import io
            from PIL import Image
            with Image.open(io.BytesIO(data)) as img:
                return ocr_service.read_image(img.convert("RGB")).text
    except Exception as e:
        logger.info("document bank: the file could not be read as text (%s)", type(e).__name__)
    return ""


def _suggestion(text: str, settings_: dict, respect_muted: bool, lang: str = "en") -> dict:
    hit = kinds.recognise(text, settings_["packs"], settings_["muted_kinds"] if respect_muted else None)
    if not hit:
        return {"kind": None}
    names = kinds.kind(hit["kind"])["names"]
    return {**hit, "name": names.get(lang) or names["en"]}


@router.post("/recognise")
def recognise(file: UploadFile = File(...), lang: str = Query("en"), db: Session = Depends(get_db),
              user: models.User = Depends(open_bank)):
    """For "add a file or photo": which kind this looks like and what the app could read. Stores nothing."""
    data = file.file.read(store.MAX_FILE_BYTES + 1)
    if len(data) > store.MAX_FILE_BYTES:
        raise _bad(store.BankError("file_too_large"))
    if not store.file_type(file.filename or ""):
        raise _bad(store.BankError("file_type"))
    return _suggestion(_text_of(file.filename or "", data), store.get_settings(db, user.id), respect_muted=False, lang=lang)


class WorkspaceDocument(BaseModel):
    workspace_id: int
    document_id: int


def _workspace_document(db, user, ref: WorkspaceDocument):
    from app.services.household import ws_visible
    ws = db.query(models.Workspace).filter(models.Workspace.id == ref.workspace_id, ws_visible(user.id)).first()
    doc = ws and db.query(models.Document).filter(models.Document.id == ref.document_id,
                                                  models.Document.workspace_id == ref.workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


def _workspace_text(user, ref: WorkspaceDocument, doc) -> str:
    from app.api.documents import _indexed_pages
    pages = _indexed_pages(ref.workspace_id, user.id, doc.filepath)
    return "\n".join(pages[p] for p in sorted(pages))


@router.post("/suggest")
def suggest(ref: WorkspaceDocument, lang: str = Query("en"), db: Session = Depends(get_db),
            user: models.User = Depends(bank_user)):
    """After a document was added to a workspace: does it look like a kind for the bank? Answers only when the app is
    sure and the user did not say "do not ask again for this kind". Reads the workspace document; touches no bank
    document and stores nothing."""
    if not store.available() or protection.locked:
        return {"kind": None}
    doc = _workspace_document(db, user, ref)
    if store.file_type(doc.filename or "") is None:
        return {"kind": None}
    return _suggestion(_workspace_text(user, ref, doc), store.get_settings(db, user.id), respect_muted=True, lang=lang)


# --- documents -------------------------------------------------------------------------------------------------------

def _meta(raw: str) -> dict:
    try:
        meta = json.loads(raw)
    except ValueError:
        meta = None
    if not isinstance(meta, dict):
        raise _bad(store.BankError("bad_request"))
    return meta


@router.get("/documents")
def documents(db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    return Response(content=json.dumps({"documents": store.list_documents(db, user.id)}), media_type="application/json",
                    headers=NO_STORE)


@router.post("/documents")
def add(meta: str = Form(...), files: List[UploadFile] = File(...), db: Session = Depends(get_db),
        user: models.User = Depends(open_bank)):
    """Add a document with its file(s) after the user checked the kind and the fields."""
    loaded = []
    for f in files[:store.MAX_FILES + 1]:
        data = f.file.read(store.MAX_FILE_BYTES + 1)
        loaded.append((f.filename or "document", data))
    try:
        store.clean_meta(_meta(meta))           # a wrong field is reported before the files are read as text
        text = _text_of(*loaded[0]) if loaded and store.file_type(loaded[0][0]) and len(loaded[0][1]) <= store.MAX_FILE_BYTES else ""
        return store.add_document(db, user.id, _meta(meta), loaded, text)
    except store.BankError as e:
        raise _bad(e)


class FromWorkspace(BaseModel):
    workspace_id: int
    document_id: int
    meta: dict


@router.post("/documents/from-workspace")
def add_from_workspace(req: FromWorkspace, db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    """"Yes, keep it in the bank" for a document that was added to a workspace: a copy goes into the bank. The
    workspace document stays as it is (the page offers to remove it there)."""
    from app.services import vault
    ref = WorkspaceDocument(workspace_id=req.workspace_id, document_id=req.document_id)
    doc = _workspace_document(db, user, ref)
    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="Document not found")
    if vault.size(doc.filepath) > store.MAX_FILE_BYTES:
        raise _bad(store.BankError("file_too_large"))
    try:
        return store.add_document(db, user.id, req.meta, [(doc.filename or "document", vault.read_bytes(doc.filepath))],
                                  _workspace_text(user, ref, doc))
    except store.BankError as e:
        raise _bad(e)


@router.get("/documents/{document_id}")
def one(document_id: int, db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    doc = store.get_document(db, user.id, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return Response(content=json.dumps(doc), media_type="application/json", headers=NO_STORE)


class MetaRequest(BaseModel):
    meta: dict


@router.put("/documents/{document_id}")
def change(document_id: int, req: MetaRequest, db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    try:
        doc = store.update_document(db, user.id, document_id, req.meta)
    except store.BankError as e:
        raise _bad(e)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc


@router.delete("/documents/{document_id}")
def remove(document_id: int, db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    if not store.delete_document(db, user.id, document_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True}


@router.get("/documents/{document_id}/files/{file_id}")
def view(document_id: int, file_id: int, db: Session = Depends(get_db), user: models.User = Depends(open_bank)):
    """The file, to be shown inside the bank page. Not a download: it is never offered as a file to save."""
    f = store.read_file(db, user.id, document_id, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    return Response(content=f["data"], media_type=f["type"], headers={**NO_STORE, "Content-Disposition": "inline"})


class ExportRequest(BaseModel):
    acknowledged: bool = False


@router.post("/documents/{document_id}/files/{file_id}/export")
def export(document_id: int, file_id: int, req: ExportRequest, db: Session = Depends(get_db),
           user: models.User = Depends(open_bank)):
    """One file, on purpose: the user read that the copy outside the bank is not protected, and said yes."""
    if req.acknowledged is not True:
        raise HTTPException(status_code=400, detail={"code": "not_acknowledged",
                                                     "message": "An export needs the user's yes to the warning."})
    f = store.read_file(db, user.id, document_id, file_id)
    if not f:
        raise HTTPException(status_code=404, detail="File not found")
    logger.info("document bank: one file exported by the user")
    return Response(content=f["data"], media_type=f["type"], headers={
        **NO_STORE, "Content-Disposition": f"attachment; filename*=UTF-8''{quote(f['name'])}"})
