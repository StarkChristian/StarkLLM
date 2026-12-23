import os
import shutil
import tempfile
import zipfile
import logging
from datetime import datetime
import subprocess
import time
from typing import Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from app.core.user_error import UserError
from fastapi.responses import FileResponse
from fastapi.background import BackgroundTasks
from app.api.auth import get_current_user
from app.core import chroma_pause, index_repair, index_space
from app.core.config import settings
from app.core.protection import protection
from app.db import models
from app.db.schema import SchemaFailed, ensure_schema, ensure_schema_of_file
from sqlalchemy import func
from app.db.session import engine, get_db
import sqlite3

router = APIRouter()
logger = logging.getLogger(__name__)


def is_admin(user: models.User, db) -> bool:
    """The instance owner (first registered account) is the only administrator."""
    return user.id == db.query(func.min(models.User.id)).scalar()


def admin_only(detail: str):
    """A dependency that lets only the administrator through. detail: what the others are told; it names what they
    wanted to do (an account that asked for a reading language was told about backup/restore)."""
    def dependency(current_user: models.User = Depends(get_current_user), db=Depends(get_db)) -> models.User:
        if not is_admin(current_user, db):
            raise HTTPException(status_code=403, detail=detail)
        return current_user
    return dependency


# Backup/restore expose or replace the data of ALL users, so ordinary accounts must not reach them.
require_admin = admin_only("Only the instance administrator may use backup/restore.")


def _validate_backup_db(path: str) -> None:
    """A restore must never replace a working database with garbage."""
    try:
        con = sqlite3.connect(path)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("integrity check failed")
            tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        finally:
            con.close()
    except Exception as e:
        raise UserError("backup_bad_database", status_code=400, detail=f"Invalid backup file: starkllm.db is not a valid database ({e}).", params={"error": f'{e}'})
    for needed in ("users", "workspaces"):
        if needed not in tables:
            raise UserError("backup_table_missing", status_code=400, detail=f"Invalid backup file: table '{needed}' missing.", params={"table": f'{needed}'})

# Identify the root data directory.
# Since CHROMA_PERSIST_DIRECTORY is usually "data/chroma", its parent is "data".
# We use abspath to be safe.
DATA_DIR = os.path.abspath("data")

def _older_data(name: str) -> bool:
    """A folder in the data folder that is not the data in use: a damaged search index that was replaced, the data before a
    restore, a staged restore, half a repair. No restore needs them, they can hold text that was deleted since, and they
    may be unreadable. While a restore is not finished, a part of the data can lie only there."""
    store = os.path.basename(os.path.abspath(settings.CHROMA_PERSIST_DIRECTORY))
    if name in ("restore-undo", "restore-staging"):
        return not os.path.exists(os.path.join(DATA_DIR, "restore-staging", "READY"))
    return name == store + ".rebuilding" or name.startswith(store + ".damaged-")


def _about_this_pc(name: str) -> bool:
    """The note for the check of the search index at the next start (index_repair): it is about the store on this PC, not
    about one in a backup. Archives of earlier versions can hold one."""
    note = os.path.basename(os.path.abspath(settings.CHROMA_PERSIST_DIRECTORY)) + index_repair.CHECK
    return name in (note, note + ".tmp")


def _unused_lengths_of(store: str) -> set:
    """Only the store in use can refuse a copy (StoreBusy), and have itself checked at the next start."""
    if os.path.realpath(store) == os.path.realpath(settings.CHROMA_PERSIST_DIRECTORY) or chroma_pause.is_open(store):
        return index_space.lengths_for_a_copy(store)
    return index_space.meaningless_lengths(store)


