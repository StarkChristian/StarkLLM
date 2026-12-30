from app.core import onnx_quiet  # noqa: F401  (before anything that may load onnxruntime)
import logging
import time

from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool
from app.core import config
from app.core.config import settings
logger = logging.getLogger(__name__)
_STARTED = time.monotonic()        # the desktop app waits 10 minutes from here (index_repair.BUDGET)

# A restore that could not be put in place while the engine ran (locked files) is finished now, before anything
# opens the database or the vector store.
try:
    from app.services import backup_service as _backup_service
    _restored = _backup_service.apply_pending_restore()
    if _restored and _restored.get("data_key"):
        from app.core.protection import protection as _protection
        _protection.set_key(__import__("base64").b64decode(_restored["data_key"]))
except Exception as _e:
    logger.error("Pending restore could not be applied: %s", _e)
    # never stop the engine from starting, with one exception: part of the data is not in its place and could not be
    # moved (files in use). Started now, the app would show an empty database and the user would begin again in it.
    if getattr(_e, "code", "") == "restore_incomplete":
        raise

# A search index that was being saved when the PC or the engine was stopped is found and built again before anything
# opens it: opening it can end the engine (app/core/index_repair.py).
_index_state = "ok"
try:
    from app.core import index_repair as _index_repair
    if not _backup_service.pending_restore():
        _index_state = _index_repair.repair_at_start(settings.CHROMA_PERSIST_DIRECTORY, started=_STARTED)["state"]
except Exception as _e:
    logger.error("The search index was not checked: %s", _e)

# What deleted documents left in the files of the search index is removed here, while nothing has opened it yet
# (importing app.api opens it).
try:
    from app.core import chroma_clean as _chroma_clean
    from app.core.protection import protection as _protection_state
    if _index_state != "unfinished":                          # the time of this start is used up
        _chroma_clean.clean_at_start(settings.CHROMA_PERSIST_DIRECTORY, restore_pending=_backup_service.pending_restore(),
                                     protection_state=_protection_state.state())
except Exception as _e:
    logger.error("The search index was not cleaned: %s", _e)

# Folders of deleted collections that an engine left behind (it frees them while it runs, chroma_store.release_now) are
# removed here too, also when the clean-up above is skipped; and ChromaDB may trim its log.
try:
    from app.core import chroma_store as _chroma_store
    if not _backup_service.pending_restore():
        _chroma_store.sweep_at_start(settings.CHROMA_PERSIST_DIRECTORY)
except Exception as _e:
    logger.error("The search index folders were not checked: %s", _e)

from app.db.session import engine
from app.api import api_router
from app.core import app_auth, netguard
from app.core.protection import ProtectionLocked
from sqlalchemy.exc import StatementError
from app.services import vault
import os

# Create database tables, and add columns to existing tables if they don't exist
from app.db.schema import ensure_schema
ensure_schema(engine)

# Decrypted scratch copies of protected documents never survive a restart
vault.wipe_temp()



class _PathOnly(logging.Filter):
    """The access log names the path of a request, never what was asked for (search texts, file names after the "?")."""

    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) == 5 and "?" in str(record.args[2]):
            record.args = (*record.args[:2], str(record.args[2]).split("?", 1)[0], *record.args[3:])
        return True


logging.getLogger("uvicorn.access").addFilter(_PathOnly())

# Create upload directory if it doesn't exist
os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.CHROMA_PERSIST_DIRECTORY, exist_ok=True)

# Pages of other ports that may use the engine from a browser: the published ports, and dev servers only in dev mode
# (app/core/origins.py). The engine's own page needs no CORS.
from app.core import origins as _origins

CORS_HEADERS = {
    "Access-Control-Allow-Methods": "GET, POST, PUT, DELETE, OPTIONS, PATCH",
    "Access-Control-Allow-Headers": "Content-Type, Authorization, Accept, Origin, X-Requested-With",
    "Access-Control-Allow-Credentials": "true",
    "Access-Control-Expose-Headers": "X-Chat-ID, X-KB-Used, X-KB-Sources, X-WS-Sources, X-Web-Sources, X-Web-Sources-Urls, X-Cloud-Provider, X-Chat-Renamed, X-Question-ID",
    "Access-Control-Max-Age": "600",
}

