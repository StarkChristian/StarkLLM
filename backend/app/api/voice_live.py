"""Live text while speaking (docs/design/live-voice.md section 9).

POST /voice/live (a logged-in user, like every voice route) gives {"session", "ticket"}. The ticket can be used once,
within TICKET_SECONDS. The page opens WS /voice/live/{session} and sends {"ticket": "..."} as its first message: a
browser cannot send the login with a WebSocket, and the ticket never goes into the address. After that:
- page -> engine: binary messages of 16 kHz mono PCM16 sound (100 ms each); text {"type": "stop"} when the speaker is done.
- engine -> page: {"type": "ready"}, {"type": "language", ...}, {"type": "partial", "seg", "text"},
  {"type": "commit", "seg", "text", "space", "words", "lang"}, {"type": "lagging"}, {"type": "error", "code"},
  {"type": "done"}; with "turns": true in POST /voice/live also {"type": "speech", "state": "start"|"end", "at"}
  (turn_detection.py), as soon as the sound that led to it has come in.
One live session per account: a new ticket ends the older session (checked every CHECK_SECONDS even while the page
sends nothing), and a session that hears nothing from the page for QUIET_SECONDS ends with the code "quiet". The sound stays in memory (live_dictation.py) and
is let go when the session ends; neither sound nor text is written or logged here."""
import asyncio
import hmac
import json
import logging
import secrets
import threading
import time
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.local_hosts import local_request
from app.db import models
from app.db.session import get_db
from app.services import dictation, dictation_names, live_dictation, live_engines, speech_models, turn_detection
from app.services.dictation_candidates import candidates

router = APIRouter()
logger = logging.getLogger(__name__)

TICKET_SECONDS = 10.0
FIRST_MESSAGE_SECONDS = 5.0
MAX_MESSAGE_BYTES = 64 * 1024       # one message of sound is 3.2 KB
QUIET_SECONDS = 15.0                # nothing from the page for this long (a stuck or sleeping tab): the session ends
CHECK_SECONDS = 1.0                 # how often a session waiting for the page checks that a newer one did not replace it
POLICY = 1008                       # WebSocket close codes
TOO_BIG = 1009

_tickets: Dict[str, Dict] = {}      # session -> {"ticket", "user", "until", "config"}
_current: Dict[int, str] = {}       # account -> its live session
_lock = threading.Lock()


class LiveIn(BaseModel):
    languages: Optional[str] = None     # "auto" (the user's languages) or codes like "de,fa"
    language: Optional[str] = None      # one language, chosen by the user for this session
    ui_language: Optional[str] = None
    workspace_id: Optional[int] = None  # its names help the speech model (dictation_names.py)
    turns: bool = False                 # also say where speech starts and a turn ends (turn_detection.py; Talk mode)


def _purge(now: float) -> None:
    for key, entry in list(_tickets.items()):
        if now > entry["until"]:
            _tickets.pop(key, None)


@router.get("/live")
def live_features(current_user: models.User = Depends(get_current_user)):
    """What this engine's live sessions can do: "turns", where speech starts and a turn ends (Talk mode's "Send when I
    stop speaking"). A page asks before it offers that; an engine without this answer cannot."""
    return {"turns": True}


