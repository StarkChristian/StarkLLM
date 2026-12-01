"""The second reader at work (services/second_reader.py): in the background, one letter at a time, behind everything else.

  * Letters added since the feature is there are read by themselves; older ones when the user asks for one, or, with the
    switch in Settings, slowly (one every OLDER_EVERY seconds).
  * The user's chat always goes first: nothing starts within CHAT_QUIET_S of a question, and a question stops the answer the
    model is just writing (the letter is read again later). One model call at a time together with the document summaries,
    at their gentle pace (a rest after each call, nothing on battery power, a pause for a hot graphics card).
  * Only a model that runs on this PC, asked through the Ollama on this PC (llm_service.generate_json refuses the rest).

The setting is for this PC (data/second_reader.json): "auto" (the default), "on" or "off".
"auto" reads only when a suitable model is installed, and adapts to the PC:
  - suitable: runs on this PC, writes text, at least MIN_PARAMETERS parameters, and fits the PC (model_fit: not "no", not slowly on the
    processor). Seven billion is the smallest size that was measured on letters; smaller ones were not measured.
  - a time budget: when the last letters took more than SLOW_S seconds each (median of three or more), it stops by itself and
    Settings says so; and at most DAY_BUDGET_S seconds of model time a day.
"on" reads with any local chat model that fits and without these two limits; a single letter keeps its time limit.
Why not simply on: a 7B model on a processor takes minutes for a letter, and the user's chat would wait for the end of its
current step."""
import json
import logging
import os
import statistics
import tempfile
import threading
import time
from datetime import datetime, timedelta
from typing import List, Optional, Tuple

from app.core import netguard
from app.core.config import settings

logger = logging.getLogger(__name__)

MODES = ("auto", "on", "off")
MIN_PARAMETERS = 6.5e9   # "7B" and more
SLOW_S = 60.0            # seconds per letter (both readings), "auto" gives up above this
SLOW_AFTER = 3           # letters
DAY_BUDGET_S = 20 * 60.0
OLDER_EVERY = 10 * 60.0
RETRY_S = 10 * 60.0      # after Ollama did not answer
LOOK_EVERY = 30.0
MAX_INTERRUPTIONS = 5    # so many questions of the user and the letter waits for the next start


# ------------------------------------------------------------------------------------------------ the setting
def _settings_file() -> str:
    return os.path.abspath(os.getenv("STARKLLM_SECOND_READER_FILE", "data/second_reader.json"))


def load_settings() -> dict:
    """{"mode", "older", "since"}: since is the day the feature came, what was there before counts as older."""
    try:
        with open(_settings_file(), encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError):
        raw = {}
    raw = raw if isinstance(raw, dict) else {}
    mode = raw.get("mode") if raw.get("mode") in MODES else "auto"
    return {"mode": mode, "older": raw.get("older") is True, "since": raw.get("since") if isinstance(raw.get("since"), str) else None}


def save_settings(**change) -> dict:
    value = {**load_settings(), **change}
    path = _settings_file()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)
    return value


def _since() -> datetime:
    value = load_settings()["since"]
    try:
        return datetime.fromisoformat(value)
    except (TypeError, ValueError):
        now = datetime.utcnow()
        save_settings(since=now.isoformat())
        return now


# ------------------------------------------------------------------------------------------------ a suitable model
def parameters(entry: dict) -> float:
    """7.0e9 of "7.0B"; 0 when Ollama does not say."""
    text = str((entry.get("details") or {}).get("parameter_size") or "").strip().upper()
    try:
        return float(text[:-1]) * {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}[text[-1:]]
    except (KeyError, ValueError):
        return 0.0


def judge(entry: dict, hw: dict, mode: str) -> Optional[str]:
    """Why this model is not used as a second reader, or None: cloud, embedding, small, memory, slow."""
    from app.services.model_fit import assess
    name = entry.get("name") or ""
    details = entry.get("details") or {}
    families = {str(f).lower() for f in (details.get("families") or []) + [details.get("family")] if f}
    if netguard.is_cloud_model(name) or entry.get("remote_host") or entry.get("remote_model"):
        return "cloud"
    if "embed" in name.lower() or any("bert" in f for f in families) or "bge-" in name.lower():
        return "embedding"
    if mode == "auto" and parameters(entry) < MIN_PARAMETERS:
        return "small"
    if (hw or {}).get("ram_total") or (hw or {}).get("gpus"):  # an unknown PC is not judged; the time budget still is
        fit = assess(entry.get("size") or 0, hw, installed=True)
        if fit["fit"] == "no":
            return "memory"
        if mode == "auto" and fit["reason"] == "cpu_slow":
            return "slow"
    return None


