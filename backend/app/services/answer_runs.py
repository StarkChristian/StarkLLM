"""An answer that is being written: which question it belongs to, how it is stopped, and that it is saved once, under
its own question.

Found on the MSI (2.7.1-t1, B16): Stop closed only the connection of the page. The engine noticed that with the next
piece of the model, and saved what it had then; a question asked in between had become the newest one, so the first
answer was stored under the second question, and the answer to the second question was thrown away as a duplicate.

- Every answer has an AnswerRun with the id of its question. It is saved under that question, whatever was asked
  meanwhile (in this window, in another one, on the phone).
- A thread reads the model, a second one writes the answer. Stop (POST /chat/stop) and a client that goes away end the
  model's request at once: the connection to Ollama is shut down, also while the model has not written a word yet
  (Ollama sees the closed connection and stops computing). The writer does not wait for the reader then: on Windows a
  thread that waits for data does not wake up when its own connection is shut down.
- A new question in the same chat waits until a stopped answer is saved (wait_for_stopped).
- The answer is saved while it is written, every few seconds, as "incomplete" (B17: closing the app while an answer ran
  lost it, although Stop kept it); when it ends, that message becomes the whole, the stopped or the failed answer.
"""
from __future__ import annotations

import asyncio
import collections
import contextvars
import logging
import queue
import threading
import time
from datetime import datetime, timedelta
from typing import Callable, Optional

from app.core import netguard

logger = logging.getLogger(__name__)

# what stands in the chat when an answer was stopped before its first word
STOPPED_MARK = "*[Generation stopped]*"
# how long Stop and a new question wait for a stopped answer to be saved
STOP_WAIT_SECONDS = 10.0
# a Stop can come before its question (the question's request is still on its way): it is remembered this long
EARLY_STOP_SECONDS = 120.0
# how often an answer is saved while it is written
SAVE_EVERY_SECONDS = 2.0
# messages.status (None: whole)
STOPPED, ERROR, INCOMPLETE = "stopped", "error", "incomplete"
# the page ended the answer because it took too long on this computer (services/slow_answer.py): not "the user stopped it"
SLOW = "slow"
MAX_EARLY_STOPS = 200
# ... or after the closed connection already ended the answer: the last answers are remembered too
MAX_RECENT = 200


