"""An answer that is written to the end although the asker left (the phone lost its connection, the app went to the
background, iOS gave it its ~30 s).

The model is read in a worker thread of its own (AnswerRun.start). The worker writes every piece of the answer into
a queue and, when the model is done, saves the whole answer once. The HTTP response only relays that queue
(AnswerRun.pieces): when the client goes away, the relay ends and the worker goes on. Only an explicit stop ends the
model early: POST /chat/session/{id}/stop (the phones), /chat/save-partial (the desktop's Stop), a new question in the
same chat, or the cap (ANSWER_MAX_SECONDS). While an answer is written, the chat fetch (GET /chat/session/{id}) shows
it as it grows (status "generating"); see docs/phone-answer-api.md.
"""
from __future__ import annotations

import logging
import os
import queue
import threading
import time
from typing import Callable, Iterator, Optional

logger = logging.getLogger(__name__)

# the longest an answer is written (the token limit of the model, num_predict, applies as before)
ANSWER_MAX_SECONDS = float(os.getenv("STARK_ANSWER_MAX_SECONDS", "1800"))
# how long a finished run is still reported by the chat fetch (its status: "stopped", "error")
KEEP_FINISHED_SECONDS = 600

GENERATING, COMPLETE, STOPPED, ERROR = "generating", "complete", "stopped", "error"

_END = object()


class AnswerRun:
    """One answer being written for one chat."""

    def __init__(self, chat_id: int, compare: bool = False, question_id: Optional[int] = None,
                 max_seconds: Optional[float] = None):
        self.chat_id = chat_id
        self.compare = compare
        self.question_id = question_id
        self.max_seconds = ANSWER_MAX_SECONDS if max_seconds is None else max_seconds
        self.text = ""                 # what the user has been shown of the answer so far (after the sanitizer)
        self.status = GENERATING
        self.error: Optional[str] = None
        self.stop_reason: Optional[str] = None
        self.message_id: Optional[int] = None   # the saved assistant message
        self.started = time.monotonic()
        self.finished_at: Optional[float] = None
        self.lock = threading.Lock()   # the save of the worker and /save-partial do not both save
        self.skip_save = False         # /save-partial saves the answer itself
        self._stop = threading.Event()
        self._done = threading.Event()
        self._queue: "queue.Queue" = queue.Queue()
        self._thread: Optional[threading.Thread] = None

    # -- the worker's side
    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def over_time(self) -> bool:
        return time.monotonic() - self.started > self.max_seconds

    def emit(self, piece: str, keep: bool = True) -> None:
        """A piece for the client; keep=False: shown, but not part of the saved answer (an error note)."""
        if not piece:
            return
        if keep:
            self.text += piece
        self._queue.put(piece)

    def start(self, work: Callable[["AnswerRun"], None]) -> "AnswerRun":
        def main():
            try:
                work(self)
            except Exception:  # the work saves and logs itself; this only keeps the relay from waiting forever
                logger.exception("answer run of chat %s failed", self.chat_id)
                if self.status == GENERATING:
                    self.status = ERROR
            finally:
                if self.status == GENERATING:
                    self.status = COMPLETE
                self.finished_at = time.monotonic()
                self._done.set()
                self._queue.put(_END)
        _register(self)
        self._thread = threading.Thread(target=main, name=f"answer-chat-{self.chat_id}", daemon=True)
        self._thread.start()
        return self

    # -- the asker's side
    def pieces(self) -> Iterator[str]:
        """The answer as it is written, for the HTTP response. Leaving this early (the client went away) does not
        stop the worker."""
        while True:
            piece = self._queue.get()
            if piece is _END:
                return
            yield piece

    def stop(self, reason: str = "stop") -> None:
        if not self._stop.is_set():
            self.stop_reason = reason
            self._stop.set()

    def wait(self, timeout: Optional[float] = None) -> bool:
        return self._done.wait(timeout)

    @property
    def done(self) -> bool:
        return self._done.is_set()


_runs: dict[int, list[AnswerRun]] = {}
_runs_lock = threading.Lock()


def _prune(now: float) -> None:
    for chat_id in list(_runs):
        keep = [r for r in _runs[chat_id]
                if not r.done or (r.finished_at is not None and now - r.finished_at < KEEP_FINISHED_SECONDS)]
        if keep:
            _runs[chat_id] = keep
        else:
            del _runs[chat_id]


def _register(run: AnswerRun) -> None:
    with _runs_lock:
        _prune(time.monotonic())
        _runs.setdefault(run.chat_id, []).append(run)


def active(chat_id: int, include_compare: bool = True) -> list[AnswerRun]:
    with _runs_lock:
        return [r for r in _runs.get(chat_id, []) if not r.done and (include_compare or not r.compare)]


def latest(chat_id: int) -> Optional[AnswerRun]:
    """The newest answer of the chat that is saved (not a comparison), running or finished a short while ago."""
    with _runs_lock:
        _prune(time.monotonic())
        runs = [r for r in _runs.get(chat_id, []) if not r.compare]
        return runs[-1] if runs else None


def stop_chat(chat_id: int, reason: str = "stop", wait: float = 0.0) -> list[AnswerRun]:
    """Stops every answer being written in the chat; with wait, until they saved what they have (at most wait s)."""
    runs = active(chat_id)
    for r in runs:
        r.stop(reason)
    deadline = time.monotonic() + wait
    for r in runs:
        left = deadline - time.monotonic()
        if left > 0:
            r.wait(left)
    return runs


def answer_state(chat_id: int) -> dict:
    """For the chat fetch: is an answer being written, and how did the last one end."""
    run = latest(chat_id)
    if run is None:
        return {"generating": False, "answer_status": None}
    state = {"generating": not run.done, "answer_status": run.status}
    if run.status == ERROR and run.error:
        state["answer_error"] = run.error
    return state
