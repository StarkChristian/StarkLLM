import os
import shutil
import asyncio
import logging
import threading
import time
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.db.session import get_db, SessionLocal
from app.db import models
from app.db.models import DocStatus
import re
from typing import Optional, List
from pydantic import BaseModel
from app.services.rag_service import rag_service, HTMLTextExtractor
from app.services.llm_service import describe_indexing_error
from app.core.config import settings
from app.core import netguard
import requests
from app.services import vault
from app.core.protection import ProtectionLocked, protection
from app.services import label_search
from app.services import household
from app.api.auth import get_current_user

router = APIRouter()
logger = logging.getLogger(__name__)


def _github_get(url: str, headers: dict, timeout: int):
    """One request to GitHub through the network layer (recorded; refused while the app is fully offline)."""
    return netguard.fetch(url, feature="github_import", headers=headers, timeout=timeout)


def _html_title(html: str) -> str:
    """The text of the first <title> (looked for at the start of the page only)."""
    head = html[:200_000]
    low = head.lower()
    start = low.find("<title>")
    end = low.find("</title>", start) if start >= 0 else -1
    return head[start + 7:end].strip() if end >= 0 else ""


def _set_doc_status(doc_id: int, status: str, error_message: str = None):
    """Helper: open a new DB session and update doc status (safe to call from background threads)."""
    db = SessionLocal()
    try:
        doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
        if doc:
            doc.status = status
            doc.error_message = error_message
            if status in (DocStatus.INDEXED, DocStatus.FAILED):
                doc.index_attempts = 0   # read to its end: a later interruption is counted from the start
            db.commit()
    except Exception as e:
        logger.error(f"Failed to update doc {doc_id} status to {status}: {e}")
    finally:
        db.close()


def _display_name(doc_id: int) -> Optional[str]:
    """The name the user gave the file (the copy on disk has a hash prefix)."""
    db = SessionLocal()
    try:
        doc = db.query(models.Document).filter(models.Document.id == doc_id).first()
        return doc.filename if doc else None
    finally:
        db.close()



def _document_exists(doc_id: int) -> bool:
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        return db.query(models.Document.id).filter(models.Document.id == doc_id).first() is not None
    finally:
        db.close()

MAX_RESUMES = 3   # starts at which a cut-off document is read again before it is marked failed
INTERRUPTED = (DocStatus.UPLOADING, DocStatus.EXTRACTING, DocStatus.CHUNKING, DocStatus.EMBEDDING)


def resume_interrupted_indexing():
    """Documents whose indexing was cut off when StarkLLM closed (MSI night test of 2.3.0, N40: Moby-Dick stayed at
    "embedding" for good, with Re-index and Delete disabled). At the start they are indexed again, one after the
    other, in the background; a document whose file is gone is marked failed with what to do."""
    from app.core.protection import protection
    from app.db.session import SessionLocal
    while protection.locked:
        time.sleep(30)  # the files can be read once the app has unlocked them
    db = SessionLocal()
    try:
        rows = (db.query(models.Document, models.Workspace)
                .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
                .filter(models.Document.status.in_(INTERRUPTED)).order_by(models.Document.id).all())
        todo = [(d.id, w.id, w.user_id, d.filepath, d.index_attempts or 0) for d, w in rows]
    finally:
        db.close()
    for doc_id, workspace_id, user_id, path, attempts in todo:
        if attempts >= MAX_RESUMES:
            # a limit on how often a file is read again (reading it may need more memory than there is)
            _set_doc_status(doc_id, DocStatus.FAILED, error_message="Reading this file was interrupted several times. "
                            "It may be too large for this PC. Press \"Re-index\" to try again.")
            continue
        if not path or not os.path.exists(path):
            from app.services import meetings
            if meetings.resume(doc_id):
                continue  # a meeting cut off while it was written down: its recording is written down again
            _set_doc_status(doc_id, DocStatus.FAILED, error_message="Indexing was interrupted and the file is no longer "
                            "on this PC. Delete this entry and upload the file again.")
            continue
        logger.info(f"Document {doc_id}: indexing was interrupted when StarkLLM closed; indexing it again")
        # what it has in the index stays until the new passages are embedded (Ollama may not be running yet)
        _note_resume(doc_id, attempts + 1)
        netguard.start_thread(_index_document_background, doc_id, workspace_id, user_id, path).join()   # a mark of its own for each


def _note_resume(doc_id: int, attempts: int) -> None:
    """Counted before the file is read, so every start of a reading counts."""
    db = SessionLocal()
    try:
        db.query(models.Document).filter(models.Document.id == doc_id).update({"index_attempts": attempts})
        db.commit()
    finally:
        db.close()


def _by_phone(doc_id: int) -> Optional[bool]:
    """Whether the document came from a paired phone (kept with it, for reading it again after a restart)."""
    db = SessionLocal()
    try:
        row = db.query(models.Document.by_phone).filter(models.Document.id == doc_id).first()
        return None if row is None else bool(row[0])
    finally:
        db.close()


def _own_path(doc, user):
    """Where a document lies on this PC (it names the Windows account): only for the one who added it."""
    return doc.filepath if doc.added_by in (None, user.id) else None


def _start_indexing(db, doc, workspace_id: int, user_id: int, file_path: str, rebuild: bool = False):
    """Reads a document in the background. Where it came from is written down before the reading starts."""
    if netguard.is_phone_request() and not doc.by_phone:
        doc.by_phone = 1
        db.commit()
    return netguard.start_thread(_index_document_background, doc.id, workspace_id, user_id, file_path, *((True,) if rebuild else ()))