class AnswerRun:
    """One answer being written. ``question_id``/``question_at``: the user message it answers."""

    def __init__(self, chat_id: int, user_id: int, question_id: Optional[int] = None,
                 question_at: Optional[datetime] = None, request_id: Optional[str] = None, compare: bool = False):
        self.chat_id = chat_id
        self.user_id = user_id
        self.question_id = question_id
        self.question_at = question_at
        self.request_id = request_id
        self.compare = compare          # a second answer to compare: never saved
        self.text = ""                  # the answer as far as the user was shown it
        self.message_id: Optional[int] = None
        self.stopped_by: Optional[str] = None   # "user", "disconnected" or "deleted"
        self.failed = False             # the model ended with an error
        self.partial_id: Optional[int] = None   # the message that holds what there is so far
        self._saved_at: Optional[float] = None
        self.lock = threading.RLock()
        self._done = threading.Event()
        self._sockets: list = []
        self._read: "queue.SimpleQueue" = queue.SimpleQueue()   # what the model wrote: ("piece" | "end" | "error", value)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._wake: Optional[asyncio.Event] = None
        self._pieces: collections.deque = collections.deque()

    # -- stopping
    @property
    def stopped(self) -> bool:
        return self.stopped_by is not None

    @property
    def done(self) -> bool:
        return self._done.is_set()

    def stop(self, by: str = "user") -> None:
        """Ends the answer: the model's connection is closed now, not with its next word."""
        with self.lock:
            if self.done:
                return
            # "deleted" outranks the others (nothing is saved), and a Stop outranks the closed connection it causes
            if self.stopped_by is None or by == "deleted" or (by == "user" and self.stopped_by == "disconnected"):
                self.stopped_by = by
            sockets, self._sockets = self._sockets, []
        self._read.put(("stop", None))
        for s in sockets:
            netguard.end_connection(s)

    def wait(self, timeout: float = STOP_WAIT_SECONDS) -> bool:
        return self._done.wait(timeout)

    def attach(self, sock) -> None:
        """The connection the reader just opened (netguard.connections_to)."""
        with self.lock:
            if not self.stopped:
                self._sockets.append(sock)
                return
        netguard.end_connection(sock)

    # -- the worker
    def start(self, work: Callable[["AnswerRun"], None]) -> None:
        """Runs ``work`` in a thread of its own; call from the event loop that relays the pieces."""
        self._loop = asyncio.get_running_loop()
        self._wake = asyncio.Event()

        def main():
            try:
                work(self)
            except Exception:  # work() handles its own errors; a client must never wait for an answer that is gone
                logger.exception("the answer of chat %s failed", self.chat_id)
            finally:
                self.finish()
        # the thread works in the request's context: what the request set (the answer language of the hidden file
        # names, #599) holds there too
        threading.Thread(target=contextvars.copy_context().run, args=(main,), name=f"answer-chat-{self.chat_id}",
                         daemon=True).start()

    def read(self, ask: Callable[[], object]):
        """The pieces of ask() (the model's stream), until its end or a stop; its error is raised here."""
        given_up = threading.Event()   # the caller went on without the rest (a closed generator)
        mine = self._read = queue.SimpleQueue()   # of this request alone: a late piece never reaches the next one

        def reader():
            chunks = None
            try:
                with netguard.connections_to(self.attach):
                    chunks = ask()
                    for chunk in chunks:
                        if self.stopped or given_up.is_set():
                            return
                        mine.put(("piece", chunk))
                mine.put(("end", None))
            except Exception as e:
                mine.put(("error", e))
            finally:
                if hasattr(chunks, "close"):
                    chunks.close()
        if self.stopped:
            return
        threading.Thread(target=reader, name=f"model-chat-{self.chat_id}", daemon=True).start()
        try:
            while True:
                kind, value = mine.get()
                if self.stopped or kind in ("end", "stop"):
                    return
                if kind == "error":
                    raise value
                yield value
        finally:
            given_up.set()

    def emit(self, piece: str, keep: bool = True) -> None:
        """A piece for the client; keep=False: shown, but not part of the answer (an error note)."""
        if not piece:
            return
        with self.lock:
            if keep:
                self.text += piece
            self._pieces.append(piece)
        self._notify()
        if keep and (self._saved_at is None or time.monotonic() - self._saved_at >= SAVE_EVERY_SECONDS):
            self._saved_at = time.monotonic()
            save_so_far(self)

    def finish(self) -> None:
        with self.lock:
            self._sockets = []
            self._done.set()
        with _lock:
            _runs.pop(id(self), None)
            if self.request_id:
                _recent[(self.user_id, self.request_id)] = self
                while len(_recent) > MAX_RECENT:
                    _recent.popitem(last=False)
        self._notify()

    def _notify(self) -> None:
        if self._loop is not None:
            try:
                self._loop.call_soon_threadsafe(self._wake.set)
            except RuntimeError:
                pass  # the loop is closed: nobody relays any more

    # -- the response
    async def relay(self, request):
        """The pieces for the HTTP response. When the client goes away the answer ends (what it has is saved)."""
        watch = asyncio.ensure_future(self._watch(request))
        try:
            while True:
                finished = self.done   # looked at before the pieces: a piece written in between is not lost
                while self._pieces:
                    yield self._pieces.popleft()
                if finished:
                    return
                await self._wake.wait()
                self._wake.clear()
        finally:
            watch.cancel()
            if not self.done:
                self.stop("disconnected")

    async def _watch(self, request):
        if await client_left(request):
            self.stop("disconnected")


async def client_left(request, within: Optional[float] = None) -> bool:
    """Waits until the client closed the connection (or until within seconds are over). request.is_disconnected() never
    sees it behind the http middleware of the engine (BaseHTTPMiddleware)."""
    async def left():
        while (await request.receive())["type"] != "http.disconnect":
            pass
        return True
    try:
        return await asyncio.wait_for(left(), within)
    except asyncio.TimeoutError:
        return False
    except RuntimeError:  # the request says it is over
        return True


# ---------------------------------------------------------------------------------------------------------------
# the running answers
# ---------------------------------------------------------------------------------------------------------------
_lock = threading.Lock()
_runs: dict[int, AnswerRun] = {}
_recent: "collections.OrderedDict[tuple, AnswerRun]" = collections.OrderedDict()
_early_stops: "collections.OrderedDict[tuple, float]" = collections.OrderedDict()


def register(run: AnswerRun) -> AnswerRun:
    with _lock:
        _runs[id(run)] = run
        early = _early_stops.pop((run.user_id, run.request_id), None) if run.request_id else None
    if early is not None and time.monotonic() - early < EARLY_STOP_SECONDS:
        run.stop("user")
    return run


def of_chat(chat_id: int) -> list[AnswerRun]:
    with _lock:
        return [r for r in _runs.values() if r.chat_id == chat_id]


