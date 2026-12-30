"""Scanners on the home network (eSCL): find them, save one, see what it can do and whether it is ready, and scan
letters into a workspace's inbox (docs/design/eyes.md, 1.5): a session holds the pages until "Add" makes one PDF of
them, which is stored and read like an upload.

Everyone signed in may look and search; saving or forgetting a scanner is for the administrator of this StarkLLM (the
scanner is shared by all accounts of this installation, like the reading languages)."""
import logging
import os
import re
import time
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.api.system import admin_only
from app.core import netguard
from app.db import models
from app.db.session import get_db
from app.services import escl_client, escl_discovery, household, scan_session, vault
from app.services.escl_client import Scanner, ScannerError

router = APIRouter()
logger = logging.getLogger(__name__)
require_admin = admin_only("Only the administrator of this StarkLLM can add or remove a scanner.")

# where eSCL scanners usually answer when the user typed only an address: https first, then http
USUAL_PLACES = ((True, 443), (False, 80), (False, 8080))
TRY_SECONDS = 4


class AddScanner(BaseModel):
    host: str = Field(min_length=1, max_length=253)
    port: Optional[int] = Field(default=None, ge=1, le=65535)
    rs: Optional[str] = Field(default=None, max_length=64)
    https: Optional[bool] = None


def _public(item: dict) -> dict:
    """What the app shows of a scanner (not the certificate's fingerprint)."""
    return {k: item.get(k) for k in ("id", "name", "host", "port", "https", "uuid", "added") if k in item}


def _found(s: Scanner) -> dict:
    return {"name": s.name, "host": s.host, "port": s.port, "rs": s.rs, "https": s.https, "uuid": s.uuid}


def _error(e: ScannerError, status: int = 502):
    logger.info("scanner: %s", e)
    raise HTTPException(status_code=400 if e.code == "not_home_network" else status, detail={"code": e.code})


def _summary(caps: dict) -> dict:
    sources = caps["sources"]
    return {
        "make_and_model": caps["make_and_model"][:120],
        "flatbed": "Platen" in sources,
        "feeder": "Feeder" in sources,
        "two_sided": bool(caps["duplex"]),
        "color": any("RGB24" in s.get("color_modes", []) for s in sources.values()),
    }


@router.get("/devices")
def devices(search: bool = False, current_user: models.User = Depends(get_current_user)):
    items = escl_discovery.saved()
    found = []
    if search:
        found = [_found(s) for s in escl_discovery.search() if not escl_discovery.is_saved(s, items)]
    return {"saved": [_public(i) for i in items], "found": found, "offline": netguard.is_offline()}


def _first_answer(req: AddScanner):
    """The scanner at the typed address: the place given, else the usual places one after the other."""
    host = escl_client.check_host(req.host)
    places = [(req.https if req.https is not None else req.port == 443, req.port)] if req.port else list(USUAL_PLACES)
    last = ScannerError("unreachable", host)
    for https, port in places:
        s = Scanner(host=host, port=port, rs=(req.rs or "eSCL").strip("/"), https=bool(https))
        try:
            return s, escl_client.capabilities(s, timeout=TRY_SECONDS)
        except ScannerError as e:
            if e.code in ("offline", "not_home_network", "certificate_changed"):
                raise
            last = e
    raise last


@router.post("/devices")
def add_device(req: AddScanner, current_user: models.User = Depends(require_admin)):
    try:
        scanner, caps = _first_answer(req)
    except ScannerError as e:
        _error(e)
    scanner.name = caps["make_and_model"][:120] or scanner.name or scanner.host
    scanner.uuid = (caps["uuid"] or "").lower()[:64]
    entry = escl_discovery.save(scanner)
    return {"scanner": _public(entry), "abilities": _summary(caps)}


@router.delete("/devices/{scanner_id}")
def remove_device(scanner_id: str, current_user: models.User = Depends(require_admin)):
    if not escl_discovery.forget(scanner_id):
        raise HTTPException(status_code=404, detail="No such scanner.")
    return {"removed": scanner_id}


@router.get("/devices/{scanner_id}/status")
def device_status(scanner_id: str, current_user: models.User = Depends(get_current_user)):
    item = escl_discovery.get(scanner_id)
    if item is None:
        raise HTTPException(status_code=404, detail="No such scanner.")
    scanner = escl_discovery.scanner_of(item)
    try:
        caps = escl_client.capabilities(scanner)
        state = escl_client.status(scanner)
    except ScannerError as e:
        _error(e)
    if scanner.fingerprint and not item.get("fingerprint"):
        escl_discovery.update_fingerprint(scanner_id, scanner.fingerprint)
    return {"scanner": _public(item), "abilities": _summary(caps), "status": state}


