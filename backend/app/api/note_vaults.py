"""Settings > Notes apps: the user's Obsidian vault as a knowledge source, and two buttons under an answer ("Save as a
note", "Add to today's daily note"). The notes themselves: services/note_vaults.py. The vault is indexed by the
knowledge base (a knowledge base folder that takes only Markdown notes); removing it here removes it from the search
and leaves every file where it is."""
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user, native_engine, require_desktop_app
from app.api.knowledge_base import FOLDER_OF_ANOTHER, _folders_of_others, _overlap
from app.core.config import settings
from app.core.local_paths import names_other_place
from app.db import models
from app.db.session import get_db
from app.services import note_vaults, watch_service
from app.services.kb_service import kb_service

router = APIRouter()


class VaultIn(BaseModel):
    vault_path: str
    kind: str = "obsidian"


class NoteIn(BaseModel):
    text: str
    title: Optional[str] = None


def _vault_row(db: Session, user: models.User, vault_id: int) -> models.NoteVault:
    row = db.query(models.NoteVault).filter(models.NoteVault.id == vault_id,
                                            models.NoteVault.user_id == user.id).first()
    if row is None or row.folder is None:
        raise HTTPException(status_code=404, detail="Vault not found")
    return row


def _out(row: models.NoteVault) -> dict:
    path = row.folder.folder_path
    out = {"id": row.id, "kind": row.kind, "name": row.folder.folder_name, "vault_path": path,
           "kb_folder_id": row.kb_folder_id, "available": os.path.isdir(path), "looks_like_vault": False, "daily": None}
    if out["available"]:
        vault = note_vaults.open_vault(row.kind, path)
        out["looks_like_vault"] = vault.looks_like_vault()
        if isinstance(vault, note_vaults.ObsidianVault):
            out["daily"] = vault.daily_settings()
    return out


@router.get("/")
@router.get("", include_in_schema=False)
def list_vaults(db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    rows = db.query(models.NoteVault).filter(models.NoteVault.user_id == current_user.id).order_by(models.NoteVault.id).all()
    return [_out(r) for r in rows if r.folder is not None]


@router.post("/", status_code=201, dependencies=[Depends(require_desktop_app)])   # the path comes from the folder dialog
@router.post("", status_code=201, include_in_schema=False, dependencies=[Depends(require_desktop_app)])
def add_vault(body: VaultIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    if body.kind not in note_vaults.VAULT_KINDS:
        raise HTTPException(status_code=400, detail="This notes app is not supported yet.")
    path = (body.vault_path or "").strip()
    if not path or names_other_place(path) or not os.path.isabs(path):
        raise HTTPException(status_code=400, detail="Please choose the folder of your vault on this PC.")
    if not os.path.isdir(path):
        raise HTTPException(status_code=400, detail="This folder was not found on this PC.")
    real = os.path.realpath(path)
    # with Docker the engine sees only the knowledge base folder; without Docker the desktop app passes on only a folder
    # chosen in its dialog. StarkLLM's own data folder is never a vault.
    if not native_engine():
        kb_root = os.path.realpath(settings.KB_DATA_DIR)
        if real != kb_root and not real.startswith(kb_root + os.sep):
            raise HTTPException(status_code=403, detail=f"Only folders inside {settings.KB_DATA_DIR} can be used here.")
    if _overlap(real, watch_service.data_folder()):
        raise HTTPException(status_code=400, detail="This is StarkLLM's own data folder. Please choose another folder.")
    if any(_overlap(real, other) for other in _folders_of_others(db, current_user.id)):
        raise HTTPException(status_code=409, detail=FOLDER_OF_ANOTHER)
    own = db.query(models.KnowledgeBaseFolder).filter(models.KnowledgeBaseFolder.user_id == current_user.id).all()
    if any(_overlap(real, f.folder_path) for f in own if f.folder_path):
        raise HTTPException(status_code=409, detail="This folder, or a folder around or inside it, is already a knowledge source.")
    folder = kb_service.add_folder(db=db, user_id=current_user.id, folder_path=real,
                                   folder_name=os.path.basename(real.rstrip("/\\")) or real)
    row = models.NoteVault(user_id=current_user.id, kb_folder_id=folder.id, kind=body.kind)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete("/{vault_id}")
def remove_vault(vault_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Leaves the search; the vault and its notes stay as they are."""
    row = _vault_row(db, current_user, vault_id)
    folder_id = row.kb_folder_id
    db.delete(row)
    db.commit()
    kb_service.delete_folder(db, folder_id, current_user.id)
    return {"status": "removed"}


def _write(row: models.NoteVault, action):
    path = row.folder.folder_path
    if not os.path.isdir(path):
        raise HTTPException(status_code=409, detail="The vault folder is not there right now.")
    try:
        rel = action(note_vaults.open_vault(row.kind, path))
    except note_vaults.VaultPathError:
        raise HTTPException(status_code=400, detail="The note would be outside the vault.")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except OSError:
        raise HTTPException(status_code=500, detail="The note could not be written.")
    return {"status": "saved", "path": rel}


@router.post("/{vault_id}/notes", status_code=201)
def save_note(vault_id: int, body: NoteIn, db: Session = Depends(get_db),
              current_user: models.User = Depends(get_current_user)):
    row = _vault_row(db, current_user, vault_id)
    return _write(row, lambda v: v.save_note(body.title or "", body.text))


@router.post("/{vault_id}/daily", status_code=201)
def append_daily(vault_id: int, body: NoteIn, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    row = _vault_row(db, current_user, vault_id)
    return _write(row, lambda v: v.append_daily(body.text))
