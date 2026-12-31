"""Start the StarkLLM engine without Docker (roadmap phase 2).

The desktop app runs it with the bundled Python of the engine package:

    runtime\\python.exe backend\\serve_native.py --port 8000               (Windows)
    runtime/bin/python3 -s -P -X utf8 backend/serve_native.py --port 8000   (macOS)

It does what the Docker container does at start (create the tables, run the migrations, start uvicorn). The working
directory is the user's StarkLLM folder (%APPDATA%\\StarkLLM; macOS: ~/Library/Application Support/StarkLLM): the engine keeps its data in .\\data there, which is the
same folder the Docker engine uses as its volume, so chats and documents carry over between the two.
"""
import os

os.environ["ORT_DISABLE_TELEMETRY"] = "1"  # before anything else is imported (app/core/onnx_quiet.py)

import argparse
import errno
import json
import logging
import socket
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PACKAGE = os.path.dirname(HERE)


def use_bundled_tesseract(package=PACKAGE, env=os.environ):
    """The package brings Tesseract (OCR) in tesseract\\; the OCR service finds it through these variables.
    A Tesseract set in STARKLLM_TESSERACT wins."""
    exe = os.path.join(package, "tesseract", "tesseract.exe")
    if not os.path.isfile(exe):
        exe = os.path.join(package, "tesseract", "tesseract")  # macOS
    if env.get("STARKLLM_TESSERACT") or not os.path.isfile(exe):
        return False
    env["STARKLLM_TESSERACT"] = exe
    env["TESSDATA_PREFIX"] = os.path.join(package, "tesseract", "tessdata")
    return True


def use_bundled_models(package=PACKAGE, env=os.environ):
    """The package brings the search reranker's model in models\\ (the Docker image has it in /opt/starkllm-models), so
    it is never fetched from the internet on the user's PC and search works fully offline from the first start."""
    models = os.path.join(package, "models")
    if env.get("STARKLLM_RERANKER_DIR") or not os.path.isdir(os.path.join(models, "ms-marco-TinyBERT-L-2-v2")):
        return False
    env["STARKLLM_RERANKER_DIR"] = models
    return True


def use_pycache_folder(env=os.environ, sys_module=sys):
    """Python's bytecode cache goes to the folder the desktop app names (STARKLLM_PYCACHE, under
    %LOCALAPPDATA%\\StarkLLM\\engine\\pycache), never into the installed program folder: that folder is the
    installer's, may be read-only (installed for all users), and an update replaces it. The variable has its own name
    because the package's python311._pth puts Python in isolated mode, which ignores PYTHONPYCACHEPREFIX."""
    folder = env.get("STARKLLM_PYCACHE")
    if not folder:
        return False
    sys_module.pycache_prefix = folder
    return True


def raise_open_files_limit(platform=sys.platform, resource=None, wanted=(10240, 8192, 4096)):
    """macOS gives an app started from the Finder a soft limit of 256 open files; ChromaDB sizes its pool of search
    indexes by that limit. Raises the soft limit and returns it; does nothing on other systems."""
    if platform != "darwin":
        return None
    if resource is None:
        import resource
    soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
    unlimited = resource.RLIM_INFINITY
    for n in wanted:  # macOS refuses more than kern.maxfilesperproc, even when the hard limit says unlimited
        if soft == unlimited or soft >= n:
            return soft
        if hard != unlimited and n > hard:
            continue
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (n, hard))
            return n
        except (ValueError, OSError):
            continue
    return soft


# the exit code of an engine whose port is taken: the app then waits for the engine that has it (desktop/native-start.js)
PORT_TAKEN = 98
IN_USE = {errno.EADDRINUSE, 10048}   # 10048: WSAEADDRINUSE, what Windows says