def stop_request(user_id: int, request_id: str) -> list[AnswerRun]:
    """Stops the answer a page asked for with this request id; one that did not arrive yet is stopped when it does."""
    with _lock:
        runs = [r for r in _runs.values() if r.user_id == user_id and r.request_id == request_id]
        ended = None if runs else _recent.get((user_id, request_id))
        if not runs and ended is None:
            _early_stops[(user_id, request_id)] = time.monotonic()
            while len(_early_stops) > MAX_EARLY_STOPS:
                _early_stops.popitem(last=False)
    for r in runs:
        r.stop("user")
    if ended is not None:
        # the page closed its connection with the Stop, and that came first: it was the user all the same
        with ended.lock:
            if ended.stopped_by == "disconnected":
                ended.stopped_by = "user"
                if ended.message_id is None:
                    save(ended, ended.text)
                else:
                    _mark_stopped(ended.message_id)
        runs = [ended]
    return runs


def wait_for_stopped(chat_id: int, timeout: float = STOP_WAIT_SECONDS) -> None:
    """Waits until the stopped answers of the chat are saved (a new question comes after them)."""
    deadline = time.monotonic() + timeout
    for r in of_chat(chat_id):
        if r.stopped and not r.compare:
            r.wait(max(0.0, deadline - time.monotonic()))


def discard(chat_id: int, question_ids=None) -> None:
    """The questions (None: all of the chat) are deleted: their answers end and are not saved."""
    for r in of_chat(chat_id):
        if question_ids is None or r.question_id in question_ids:
            r.stop("deleted")


# ---------------------------------------------------------------------------------------------------------------
# saving under the question
# ---------------------------------------------------------------------------------------------------------------
def place_after(db, question) -> datetime:
    """The time an answer to this question is saved with: now; or, when something came after the question meanwhile,
    right after the question, so the chat shows it (and later prompts read it) under its own question."""
    from app.db import models
    right_after = question.created_at + timedelta(microseconds=1)
    later = (db.query(models.Message.id)
             .filter(models.Message.chat_id == question.chat_id, models.Message.id > question.id).first())
    return max(datetime.utcnow(), right_after) if later is None else right_after


def answer_of(db, question):
    """The saved answer to this question, or None."""
    from app.db import models
    return (db.query(models.Message)
            .filter(models.Message.chat_id == question.chat_id, models.Message.role == "assistant",
                    models.Message.question_id == question.id)
            .order_by(models.Message.id.desc()).first())


def ended_as(reason: Optional[str], status: Optional[str] = None) -> str:
    """The status of an answer the page ended and saved (save-partial): SLOW when the page says it took too long,
    else what it had, else STOPPED."""
    return SLOW if reason == SLOW else (status or STOPPED)


def _status(run: AnswerRun) -> Optional[str]:
    if run.stopped_by == "user":
        return STOPPED
    if run.stopped:
        return INCOMPLETE
    return ERROR if run.failed else None


def _mark_stopped(message_id: int) -> None:
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        m = db.get(models.Message, message_id)
        if m is not None and m.status == INCOMPLETE:
            m.status = STOPPED
            db.commit()
    finally:
        db.close()


def save_so_far(run: AnswerRun) -> None:
    """What there is of the answer, kept for the case that the engine ends before it is whole."""
    if run.text.strip():
        _store(run, run.text.strip(), None, INCOMPLETE)


def save(run: AnswerRun, content: str, sources: Optional[str] = None) -> Optional[int]:
    """Saves the answer once, under its question. Nothing is saved for a comparison, for a question that was deleted
    meanwhile, or when the question has its answer already."""
    with run.lock:
        if run.message_id is not None:
            return run.message_id
        if not content.strip():
            if run.stopped_by != "user":
                return None
            content = STOPPED_MARK
        run.message_id = _store(run, content, sources, _status(run))
        return run.message_id


def _store(run: AnswerRun, content: str, sources: Optional[str], status: Optional[str]) -> Optional[int]:
    from app.db import models
    from app.db.session import SessionLocal
    with run.lock:
        if run.compare or run.stopped_by == "deleted":
            return None
        db = SessionLocal()
        try:
            q = db.get(models.Message, run.question_id) if run.question_id is not None else None
            # SQLite gives a deleted question's id to the next message: the time tells the two apart
            if q is None or q.chat_id != run.chat_id or q.role != "user" or q.created_at != run.question_at:
                logger.info("The answer of chat %s is not saved: its question is gone.", run.chat_id)
                return None
            there = answer_of(db, q)
            if there is None:
                if run.partial_id is not None:
                    return None  # the user deleted the answer while it was written
                there = models.Message(chat_id=run.chat_id, role="assistant", content=content, sources=sources,
                                       question_id=q.id, status=status, created_at=place_after(db, q))
                db.add(there)
                db.commit()
                run.partial_id = there.id
            elif there.id == run.partial_id:
                there.content, there.sources, there.status = content, sources, status
                db.commit()
            return there.id
        except Exception as e:
            logger.error("Failed to save the assistant message: %s", e)
            return None
        finally:
            db.close()
