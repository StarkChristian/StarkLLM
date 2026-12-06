"""The document bank: a small, separate, always-encrypted archive for lasting personal documents (passport, tax
number, payslips, contracts).

What makes it different from the documents of a workspace:

* Nothing of it is ever put into a search index, a chat, a memory or a summary. This module is not imported by the
  chat, the search, the interface for other programs or the tool servers, and a test keeps it that way.
* Everything is stored encrypted, the fields as well as the files, with a key of its own derived from the PC's data
  key (`protection.sub_key("docbank")`), in tables of its own. The bank therefore only works while protection is on;
  without the key nothing can be read or written. The tables are part of the database, so the encrypted backup
  carries the bank with it, still encrypted.
* It belongs to one account. A shared household workspace never shows it.
* It is opened on purpose: a bank session is asked for, lasts while it is used and ends after five idle minutes.
  With the lock "Windows confirmation", a session is only given for a ticket the desktop app made after Windows
  confirmed the user.

A row holds nothing readable: the kind, the title, the fields and the file names are one sealed value.
"""
import hashlib
import hmac
import io
import json
import logging
import secrets
import threading
import time
from datetime import date, datetime
from typing import Dict, List, Optional

from app.core import crypto
from app.core.config import settings
from app.core.protection import protection, on_forget
from app.db import models
from app.services import docbank_kinds as kinds

logger = logging.getLogger(__name__)

KEY_PURPOSE = "docbank"
MAX_FILE_BYTES = 25 * 1024 * 1024
MAX_FILES = 6
MAX_TEXT_CHARS = 60_000
MAX_TITLE_CHARS = 160
FILE_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
              "webp": "image/webp", "tif": "image/tiff", "tiff": "image/tiff"}
OWNERS = ("me", "partner", "child", "other")
LOCK_MODES = ("app", "device")
IDLE_SECONDS = 5 * 60
TICKET_SECONDS = 60
TICKET_CONTEXT = b"starkllm-docbank-open"
_FALLBACK_SECRET_PREFIX = "starkllm_research_beta_secure_fallback_key"


class BankUnavailable(Exception):
    """Protection is off: the bank does not store anything unprotected."""


class BankLocked(Exception):
    """No open bank session."""


class BankError(ValueError):
    """A request that cannot be stored; `code` is stable (the page translates it), `field` names the field."""

    def __init__(self, code: str, field: str = ""):
        super().__init__(code)
        self.code, self.field = code, field


# --- key and sealing ---------------------------------------------------------------------------------------------------

def available() -> bool:
    return protection.enabled


def _key() -> bytes:
    if not protection.enabled:
        raise BankUnavailable("Turn on protection first: the document bank only stores protected data.")
    return protection.sub_key(KEY_PURPOSE)           # raises ProtectionLocked while the app is locked


def _seal(value: dict, context: str) -> str:
    return crypto.encrypt_text(_key(), json.dumps(value, ensure_ascii=False, separators=(",", ":")), context)


def _open(token: str, context: str) -> dict:
    return json.loads(crypto.decrypt_text(_key(), token, context))


def _doc_context(user_id: int) -> str:
    return f"docbank_documents.sealed:{user_id}"


def _file_context(user_id: int) -> str:
    return f"docbank_files.sealed:{user_id}"


def _seal_bytes(data: bytes) -> bytes:
    key, out = _key(), io.BytesIO()
    writer = crypto.StreamWriter(out, key, crypto.file_header(key))
    writer.write(data)
    writer.close()
    return out.getvalue()


def _open_bytes(blob: bytes) -> bytes:
    return b"".join(crypto.read_stream(io.BytesIO(blob), _key(), crypto.FILE_HEADER_LEN))


# --- opening the bank --------------------------------------------------------------------------------------------------

_SESSIONS: Dict[str, dict] = {}       # session -> {"user": id, "seen": monotonic seconds}; in memory only
_USED_NONCES: Dict[str, float] = {}
_LOCK = threading.Lock()