def _index_document_background(doc_id: int, workspace_id: int, user_id: int, file_path: str, rebuild: bool = False):
    """Background thread: runs the full indexing pipeline with status updates. rebuild: the user pressed "Re-index"
    (see rag_service.replace_passages)."""
    netguard.set_phone_request(bool(_by_phone(doc_id)) or netguard.is_phone_request())
    try:
        _set_doc_status(doc_id, DocStatus.EXTRACTING)
        # rag_service.add_document handles extraction, chunking, embedding internally.
        # We approximate the stages by updating status around the call.
        _set_doc_status(doc_id, DocStatus.CHUNKING)
        _set_doc_status(doc_id, DocStatus.EMBEDDING)

        # Run the synchronous rag_service call
        more = {"rebuild": True} if rebuild else {}
        # read to its end: from here on only the embedding is cut off when StarkLLM is closed, which may happen often
        rag_service.add_document(workspace_id, user_id, file_path, display_name=_display_name(doc_id),
                                 on_read=lambda: _note_resume(doc_id, 0), **more)
        if not _document_exists(doc_id):
            # deleted while it was being indexed (Delete is no longer disabled then): no vectors may stay behind
            try:
                rag_service.get_or_create_collection(workspace_id, user_id).delete(where={"source": file_path})
            except Exception as e:
                logger.warning(f"Could not remove vectors of deleted document {doc_id}: {e}")
            return

        _set_doc_status(doc_id, DocStatus.INDEXED)
        logger.info(f"Document {doc_id} indexed successfully.")
        if os.environ.get("STARKLLM_SUMMARIES", "on") != "off":
            from app.services import summaries
            summaries.enqueue(doc_id)  # large documents get layered summaries in the background
    except Exception as e:
        logger.error(f"Background indexing failed for doc {doc_id}: {e}", exc_info=True)
        _set_doc_status(doc_id, DocStatus.FAILED, error_message=describe_indexing_error(e))
        # The file stays on disk: the document entry still points to it, "Re-index" needs it after the cause is
        # fixed, and deleting the entry removes the file. (Deleting it here made every re-index of a failed
        # document answer "Original file is missing from disk".)


def _disk_name(prefix: str, display: str) -> str:
    """Name of the stored copy. While protection is on it carries nothing of the user's file name (the name is
    stored protected in the database); otherwise it is the hash prefix and the name, as before."""
    if protection.enabled:
        import secrets
        ext = os.path.splitext(display)[1].lower()
        return f"{prefix}{secrets.token_hex(4)}{ext if re.fullmatch(r'[.][a-z0-9]{1,8}', ext) else ''}"
    # a ":" on Windows would put the file into a hidden stream of another one; the name the user sees is kept elsewhere
    return f"{prefix}_" + re.sub(r'[<>:"|?*\x00-\x1f]', "_", display)


def _new_prefix() -> str:
    """The eight characters in front of a stored file's name, new for every file. They were made from the time of day,
    which on Windows moves in steps of about 15 ms: two files with the same name in one step got the same path, the
    second was written over the first, and the same-bytes check took both for one file."""
    import secrets
    while True:
        prefix = secrets.token_hex(4)
        try:
            if not any(name.startswith(prefix) for name in os.listdir(settings.UPLOAD_DIR)):
                return prefix
        except FileNotFoundError:
            return prefix


_HASHES: dict = {}  # path -> (size, mtime, sha256): files are hashed once


def _sha256(path: str) -> str:
    stat = os.stat(path)
    cached = _HASHES.get(path)
    if cached and cached[:2] == (stat.st_size, stat.st_mtime):
        return cached[2]
    _HASHES[path] = (stat.st_size, stat.st_mtime, vault.sha256(path))   # of the document itself, also if protected
    return _HASHES[path][2]


def _same_document(db, workspace_id: int, path: str, size: int):
    """A document of the workspace with exactly the same bytes (not a failed one), or None. Only files of the same size
    are hashed, so this stays quick with many documents."""
    candidates = (db.query(models.Document)
                  .filter(models.Document.workspace_id == workspace_id, models.Document.status != DocStatus.FAILED).all())
    digest = None
    for doc in candidates:
        try:
            if not doc.filepath or doc.filepath == path or vault.size(doc.filepath) != size:
                continue
            digest = digest or _sha256(path)
            if _sha256(doc.filepath) == digest:
                return doc
        except OSError:
            continue
    return None


_ADD_LOCKS: dict = {}               # workspace -> lock: the same-bytes check and the new entry are one step
_ADD_LOCKS_GUARD = threading.Lock()


def _adding_to(workspace_id: int):
    with _ADD_LOCKS_GUARD:
        return _ADD_LOCKS.setdefault(workspace_id, threading.Lock())


def _entry_unless_same(db, workspace_id: int, user_id: int, file_path: str, display_name: str, ext: str, size: int):
    """(document, duplicate): a new entry for the saved copy, or the document of the workspace with the same bytes (the
    copy is then removed). One caller at a time per workspace: a letter that comes by watched folder, mail and upload
    at once was stored several times."""
    with _adding_to(workspace_id):
        same = _same_document(db, workspace_id, file_path, size)
        if same is not None:
            os.remove(file_path)
            return same, True
        doc = models.Document(workspace_id=workspace_id, added_by=user_id, filename=display_name, filepath=file_path,
                              file_type=ext, status=DocStatus.UPLOADING)
        db.add(doc)
        db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, user_id)   # "Added by Anna" in a shared workspace
    return doc, False


def _register_saved_file(db, workspace_id: int, user_id: int, file_path: str, display_name: str, ext: str, size: int):
    """The second half of an upload, once the copy is in the upload folder: the same-bytes check, the document entry
    and the background indexing (text and OCR; facts, deadlines and the checks read the indexed text).
    Returns (document, duplicate). An upload and a letter from a watched folder both go through here."""
    # The same letter twice (uploaded again, or from the phone and the scanner) would be read twice and show its
    # dates and answers twice. Same bytes in this workspace: keep the one that is there.
    # A new one gets its entry at once, with status UPLOADING.
    doc, duplicate = _entry_unless_same(db, workspace_id, user_id, file_path, display_name, ext, size)
    if duplicate:
        logger.info(f"'{display_name}' is the same file as document {doc.id} ('{doc.filename}'); not added again")
        return doc, True

    # Kick off background indexing thread (does not block the HTTP response)
    _start_indexing(db, doc, workspace_id, user_id, file_path)
    return doc, False


def add_file_from_disk(db, workspace_id: int, user_id: int, source_path: str, display_name: str):
    """A file on this PC into the workspace, like an upload (watched folders, services/watch_service.py): a copy in
    the upload folder, encrypted while protection is on, then _register_saved_file. The file itself is only read.
    Returns (document, duplicate)."""
    display_name = os.path.basename(display_name)
    ext = os.path.splitext(display_name)[1].lower().lstrip(".")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    unique_prefix = _new_prefix()
    file_path = os.path.join(settings.UPLOAD_DIR, _disk_name(unique_prefix, display_name))
    try:
        with open(source_path, "rb") as src, vault.open_write(file_path, workspace_id) as out:
            shutil.copyfileobj(src, out)
    except BaseException:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise
    return _register_saved_file(db, workspace_id, user_id, file_path, display_name, ext, vault.size(file_path))