# ---------------------------------------------------------------------------------------------------------------
# scanning
# ---------------------------------------------------------------------------------------------------------------
class StartSession(BaseModel):
    scanner_id: str = Field(min_length=1, max_length=32)
    workspace_id: int
    source: str = "Platen"
    color: str = "Grayscale8"
    dpi: int = 300
    paper: str = "A4"
    duplex: bool = False


class EditSession(BaseModel):
    order: Optional[List[str]] = Field(default=None, max_length=scan_session.MAX_PAGES)
    rotate: Optional[Dict[str, int]] = None
    remove: Optional[List[str]] = Field(default=None, max_length=scan_session.MAX_PAGES)


class FinishSession(BaseModel):
    name: Optional[str] = Field(default=None, max_length=200)


def _visible_workspace(db, user: models.User, workspace_id: int) -> None:
    ws = db.query(models.Workspace).filter(models.Workspace.id == workspace_id, household.ws_visible(user.id)).first()
    if ws is None:
        raise HTTPException(status_code=404, detail="Workspace not found")


def _session(session_id: str, user: models.User) -> scan_session.Session:
    s = scan_session.get(session_id, user.id)
    if s is None:
        raise HTTPException(status_code=404, detail="This scan has ended.")
    return s


def save_pdf(db, workspace_id: int, user_id: int, display: str, data: bytes):
    """A PDF made on this PC (a scan, the photos of a letter: api/document_pages.py) as a document of the workspace,
    read like an upload. Returns (document, duplicate)."""
    from app.api import documents
    from app.core.config import settings
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    path = os.path.join(settings.UPLOAD_DIR, documents._disk_name(documents._new_prefix(), display))
    try:
        vault.write_bytes(path, data, workspace_id)   # encrypted on disk while protection is on
    except Exception:
        if os.path.exists(path):
            os.remove(path)
        raise
    return documents._register_saved_file(db, workspace_id, user_id, path, display, "pdf", vault.size(path))


def file_name(name: Optional[str]) -> str:
    """The name of the scanned letter: the one the app suggests in the user's language, without folders or
    characters that are not allowed in file names; else "Scan <date> <time>.pdf"."""
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', " ", os.path.basename((name or "").replace("\\", "/"))).strip(" .")
    if base.lower().endswith(".pdf"):
        base = base[:-4].rstrip(" .")
    return (base[:120] or time.strftime("Scan %Y-%m-%d %H.%M")) + ".pdf"


@router.post("/sessions")
def start_session(req: StartSession, current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    _visible_workspace(db, current_user, req.workspace_id)
    item = escl_discovery.get(req.scanner_id)
    if item is None:
        raise HTTPException(status_code=404, detail="No such scanner.")
    s = scan_session.start(current_user.id, req.workspace_id, req.scanner_id, escl_discovery.scanner_of(item),
                           req.model_dump(exclude={"scanner_id", "workspace_id"}))
    return scan_session.public(s)


@router.get("/sessions/{session_id}")
def session_state(session_id: str, current_user: models.User = Depends(get_current_user)):
    return scan_session.public(_session(session_id, current_user))


@router.post("/sessions/{session_id}/scan")
def scan_pages(session_id: str, current_user: models.User = Depends(get_current_user)):
    s = _session(session_id, current_user)
    if not scan_session.begin_scan(s, netguard.start_thread):
        raise HTTPException(status_code=409, detail={"code": "busy" if s.state == "scanning" else "too_many_pages"})
    return scan_session.public(s)


@router.patch("/sessions/{session_id}")
def edit_session(session_id: str, req: EditSession, current_user: models.User = Depends(get_current_user)):
    s = _session(session_id, current_user)
    scan_session.edit(s, order=req.order, rotate=req.rotate, remove=req.remove)
    return scan_session.public(s)


@router.post("/sessions/{session_id}/finish")
def finish_session(session_id: str, req: FinishSession, current_user: models.User = Depends(get_current_user),
                   db=Depends(get_db)):
    s = _session(session_id, current_user)
    if s.state == "scanning":
        raise HTTPException(status_code=409, detail={"code": "busy"})
    _visible_workspace(db, current_user, s.workspace_id)
    try:
        data = scan_session.to_pdf(s)
    except escl_client.ScannerError as e:
        _error(e, status=409)
    doc, duplicate = save_pdf(db, s.workspace_id, current_user.id, file_name(req.name), data)
    scan_session.end(session_id, current_user.id)
    return {"document_id": doc.id, "filename": doc.filename, "duplicate": duplicate, "pages": len(s.pages)}


@router.delete("/sessions/{session_id}")
def end_session(session_id: str, current_user: models.User = Depends(get_current_user)):
    return {"ended": scan_session.end(session_id, current_user.id)}