def ticket_key(secret: str) -> str:
    return hmac.new(secret.encode(), TICKET_CONTEXT, hashlib.sha256).hexdigest()


def make_ticket(secret: str, method: str, now: Optional[float] = None, nonce: Optional[str] = None) -> str:
    """What the desktop app makes after Windows confirmed the user (the same code is in desktop/docbank-lock.js)."""
    body = f"{int(now if now is not None else time.time())}.{nonce or secrets.token_hex(12)}.{method}"
    return body + "." + hmac.new(ticket_key(secret).encode(), body.encode(), hashlib.sha256).hexdigest()


def ticket_method(ticket: str, now: Optional[float] = None) -> Optional[str]:
    """The method a valid ticket names ("device": Windows confirmed the user; "none": this PC has no such
    confirmation, the desktop app says so). None for a ticket that is forged, old or used before."""
    secret = settings.SECRET_KEY
    if secret.startswith(_FALLBACK_SECRET_PREFIX):       # a key anybody can compute proves nothing
        return None
    parts = (ticket or "").split(".")
    if len(parts) != 4 or parts[2] not in ("device", "none"):
        return None
    stamp, nonce, method, sig = parts
    expected = hmac.new(ticket_key(secret).encode(), f"{stamp}.{nonce}.{method}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig.encode(), expected.encode()):
        return None
    now = now if now is not None else time.time()
    try:
        if abs(now - int(stamp)) > TICKET_SECONDS:
            return None
    except ValueError:
        return None
    with _LOCK:
        for old in [n for n, t in _USED_NONCES.items() if now - t > 2 * TICKET_SECONDS]:
            del _USED_NONCES[old]
        if nonce in _USED_NONCES:
            return None
        _USED_NONCES[nonce] = now
    return method


def open_session(user_id: int) -> str:
    session = secrets.token_urlsafe(32)
    with _LOCK:
        for s in [s for s, v in _SESSIONS.items() if v["user"] == user_id]:   # one open bank per account
            del _SESSIONS[s]
        _SESSIONS[session] = {"user": user_id, "seen": time.monotonic()}
    return session


def session_open(user_id: int, session: Optional[str], touch: bool = True) -> bool:
    """Is this the open bank session of this account? Using it keeps it open; five idle minutes end it."""
    if not session:
        return False
    with _LOCK:
        entry = _SESSIONS.get(session)
        if not entry or entry["user"] != user_id:
            return False
        if time.monotonic() - entry["seen"] > IDLE_SECONDS:
            del _SESSIONS[session]
            return False
        if touch:
            entry["seen"] = time.monotonic()
        return True


def close_sessions(user_id: Optional[int] = None):
    with _LOCK:
        for s in [s for s, v in _SESSIONS.items() if user_id is None or v["user"] == user_id]:
            del _SESSIONS[s]


on_forget(close_sessions)        # the app was locked: every open bank closes with it


# --- settings ----------------------------------------------------------------------------------------------------------

def _settings_row(db, user_id: int, create: bool = False):
    row = db.query(models.DocbankSettings).filter(models.DocbankSettings.user_id == user_id).first()
    if row is None and create:
        row = models.DocbankSettings(user_id=user_id)
        db.add(row)
    return row


def _json_list(raw) -> Optional[List[str]]:
    try:
        value = json.loads(raw) if raw else None
    except ValueError:
        return None
    return [str(v) for v in value] if isinstance(value, list) else None


def get_settings(db, user_id: int) -> dict:
    row = _settings_row(db, user_id)
    packs = _json_list(row.packs) if row else None
    return {"lock_mode": row.lock_mode if row and row.lock_mode in LOCK_MODES else None,
            "packs": [p for p in kinds.pack_codes() if p != kinds.COMMON and (packs is None or p in packs)],
            "muted_kinds": (_json_list(row.muted_kinds) if row else None) or [],
            "idle_minutes": IDLE_SECONDS // 60}


def set_lock_mode(db, user_id: int, mode: str):
    if mode not in LOCK_MODES:
        raise BankError("bad_lock_mode")
    _settings_row(db, user_id, create=True).lock_mode = mode
    db.commit()


def set_packs(db, user_id: int, packs: List[str]):
    known = [p for p in kinds.pack_codes() if p != kinds.COMMON]
    _settings_row(db, user_id, create=True).packs = json.dumps([p for p in known if p in set(packs or [])])
    db.commit()


def set_muted(db, user_id: int, kind_id: str, muted: bool):
    """"Do not ask again for this kind" (and its undo in the settings)."""
    if not kinds.kind(kind_id):
        raise BankError("unknown_kind")
    row = _settings_row(db, user_id, create=True)
    now = set(_json_list(row.muted_kinds) or [])
    (now.add if muted else now.discard)(kind_id)
    row.muted_kinds = json.dumps(sorted(now))
    db.commit()


# --- documents ---------------------------------------------------------------------------------------------------------

def file_type(filename: str) -> Optional[str]:
    ext = (filename or "").rsplit(".", 1)[-1].lower() if "." in (filename or "") else ""
    return FILE_TYPES.get(ext)


def clean_meta(meta: dict) -> dict:
    """The part of a document the user confirms: kind, title, owner, fields. Raises BankError."""
    k = kinds.kind(str((meta or {}).get("kind") or ""))
    if not k:
        raise BankError("unknown_kind")
    try:
        fields = kinds.clean_fields(k, meta.get("fields") or {})
    except ValueError as e:
        raise BankError("bad_field", str(e))
    title = " ".join(str(meta.get("title") or "").split())[:MAX_TITLE_CHARS]
    owner = meta.get("owner") if meta.get("owner") in OWNERS else "me"
    return {"kind": k["id"], "title": title, "owner": owner, "fields": fields, "expires": kinds.expiry(k, fields)}


def _row_view(row, body: dict, files: List[dict], today: Optional[date] = None) -> dict:
    k = kinds.kind(body.get("kind")) or kinds.kind("common.other")
    state = kinds.expiry_state(k, body.get("expires"), today)
    return {"id": row.id, "kind": k["id"], "pack": k["id"].split(".", 1)[0], "title": body.get("title") or "",
            "owner": body.get("owner") or "me", "fields": body.get("fields") or {}, "expires": body.get("expires"),
            "days_left": state["days_left"] if state else None, "state": state["state"] if state else None,
            "status": body.get("status") or "active", "files": files,
            "created_at": row.created_at.isoformat(timespec="seconds") if row.created_at else None}


def _file_views(db, user_id: int, document_id: int) -> List[dict]:
    rows = (db.query(models.DocbankFile.id, models.DocbankFile.sealed)
            .filter(models.DocbankFile.document_id == document_id, models.DocbankFile.user_id == user_id)
            .order_by(models.DocbankFile.id).all())
    out = []
    for fid, sealed in rows:
        meta = _open(sealed, _file_context(user_id))
        out.append({"id": fid, "name": meta.get("name") or "", "type": meta.get("type") or "", "size": meta.get("size") or 0})
    return out


def add_document(db, user_id: int, meta: dict, files: List[tuple], text: str = "") -> dict:
    """Store a new document. files: [(file name, bytes)], at least one. Nothing is written unless all of it fits."""
    body = clean_meta(meta)
    if not files:
        raise BankError("no_file")
    if len(files) > MAX_FILES:
        raise BankError("too_many_files")
    prepared = []
    for name, data in files:
        mime = file_type(name)
        if not mime:
            raise BankError("file_type")
        if not data:
            raise BankError("empty_file")
        if len(data) > MAX_FILE_BYTES:
            raise BankError("file_too_large")
        prepared.append((_seal({"name": str(name)[-200:], "type": mime, "size": len(data),
                                "sha256": hashlib.sha256(data).hexdigest()}, _file_context(user_id)), _seal_bytes(data)))
    body["text"] = (text or "")[:MAX_TEXT_CHARS]
    body["status"] = "active"
    row = models.DocbankDocument(user_id=user_id, sealed=_seal(body, _doc_context(user_id)))
    db.add(row)
    db.flush()
    for sealed, blob in prepared:
        db.add(models.DocbankFile(document_id=row.id, user_id=user_id, sealed=sealed, data=blob))
    db.commit()
    db.refresh(row)
    return _row_view(row, body, _file_views(db, user_id, row.id))


def _row(db, user_id: int, document_id: int):
    return (db.query(models.DocbankDocument)
            .filter(models.DocbankDocument.id == document_id, models.DocbankDocument.user_id == user_id).first())


def list_documents(db, user_id: int, today: Optional[date] = None) -> List[dict]:
    rows = (db.query(models.DocbankDocument).filter(models.DocbankDocument.user_id == user_id)
            .order_by(models.DocbankDocument.id.desc()).all())
    return [_row_view(r, _open(r.sealed, _doc_context(user_id)), _file_views(db, user_id, r.id), today) for r in rows]


def get_document(db, user_id: int, document_id: int) -> Optional[dict]:
    row = _row(db, user_id, document_id)
    return _row_view(row, _open(row.sealed, _doc_context(user_id)), _file_views(db, user_id, row.id)) if row else None


def update_document(db, user_id: int, document_id: int, meta: dict) -> Optional[dict]:
    row = _row(db, user_id, document_id)
    if not row:
        return None
    old = _open(row.sealed, _doc_context(user_id))
    body = clean_meta(meta)
    body["text"], body["status"] = old.get("text") or "", old.get("status") or "active"
    row.sealed = _seal(body, _doc_context(user_id))
    row.updated_at = datetime.utcnow()
    db.commit()
    return _row_view(row, body, _file_views(db, user_id, row.id))


def delete_document(db, user_id: int, document_id: int) -> bool:
    row = _row(db, user_id, document_id)
    if not row:
        return False
    db.query(models.DocbankFile).filter(models.DocbankFile.document_id == row.id,
                                        models.DocbankFile.user_id == user_id).delete(synchronize_session=False)
    db.delete(row)
    db.commit()
    return True


def read_file(db, user_id: int, document_id: int, file_id: int) -> Optional[dict]:
    """The file itself, decrypted in memory only: {"name", "type", "data"}. No readable copy is written to disk."""
    row = (db.query(models.DocbankFile)
           .filter(models.DocbankFile.id == file_id, models.DocbankFile.document_id == document_id,
                   models.DocbankFile.user_id == user_id).first())
    if not row:
        return None
    meta = _open(row.sealed, _file_context(user_id))
    data = _open_bytes(row.data)
    if meta.get("sha256") and hashlib.sha256(data).hexdigest() != meta["sha256"]:
        raise crypto.CorruptData("A file of the document bank does not match its record.")
    return {"name": meta.get("name") or "document", "type": meta.get("type") or "application/octet-stream", "data": data}


def count(db, user_id: Optional[int] = None) -> int:
    q = db.query(models.DocbankDocument.id)
    return (q.filter(models.DocbankDocument.user_id == user_id) if user_id is not None else q).count()


def reminders(db, user_id: int, today: Optional[date] = None) -> List[dict]:
    """Documents whose end of validity is near or past, soonest first. Only the kind and the days: a reminder never
    carries a number, a name or a title."""
    out = []
    for r in db.query(models.DocbankDocument).filter(models.DocbankDocument.user_id == user_id).all():
        body = _open(r.sealed, _doc_context(user_id))
        k = kinds.kind(body.get("kind"))
        state = kinds.expiry_state(k, body.get("expires"), today) if k else None
        if state and state["state"] != "valid" and (body.get("status") or "active") == "active":
            due = [d for d in kinds.remind_days(k) if state["days_left"] <= d]
            out.append({"kind": k["id"], "days_left": state["days_left"], "state": state["state"],
                        "step": min(due) if due else None})
    return sorted(out, key=lambda r: r["days_left"])
