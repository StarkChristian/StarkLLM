"""Scanners on the home network (eSCL): find them, save one, see what it can do and whether it is ready
(docs/design/eyes.md, 1.5). Scanning itself (pages, one PDF into the inbox) comes with the scan sessions.

Everyone signed in may look and search; saving or forgetting a scanner is for the administrator of this StarkLLM (the
scanner is shared by all accounts of this installation, like the reading languages)."""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.api.system import admin_only
from app.core import netguard
from app.db import models
from app.services import escl_client, escl_discovery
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