# The pages that describe the API (/docs, /redoc, /openapi.json) are off: the app's own origin has
# no page but the app. Developers turn them on with STARKLLM_API_DOCS=1.
_API_DOCS = os.getenv("STARKLLM_API_DOCS", "") == "1"

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    docs_url="/docs" if _API_DOCS else None,
    redoc_url="/redoc" if _API_DOCS else None,
    openapi_url="/openapi.json" if _API_DOCS else None,
)

# The same policy as the <meta> tag of the built page (frontend/vite.config.js), sent as a header too: it holds from the
# first byte and for every file of the UI; only a header can forbid framing. Keep both equal (tests/test_ui_headers.py).
UI_CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "media-src 'self' data: blob:",
    "font-src 'self' data:",
    "connect-src 'self'",
    "worker-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))
# Everything else the engine answers (JSON, files) is data, never a page that runs something
DATA_CSP = "default-src 'none'; frame-ancestors 'none'; sandbox"


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    if not _API_DOCS:
        response.headers.setdefault("Content-Security-Policy", DATA_CSP)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    return response


# ---------------------------------------------------------------------------
# Bulletproof CORS middleware — pure ASGI, wraps every response including
# error responses raised by OAuth2PasswordBearer / HTTPException / 500s.
# ---------------------------------------------------------------------------
@app.middleware("http")
async def cors_middleware(request: Request, call_next):
    CALENDAR.set("gregory" if request.headers.get("x-starkllm-calendar") == "gregory" else "auto")
    origin = request.headers.get("origin", "")

    # Handle preflight (OPTIONS) immediately — don't even call the route
    if request.method == "OPTIONS":
        if _origins.allowed_cors(origin):
            headers = {**CORS_HEADERS, "Access-Control-Allow-Origin": origin}
        else:
            headers = {}
        return Response(status_code=204, headers=headers)

    # Call the actual route handler
    response = await call_next(request)

    # Inject CORS headers into every response (including 401/403/500)
    if _origins.allowed_cors(origin):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Expose-Headers"] = "X-Chat-ID, X-KB-Used, X-KB-Sources, X-WS-Sources, X-Web-Sources, X-Web-Sources-Urls, X-Cloud-Provider, X-Chat-Renamed, X-Question-ID"

    return response


# ---------------------------------------------------------------------------
# Local only. The engine listens on 127.0.0.1; it answers requests that name a local host, and changes something only for
# requests of its own pages (Origin) or of programs on the PC (curl, MCP clients), which send no Origin. Registered last,
# so it runs first.
# ---------------------------------------------------------------------------
from app.core.local_hosts import LOCAL_HOSTS, host_name as _host_name, allowed_hosts as _allowed_hosts  # noqa: E402,F401


@app.middleware("http")
async def local_only(request: Request, call_next):
    allowed = _allowed_hosts()
    if _host_name(request.headers.get("host", "")) not in allowed:
        return JSONResponse({"detail": "StarkLLM answers only on this computer (localhost)."}, status_code=403)
    origin = request.headers.get("origin")
    if origin and request.method not in ("GET", "HEAD", "OPTIONS"):
        if not _origins.may_use(origin, request.headers.get("host", ""), allowed, request.url.scheme):
            return JSONResponse({"detail": "Requests from other web sites are not allowed."}, status_code=403)
    return await call_next(request)


@app.middleware("http")
async def phone_requests(request: Request, call_next):
    """Requests of a paired phone are marked: the desktop app says so when it passes one on, and a phone's own session
    says so too. Their questions are answered only by models on this PC (netguard.check_model)."""
    from app.api.auth import is_phone_session
    from app.core import request_account
    request_account.begin()   # get_current_user names the account; records kept per account use it
    netguard.set_phone_request(request.headers.get("x-starkllm-phone") == "1"
                               or is_phone_session(request.headers.get("authorization", "")))
    response = await call_next(request)
    from app.services import audit_routes   # the activity log: a line for what succeeded (services/audit_routes.py)
    # Only a logged request goes to a thread: /alive and every other route stay on the event loop.
    if response.status_code < 300 and audit_routes.match(request.method, request.url.path, settings.API_V1_STR):
        await run_in_threadpool(audit_routes.after, request.method, request.url.path, response.status_code,
                                request_account.current(), settings.API_V1_STR)
    return response