def store_document_bytes(db, workspace_id: int, user_id: int, filename: str, data: bytes):
    """The upload pipeline for a file that does not come from the browser (Letters from e-mail, docs/mail-import.md):
    stored protected while protection is on, a document of the workspace with the same bytes is kept instead
    (duplicate), otherwise a new document is read like an upload (text, OCR, facts, the checks for scams and for notes
    to the AI). Runs the reading in the calling thread: the caller is a background job. Returns (document, duplicate)."""
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    display = os.path.basename((filename or "").replace("\\", "/")) or "attachment"
    ext = (display.rsplit(".", 1)[-1] if "." in display else "").lower()
    prefix = _new_prefix()
    file_path = os.path.join(settings.UPLOAD_DIR, _disk_name(prefix, display))
    try:
        vault.write_bytes(file_path, data, workspace_id)   # encrypted on disk while protection is on
    except Exception:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise
    doc, duplicate = _entry_unless_same(db, workspace_id, user_id, file_path, display, ext, vault.size(file_path))
    if duplicate:
        return doc, True
    _index_document_background(doc.id, workspace_id, user_id, file_path)
    return doc, False


# The handlers that save, fetch or import a document are plain functions: FastAPI runs them in a worker thread. As
# "async def" their network and disk work stopped every other request and every running answer (they await nothing).

@router.post("/{workspace_id}/upload")
def upload_document(
    workspace_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    # Validate file extension
    ALLOWED_EXTENSIONS = {'pdf', 'txt', 'png', 'jpg', 'jpeg', 'webp', 'tif', 'tiff', 'md', 'markdown', 'csv', 'docx', 'xlsx', 'epub', 'pptx', 'html', 'json', 'xml', 'log'}
    # recordings (meetings, voice memos): written down with times by the speech model on this PC (R3)
    from app.services.recordings import RECORDING_EXTENSIONS, MAX_BYTES as RECORDING_MAX_BYTES
    ALLOWED_EXTENSIONS = ALLOWED_EXTENSIONS | {e.lstrip('.') for e in RECORDING_EXTENSIONS}
    ext = (file.filename.rsplit('.', 1)[-1] if '.' in file.filename else '').lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '.{ext}'. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}"
        )

    # Ensure upload directory exists
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    # Sanitize filename to avoid path traversal and collisions
    safe_name = os.path.basename(file.filename)
    # Add a short hash to avoid overwriting files with the same name
    unique_prefix = _new_prefix()
    safe_name = _disk_name(unique_prefix, safe_name)
    file_path = os.path.join(settings.UPLOAD_DIR, safe_name)

    try:
        with vault.open_write(file_path, workspace_id) as buffer:   # encrypted on disk while protection is on
            shutil.copyfileobj(file.file, buffer)
    except ProtectionLocked:
        if os.path.exists(file_path):
            os.remove(file_path)
        raise
    except Exception as e:
        logger.error(f"Failed to save uploaded file '{file.filename}': {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Failed to save file to disk: {str(e)[:200]}")

    # Validate file size after saving (100 MB; recordings 500 MB)
    is_recording = f".{ext}" in RECORDING_EXTENSIONS
    MAX_FILE_SIZE = RECORDING_MAX_BYTES if is_recording else 100 * 1024 * 1024
    actual_size = vault.size(file_path)
    if actual_size > MAX_FILE_SIZE:
        os.remove(file_path)
        size_mb = actual_size / (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Maximum allowed size is {MAX_FILE_SIZE // (1024 * 1024)} MB."
        )
    if actual_size == 0:
        os.remove(file_path)
        raise HTTPException(status_code=400, detail="Uploaded file is empty (0 bytes).")

    logger.info(f"File saved: '{file.filename}' ({actual_size} bytes) → {file_path}")

    doc, duplicate = _register_saved_file(db, workspace_id, current_user.id, file_path, file.filename, ext, actual_size)
    if duplicate:
        same = doc
        return {
            "id": same.id,
            "filename": same.filename,
            "filepath": _own_path(same, current_user),
            "file_type": same.file_type,
            "status": same.status,
            "error_message": same.error_message,
            "created_at": same.created_at.isoformat() if same.created_at else None,
            "file_size": actual_size,
            "duplicate": True,
        }

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filepath": doc.filepath,
        "file_type": doc.file_type,
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_size": actual_size,
    }


class IngestUrlRequest(BaseModel):
    url: str


@router.post("/{workspace_id}/ingest-url")
def ingest_url(
    workspace_id: int,
    req: IngestUrlRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Fetch and ingest an external webpage URL into the Workspace RAG.
    Extracts text, strips scripts/styles, saves as a clean Markdown/HTML file, and indexes in background.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    target_url = req.url.strip()
    if not target_url.startswith("http://") and not target_url.startswith("https://"):
        raise HTTPException(status_code=400, detail="Invalid URL. Must begin with http:// or https://")

    # Fetch webpage content
    from urllib.parse import urlparse

    try:
        page = netguard.fetch(
            target_url, feature="web_import",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StarkLLM-Scraper/1.0"},
            timeout=20,
        )
        html_raw = page.content.decode("utf-8", errors="replace")
    except Exception as e:
        logger.error(f"Failed to fetch URL {target_url}: {e}")
        raise HTTPException(status_code=400, detail=f"Could not fetch URL: {str(e)[:200]}")

    # Extract text and title
    page_title = _html_title(html_raw) or urlparse(target_url).netloc
    page_title = re.sub(r'[\\/*?:"<>|]', "", page_title)[:60]

    extractor = HTMLTextExtractor()
    extractor.feed(html_raw)
    clean_text = extractor.get_data().strip()
    if extractor.hidden and clean_text:
        # text the page hides from its readers (display:none, white, zero size) is not imported; the user is told
        from app.services import untrusted
        clean_text += "\n\n" + untrusted.hidden_marker(extractor.hidden)

    if not clean_text or len(clean_text) < 30:
        raise HTTPException(status_code=400, detail="Webpage contains no indexable text content.")

    # Save to upload dir as Markdown
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    unique_prefix = _new_prefix()
    safe_filename = f"{page_title or 'webpage'}.md"
    file_disk_name = _disk_name(unique_prefix, safe_filename)
    file_path = os.path.join(settings.UPLOAD_DIR, file_disk_name)

    markdown_content = f"# {page_title}\n\n**Source URL:** {target_url}\n\n---\n\n{clean_text}"
    vault.write_text(file_path, markdown_content, workspace_id)

    actual_size = vault.size(file_path)

    doc = models.Document(
        workspace_id=workspace_id,
        added_by=current_user.id,
        filename=safe_filename,
        filepath=file_path,
        file_type="md",
        status=DocStatus.UPLOADING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, current_user.id)   # "Added by Anna" in a shared workspace

    _start_indexing(db, doc, workspace_id, current_user.id, file_path)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filepath": doc.filepath,
        "file_type": doc.file_type,
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_size": actual_size,
        "source_url": target_url
    }


