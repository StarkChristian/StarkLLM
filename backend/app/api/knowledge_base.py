"""
api/knowledge_base.py — REST endpoints for the modern Knowledge Base feature.
"""

import os
import asyncio
from datetime import datetime
from typing import List, Optional
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from app.core.user_error import UserError
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.local_paths import may_look_at
from app.core.config import settings
from app.db import models
from app.db.session import get_db
from app.core.index_retry import IndexBusy, answer
from app.core.protection import ProtectionLocked
from app.services.kb_service import kb_service
from app.services.rag_service import rag_service

router = APIRouter()

# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------

class FolderCreate(BaseModel):
    folder_path: str
    folder_name: Optional[str] = None


class FolderResponse(BaseModel):
    id: int
    user_id: int
    folder_path: str
    folder_name: str
    is_active: int
    last_indexed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    id: int
    folder_id: int
    file_path: str
    file_name: str
    file_type: str
    file_size: int
    last_modified: datetime
    status: str
    chunk_count: int
    error_message: Optional[str] = None
    indexed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class IndexDocumentResponse(BaseModel):
    status: str
    message: str
    document_id: int


class IndexFolderResponse(BaseModel):
    status: str
    message: str
    indexed_document_ids: List[int]


class SyncFolderResponse(BaseModel):
    status: str
    added: int
    updated: int
    deleted: int
    indexed: int
    failed: int
    message: Optional[str] = None
    is_syncing: Optional[bool] = None


class FolderStatusResponse(BaseModel):
    folder_id: int
    is_syncing: bool
    is_active: bool
    last_indexed_at: Optional[datetime] = None


class BrowseEntry(BaseModel):
    name: str
    is_dir: bool


class BrowseResponse(BaseModel):
    path: str
    parent: Optional[str]
    entries: List[BrowseEntry]
    roots: List[str]


# ---------------------------------------------------------------------------
# Safe browse roots (start with KB_DATA_DIR; extend via KB_BROWSE_ROOTS env)
# ---------------------------------------------------------------------------

def _get_safe_roots() -> List[str]:
    """Returns the list of allowed top-level browse roots."""
    roots = [settings.KB_DATA_DIR]
    # Optional: space-separated extra roots via env KB_BROWSE_ROOTS
    extra = os.environ.get("KB_BROWSE_ROOTS", "")
    for r in extra.split():
        r = r.strip()
        if r and r not in roots:
            roots.append(r)
    return roots