from app.core.body_limit import BodyLimit

app.add_middleware(BodyLimit)                # last added: it runs first


@app.exception_handler(ProtectionLocked)
async def protection_locked_handler(request: Request, exc: ProtectionLocked):
    """Protection at rest is on but the key has not been handed to the engine: nothing protected can be read."""
    return JSONResponse(status_code=423, content={"detail": str(exc), "code": "protection_locked"})


@app.exception_handler(StatementError)
async def statement_error_handler(request: Request, exc: StatementError):
    """SQLAlchemy wraps what a column type raises; a locked key must still answer 423, not 500."""
    if isinstance(exc.orig, ProtectionLocked):
        return await protection_locked_handler(request, exc.orig)
    raise exc


# Custom HTTPException handler: returns JSON with CORS headers baked in.
# This catches exceptions raised before/outside the middleware chain.
@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    origin = request.headers.get("origin", "")
    extra_headers = {}
    if _origins.allowed_cors(origin):
        extra_headers["Access-Control-Allow-Origin"] = origin
        extra_headers["Access-Control-Allow-Credentials"] = "true"
    content = {"detail": exc.detail}
    if getattr(exc, "reason", None):  # a code for programs (services/failure_reason.py)
        content["reason"] = exc.reason
    return JSONResponse(
        status_code=exc.status_code,
        content=content,
        headers=extra_headers,
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    origin = request.headers.get("origin", "")
    extra_headers = {}
    if _origins.allowed_cors(origin):
        extra_headers["Access-Control-Allow-Origin"] = origin
        extra_headers["Access-Control-Allow-Credentials"] = "true"
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
        headers=extra_headers,
    )


@app.get("/alive", include_in_schema=False)
async def alive():
    """The desktop app's ping (desktop/engine-watch-core.js): answered by the event loop itself, never by the threads that
    read documents, so it fails only when the engine cannot answer at all. Nothing else is read or said."""
    return {"ok": True}


@app.get("/health")
def health_check():
    from app.services.ocr_service import ocr_service

    # build: fingerprint of the engine files, set by the desktop app; it rebuilds the engine when it differs
    ocr = ocr_service.status()
    return {"status": "ok", "app": settings.PROJECT_NAME, "version": settings.VERSION,
            "build": os.getenv("STARKLLM_ENGINE_BUILD", ""),
            "ocr": {"available": ocr["available"], "languages": ocr["languages"]}}

@app.get(settings.API_V1_STR + "/version")
def version():
    """The web UI only reaches /api/ through its proxy; the About page reads the version here.
    code_runner: whether the chat's "Run" button for Python is available (off in the engine without Docker).
    own_key: false while the engine runs with a SECRET_KEY that is published as an example (the UI says so).
    chat_rewind: whether chats offer "Rewind to here" and "New chat from here" (STARKLLM_CHAT_REWIND)."""
    from app.api.system import code_runner_enabled
    from app.services import chat_rewind
    return {"version": settings.VERSION, "code_runner": code_runner_enabled(), "own_key": app_auth.available(),
            "chat_rewind": chat_rewind.enabled()}

# Every outgoing connection of the engine is recorded, and refused while the app is fully offline (roadmap phase 3)
netguard.install()

# Include routers
app.include_router(api_router, prefix=settings.API_V1_STR)

# Mount OpenAI-compatible developer API endpoints directly at /v1
from app.api.openai_compat import router as openai_compat_router
app.include_router(openai_compat_router, prefix="/v1", tags=["OpenAI Compatible"])

# StarkLLM as an MCP server for other programs on this PC (Settings > Other apps)
from app.api.mcp_server import router as mcp_server_router
app.include_router(mcp_server_router, tags=["MCP server"])

from app.services.kb_service import kb_service