@router.post("/live")
def start_live(body: LiveIn, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    profile = dictation.read_profile(db, current_user.id)
    fixed = dictation.code_of(body.language)
    if fixed:
        mine = [fixed]
    else:
        sent = [] if (body.languages or "").strip().lower() in ("", "auto") else dictation.codes_of(body.languages)
        mine = sent or candidates(db, current_user.id, profile, body.ui_language)
    name = live_engines.live_model(speech_models.pick(profile["model"], mine))
    names = dictation_names.hint(dictation_names.workspace_names(db, current_user.id, body.workspace_id))
    session, ticket = secrets.token_urlsafe(16), secrets.token_urlsafe(32)
    now = time.monotonic()
    with _lock:
        _purge(now)
        for key, entry in list(_tickets.items()):
            if entry["user"] == current_user.id:
                _tickets.pop(key, None)
        _tickets[session] = {"ticket": ticket, "user": current_user.id, "until": now + TICKET_SECONDS,
                             "config": {"languages": mine, "fixed": fixed, "recent": profile["used"], "model": name,
                                        "names": names, "turns": body.turns}}
        _current[current_user.id] = session
    return {"session": session, "ticket": ticket, "model": name, "languages": mine,
            "rate": live_dictation.RATE, "frame_ms": 100, "ticket_seconds": TICKET_SECONDS}


def redeem(session: str, ticket, now: Optional[float] = None) -> Optional[Dict]:
    """The ticket's session, once: a ticket is gone after its first use, right or wrong."""
    now = time.monotonic() if now is None else now
    with _lock:
        entry = _tickets.pop(session, None)
    if not entry or now > entry["until"] or not isinstance(ticket, str):
        return None
    if not hmac.compare_digest(entry["ticket"].encode(), ticket.encode("utf-8", "replace")):
        return None
    return entry


async def _first_ticket(ws: WebSocket):
    try:
        msg = await asyncio.wait_for(ws.receive(), FIRST_MESSAGE_SECONDS)
        return json.loads(msg.get("text") or "{}").get("ticket")
    except Exception:
        return None


@router.websocket("/live/{session}")
async def live(ws: WebSocket, session: str):
    # the "http" request filters of main.py do not see a WebSocket: this PC and its own pages only, here too
    if not local_request(ws.headers.get("host", ""), ws.headers.get("origin", "")):
        await ws.close(code=POLICY)
        return
    await ws.accept()
    entry = redeem(session, await _first_ticket(ws))
    if entry is None:
        await ws.close(code=POLICY)
        return
    cfg, user = entry["config"], entry["user"]
    talk = live_dictation.LiveSession(live_engines.WhisperWindow(cfg["model"]), cfg["languages"], cfg["recent"],
                                      cfg["fixed"], cfg["names"],
                                      turns=turn_detection.TurnTracker() if cfg.get("turns") else None)
    try:
        await _send(ws, {"type": "ready", "model": cfg["model"], "languages": cfg["languages"]})
        await _run(ws, talk, user, session)
    except _Gone:
        pass                            # the page closed the connection: a normal end
    finally:
        talk.close()
        with _lock:
            if _current.get(user) == session:
                _current.pop(user, None)


class _Gone(Exception):
    """The page closed the connection while the engine was sending to it: a normal end of the session."""


async def _send(ws: WebSocket, event: Dict) -> None:
    try:
        await ws.send_json(event)
    except (WebSocketDisconnect, OSError, RuntimeError) as e:     # RuntimeError: the socket is already closed
        raise _Gone() from e


async def _close(ws: WebSocket, code: int = 1000) -> None:
    try:
        await ws.close(code=code)
    except (WebSocketDisconnect, OSError, RuntimeError):
        pass                            # already closed by the page


async def _receive(ws: WebSocket, talk, user: int, session: str) -> str:
    waiting = None
    last = time.monotonic()
    try:
        while True:
            waiting = waiting or asyncio.ensure_future(ws.receive())
            done, _ = await asyncio.wait({waiting}, timeout=CHECK_SECONDS)
            if not done:
                if _current.get(user) != session:
                    return "replaced"
                if time.monotonic() - last > QUIET_SECONDS:
                    return "quiet"
                continue
            msg, waiting, last = waiting.result(), None, time.monotonic()
            events: List[Dict] = []
            reason = _message(msg, talk, events)
            for event in events:            # speech start / turn end, as soon as the sound that led to it came in
                await _send(ws, event)
            if reason:
                return reason
            if _current.get(user) != session:
                return "replaced"
    finally:
        if waiting is not None:
            waiting.cancel()


def _message(msg: Dict, talk, events: List[Dict]) -> Optional[str]:
    """One message from the page; the reason the session ends, or None. Turn events go into `events`."""
    if msg["type"] == "websocket.disconnect":
        return "gone"
    data = msg.get("bytes")
    if data is not None:
        if len(data) > MAX_MESSAGE_BYTES:
            return "too_big"
        events.extend(talk.feed(data))
        return "too_long" if talk.too_long() else None
    try:
        kind = json.loads(msg.get("text") or "{}").get("type")
    except (ValueError, AttributeError):
        kind = None
    return "stop" if kind == "stop" else None


async def _ticks(ws: WebSocket, talk, stopping: asyncio.Event) -> None:
    """A pass every TICK_SECONDS. Once `stopping` is set no new pass starts; a pass that runs ends and is sent."""
    while True:
        try:
            await asyncio.wait_for(stopping.wait(), live_dictation.TICK_SECONDS)
            return
        except asyncio.TimeoutError:
            pass
        if talk.has_new():
            for event in await asyncio.to_thread(talk.tick):
                await _send(ws, event)


def _error_code(e: Exception) -> str:
    return "no_model" if isinstance(e, (speech_models.NoModel, ImportError, OSError)) else "failed"


async def _run(ws: WebSocket, talk, user: int, session: str) -> None:
    stopping = asyncio.Event()
    receiver = asyncio.create_task(_receive(ws, talk, user, session))
    ticker = asyncio.create_task(_ticks(ws, talk, stopping))
    done, _ = await asyncio.wait({receiver, ticker}, return_when=asyncio.FIRST_COMPLETED)
    if receiver in done and receiver.exception() is None and receiver.result() in ("stop", "too_long"):
        # the words of a pass that runs now are sent before the last pass, or they would be lost
        stopping.set()
        await asyncio.wait({ticker})
        if isinstance(ticker.exception(), _Gone):
            return
    ticker.cancel()
    if receiver not in done:
        receiver.cancel()
        e = ticker.exception()
        if isinstance(e, _Gone):        # the page left while a pass was being sent: nothing failed
            return
        # a pass failed (no speech model, a library that cannot load)
        logger.error(f"Live text: a pass failed ({type(e).__name__})")
        await _send(ws, {"type": "error", "code": _error_code(e)})
        await _close(ws)
        return
    if isinstance(receiver.exception(), _Gone):
        return
    reason = receiver.result()
    if reason == "gone":
        return
    if reason == "too_big":
        await _close(ws, TOO_BIG)
        return
    if reason in ("stop", "too_long"):
        try:
            events = await asyncio.to_thread(talk.finish)
        except Exception as e:
            logger.error(f"Live text: the last pass failed ({type(e).__name__})")
            events = [{"type": "error", "code": _error_code(e)}]
        for event in events:
            await _send(ws, event)
    if reason != "stop":
        await _send(ws, {"type": "error", "code": reason})
    await _send(ws, {"type": "done"})
    await _close(ws)