def choose_model(preferred: Optional[str], installed: List[dict], hw: dict, mode: str) -> Tuple[Optional[dict], Optional[str]]:
    """(the model, why none): the user's own chat model when it is suitable, else the app's, else the largest suitable one.
    The reason is the one of the first candidate, "none" without any local chat model."""
    by_name = {}
    for m in installed or []:
        by_name.setdefault(m.get("name"), m)
        by_name.setdefault((m.get("name") or "").removesuffix(":latest"), m)
    wanted = [by_name[n] for n in (preferred, settings.DEFAULT_TEXT_MODEL) if n in by_name]
    rest = sorted((m for m in installed or [] if m not in wanted), key=lambda m: -parameters(m))
    reason = None
    for m in wanted + rest:
        why = judge(m, hw, mode)
        if why is None:
            return m, None
        if why not in ("embedding", "cloud") and reason is None:
            reason = why
    return None, reason or "none"


def model_id(entry: dict) -> str:
    return f"{entry.get('name')}@{(entry.get('digest') or '')[:12]}"


# ------------------------------------------------------------------------------------------------ the time budget
def too_slow(seconds: List[float]) -> bool:
    return len(seconds) >= SLOW_AFTER and statistics.median(seconds[:5]) > SLOW_S


def _times(db, model: str) -> List[float]:
    from app.db import models
    rows = (db.query(models.SecondReading.seconds).filter(models.SecondReading.model == model, models.SecondReading.status.in_(("ok", "timeout")))
            .order_by(models.SecondReading.id.desc()).limit(5).all())
    return [s for s, in rows if s]


def _spent_today(db) -> float:
    from app.db import models
    rows = db.query(models.SecondReading.seconds).filter(models.SecondReading.created_at >= datetime.utcnow() - timedelta(days=1)).all()
    return sum(s or 0 for s, in rows)


# ------------------------------------------------------------------------------------------------ the queue
_lock = threading.Lock()
_wake = threading.Event()
_stop = threading.Event()
_worker = None
_asked: list = []                # documents the user asked for: (scope, id)
_interrupted: dict = {}
_state = {"state": "idle", "reading": None}
_last_older = 0.0


def request(scope: str, document_id: int) -> None:
    """The user asks for this document: it goes first."""
    with _lock:
        if (scope, document_id) not in _asked:
            _asked.append((scope, document_id))
    _wake.set()
    start()


def wake() -> None:
    _wake.set()


def start() -> None:
    global _worker
    if os.environ.get("STARKLLM_SECOND_READER", "on") == "off":
        return
    with _lock:
        if _worker is None or not _worker.is_alive():
            _stop.clear()
            _worker = threading.Thread(target=_run, name="second-reader", daemon=True)
            _worker.start()


def stop() -> None:
    _stop.set()
    _wake.set()


def candidates(db, model: str, older: bool) -> List[tuple]:
    """Documents without a reading by this model: [(scope, id, is it an older one)], newest first."""
    from app.db import models
    from app.services.second_reader import VERSION
    read = {(r.scope, r.document_id): r.created_at for r in db.query(
        models.SecondReading.scope, models.SecondReading.document_id, models.SecondReading.created_at).filter(
        models.SecondReading.model == model, models.SecondReading.version == VERSION).all()}
    since, out = _since(), []
    for doc_id, added in (db.query(models.Document.id, models.Document.created_at)
                                   .join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
                                   .filter(models.Document.status == models.DocStatus.INDEXED).all()):
        if ("ws", doc_id) not in read:
            out.append((added or datetime.min, "ws", doc_id, (added or datetime.min) < since))
    for doc_id, indexed, created in (
            db.query(models.KnowledgeBaseDocument.id, models.KnowledgeBaseDocument.indexed_at, models.KnowledgeBaseDocument.created_at)
            .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
            .filter(models.KnowledgeBaseDocument.status == "indexed").all()):
        done = read.get(("kb", doc_id))
        if done is None or (indexed and indexed > done):
            out.append((created or datetime.min, "kb", doc_id, (created or datetime.min) < since))
    return [(scope, doc_id, old) for _, scope, doc_id, old in sorted(out, reverse=True) if older or not old]