def _settle_index_deletions():
    import time
    from app.core import index_deletions
    from app.core.protection import protection
    if not os.path.exists(os.path.join(settings.CHROMA_PERSIST_DIRECTORY, index_deletions.FILE)):
        return
    while protection.locked:
        time.sleep(10)                                  # the encrypted index can be changed once the app has unlocked it
    from app.db.session import SessionLocal
    from app.services.rag_service import rag_service
    try:
        with SessionLocal() as db:
            index_deletions.settle(settings.CHROMA_PERSIST_DIRECTORY, rag_service._index_client(), db)
    except Exception as e:
        logger.error("What is left in the search index could not be deleted: %s", e)


@app.on_event("startup")
def on_startup():
    if not app_auth.available():
        logger.warning("SECRET_KEY is a published example (allowed with STARKLLM_ENV=development only). Set a key of your "
                       "own (docker-compose.yml, .env): sessions are only as private as it is.")
    elif config.SECRET_KEY_SOURCE == "stored":
        logger.warning("SECRET_KEY of the environment is a published example: this engine uses its own key instead, kept in "
                       "data/engine-secret.key (sessions of before end; sign in again). Set one in .env to choose it.")
    try:  # decisions about deleted documents must not pass to new ones with the same id (N38)
        from app.db.models import forget_orphans
        from app.db.session import SessionLocal
        _db = SessionLocal()
        try:
            gone = forget_orphans(_db)
            if gone:
                logger.info(f"Removed {gone} inbox decision(s) of deleted documents")
        finally:
            _db.close()
    except Exception as e:
        logger.warning(f"Could not clean up decisions of deleted documents: {e}")
    try:  # a document without the day it was added gets one, once (what "bis zum 15.12." is counted from)
        from app.db.models import fill_missing_days
        from app.db.session import SessionLocal
        _db = SessionLocal()
        try:
            fill_missing_days(_db)
        finally:
            _db.close()
    except Exception as e:
        import logging as _days_logging
        _days_logging.getLogger(__name__).warning("Could not fill the day of documents without one: %s", e)
    # the search index of a protection change that was cut off is put back in its place before anything uses it
    from app.services import protection_migration
    protection_migration.finish_interrupted_swaps()
    from app.core.protection import protection
    if protection.enabled:
        # index files created by an earlier run can still hold uncleared memory (app.core.chroma_store)
        from app.core.chroma_store import scrub_soon
        scrub_soon(settings.CHROMA_PERSIST_DIRECTORY, delay=1.0)
    kb_service.start_background_watcher()
    # watched folders for letters: the first look imports what arrived while StarkLLM was closed (2.7, option 8)
    from app.services.watch_service import watcher as _folder_watcher
    _folder_watcher.start()
    # what could not be deleted from the search index when it was deleted in the app
    import threading as _threads
    _threads.Thread(target=_settle_index_deletions, name="index-deletions", daemon=True).start()
    # the German and the English voice of the setup are copied to the data folder once, so that an update cannot lose them
    from app.services import voice_packages
    _threads.Timer(20.0, voice_packages.keep_the_voices_of_the_setup).start()
    try:  # after a repair in which text was missing: the documents are read again (as interrupted ones, below)
        from app.core import index_repair
        from app.db.session import SessionLocal
        with SessionLocal() as _db:
            index_repair.read_again(settings.CHROMA_PERSIST_DIRECTORY, _db)
        if index_repair.state(settings.CHROMA_PERSIST_DIRECTORY):
            _threads.Thread(target=index_repair.finish_in_background, args=(settings.CHROMA_PERSIST_DIRECTORY,),
                            name="index-repair", daemon=True).start()
    except Exception as e:
        logger.error("What is left of the repair of the search index could not be started: %s", e)
    # documents whose indexing was cut off by closing the app are indexed again (N40)
    import threading as _threading
    from app.api.documents import resume_interrupted_indexing
    _threading.Timer(5.0, resume_interrupted_indexing).start()
    # layered summaries of large documents (owner decision: automatic, in the background); 30 s after the start, so
    # the first answers and the unlock come first
    if os.environ.get("STARKLLM_SUMMARIES", "on") != "off":
        import threading
        from app.services import summaries
        threading.Timer(30.0, summaries.resume_on_start).start()
    # Letters from e-mail (docs/mail-import.md): checks every N minutes, only while the engine runs and never offline
    if os.environ.get("STARKLLM_MAIL_IMPORT", "on") != "off":
        from app.services import mail_import
        mail_import.start()

    try:  # a temporary chat lives only while it is open: one left by a hard close goes now (services/temporary_chat.py)
        from app.db.session import SessionLocal
        from app.services import temporary_chat
        with SessionLocal() as _db:
            temporary_chat.wipe_leftovers(_db)
    except Exception as e:
        logger.warning(f"Could not remove temporary chats of an earlier run: {type(e).__name__}")
    from app.services import trash
    trash.start()   # sorts out what an interrupted deletion or an older version left; it empties nothing

