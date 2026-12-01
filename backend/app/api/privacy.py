"""Settings > Privacy: the fully offline switch and the list of outgoing connections (roadmap phase 3)."""
import csv
import io
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel

from app.api.auth import desktop_key_valid, get_current_user
from app.api.system import is_admin
from app.core import netguard, netlevel
from app.db import models
from app.db.session import get_db
from app.services import what_works

router = APIRouter()

CSV_COLUMNS = ["time", "source", "feature", "purpose", "host", "port", "method", "zone", "outcome", "bytes_out",
               "bytes_in", "status", "error"]


class OfflineSwitch(BaseModel):
    enabled: bool


@router.get("/status")
def get_status(current_user: models.User = Depends(get_current_user)):
    return netguard.status()


OFF_NOT_ALLOWED = ('Only the administrator of this StarkLLM, or the account that turned "Fully offline" on, '
                   'can turn it off.')


def _switched() -> dict:
    """The state after a change, and which running transfers it ended."""
    return {**netguard.status(), "stopped": netguard.last_stopped()}


@router.put("/offline")
def put_offline(body: OfflineSwitch, current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    # Turning it on is always allowed, and who did it is kept. Turning it off lets the engine reach the internet again
    # for every account: the administrator may, and so may the account that turned it on (nobody else is affected
    # more than before it did). When it came from the desktop app or STARKLLM_OFFLINE (set_by None), only the
    # administrator, or the desktop app through /offline/desktop.
    if not body.enabled and netguard.is_offline():
        if not (is_admin(current_user, db) or netguard.may_open("connected", current_user.id)):
            raise HTTPException(status_code=403, detail=OFF_NOT_ALLOWED)
    netguard.set_offline(body.enabled, set_by=current_user.id)
    return _switched()


@router.put("/offline/desktop")
def put_offline_desktop(body: OfflineSwitch, x_desktop_key: str = Header(default="")):
    """The switch of the desktop app on this PC: the person at the app owns the PC (like the first-start question), so
    it may turn it on and off. Authorised by the same key as /auth/desktop-session."""
    if not desktop_key_valid(x_desktop_key):
        raise HTTPException(status_code=403, detail="Not allowed")
    netguard.set_offline(body.enabled, set_by=None)
    return _switched()


class LevelSwitch(BaseModel):
    level: Literal["connected", "home", "confidential"]


class DesktopLevelSwitch(LevelSwitch):
    tighten: bool = False   # never open anything: the stricter of this level and the one in force


@router.put("/level")
def put_level(body: LevelSwitch, current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    """The connection level. Closing further is for every account; opening for the administrator and for the account
    that closed it (netguard.may_open)."""
    if netlevel.rank(body.level) < netlevel.rank(netguard.level()):
        if not (is_admin(current_user, db) or netguard.may_open(body.level, current_user.id)):
            raise HTTPException(status_code=403, detail=OFF_NOT_ALLOWED)
    netguard.set_level(body.level, set_by=current_user.id)
    return _switched()


@router.put("/level/desktop")
def put_level_desktop(body: DesktopLevelSwitch, x_desktop_key: str = Header(default="")):
    """The level of the desktop app on this PC, authorised like /offline/desktop."""
    if not desktop_key_valid(x_desktop_key):
        raise HTTPException(status_code=403, detail="Not allowed")
    netguard.set_level(body.level, set_by=None, only_tighter=body.tighten)
    return _switched()


class HomeNetworks(BaseModel):
    subnets: list[str]


@router.put("/home-network/desktop")
def put_home_network(body: HomeNetworks, x_desktop_key: str = Header(default="")):
    """Where the home networks are that the person at the desktop app confirmed, authorised like /offline/desktop."""
    if not desktop_key_valid(x_desktop_key):
        raise HTTPException(status_code=403, detail="Not allowed")
    netguard.set_home(body.subnets)
    return {"at_home": netguard.at_home()}


@router.get("/what-works")
def what_works_now(level: Optional[Literal["connected", "home", "confidential"]] = None,
                   language: str = Query("en", pattern="^[a-zA-Z-]{2,12}$"), desktop: bool = True,
                   current_user: models.User = Depends(get_current_user), db=Depends(get_db)):
    """What works at the level in force (or at another one, to look before closing), and what is missing on this PC."""
    # can_manage: scan languages and the document search are shared by every account, so the administrator adds them
    return {**what_works.overview(level, language, desktop), "can_manage": is_admin(current_user, db)}


@router.get("/network-log")
def get_network_log(limit: int = Query(500, ge=1, le=5000), current_user: models.User = Depends(get_current_user)):
    return {"status": netguard.status(), "features": netguard.FEATURES, "entries": netguard.entries(limit)}


@router.delete("/network-log")
def delete_network_log(current_user: models.User = Depends(get_current_user)):
    netguard.clear_log()
    return {"ok": True}


@router.get("/network-log/export")
def export_network_log(format: str = Query("csv", pattern="^(csv|json)$"), current_user: models.User = Depends(get_current_user)):
    rows = netguard.entries(5000)
    if format == "json":
        import json
        return Response(json.dumps(rows, ensure_ascii=False, indent=1), media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="starkllm-network-log.json"'})
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=CSV_COLUMNS, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        # a cell that starts with = + - @ is read as a formula by spreadsheet programs
        w.writerow({k: ("'" + str(v) if isinstance(v, str) and v[:1] in "=+-@" else v) for k, v in r.items() if k in CSV_COLUMNS})
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="starkllm-network-log.csv"'})