class IngestPageRequest(BaseModel):
    url: str
    title: str = ""
    text: str


@router.post("/{workspace_id}/ingest-page")
def ingest_page(
    workspace_id: int,
    req: IngestPageRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Keep a page of a web task (docs/web-tasks.md) as a document of the workspace: the text that StarkLLM's browser
    window shows, sent by the desktop app. Unlike ingest-url the engine fetches nothing: no connection, and the page
    is the one the user saw (after a search or a sign-in), not a fresh copy.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    target_url = req.url.strip()
    if not re.match(r"^https?://\S+$", target_url) or len(target_url) > 2000:
        raise HTTPException(status_code=400, detail="Invalid URL. Must begin with http:// or https://")
    clean_text = (req.text or "").strip()[:500000]
    if len(clean_text) < 30:
        raise HTTPException(status_code=400, detail="The page contains no text to keep.")

    from urllib.parse import urlparse

    page_title = re.sub(r'[\\/*?:"<>|\r\n\t]', "", (req.title or "").strip())[:60] or urlparse(target_url).netloc[:60]
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    unique_prefix = _new_prefix()
    safe_filename = f"{page_title or 'webpage'}.md"
    file_disk_name = _disk_name(unique_prefix, safe_filename)
    file_path = os.path.join(settings.UPLOAD_DIR, file_disk_name)
    markdown_content = f"# {page_title}\n\n**Source URL:** {target_url}\n\n---\n\n{clean_text}"
    vault.write_text(file_path, markdown_content, workspace_id)
    actual_size = vault.size(file_path)

    doc = models.Document(
        workspace_id=workspace_id,
        added_by=current_user.id,
        filename=safe_filename,
        filepath=file_path,
        file_type="md",
        status=DocStatus.UPLOADING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, current_user.id)   # "Added by Anna" in a shared workspace

    _start_indexing(db, doc, workspace_id, current_user.id, file_path)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "status": doc.status,
        "file_size": actual_size,
        "source_url": target_url,
    }


class IngestYoutubeRequest(BaseModel):
    url: str


def _extract_youtube_id(url: str):
    url = url.strip()
    patterns = [
        r"(?:v=|\/v\/|youtu\.be\/|embed\/|shorts\/|^)([0-9A-Za-z_-]{11})(?:[?&/]|$)",
    ]
    for pattern in patterns:
        m = re.search(pattern, url)
        if m:
            return m.group(1)
    return None


@router.post("/{workspace_id}/ingest-youtube")
def ingest_youtube(
    workspace_id: int,
    req: IngestYoutubeRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Fetch and ingest a YouTube video transcript into the Workspace RAG.
    Retrieves video title, extracts transcript, formats with timestamps, and indexes in background.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    video_id = _extract_youtube_id(req.url)
    if not video_id:
        raise HTTPException(status_code=400, detail="Invalid YouTube URL. Please provide a valid video link or video ID.")

    import json

    # Fetch title & author via YouTube oEmbed
    video_title = f"YouTube Video {video_id}"
    channel_title = "YouTube"
    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        data = netguard.fetch(
            oembed_url, feature="youtube_import",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StarkLLM-Scraper/1.0"},
            timeout=10,
        ).json()
        video_title = data.get("title", video_title)
        channel_title = data.get("author_name", channel_title)
    except Exception as e:
        logger.warning(f"Could not fetch YouTube oEmbed title for {video_id}: {e}")

    # Fetch transcript using youtube_transcript_api
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        # the library brings its own HTTP client (without a time limit): the network layer records it, refuses it
        # while offline, and gives up after a minute
        with netguard.external("youtube_import", "www.youtube.com", purpose="Transcript of the video the user entered"):
            def read_transcript():
                yt_api = YouTubeTranscriptApi()
                transcript_list = yt_api.list(video_id)
                transcript = None
                try:
                    transcript = transcript_list.find_transcript(['en', 'de'])
                except Exception:
                    for t in transcript_list:
                        transcript = t
                        break

                if not transcript:
                    raise HTTPException(status_code=400, detail="No transcript or subtitles available for this YouTube video.")
                return transcript, transcript.fetch()

            transcript, fetched = netguard.within(netguard.FETCH_SECONDS, read_transcript)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to fetch YouTube transcript for {video_id}: {e}")
        raise HTTPException(status_code=400, detail=f"Could not extract transcript: {str(e)[:250]}")

    lines = []
    for snippet in fetched:
        start_sec = int(snippet.start) if hasattr(snippet, 'start') else int(snippet.get('start', 0))
        text = snippet.text if hasattr(snippet, 'text') else snippet.get('text', '')
        m = start_sec // 60
        s = start_sec % 60
        lines.append(f"[{m:02d}:{s:02d}] {text}")

    full_transcript_text = "\n".join(lines).strip()
    if not full_transcript_text:
        raise HTTPException(status_code=400, detail="Transcript is empty.")

    safe_title = re.sub(r'[\\/*?:"<>|]', "", video_title)[:60].strip() or f"youtube_{video_id}"
    safe_filename = f"{safe_title}.md"
    unique_prefix = _new_prefix()
    file_disk_name = _disk_name(unique_prefix, safe_filename)
    file_path = os.path.join(settings.UPLOAD_DIR, file_disk_name)

    lang_name = transcript.language if hasattr(transcript, 'language') else 'Unknown'
    markdown_content = (
        f"# {video_title}\n\n"
        f"**Channel:** {channel_title}\n\n"
        f"**Source Video:** https://www.youtube.com/watch?v={video_id}\n\n"
        f"**Language:** {lang_name}\n\n"
        f"---\n\n"
        f"## Transcript\n\n"
        f"{full_transcript_text}\n"
    )

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    vault.write_text(file_path, markdown_content, workspace_id)

    actual_size = vault.size(file_path)

    doc = models.Document(
        workspace_id=workspace_id,
        added_by=current_user.id,
        filename=safe_filename,
        filepath=file_path,
        file_type="md",
        status=DocStatus.UPLOADING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, current_user.id)   # "Added by Anna" in a shared workspace

    _start_indexing(db, doc, workspace_id, current_user.id, file_path)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filepath": doc.filepath,
        "file_type": doc.file_type,
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_size": actual_size,
        "source_url": f"https://www.youtube.com/watch?v={video_id}",
        "video_title": video_title
    }