@app.on_event("shutdown")
def on_shutdown():
    from app.services import trash
    trash.stop()
    kb_service.stop_background_watcher()
    from app.services.watch_service import watcher as _folder_watcher
    _folder_watcher.stop()
    from app.services import summaries
    summaries.stop()
    from app.services import mail_import
    mail_import.stop()
    mail_import.forget_password(None)
    from app.services import cloud_keys, search_keys
    cloud_keys.forget()
    search_keys.forget()


# ---------------------------------------------------------------------------
# Launcher-only endpoint — no JWT required, localhost-only IP guard.
# The Windows launcher (start.exe) calls this after robocopy mirror is ready
# so it can register the KB folder without requiring the user to have logged
# in yet. Bound only on localhost:8000 which Docker exposes as 127.0.0.1.
#
# Docker Desktop NATs host→container traffic through a gateway IP (e.g.
# 192.168.65.254) so the container never sees raw 127.0.0.1 for host calls.
# We resolve host.docker.internal once at startup and add that single IP to
# the allowlist. Combined with the 127.0.0.1 port binding in docker-compose,
# only the local machine can reach this port.
# ---------------------------------------------------------------------------
import logging as _logging

_logger = _logging.getLogger(__name__)

from pydantic import BaseModel as _BM
from app.db.session import SessionLocal as _SL
from app.db.models import User as _User
from app.services.payments_overview import CALENDAR


class _LauncherFolderReq(_BM):
    folder_path: str
    folder_name: str
    launcher_token: str