def pages_of(db, scope: str, document_id: int):
    """(pages, file name, day it was added) of a document, or None when it is gone."""
    from app.api.dashboard import _pages_by_where
    from app.db import models
    from app.services.rag_service import rag_service
    if scope == "ws":
        row = (db.query(models.Document, models.Workspace).join(models.Workspace, models.Document.workspace_id == models.Workspace.id)
               .filter(models.Document.id == document_id, models.Document.status == models.DocStatus.INDEXED).first())
        if not row:
            return None
        doc, ws = row
        col = rag_service.get_or_create_collection(ws.id, ws.user_id)
        return _pages_by_where(col, {"source": doc.filepath}), doc.filename, doc.created_at
    row = (db.query(models.KnowledgeBaseDocument, models.KnowledgeBaseFolder)
           .join(models.KnowledgeBaseFolder, models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id)
           .filter(models.KnowledgeBaseDocument.id == document_id).first())
    if not row:
        return None
    doc, folder = row
    col = rag_service.get_or_create_kb_collection(folder.user_id)
    return _pages_by_where(col, {"document_id": doc.id}), doc.file_name, doc.created_at


def _hardware() -> dict:
    from app.services.model_fit import detect_hardware
    try:
        return detect_hardware("data")
    except Exception:
        return {}


def _preferred(db) -> Optional[str]:
    """One model reads for the whole PC: the chat model the first account (the PC's owner) chose, if any."""
    from app.db import models
    row = db.query(models.User.default_model).order_by(models.User.id).first()
    return row[0] if row else None


def _ask(model: str, spent: list):
    """The question to the model as second_reader.read_letter wants it: waits for quiet, one call at a time, stopped by a
    question of the user. spent[0] counts the seconds of model work; waiting and resting are none."""
    from app.services import second_reader, summaries
    from app.services.llm_service import llm_service

    def ask(messages, schema, timeout):
        summaries._wait_until_quiet(_stop)
        since = time.time()

        def cancelled():
            return _stop.is_set() or summaries._last_chat > since
        with summaries.MODEL_CALL:
            if cancelled():
                raise second_reader.Cancelled()
            started = time.monotonic()
            try:
                text = llm_service.generate_json(model, messages, schema, timeout=timeout, cancelled=cancelled)
            finally:
                worked = time.monotonic() - started
                spent[0] += worked
        summaries._rest(worked, _stop)
        return text
    return ask


def read_document(scope: str, document_id: int, entry: dict) -> str:
    """Read one document with this model and keep what came out. Returns the status; Cancelled passes through."""
    from app.db.session import SessionLocal
    from app.services import second_reader, second_reader_store
    from app.services.facts_service import document_facts_cached
    db = SessionLocal()
    try:
        got = pages_of(db, scope, document_id)
        if got is None:
            return "gone"
        pages, name, added = got
        db.close()   # nothing is held while the model works; the session opens again by itself
        if not any((t or "").strip() for t in pages.values()):
            _interrupted[(scope, document_id)] = MAX_INTERRUPTIONS  # nothing of it in the index now: not again before the next start
            return "gone"
        facts = document_facts_cached(pages, name, added)
        spent = [0.0]
        result = second_reader.read_letter(pages, facts, _ask(entry["name"], spent), clock=lambda: spent[0])
        if result["status"] == "error":
            return "error"   # Ollama is not there or broke off: nothing is kept, it is tried again later
        if pages_of(db, scope, document_id) is None:
            return "gone"    # deleted meanwhile
        second_reader_store.save(db, scope, document_id, model_id(entry), pages, result)
        return result["status"]
    finally:
        db.close()