def _plain_zip(out: str, scratch: str) -> str:
    """The data folder as a .zip, without older data (_older_data). Every search index goes in as a copy without its unused
    space (app.core.index_space)."""
    from app.services.backup_service import _sqlite_snapshot
    stores = {}                                               # folder of a store -> its indexes whose lengths mean nothing
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(DATA_DIR):
            if base == DATA_DIR:
                dirs[:] = [d for d in dirs if not _older_data(d)]
                files = [f for f in files if not _about_this_pc(f)]
            dirs.sort()
            rel = os.path.relpath(base, DATA_DIR)
            if rel != os.curdir:
                z.write(base, rel)
            source, store = base, os.path.dirname(base)
            if index_space.INDEX_HEADER in files:
                if store not in stores:
                    stores[store] = _unused_lengths_of(store)
                if not index_space.copy_index_folder(base, scratch, os.path.basename(base) in stores[store]):
                    continue
                source = scratch
            in_use = "chroma.sqlite3" in files and chroma_pause.is_open(base)
            app_database = base == DATA_DIR and "starkllm.db" in files
            for name in sorted(os.listdir(scratch) if source == scratch else files):
                full = os.path.join(source, name)
                if in_use and name == "chroma.sqlite3":
                    full = index_space.snapshot(full, scratch + ".sqlite3")
                elif in_use and name.startswith("chroma.sqlite3-"):
                    continue                                  # the journal of a write: it does not belong to the copy
                elif app_database and name == "starkllm.db":  # in use too: a snapshot, as in the encrypted backup
                    full = scratch + ".db"
                    _sqlite_snapshot(os.path.join(source, name), full)
                elif app_database and name.startswith("starkllm.db-"):
                    continue
                if os.path.isfile(full):
                    z.write(full, os.path.normpath(os.path.join(rel, name)))
            if source == scratch:
                shutil.rmtree(scratch)
    return out


@router.get("/backup")
def backup_system(current_user: models.User = Depends(require_admin)):
    """
    Creates a zip archive of the local data directory and returns it as a download.
    """
    if protection.enabled:
        raise UserError("backup_needs_encrypted", status_code=409, detail="Protection is on: a plain .zip backup would not contain the key and "
                            "could not be restored. Use the encrypted backup (Settings > Backup & Restore).")
    if not os.path.exists(DATA_DIR):
        raise HTTPException(status_code=404, detail="Data directory not found.")
        
    try:
        # Create a temporary directory to store the zip file
        temp_dir = tempfile.mkdtemp()
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        zip_filename = f"starkllm_backup_{timestamp}"
        zip_path = os.path.join(temp_dir, zip_filename)
        
        # shutil.make_archive adds the .zip extension automatically
        archive_path = _plain_zip(zip_path + ".zip", os.path.join(temp_dir, "index"))
        
        # Return the file response, allowing the browser to download it
        # We attach a background task to clean up the temporary directory after the download
        background_tasks = BackgroundTasks()
        background_tasks.add_task(shutil.rmtree, temp_dir, ignore_errors=True)
        
        return FileResponse(
            path=archive_path,
            filename=f"{zip_filename}.zip",
            media_type="application/zip",
            background=background_tasks
        )
    except Exception as e:
        logger.error(f"Backup failed: {e}")
        # Clean up immediately if it failed before returning
        if 'temp_dir' in locals():
            shutil.rmtree(temp_dir, ignore_errors=True)
        raise UserError("backup_failed", status_code=500, detail=f"Failed to create backup: {str(e)}", params={"error": f'{str(e)}'})