def take_port(host, port):
    """The first thing an engine does: take its port, before it touches the data. A second engine on the same data (the
    app crashed while its engine was starting, and was opened again) ends here at once. Before, it found out last: it had
    already run the migrations and the clean-up of a start, and timers of app/main.py kept it alive, and at work on the
    same documents, for half a minute more. Bound but not listening: until the engine is ready, connections are refused."""
    sock = socket.socket(socket.AF_INET6 if ":" in host else socket.AF_INET, socket.SOCK_STREAM)
    if os.name == "posix":   # a port that was just closed counts as free; on Windows this would let two programs share it
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind((host, port))
    except OSError as e:
        sock.close()
        taken = e.errno in IN_USE
        print(f"The engine ends: port {port} is already in use (another engine of StarkLLM, or another program)" if taken
              else f"The engine ends: port {port} cannot be used: {e}", file=sys.stderr, flush=True)
        raise SystemExit(PORT_TAKEN if taken else 1)
    return sock


def watch_stop_file(server, path=None, pause=0.2, patience=4.0, leave=os._exit):
    """The desktop app asks the engine to end by making this file (Windows has no signal for it). The engine ends between
    two writes to the search index, not in the middle of saving it; the app waits for it and ends it by force otherwise."""
    path = path or os.environ.get("STARKLLM_STOP_FILE")
    if not path:
        return None
    import threading
    import time
    if os.path.exists(path):                                   # of an engine that was ended by force
        try:
            os.remove(path)
        except OSError:
            return None

    def watch():
        while not os.path.exists(path):
            time.sleep(pause)
        server.should_exit = True                              # no new requests
        held = []
        for lock in index_locks():
            if lock.acquire(timeout=patience / 2):
                held.append(lock)
        try:
            os.remove(path)
        except OSError:
            pass
        leave(0)

    thread = threading.Thread(target=watch, name="stop-file", daemon=True)
    thread.start()
    return thread


def index_locks():
    """Held by whoever writes to the search index. Empty before the engine has started."""
    rag, store = sys.modules.get("app.services.rag_service"), sys.modules.get("app.core.chroma_store")
    return [lock for lock in (getattr(getattr(rag, "rag_service", None), "_index_lock", None),
                              getattr(store, "WRITE_LOCK", None)) if lock is not None]


# third-party libraries stay at WARNING in the log: their INFO lines (every request to Ollama, ChromaDB's own messages)
# would bury the engine's
QUIET_LOGGERS = ("httpx", "httpcore", "chromadb", "urllib3", "requests", "multipart", "PIL", "filelock", "fsspec",
                 "huggingface_hub", "sentence_transformers", "transformers", "onnxruntime", "posthog", "asyncio",
                 "sqlalchemy", "alembic", "watchfiles", "faster_whisper", "matplotlib", "pdfminer", "pypdf")


def configure_logging(stream=None, level=logging.INFO):
    """The engine's own log lines (logger.info of app.*, e.g. "Search index: removed ... folders") reach the log file,
    like in the Docker container. Without Docker nothing set this up: Alembic's logging setup (alembic.ini, run by
    prepare_database) left the root logger at WARNING and switched off the loggers that existed then, so only print()
    lines and warnings reached engine-native.log. One handler on the root logger writes to stderr, which the desktop
    app sends to engine-native.log (desktop/native-engine.js); the app's loggers at INFO, everything else at WARNING."""
    from app.core import log_privacy
    log_privacy.install()   # also before app.main: the lines of the start name no file or folder of the user
    stream = stream or sys.stderr
    root = logging.getLogger()
    for old in list(root.handlers):
        root.removeHandler(old)
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s", "%Y-%m-%d %H:%M:%S"))
    root.addHandler(handler)
    root.setLevel(logging.WARNING)
    app = logging.getLogger("app")
    app.setLevel(level)
    app.disabled = False
    for name, existing in list(logging.Logger.manager.loggerDict.items()):
        if (name == "app" or name.startswith("app.")) and isinstance(existing, logging.Logger):
            existing.disabled = False  # switched off by Alembic's fileConfig (disable_existing_loggers)
    for name in QUIET_LOGGERS:
        logging.getLogger(name).setLevel(logging.WARNING)
    return handler