# --- GitHub Repository Connector ---

class IngestGithubRequest(BaseModel):
    repo_url: str
    branch: Optional[str] = None
    max_files: Optional[int] = 25


def _parse_github_repo(url: str):
    url = url.strip()
    m = re.search(r"(?:https?:\/\/)?(?:www\.)?github\.com\/([^\/\s]+)\/([^\/\s#?]+)", url)
    if m:
        owner = m.group(1)
        repo = m.group(2).removesuffix(".git")
        return owner, repo
    m2 = re.match(r"^([a-zA-Z0-9_.-]+)\/([a-zA-Z0-9_.-]+)$", url)
    if m2:
        return m2.group(1), m2.group(2).removesuffix(".git")
    return None, None


@router.post("/{workspace_id}/ingest-github")
def ingest_github(
    workspace_id: int,
    req: IngestGithubRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Fetch and ingest a GitHub repository into the Workspace RAG.
    Parses repo tree, extracts key documentation, configuration, and source files,
    compiles into a unified structured Markdown document, and indexes in background.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    owner, repo_name = _parse_github_repo(req.repo_url)
    if not owner or not repo_name:
        raise HTTPException(
            status_code=400,
            detail="Invalid GitHub repository. Format: https://github.com/owner/repo or owner/repo"
        )

    import json

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StarkLLM-Agent/1.0",
        "Accept": "application/vnd.github.v3+json"
    }

    # 1. Fetch repo metadata
    repo_meta_url = f"https://api.github.com/repos/{owner}/{repo_name}"
    try:
        meta = _github_get(repo_meta_url, headers, 12).json()
    except requests.exceptions.HTTPError as he:
        code = he.response.status_code if he.response is not None else 0
        if code == 404:
            raise HTTPException(status_code=404, detail=f"GitHub repository '{owner}/{repo_name}' not found or is private.")
        elif code == 403:
            raise HTTPException(status_code=429, detail="GitHub API rate limit exceeded. Please wait a moment and try again.")
        else:
            raise HTTPException(status_code=400, detail=f"GitHub API error: HTTP {code}")
    except Exception as e:
        logger.error(f"Failed to query GitHub API for {owner}/{repo_name}: {e}")
        raise HTTPException(status_code=400, detail=f"Could not connect to GitHub: {str(e)[:200]}")

    default_branch = req.branch or meta.get("default_branch", "main")
    description = meta.get("description") or "No description provided."
    stars = meta.get("stargazers_count", 0)
    language = meta.get("language") or "General"
    topics = ", ".join(meta.get("topics", [])) or "None"

    # 2. Fetch git tree recursively
    tree_url = f"https://api.github.com/repos/{owner}/{repo_name}/git/trees/{default_branch}?recursive=1"
    try:
        tree_data = _github_get(tree_url, headers, 15).json()
    except Exception as e:
        logger.error(f"Failed to fetch git tree for {owner}/{repo_name} ({default_branch}): {e}")
        raise HTTPException(status_code=400, detail=f"Could not fetch file tree for branch '{default_branch}': {str(e)[:200]}")

    raw_tree = tree_data.get("tree", [])
    if not raw_tree:
        raise HTTPException(status_code=400, detail="Repository appears to be empty.")

    # 3. Filter files
    EXCLUDED_PREFIXES = (
        ".git/", "node_modules/", "dist/", "build/", "vendor/", "__pycache__/",
        ".next/", "venv/", ".venv/", "env/", ".idea/", ".vscode/", "coverage/",
        "target/", ".github/workflows/"
    )
    EXCLUDED_FILENAMES = {
        "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "cargo.lock",
        "poetry.lock", "composer.lock", "gemfile.lock"
    }
    ALLOWED_EXTENSIONS = {
        ".py", ".js", ".jsx", ".ts", ".tsx", ".md", ".json", ".yaml", ".yml",
        ".go", ".rs", ".html", ".css", ".sql", ".sh", ".txt", ".toml", ".rst",
        ".cpp", ".c", ".h", ".cs", ".java", ".rb", ".php"
    }

    candidate_files = []
    for item in raw_tree:
        if item.get("type") != "blob":
            continue
        p = item.get("path", "")
        if any(p.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            continue
        fname = os.path.basename(p).lower()
        if fname in EXCLUDED_FILENAMES:
            continue
        _, ext = os.path.splitext(fname)
        if ext in ALLOWED_EXTENSIONS or fname in ("readme", "license", "dockerfile"):
            size = item.get("size", 0)
            if size <= 120_000:
                candidate_files.append((p, size))

    if not candidate_files:
        raise HTTPException(status_code=400, detail="No readable text or code files found in this repository.")

    def file_priority(item):
        path = item[0].lower()
        if "readme" in path:
            return 0
        if "architecture" in path or "contributing" in path:
            return 1
        if path.startswith("docs/"):
            return 2
        if any(path.endswith(ext) for ext in (".py", ".js", ".ts", ".jsx", ".tsx", ".go", ".rs")):
            return 3
        return 4

    candidate_files.sort(key=file_priority)
    max_count = min(req.max_files or 20, 30)
    selected_files = candidate_files[:max_count]

    # 4. Fetch content for each selected file
    file_sections = []
    file_tree_list = [p for p, _ in candidate_files[:50]]

    for path, _ in selected_files:
        raw_url = f"https://raw.githubusercontent.com/{owner}/{repo_name}/{default_branch}/{path}"
        try:
            content = _github_get(raw_url, {"User-Agent": "StarkLLM-Scraper/1.0"}, 10).content.decode("utf-8", errors="replace")
            ext = path.rsplit(".", 1)[-1] if "." in path else ""
            file_sections.append(f"### File: `{path}`\n```{ext}\n{content}\n```")
        except Exception as err:
            logger.warning(f"Could not fetch file {path}: {err}")

    if not file_sections:
        raise HTTPException(status_code=400, detail="Failed to fetch contents of repository files.")

    # 5. Assemble Markdown
    tree_preview = "\n".join(f"- `{f}`" for f in file_tree_list[:30])
    if len(file_tree_list) > 30:
        tree_preview += f"\n- ... and {len(file_tree_list) - 30} more files"

    markdown_content = (
        f"# GitHub Repository: {owner}/{repo_name}\n\n"
        f"**Repository URL:** https://github.com/{owner}/{repo_name}\n\n"
        f"**Description:** {description}\n\n"
        f"**Default Branch:** {default_branch} | **Primary Language:** {language} | **Stars:** {stars}\n\n"
        f"**Topics:** {topics}\n\n"
        f"---\n\n"
        f"## Repository File Structure\n\n"
        f"{tree_preview}\n\n"
        f"---\n\n"
        f"## Source Code and Documentation ({len(file_sections)} files indexed)\n\n"
        + "\n\n---\n\n".join(file_sections)
    )

    safe_title = f"{owner}_{repo_name}_repo"
    safe_filename = f"{safe_title}.md"
    unique_prefix = _new_prefix()
    file_disk_name = _disk_name(unique_prefix, safe_filename)
    file_path = os.path.join(settings.UPLOAD_DIR, file_disk_name)

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    vault.write_text(file_path, markdown_content, workspace_id)

    actual_size = vault.size(file_path)

    doc = models.Document(
        workspace_id=workspace_id,
        added_by=current_user.id,
        filename=safe_filename,
        filepath=file_path,
        file_type="md",
        status=DocStatus.UPLOADING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, current_user.id)   # "Added by Anna" in a shared workspace

    _start_indexing(db, doc, workspace_id, current_user.id, file_path)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filepath": doc.filepath,
        "file_type": doc.file_type,
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_size": actual_size,
        "source_url": f"https://github.com/{owner}/{repo_name}",
        "repo_name": f"{owner}/{repo_name}"
    }