@router.post("/restore")
async def restore_system(
    file: UploadFile = File(...),
    current_user: models.User = Depends(require_admin)
):
    """
    Restores the system from an uploaded zip backup.
    NOTE: On Windows, file locks on sqlite/chroma files may prevent overwrite.
    """
    if protection.enabled:
        raise UserError("restore_needs_encrypted", status_code=409, detail="Protection is on: restore an encrypted backup (.starkbackup) instead.")
    if not file.filename.endswith('.zip'):
        raise UserError("backup_needs_zip", status_code=400, detail="Must upload a .zip backup file.")
        
    temp_dir = tempfile.mkdtemp()
    zip_path = os.path.join(temp_dir, "uploaded_backup.zip")
    extract_dir = os.path.join(temp_dir, "extracted")
    
    try:
        # Save uploaded zip
        with open(zip_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
            
        # Extract zip
        try:
            zf = zipfile.ZipFile(zip_path, 'r')
        except zipfile.BadZipFile:
            raise UserError("backup_not_zip", status_code=400, detail="Invalid backup file: not a valid zip archive.")
        with zf as zip_ref:
            root = os.path.realpath(extract_dir)
            for member in zip_ref.namelist():                       # zip-slip guard
                if not os.path.realpath(os.path.join(root, member)).startswith(root + os.sep):
                    raise UserError("backup_unsafe", status_code=400, detail="Invalid backup file: unsafe path in archive.")
            zip_ref.extractall(extract_dir)
            
        # Basic validation: check if starkllm.db exists in the extracted root
        if not os.path.exists(os.path.join(extract_dir, "starkllm.db")):
            # It might be nested one level deep depending on how it was zipped
            nested_dirs = [d for d in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, d))]
            if len(nested_dirs) == 1 and os.path.exists(os.path.join(extract_dir, nested_dirs[0], "starkllm.db")):
                extract_dir = os.path.join(extract_dir, nested_dirs[0])
            else:
                raise UserError("backup_no_database", status_code=400, detail="Invalid backup file: starkllm.db not found.")
        
        _validate_backup_db(os.path.join(extract_dir, "starkllm.db"))

        # a backup of an older version has the tables of that version: they are completed before anything is replaced
        try:
            from app.services.backup_service import keep_files_inside
            keep_files_inside(os.path.join(extract_dir, "starkllm.db"))
            ensure_schema_of_file(os.path.join(extract_dir, "starkllm.db"))
        except SchemaFailed as e:
            logger.error(f"Restore: {e}")
            raise HTTPException(status_code=500, detail="The backup could not be brought to this version. Nothing was changed.")

        # 1. Close SQLAlchemy connections to release sqlite locks
        engine.dispose()
        
        # 2. Attempt to overwrite files
        try:
            # We copy files over individually to overwrite
            index_repair.ask_for_check(settings.CHROMA_PERSIST_DIRECTORY, "a backup was restored", restored=True)
            shutil.copytree(extract_dir, DATA_DIR, dirs_exist_ok=True,
                            ignore=lambda folder, names: [n for n in names if folder == extract_dir and _about_this_pc(n)])
            engine.dispose()
            ensure_schema(engine)
        except PermissionError:
            # This is extremely common on Windows for active SQLite / ChromaDB files
            raise UserError("backup_files_locked", 
                status_code=409, 
                detail="Permission Denied: The server is actively locking the database files. "
                       "Please stop the StarkLLM backend server, manually extract this ZIP file into "
                       "the 'data' folder, and restart the server."
            )
            
        except SchemaFailed as e:
            logger.error(f"Restore: {e}")
            raise HTTPException(status_code=500, detail="The backup was put in place, but the database could not be "
                                "brought to this version. Restart StarkLLM.")

        return {"status": "success", "message": "Restore completed successfully. Please reload the page."}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Restore failed: {e}")
        raise UserError("restore_failed", status_code=500, detail=f"Restore failed: {str(e)}", params={"error": f'{str(e)}'})
    finally:
        # Cleanup temporary files
        try:
            shutil.rmtree(temp_dir, ignore_errors=True)
        except:
            pass


# --- Restricted code runner ---
#
# The chat shows a "Run" button for Python code blocks. The code is checked before it starts and runs in a separate process
# with a time, memory, CPU and file-size limit, in an empty temp directory, without the server's environment variables.
# This is a convenience limit against mistakes and obvious abuse, NOT a security boundary: do not run code you do not trust.

import ast
import sys

_BLOCKED_MODULES = {
    "os", "subprocess", "socket", "shutil", "ctypes", "importlib", "pathlib", "multiprocessing", "threading", "signal",
    "urllib", "http", "ftplib", "smtplib", "telnetlib", "requests", "httpx", "aiohttp", "sqlite3", "pickle", "marshal",
    "builtins", "sys", "inspect", "gc", "resource", "pty", "tempfile", "glob", "zipfile", "tarfile", "webbrowser", "asyncio",
    "_socket", "ssl", "_ssl", "select", "selectors", "xmlrpc", "imaplib", "poplib", "nntplib", "socketserver",
}

# The child process never opens a network connection (roadmap phase 3: nothing leaves the PC because of a snippet, for
# example pandas.read_csv("https://...")). Imports of the usual modules are refused above; this also makes the socket
# calls of libraries that are allowed (pandas, numpy ...) fail. A convenience limit like the rest of the runner.
_NO_NETWORK = (
    "import socket as _s\n"
    "def _deny(*a, **k):\n    raise OSError('The code runner has no network access.')\n"
    "for _n in ('connect', 'connect_ex', 'bind', 'listen', 'sendto'):\n    setattr(_s.socket, _n, _deny)\n"
    "for _n in ('getaddrinfo', 'gethostbyname', 'gethostbyname_ex', 'create_connection'):\n    setattr(_s, _n, _deny)\n"
    "del _s, _deny, _n\n"
)
_BLOCKED_CALLS = {"open", "exec", "eval", "compile", "__import__", "input", "breakpoint", "globals", "locals", "vars", "getattr", "setattr", "delattr"}