def package_version(package=PACKAGE):
    """The version of the engine package (engine.json, written by its build), else the engine's own setting."""
    try:
        with open(os.path.join(package, "engine.json"), encoding="utf-8") as f:
            version = json.load(f).get("version")
        if version:
            return str(version)
    except (OSError, ValueError, AttributeError):
        pass
    from app.core.config import settings
    return settings.VERSION


def backup_before_upgrade(cfg, engine, version, also_if_current=False):
    """A database of an earlier version is copied to ..\\backups before anything of this version is added to it, also
    when the update was installed without the in-app updater (app/db/upgrade_backup.py). also_if_current: one that is up
    to date, too (before the one-time rewrite of app/db/deleted_data.py)."""
    from alembic.script import ScriptDirectory
    from app.db import upgrade_backup
    from app.db.schema import ADDED_COLUMNS
    from app.db.session import Base

    db = os.path.abspath(engine.url.database or "")
    if not engine.url.database or engine.url.get_backend_name() != "sqlite":
        return None
    heads = ScriptDirectory.from_config(cfg).get_heads()
    folder = os.path.join(os.path.dirname(os.path.dirname(db)), "backups")
    return upgrade_backup.backup_if_older(db, folder, version, Base.metadata.tables, ADDED_COLUMNS, heads,
                                          also_if_current=also_if_current)


def backed_up_for_overwrite(cfg, engine, version, db):
    """Makes the copy of the database before anything changes it; True when a copy of it is there before the one-time
    rewrite of deleted data (app/db/deleted_data.py). A copy that this version does not need otherwise and that cannot
    be made only puts the rewrite off."""
    from app.db import deleted_data, upgrade_backup
    wanted = bool(db) and not deleted_data.is_done(db) and deleted_data.has_room(db, extra=1)
    try:
        copy = backup_before_upgrade(cfg, engine, version, also_if_current=wanted)
    except upgrade_backup.BackupFailed as e:
        if e.required:
            raise
        print(f"database: no copy before overwriting deleted data ({e})", flush=True)
        return False
    return wanted or bool(copy)


def prepare_database():
    from app.db.session import engine, Base
    import app.db.models  # noqa: F401  (registers the tables)

    from alembic import command
    from alembic.config import Config

    cfg = Config(os.path.join(HERE, "alembic.ini"))
    # alembic.ini names its folder relative to the working directory, which is the data folder here
    cfg.set_main_option("script_location", os.path.join(HERE, "alembic"))

    version = package_version()
    sqlite_file = engine.url.get_backend_name() == "sqlite" and engine.url.database not in (None, "", ":memory:")
    db = os.path.abspath(engine.url.database) if sqlite_file else ""
    backed_up = backed_up_for_overwrite(cfg, engine, version, db)   # before create_all: it adds the tables of this version
    Base.metadata.create_all(bind=engine)
    command.upgrade(cfg, "head")
    if db:
        from app.db import deleted_data
        engine.dispose()   # the rewrite needs the database to itself
        deleted_data.overwrite_once(db, backed_up)

    from app.db import upgrade_backup
    upgrade_backup.remember_version(os.path.abspath(engine.url.database or ""), version)

    # create_all leaves its connection open for the next use. A restore that waits for this start (app/main.py) has to
    # move the database file, and Windows does not let a file be moved that is open, not even by the engine itself.
    engine.dispose()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Start the StarkLLM engine without Docker")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args(argv)
    sock = take_port(args.host, args.port)

    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    os.makedirs("data", exist_ok=True)
    os.environ["STARKLLM_NATIVE_ENGINE"] = "1"   # no container around the engine (app/api/auth.py, native_engine)
    limit = raise_open_files_limit()
    if limit is not None:
        print(f"open files limit: {limit}", flush=True)
    use_pycache_folder()
    use_bundled_tesseract()
    use_bundled_models()
    prepare_database()
    configure_logging()  # after the migrations: Alembic sets up logging its own way

    import uvicorn

    server = uvicorn.Server(uvicorn.Config("app.main:app", host=args.host, port=args.port, log_level="info"))
    watch_stop_file(server)
    server.run(sockets=[sock])


if __name__ == "__main__":
    main()