# --- Quick Note / Raw Text Ingestion ---

class IngestNoteRequest(BaseModel):
    title: str
    content: str


@router.post("/{workspace_id}/ingest-note")
def ingest_note(
    workspace_id: int,
    req: IngestNoteRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """
    Ingest a direct custom text note or markdown snippet into the Workspace RAG.
    """
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    title = req.title.strip() if req.title else "Untitled Note"
    content = req.content.strip()
    if not content:
        raise HTTPException(status_code=400, detail="Note content cannot be empty.")


    safe_title = re.sub(r'[\\/*?:"<>|]', "", title)[:60].strip() or "note"
    safe_filename = f"{safe_title}.md"
    unique_prefix = _new_prefix()
    file_disk_name = _disk_name(unique_prefix, safe_filename)
    file_path = os.path.join(settings.UPLOAD_DIR, file_disk_name)

    markdown_content = f"# {title}\n\n---\n\n{content}"

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    vault.write_text(file_path, markdown_content, workspace_id)

    actual_size = vault.size(file_path)

    doc = models.Document(
        workspace_id=workspace_id,
        added_by=current_user.id,
        filename=safe_filename,
        filepath=file_path,
        file_type="md",
        status=DocStatus.UPLOADING,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    household.note_document_added(db, doc, current_user.id)   # "Added by Anna" in a shared workspace

    _start_indexing(db, doc, workspace_id, current_user.id, file_path)

    return {
        "id": doc.id,
        "filename": doc.filename,
        "filepath": doc.filepath,
        "file_type": doc.file_type,
        "doc_type": "note",
        "status": doc.status,
        "error_message": doc.error_message,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "file_size": actual_size,
        "title": title
    }



@router.get("/{workspace_id}")
def get_documents(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    from app.services import summaries
    summaries.note_workspace(workspace_id)  # its documents get their summaries first

    docs = db.query(models.Document).filter(
        models.Document.workspace_id == workspace_id
    ).order_by(models.Document.created_at.desc()).all()

    added = household.names(db, [d.added_by for d in docs]) if ws.shared else {}
    result = []
    for d in docs:
        exists = os.path.exists(d.filepath) if d.filepath else False
        size = vault.size(d.filepath) if exists else 0

        # If file is missing but was supposedly indexed, override status
        effective_status = d.status
        if not exists and d.status == DocStatus.INDEXED:
            effective_status = "missing"

        doc_title = d.filename.rsplit('.', 1)[0] if '.' in d.filename else d.filename
        is_note = d.file_type == "md"
        result.append({
            "id": d.id,
            "filename": d.filename,
            "title": doc_title,
            "filepath": _own_path(d, current_user),
            "file_type": d.file_type,
            "doc_type": "note" if is_note else "document",
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "file_size": size,
            "status": effective_status,
            "error_message": d.error_message,
            "summary_status": d.summary_status,
            "added_by": added.get(d.added_by),   # shared workspace: who added it
        })

    return result


@router.get("/{workspace_id}/documents/{document_id}/status")
def get_document_status(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Lightweight polling endpoint: returns current status of a single document."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    exists = os.path.exists(doc.filepath) if doc.filepath else False
    effective_status = doc.status
    if not exists and doc.status == DocStatus.INDEXED:
        effective_status = "missing"

    return {"id": doc.id, "status": effective_status, "error_message": doc.error_message}


@router.get("/{workspace_id}/preview/{document_id}")
async def preview_document(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    try:
        collection = await asyncio.to_thread(rag_service.get_or_create_collection, workspace_id, current_user.id)
        preview_text = await asyncio.to_thread(rag_service.get_document_preview, collection, doc.filepath)
        return {"document_id": document_id, "filename": doc.filename, "preview": preview_text}
    except Exception as e:
        logger.error(f"Error generating preview: {e}")
        return {"document_id": document_id, "filename": doc.filename, "preview": "Error generating preview."}


@router.post("/{workspace_id}/documents/{document_id}/reindex")
def reindex_document(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Re-parse and embed a document into ChromaDB with status tracking."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=400, detail="The original file is no longer on this PC. Delete this entry and upload the file again.")

    # Set status to EXTRACTING to let client know re-index started
    doc.status = DocStatus.EXTRACTING
    doc.error_message = None
    doc.index_attempts = 0
    doc.summary_status = None
    if netguard.is_phone_request():
        doc.by_phone = 1
    db.commit()
    from app.services import summaries
    summaries.remove(doc.filepath)  # written again after the new index

    # Re-index in background thread; the old passages are replaced when the new ones are embedded
    _start_indexing(db, doc, workspace_id, current_user.id, doc.filepath, rebuild=True)

    return {"status": "reindexing", "document_id": document_id}


@router.delete("/{workspace_id}/documents/{document_id}")
async def delete_document(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete a document from DB and remove its vectors from ChromaDB."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    if not household.may_delete_document(db, ws, doc, current_user.id):
        raise HTTPException(status_code=403, detail="In a shared workspace only the owner and the person who added a document can delete it.")

    # The search index first: while its text is there, the record and the file stay (they are what would delete it). The
    # error was logged and forgotten, and the deleted letter could still be found.
    from app.core.index_retry import IndexBusy, IndexDamaged, answer, is_locked, retry_locked
    path = doc.filepath

    def forget_text():
        retry_locked(lambda: rag_service.get_or_create_collection(workspace_id, current_user.id).delete(where={"source": path}))
    try:
        if path:
            await asyncio.to_thread(forget_text)
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.error(f"Could not remove the text of document {document_id} from the search index, it was not deleted: {e}")
        raise HTTPException(status_code=503, detail=answer(IndexBusy() if is_locked(e) else IndexDamaged()))

    # Remove file from disk
    try:
        if doc.filepath:
            from app.services import summaries
            summaries.remove(doc.filepath)
        if doc.filepath and os.path.exists(doc.filepath):
            os.remove(doc.filepath)
    except Exception as e:
        logger.warning(f"Could not remove file {doc.filepath} from disk: {e}")

    if ws.shared:
        household.log(db, ws.id, current_user.id, "document_deleted", detail=doc.filename)
    db.delete(doc)
    db.commit()
    return {"status": "deleted", "document_id": document_id}


@router.get("/{workspace_id}/documents/{document_id}/file")
def get_document_file(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Serve the raw file with appropriate media type for inline preview/streaming."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")

    ext = (doc.file_type or "").lower().strip(".")
    media_map = {
        "pdf": "application/pdf",
        "txt": "text/plain; charset=utf-8",
        "md": "text/markdown; charset=utf-8",
        "json": "application/json; charset=utf-8",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "webp": "image/webp",
        "html": "text/plain; charset=utf-8",  # never rendered as a page from this origin
        "csv": "text/csv; charset=utf-8",
        # recordings play in the document viewer
        "mp3": "audio/mpeg", "m4a": "audio/mp4", "aac": "audio/aac", "wav": "audio/wav", "ogg": "audio/ogg", "oga": "audio/ogg",
        "opus": "audio/ogg", "flac": "audio/flac", "webm": "audio/webm", "mp4": "video/mp4", "mov": "video/quicktime",
    }
    media_type = media_map.get(ext, "application/octet-stream")
    return vault.file_response(doc.filepath, media_type, doc.filename)


TEXT_FILE_TYPES = {"txt", "md", "markdown", "csv", "json", "xml", "log", "html"}
PICTURE_FILE_TYPES = {"png", "jpg", "jpeg", "webp"}  # shown by the viewer; TIFF is not shown by browsers


def _indexed_pages(workspace_id: int, user_id: int, filepath: str) -> dict:
    """The indexed text of one document, joined per page (1-based); files without pages are page 1."""
    try:
        got = rag_service.get_or_create_collection(workspace_id, user_id).get(
            where={"source": filepath}, include=["documents", "metadatas"])
    except Exception as e:
        logger.warning(f"Could not read the indexed text of {filepath}: {e}")
        return {}
    parts = {}
    for text, meta in zip(got.get("documents") or [], got.get("metadatas") or []):
        meta = meta or {}
        if meta.get("type") == "table":
            continue  # the cells of a table once more, already in the text of the page
        try:
            page = int(meta["page"]) + 1 if meta.get("page") is not None else 1
        except (TypeError, ValueError):
            page = 1
        parts.setdefault(page, []).append((meta.get("chunk") or meta.get("chunk_index") or 0, text or ""))
    return {page: "\n\n".join(t for _, t in sorted(items, key=lambda x: x[0])) for page, items in parts.items()}


@router.get("/{workspace_id}/documents/{document_id}/facts")
def get_document_facts(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """What StarkLLM understood of a document (type, sender, date, reference numbers, amounts, bank accounts, dates),
    each value with the page and line it stands on. Found by rules over the indexed text, never by the model."""
    from app.services.facts_service import document_facts_cached
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id, household.ws_visible(current_user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = db.query(models.Document).filter(
        models.Document.id == document_id, models.Document.workspace_id == workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"id": doc.id, "filename": doc.filename,
            "facts": document_facts_cached(_indexed_pages(workspace_id, current_user.id, doc.filepath), doc.filename, doc.created_at)}


@router.get("/{workspace_id}/documents/{document_id}/health")
async def get_document_health(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Document health (2.7): what StarkLLM could read from the document (the first part of the text, passages, pages,
    OCR and its languages) and what may be missing (empty pages, little text, password, tracked changes, flattened
    tables, a reading error). From the indexed passages and the file itself; see services/document_health.py."""
    from app.services import document_health
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id, household.ws_visible(current_user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = db.query(models.Document).filter(
        models.Document.id == document_id, models.Document.workspace_id == workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    filepath, file_type, status, error = doc.filepath, doc.file_type or "", doc.status, doc.error_message

    def collect():
        passages = []
        if filepath:
            try:
                got = rag_service.get_or_create_collection(workspace_id, current_user.id).get(
                    where={"source": filepath}, include=["documents", "metadatas"])
                passages = list(zip(got.get("documents") or [], got.get("metadatas") or []))
            except ProtectionLocked:
                raise
            except Exception as e:
                logger.warning(f"document health: passages of document {document_id} not readable: {e}")
        exists = bool(filepath and os.path.exists(filepath))
        effective = "missing" if not exists and status == DocStatus.INDEXED else status
        info = document_health.inspect_file(filepath, file_type) if exists else {}
        return effective, document_health.health(status=effective, error_message=error, file_type=file_type,
                                                 passages=passages, file_info=info)

    effective, result = await asyncio.to_thread(collect)
    return {"id": doc.id, "filename": doc.filename, "file_type": file_type, "status": effective, **result}


@router.get("/{workspace_id}/documents/{document_id}/content")
def get_document_content(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Retrieve extracted text and page breakdown of a document for deep citations."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")

    doc = db.query(models.Document).filter(
        models.Document.id == document_id,
        models.Document.workspace_id == workspace_id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")

    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")

    ext = (doc.file_type or "").lower().strip(".")
    # Photos, scans, Word and Excel files: the text StarkLLM indexed (OCR included), page by page
    indexed = _indexed_pages(workspace_id, current_user.id, doc.filepath)
    pages = []

    if ext == "pdf":
        try:
            from app.services import pdf_reader
            with vault.plain_path(doc.filepath) as readable, pdf_reader.open(readable) as pdf:
                if pdf.needs_pass:
                    raise pdf_reader.PdfError("document closed or encrypted")
                for p_no in range(pdf.readable_pages()):
                    try:
                        txt = pdf[p_no].text().strip()
                    except pdf_reader.TooComplex:
                        txt = pdf_reader.left_out_note(p_no + 1)
                    # a scanned page has no text layer; show what OCR read from it
                    pages.append({"page": p_no + 1, "text": txt or indexed.get(p_no + 1, "")})
        except Exception as e:
            logger.error(f"Error reading PDF content: {e}")
            pages = [{"page": n, "text": t} for n, t in sorted(indexed.items())]
    elif ext in TEXT_FILE_TYPES:
        try:
            pages.append({"page": 1, "text": vault.read_text(doc.filepath)})
        except Exception as e:
            logger.error(f"Error reading document text: {e}")
    else:
        pages = [{"page": n, "text": t} for n, t in sorted(indexed.items())]

    full_text = "\n\n".join(p["text"] for p in pages if p["text"])

    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "page_count": len(pages),
        "pages": pages,
        "full_text": full_text,
        "is_image": ext in PICTURE_FILE_TYPES,
        "is_recording": f".{ext}" in _recording_extensions(),
    }


def _document_tables(workspace_id: int, document_id: int, db: Session, user) -> tuple:
    """The document and its tables (services/document_tables.py); read from the file each time, on this PC."""
    from app.services import document_tables
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id, household.ws_visible(user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = db.query(models.Document).filter(
        models.Document.id == document_id, models.Document.workspace_id == workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    ext = "." + (doc.file_type or "").lower().strip(".")
    if not document_tables.reader_for(ext):
        return doc, []
    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")
    try:
        with vault.plain_path(doc.filepath) as readable:
            return doc, document_tables.tables_of(readable, ext)
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning(f"Tables of document {document_id} could not be read: {e}")
        return doc, []


@router.get("/{workspace_id}/documents/{document_id}/tables")
def get_document_tables(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """The ruled tables of a document (PDF so far), for the preview in the document viewer: rows of cell texts, cells
    named like in a spreadsheet (B3) by the viewer and by the answers."""
    from app.services import document_tables
    doc, tables = _document_tables(workspace_id, document_id, db, current_user)
    return {"id": doc.id, "filename": doc.filename, "supported": document_tables.supported(),
            "tables": [{**t, "columns": max((len(r) for r in t["rows"]), default=0)} for t in tables]}


@router.get("/{workspace_id}/documents/{document_id}/tables/export")
def export_document_tables(
    workspace_id: int,
    document_id: int,
    format: str = "xlsx",
    table: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """One table as CSV, or one or all tables as an Excel file (one sheet per table). Made on this PC."""
    from fastapi.responses import Response
    from urllib.parse import quote
    from app.services import document_tables
    if format not in ("csv", "xlsx"):
        raise HTTPException(status_code=400, detail="format must be csv or xlsx")
    doc, tables = _document_tables(workspace_id, document_id, db, current_user)
    if table is not None:
        tables = [t for t in tables if t["number"] == table]
    if not tables:
        raise HTTPException(status_code=404, detail="No table found")
    stem = os.path.splitext(os.path.basename(doc.filename or "document"))[0] or "document"
    if format == "csv":
        if len(tables) != 1:
            raise HTTPException(status_code=400, detail="CSV holds one table: choose it with ?table=")
        data, media, name = document_tables.to_csv(tables[0]["rows"]), "text/csv; charset=utf-8", f"{stem}-table-{tables[0]['number']}.csv"
    else:
        suffix = f"-table-{tables[0]['number']}" if table is not None else "-tables"
        data = document_tables.to_xlsx(tables)
        media, name = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{stem}{suffix}.xlsx"
    return Response(content=data, media_type=media,
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})


def _recording_extensions():
    from app.services.recordings import RECORDING_EXTENSIONS
    return RECORDING_EXTENSIONS


@router.get("/{workspace_id}/documents/lookup")
def lookup_document_by_name(
    workspace_id: int,
    filename: str,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Lookup document by filename to support inline citation jumping."""
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id,
        household.ws_visible(current_user.id)
    ).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    clean_name = filename.strip()
    # Remove citation page patterns like '(Page 4)' or '[Page 4]'
    clean_name = re.sub(r'[\(\[]Page\s*\d+[\)\]]', '', clean_name).strip()

    if protection.enabled:
        # file names are stored protected: compare here (services/label_search.py)
        pairs = db.query(models.Document.id, models.Document.filename).filter(
            models.Document.workspace_id == workspace_id).order_by(models.Document.id).all()
        hit = next((i for i, name in pairs if name == clean_name), None)
        if hit is None:
            hit = next(iter(label_search.matching_ids(pairs, clean_name, 1)), None)
        doc = db.get(models.Document, hit) if hit is not None else None
    else:
        doc = db.query(models.Document).filter(
            models.Document.workspace_id == workspace_id,
            models.Document.filename == clean_name
        ).first()

        if not doc:
            # Try case-insensitive or partial match
            doc = None if not clean_name else db.query(models.Document).filter(
                models.Document.workspace_id == workspace_id,
                models.Document.filename.icontains(clean_name, autoescape=True)
            ).first()

    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{filename}' not found")

    return {
        "id": doc.id,
        "filename": doc.filename,
        "file_type": doc.file_type,
        "status": doc.status
    }