def check_code(code: str) -> Optional[str]:
    """Return a reason if the snippet must not run, otherwise None."""
    try:
        tree = ast.parse(code)
    except SyntaxError:
        return None  # syntax errors are reported by Python itself, with a normal traceback
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in _BLOCKED_MODULES:
                    return f"import of '{a.name}' is not allowed in the code runner"
        elif isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in _BLOCKED_MODULES:
                return f"import from '{node.module}' is not allowed in the code runner"
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _BLOCKED_CALLS:
            return f"call to '{node.func.id}()' is not allowed in the code runner"
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
            return f"access to '{node.attr}' is not allowed in the code runner"
    return None


MAX_MEMORY_BYTES = 512 * 1024 * 1024
MAX_FILE_BYTES = 10 * 1024 * 1024


def _limit_resources(cpu_seconds: int):
    def apply():
        import resource
        # each on its own: a system that refuses one (macOS has no memory limit) must not lose the others with it
        for what, limit in ((resource.RLIMIT_AS, MAX_MEMORY_BYTES), (resource.RLIMIT_CPU, cpu_seconds), (resource.RLIMIT_FSIZE, MAX_FILE_BYTES)):
            try:
                resource.setrlimit(what, (limit, limit))
            except Exception:
                pass
    return apply


CODE_RUNNER_OFF = "Running code is off in StarkLLM. It comes back when StarkLLM has its own sandbox."


RUNNER_PLATFORM = sys.platform


def code_runner_enabled(platform: Optional[str] = None) -> bool:
    """Off unless the person who runs the engine in Docker turns it on (STARKLLM_CODE_RUNNER=on): the code runs in the same
    container as the engine, and what it may not do is a list of words, not a wall. Never on in the engine without Docker:
    there it would run with the user's rights on the PC itself. Never on macOS, whatever the variable says: it has no
    Docker engine there, and macOS does not enforce the memory limit."""
    if (platform or RUNNER_PLATFORM) == "darwin":
        return False
    if os.getenv("STARKLLM_NATIVE_ENGINE", "").strip() == "1":
        return False
    return os.getenv("STARKLLM_CODE_RUNNER", "").strip().lower() in ("on", "1", "true", "yes")


class ExecuteCodeRequest(BaseModel):
    code: str
    language: Optional[str] = "python"
    timeout_seconds: Optional[int] = 5


@router.post("/execute-code")
def execute_code(
    req: ExecuteCodeRequest,
    current_user: models.User = Depends(get_current_user)
):
    """
    Run a Python snippet in a restricted child process (see the note above).
    Returns stdout, stderr, execution_time_ms, and exit_code (126 = blocked before start, 124 = timeout).
    """
    if not code_runner_enabled():
        raise HTTPException(status_code=403, detail=CODE_RUNNER_OFF)
    timeout = min(max(req.timeout_seconds or 5, 1), 10)
    if (req.language or "python").lower().strip() not in ("python", "py", "python3"):
        raise HTTPException(status_code=400, detail="Only Python is supported.")
    if len(req.code) > 20000:
        raise UserError("code_too_long", status_code=413, detail="Code is too long (limit 20000 characters).")

    reason = check_code(req.code)
    if reason:
        msg = f"Blocked: {reason}."
        return {"stdout": "", "stderr": msg, "output": msg, "exit_code": 126, "execution_time_ms": 0}

    # One BLAS thread: every extra thread reserves address space, and numpy/pandas then fail to import under the memory limit.
    env = {"PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
           "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}
    if os.environ.get("SYSTEMROOT"):                       # Windows needs it to start Python
        env["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
    t0 = time.time()
    with tempfile.TemporaryDirectory() as workdir:
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", _NO_NETWORK + "exec(compile(" + repr(req.code) + ", '<string>', 'exec'))"],
                capture_output=True, text=True, timeout=timeout, cwd=workdir, env=env,
                preexec_fn=_limit_resources(timeout + 1) if os.name == "posix" else None,
            )
            exec_ms = round((time.time() - t0) * 1000)
            output = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
            return {
                "stdout": proc.stdout[:15000],
                "stderr": proc.stderr[:5000],
                "output": output[:20000],
                "exit_code": proc.returncode,
                "execution_time_ms": exec_ms,
            }
        except subprocess.TimeoutExpired:
            msg = f"Execution timed out after {timeout} seconds."
            return {"stdout": "", "stderr": msg, "output": msg, "exit_code": 124, "execution_time_ms": timeout * 1000}
        except Exception as e:
            logger.error(f"Code execution error: {e}")
            msg = f"Execution failed: {str(e)}"
            return {"stdout": "", "stderr": msg, "output": msg, "exit_code": 1, "execution_time_ms": 0}