def next_job(db, installed: List[dict], hw: dict, config: dict) -> dict:
    """What is to be read now: {"scope", "id", "entry" (the model), "old"}; or {"state"}: off, no_model, slow, budget, idle."""
    if config["mode"] == "off":
        return {"state": "off"}
    entry, _ = choose_model(_preferred(db), installed, hw, config["mode"])
    if entry is None:
        return {"state": "no_model"}
    with _lock:
        asked = _asked[0] if _asked else None
    if asked:  # the user's own request: no budget, no pause
        return {"scope": asked[0], "id": asked[1], "entry": entry, "old": False}
    if config["mode"] == "auto":
        if too_slow(_times(db, model_id(entry))):
            return {"state": "slow"}
        if _spent_today(db) > DAY_BUDGET_S:
            return {"state": "budget"}
    rows = [r for r in candidates(db, model_id(entry), config["older"]) if _interrupted.get(r[:2], 0) < MAX_INTERRUPTIONS]
    row = next((r for r in rows if not r[2]), None)
    if row is None and time.time() - _last_older >= OLDER_EVERY:
        row = rows[0] if rows else None
    return {"scope": row[0], "id": row[1], "entry": entry, "old": row[2]} if row else {"state": "idle"}


def step() -> str:
    """One round of the worker: read what comes next. Returns the state or the status of what was read."""
    global _last_older
    from app.db.session import SessionLocal
    from app.services import second_reader
    from app.services.llm_service import llm_service
    config = load_settings()
    if config["mode"] == "off":
        _state.update(state="off", reading=None)
        return "off"
    installed = llm_service.get_detailed_models()
    db = SessionLocal()
    try:
        job = next_job(db, installed, _hardware(), config)
    finally:
        db.close()
    if "state" in job:
        _state.update(state=job["state"], reading=None)
        return job["state"]
    key = (job["scope"], job["id"])
    _state.update(state="reading", reading=key)
    try:
        status = read_document(*key, job["entry"])
    except second_reader.Cancelled:
        _interrupted[key] = _interrupted.get(key, 0) + 1
        _state.update(state="waiting", reading=None)
        return "cancelled"
    if status == "error":
        _interrupted[key] = _interrupted.get(key, 0) + 1  # a letter that breaks Ollama is not tried for ever
    with _lock:
        if key in _asked:
            _asked.remove(key)
    if job["old"]:
        _last_older = time.time()
    _state.update(state="idle", reading=None)
    return status


def _run():
    from app.core.protection import protection
    pause_until = 0.0
    while not _stop.is_set():
        _wake.wait(LOOK_EVERY)
        _wake.clear()
        if _stop.is_set():
            return
        if protection.locked or time.time() < pause_until:
            continue  # the key comes with the unlock in the app
        try:
            status = step()
        except Exception as e:
            logger.error("The second reader failed: %s", type(e).__name__)
            status = "error"
        if status == "error":
            pause_until = time.time() + RETRY_S
        elif status not in ("off", "no_model", "slow", "budget", "idle"):
            _wake.set()  # the next letter


# ------------------------------------------------------------------------------------------------ for Settings
def status(db) -> dict:
    """What Settings shows: the setting, the model that reads (or why none), what it is doing and how long a letter takes."""
    from app.db import models
    from app.services.llm_service import llm_service
    config = load_settings()
    entry, why = choose_model(_preferred(db), llm_service.get_detailed_models(), _hardware(),
                              config["mode"] if config["mode"] != "off" else "auto")
    times = _times(db, model_id(entry)) if entry else []
    state = _state["state"]
    if config["mode"] == "off":
        state = "off"
    elif entry is None:
        state = "no_model"
    elif config["mode"] == "auto" and too_slow(times):
        state = "slow"
    rows = candidates(db, model_id(entry), True) if entry else []
    older = sum(1 for r in rows if r[2])
    return {"mode": config["mode"], "older": config["older"], "state": state, "reason": why, "model": entry["name"] if entry else None,
            "seconds": round(statistics.median(times), 1) if times else None, "waiting": len(rows) - older, "older_waiting": older,
            "read": db.query(models.SecondReading.id).filter(models.SecondReading.status == "ok").count()}