def _assert_safe_path(path: str) -> Path:
    """Raises 403 if path escapes all safe roots."""
    if not may_look_at(path, _get_safe_roots()):
        raise HTTPException(status_code=403, detail=f"Path '{path}' is outside all allowed browse roots: {_get_safe_roots()}")
    resolved = Path(path).resolve()
    for root in _get_safe_roots():
        try:
            resolved.relative_to(Path(root).resolve())
            return resolved  # within this root — safe
        except ValueError:
            continue
    raise HTTPException(
        status_code=403,
        detail=f"Path '{path}' is outside all allowed browse roots: {_get_safe_roots()}"
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/config")
def get_kb_config(current_user: models.User = Depends(get_current_user)):
    """Return backend configuration for the Knowledge Base UI."""
    return {
        "host_kb_path": os.environ.get("HOST_KB_PATH", "knowledge_base_data (inside the StarkLLM project folder)"),
        "container_kb_path": settings.KB_DATA_DIR,
        # set by the desktop app when the folder is in OneDrive, Dropbox, Google Drive or iCloud
        "kb_cloud_sync": os.environ.get("STARKLLM_KB_SYNC") or None,
    }


@router.get("/folders/browse", response_model=BrowseResponse)
def browse_directory(
    path: Optional[str] = Query(default=None, description="Absolute path to browse. Defaults to first safe root."),
    current_user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Lists the contents of a directory within the allowed browse roots.
    Returns only directories and files (files shown greyed-out for context).
    Path is constrained to KB_DATA_DIR (and any KB_BROWSE_ROOTS configured).
    """
    roots = _get_safe_roots()

    # Default to first root when no path given
    if not path:
        path = roots[0]

    resolved = _assert_safe_path(path)  # raises 403 if unsafe
    others = [os.path.normcase(os.path.realpath(p)).rstrip(os.sep) for p in _folders_of_others(db, current_user.id)]

    def of_another(p) -> bool:
        p = os.path.normcase(str(p)).rstrip(os.sep)
        return any((p == o or p.startswith(o + os.sep)) for o in others if o != os.path.normcase(os.path.realpath(settings.KB_DATA_DIR)).rstrip(os.sep))
    if of_another(resolved):
        raise HTTPException(status_code=403, detail=FOLDER_OF_ANOTHER)

    if not resolved.exists():
        raise UserError("kb_path_missing", status_code=404, detail=f"Path '{path}' does not exist.", params={"path": f'{path}'})
    if not resolved.is_dir():
        raise UserError("kb_not_folder", status_code=400, detail=f"Path '{path}' is not a directory.", params={"path": f'{path}'})

    # Determine parent path (None if already at a root)
    parent_path: Optional[str] = None
    resolved_str = str(resolved)
    for root in roots:
        root_resolved = str(Path(root).resolve())
        if resolved_str != root_resolved:
            parent_path = str(resolved.parent)
            break

    # List entries — skip hidden files/dirs
    entries: List[BrowseEntry] = []
    try:
        for entry in sorted(resolved.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower())):
            if entry.name.startswith(".") or of_another(entry):
                continue
            entries.append(BrowseEntry(name=entry.name, is_dir=entry.is_dir()))
    except PermissionError:
        raise UserError("kb_no_permission", status_code=403, detail=f"Permission denied reading '{path}'.", params={"path": f'{path}'})

    return BrowseResponse(
        path=str(resolved),
        parent=parent_path,
        entries=entries,
        roots=roots,
    )


def in_docker() -> bool:
    """Without Docker (the Windows and the Mac app) nothing may speak of containers, start.exe or /kb_data."""
    return os.path.exists("/.dockerenv")


def _same_folder(a: str, b: str) -> bool:
    """The disk says whether two paths are the same folder; a folder that is not there is the same as no other."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


FOLDER_OF_ANOTHER = "Another account of this PC uses this folder or a folder in it."


def _overlap(a: str, b: str) -> bool:
    """The same folder, or one lies in the other."""
    a, b = (os.path.normcase(os.path.realpath(x)).rstrip(os.sep) for x in (a, b))
    return a == b or a.startswith(b + os.sep) or b.startswith(a + os.sep)


def _folders_of_others(db, user_id: int) -> List[str]:
    return [p for (p,) in db.query(models.KnowledgeBaseFolder.folder_path).filter(models.KnowledgeBaseFolder.user_id != user_id).all()
            if p and may_look_at(p, [settings.KB_DATA_DIR])]


@router.post("/folders", response_model=FolderResponse, status_code=201)
def register_folder(
    body: FolderCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Registers a new folder to the user's Knowledge Base.

    The path must be a container-visible path (e.g. /kb_data/subfolder).
    Windows host paths (C:\\...) are not accessible from inside Docker and will
    be rejected with a 422 that explains the launcher mirror workflow.
    """
    folder_path_cleaned = body.folder_path.strip()

    # Reject Windows host paths when the backend runs in its (Linux) container — they are not accessible there.
    # The launcher (start.exe) handles the mirror: it copies the Windows folder
    # into ./knowledge_base_data/<slug>/ and then registers /kb_data/<slug>.
    # Without Docker (roadmap phase 2) the backend runs on Windows itself and such paths are real; the check below
    # still allows only folders inside the Knowledge Base directory.
    import re as _re
    if os.name != "nt" and (_re.match(r'^[A-Za-z]:[/\\]', folder_path_cleaned) or folder_path_cleaned.startswith('\\\\')):
        raise HTTPException(
            status_code=422,
            detail=(
                "Windows host paths (e.g. C:\\Users\\...) are not directly accessible "
                "from inside the Docker container. "
                "Use the StarkLLM launcher (start.exe) to pick a Windows folder: "
                "it will mirror your files into the knowledge_base_data/ directory "
                "and register the correct container path (/kb_data/...) automatically. "
                "If you want to add a folder manually, copy your files into "
                "knowledge_base_data\\<folder_name>\\ inside the StarkLLM project "
                "directory, then register the path /kb_data/<folder_name> here."
            )
        )

    # Only folders inside the Knowledge Base data directory may be registered. Without this check any logged-in
    # user could register /app/data (the databases of all users) or any other directory the container can read.
    if not may_look_at(folder_path_cleaned, [settings.KB_DATA_DIR]):
        raise HTTPException(status_code=403, detail=f"Only folders inside {settings.KB_DATA_DIR} can be added to the Knowledge Base. "
                            "Copy your files into the knowledge_base_data folder of the StarkLLM project first.")
    kb_root = os.path.realpath(settings.KB_DATA_DIR)
    resolved = os.path.realpath(folder_path_cleaned)
    if resolved != kb_root and not resolved.startswith(kb_root + os.sep):
        raise HTTPException(
            status_code=403,
            detail=f"Only folders inside {settings.KB_DATA_DIR} can be added to the Knowledge Base. "
                   + ("Copy your files into the knowledge_base_data folder of the StarkLLM project first." if in_docker()
                      else "Copy your files into it first, or use Settings > Letters from a folder.")
        )

    # Verify that the folder exists (in Docker: inside the container)
    if not os.path.exists(folder_path_cleaned):
        raise HTTPException(
            status_code=400,
            detail=f"The folder '{folder_path_cleaned}' does not exist." if not in_docker() else (
                f"The path '{folder_path_cleaned}' does not exist inside the container. "
                "Container-visible paths start with /kb_data/. "
                "Use start.exe to add a Windows folder automatically."
            )
        )

    if not os.path.isdir(folder_path_cleaned):
        raise UserError("kb_is_file", status_code=400, detail=f"'{folder_path_cleaned}' is a file, not a folder.", params={"path": f'{folder_path_cleaned}'})

    # a folder is one account's: what it indexes, others do not read through a folder around or inside it
    if any(_overlap(resolved, other) for other in _folders_of_others(db, current_user.id)):
        raise HTTPException(status_code=409, detail=FOLDER_OF_ANOTHER)

    # Prevent duplicate registrations of the same folder for the same user, also under another spelling of its path (upper
    # case or another Unicode form on a disk that does not tell them apart, a trailing slash, "..", a link): its files
    # would be indexed twice
    own = db.query(models.KnowledgeBaseFolder).filter(models.KnowledgeBaseFolder.user_id == current_user.id).all()
    existing = next((f for f in own if f.folder_path == folder_path_cleaned), None) \
        or next((f for f in own if _same_folder(f.folder_path, folder_path_cleaned)), None)

    if existing:
        # If it was deactivated/paused, we can reactivate it or notify
        if existing.is_active == 0:
            existing.is_active = 1
            db.commit()
            db.refresh(existing)
            return existing
        raise UserError("kb_folder_registered", 
            status_code=400,
            detail="This folder path is already registered."
        )

    folder_name_cleaned = body.folder_name.strip() if body.folder_name else None

    # Call service to register
    folder = kb_service.add_folder(
        db=db,
        user_id=current_user.id,
        folder_path=folder_path_cleaned,
        folder_name=folder_name_cleaned
    )
    return folder



@router.delete("/folders/{folder_id}")
def delete_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Deletes a folder and all its associated documents/vectors.
    """
    try:
        success = kb_service.delete_folder(db=db, folder_id=folder_id, user_id=current_user.id)
        if not success:
            raise UserError("kb_delete_refused", status_code=400, detail="Failed to delete folder.")
    except (HTTPException, ProtectionLocked):
        raise
    except IndexBusy as e:
        raise HTTPException(status_code=503, detail=answer(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise UserError("kb_delete_failed", status_code=500, detail="An error occurred while deleting the folder.")
    return {"status": "deleted", "index": "later" if success == "later" else "deleted"}



@router.get("/folders", response_model=List[FolderResponse])
def get_folders(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Returns all active folders belonging to the current user.
    """
    return kb_service.get_user_folders(db=db, user_id=current_user.id)


@router.get("/folders/{folder_id}/documents", response_model=List[DocumentResponse])
def get_folder_documents(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Returns all documents belonging to a specific folder (ownership verified).
    """
    folder = db.query(models.KnowledgeBaseFolder).filter(
        models.KnowledgeBaseFolder.id == folder_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base folder not found or access denied."
        )

    return kb_service.get_folder_documents(db=db, folder_id=folder_id)


@router.post("/folders/{folder_id}/scan", response_model=List[DocumentResponse])
async def scan_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Scans the physical folder and registers new files as KnowledgeBaseDocument records.
    """
    # Verify folder exists and belongs to current user
    folder = db.query(models.KnowledgeBaseFolder).filter(
        models.KnowledgeBaseFolder.id == folder_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base folder not found or access denied."
        )

    # Perform folder scan
    try:
        new_docs = await asyncio.to_thread(kb_service.scan_folder, db=db, folder_id=folder_id)
        return new_docs
    except FileNotFoundError as fnf_err:
        raise HTTPException(status_code=400, detail=str(fnf_err))
    except Exception as err:
        raise UserError("kb_scan_failed", status_code=500, detail=f"Failed to scan folder: {str(err)}", params={"error": f'{str(err)}'})


@router.post("/folders/{folder_id}/sync", response_model=SyncFolderResponse)
async def sync_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Synchronizes the folder: detects new, modified, and deleted files, and indexes as needed.
    """
    folder = db.query(models.KnowledgeBaseFolder).filter(
        models.KnowledgeBaseFolder.id == folder_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base folder not found or access denied."
        )

    try:
        stats = await asyncio.to_thread(kb_service.sync_folder, db=db, folder_id=folder_id)
        return SyncFolderResponse(
            status="success",
            added=stats.get("added", 0),
            updated=stats.get("updated", 0),
            deleted=stats.get("deleted", 0),
            indexed=stats.get("indexed", 0),
            failed=stats.get("failed", 0)
        )
    except FileNotFoundError as fnf_err:
        raise HTTPException(status_code=400, detail=str(fnf_err))
    except Exception as err:
        raise UserError("kb_sync_failed", status_code=500, detail=f"Failed to sync folder: {str(err)}", params={"error": f'{str(err)}'})


@router.post("/documents/{document_id}/index", response_model=IndexDocumentResponse)
async def index_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Triggers indexing for a specific document.
    """
    # Verify document ownership via joint query
    doc = db.query(models.KnowledgeBaseDocument).join(
        models.KnowledgeBaseFolder,
        models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id
    ).filter(
        models.KnowledgeBaseDocument.id == document_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base document not found or access denied."
        )

    # Index document
    success = await asyncio.to_thread(kb_service.index_document, db=db, document_id=document_id, rebuild=True)
    if success:
        return IndexDocumentResponse(
            status="success",
            message=f"Document '{doc.file_name}' successfully processed and indexed.",
            document_id=document_id
        )
    else:
        # Refetch document to retrieve failure error message
        db.refresh(doc)
        raise UserError("kb_document_failed", 
            status_code=500,
            detail=f"Failed to index document: {doc.error_message or 'Unknown error'}",
            params={"error": f"{doc.error_message or 'Unknown error'}"})


@router.get("/documents/{document_id}/preview")
async def preview_document(
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Returns a text preview of the parsed document from ChromaDB.
    """
    doc = db.query(models.KnowledgeBaseDocument).join(
        models.KnowledgeBaseFolder,
        models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id
    ).filter(
        models.KnowledgeBaseDocument.id == document_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not doc:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base document not found or access denied."
        )

    try:
        collection = await asyncio.to_thread(rag_service.get_or_create_kb_collection, current_user.id)
        preview_text = await asyncio.to_thread(rag_service.get_document_preview, collection, doc.file_path)
        return {"document_id": document_id, "filename": doc.file_name, "preview": preview_text}
    except Exception as e:
        return {"document_id": document_id, "filename": doc.file_name, "preview": "Error generating preview."}



@router.post("/folders/{folder_id}/index", response_model=IndexFolderResponse)
async def index_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Indexes all pending documents inside a folder.
    """
    # Verify folder ownership
    folder = db.query(models.KnowledgeBaseFolder).filter(
        models.KnowledgeBaseFolder.id == folder_id,
        models.KnowledgeBaseFolder.user_id == current_user.id
    ).first()

    if not folder:
        raise HTTPException(
            status_code=404,
            detail="Knowledge Base folder not found or access denied."
        )

    # Trigger indexing for all pending documents
    try:
        indexed_ids = await asyncio.to_thread(kb_service.index_pending_documents, db=db, folder_id=folder_id)
        
        # Update folder's last_indexed_at mtime
        folder.last_indexed_at = datetime.utcnow()
        db.commit()

        return IndexFolderResponse(
            status="success",
            message=f"Folder indexing operation complete. Successfully indexed {len(indexed_ids)} documents.",
            indexed_document_ids=indexed_ids
        )
    except Exception as err:
        raise UserError("kb_index_failed", 
            status_code=500,
            detail=f"An error occurred during folder indexing: {str(err)}",
            params={"error": f'{str(err)}'})