@app.post("/launcher/register-kb-folder", status_code=200)
def launcher_register_kb_folder(
    body: _LauncherFolderReq,
    request: Request,
):
    """
    Registers a KB folder on behalf of the currently logged-in user.
    Security constraints:
      - Host port is bound to 127.0.0.1 in docker-compose.yml.
      - Requires matching launcher token written by start.exe to local disk.
        Header-only authentication is strictly forbidden.
      - Uses active session of the logged-in user from active_session.json.
    """
    import os as _os
    import json as _json
    import hmac as _hmac
    import re as _re

    # Token verification against local file on host (header-only auth forbidden).
    token_paths = ["/app/data/.launcher_token", "data/.launcher_token"]
    expected_token = ""
    for tp in token_paths:
        if _os.path.exists(tp):
            try:
                with open(tp, "r", encoding="utf-8") as tf:
                    expected_token = tf.read().strip()
                break
            except Exception:
                pass

    if not expected_token:
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Launcher token file not found on local host."
        )

    provided_token = (body.launcher_token or "").strip()
    if not provided_token or not _hmac.compare_digest(provided_token, expected_token):
        raise HTTPException(
            status_code=403,
            detail="Forbidden: Invalid or missing launcher token."
        )

    # 3. Path sanitization
    folder_path = body.folder_path.strip()
    # only in the (Linux) container; without Docker the backend runs on Windows and these paths are real
    if os.name != "nt" and (_re.match(r'^[A-Za-z]:[/\\]', folder_path) or folder_path.startswith('\\\\')):
        raise HTTPException(
            status_code=422,
            detail="Windows host paths cannot be registered directly. Use container path."
        )

    from app.core.local_paths import may_look_at
    if not may_look_at(folder_path, [settings.KB_DATA_DIR]):
        raise HTTPException(status_code=403, detail="Only folders inside the knowledge base folder can be registered.")

    # 4. Resolve authenticated logged-in user from active_session.json
    session_paths = ["/app/data/active_session.json", "data/active_session.json"]
    logged_in_user_id = None
    for sp in session_paths:
        if _os.path.exists(sp):
            try:
                with open(sp, "r", encoding="utf-8") as sf:
                    sdata = _json.load(sf)
                    logged_in_user_id = sdata.get("user_id")
                break
            except Exception:
                pass

    with _SL() as db:
        user = None
        if logged_in_user_id:
            user = db.query(_User).filter(_User.id == logged_in_user_id).first()

        if not user:
            raise HTTPException(
                status_code=401,
                detail="No authenticated user session found. Please log in at http://localhost:5173 first."
            )

        if not _os.path.exists(folder_path):
            raise HTTPException(
                status_code=400,
                detail=f"Path '{folder_path}' does not exist inside the container yet. "
                       "Initial copy pass must finish before indexing."
            )

        from app.db.models import KnowledgeBaseFolder as _KBF
        existing = db.query(_KBF).filter(
            _KBF.user_id == user.id,
            _KBF.folder_path == folder_path
        ).first()
        if existing:
            if existing.is_active == 0:
                existing.is_active = 1
                db.commit()
                db.refresh(existing)
            try:
                kb_service.sync_folder(db, existing.id)
            except Exception as e:
                _logger.warning(f"KB sync on existing folder {existing.id} warning: {e}")
            return {"id": existing.id, "folder_path": existing.folder_path}

        folder = kb_service.add_folder(
            db=db,
            user_id=user.id,
            folder_path=folder_path,
            folder_name=body.folder_name or _os.path.basename(folder_path),
        )
        try:
            kb_service.sync_folder(db, folder.id)
        except Exception as e:
            _logger.warning(f"KB initial sync on folder {folder.id} warning: {e}")

        return {"id": folder.id, "folder_path": folder.folder_path}


# ---------------------------------------------------------------------------
# Web UI without nginx (roadmap phase 2: StarkLLM without Docker).
# In Docker the frontend container (nginx) serves the built UI and passes /api/ on to this backend. Without Docker
# the backend serves the built UI itself when STARKLLM_STATIC_DIR points at it (frontend/dist), on the same port as
# the API. Registered last, so every API route above keeps priority; unknown /api/ and /v1/ paths stay 404.
# ---------------------------------------------------------------------------
_STATIC_DIR = os.getenv("STARKLLM_STATIC_DIR", "")

if _STATIC_DIR and os.path.isfile(os.path.join(_STATIC_DIR, "index.html")):
    from fastapi.responses import FileResponse as _FileResponse

    _STATIC_ROOT = os.path.realpath(_STATIC_DIR)
    _NOT_UI = ("api/", "v1/", "launcher/", "health", "alive")
    # the files of the built UI, listed once: no text of a request becomes a path (core/local_paths.py)
    _UI_FILES = {}
    for _dir, _, _names in os.walk(_STATIC_ROOT):
        for _name in _names:
            _full = os.path.join(_dir, _name)
            if os.path.realpath(_full).startswith(_STATIC_ROOT + os.sep):
                _UI_FILES[os.path.relpath(_full, _STATIC_ROOT).replace(os.sep, "/")] = _full

    @app.get("/{path:path}", include_in_schema=False)
    def web_ui(path: str):
        if path.startswith(_NOT_UI):
            raise HTTPException(status_code=404, detail="Not Found")
        file = _UI_FILES.get(path)
        # a file of the built UI (never outside its folder), else the app itself for its own routes (/settings, ...)
        if file:
            cache = "public, max-age=31536000, immutable" if path.startswith("assets/") else "no-cache"
            return _FileResponse(file, headers={"Cache-Control": cache, "Content-Security-Policy": UI_CSP})
        return _FileResponse(os.path.join(_STATIC_ROOT, "index.html"), headers={"Cache-Control": "no-store", "Content-Security-Policy": UI_CSP})
