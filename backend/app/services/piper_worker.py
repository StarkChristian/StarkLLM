"""Faster first sound (docs/design/live-voice.md, J4): Piper stays running for a voice that was just used.

Today every part of a text read aloud starts Python, loads Piper and loads the voice, and only then speaks. A worker
(speak_worker.py) does the loading once; later parts only speak. One worker per voice and its settings, at most
MAX_WORKERS at a time; a worker unused for IDLE_SECONDS is closed, and so is every worker when the engine ends (the
worker also ends by itself when its stdin closes).

Whenever the worker cannot do a part (it cannot start, is busy with another text, fails, takes too long), speak()
returns False and voice_service speaks that part as before, with a process of its own; a voice whose worker failed
is not tried again for RETRY_SECONDS. STARKLLM_PIPER_WORKER=0 turns workers off (to compare, and in the tests).
Nothing leaves the computer: the worker reads the voice file and writes a WAV file next to the engine's other files.
"""
import atexit
import json
import logging
import os
import queue
import subprocess
import threading
import time
from typing import Callable, Optional

logger = logging.getLogger(__name__)

IDLE_SECONDS = 300
MAX_WORKERS = 2
RETRY_SECONDS = 600
LOAD_SECONDS = 60          # loading a voice; far less on any computer that can run StarkLLM


def enabled() -> bool:
    return os.getenv("STARKLLM_PIPER_WORKER", "1").strip().lower() not in ("0", "false", "no", "off")


class Worker:
    """One running speak_worker.py. Not used by two requests at once (`busy`)."""

    def __init__(self, command: list, start: Callable = subprocess.Popen):
        self.busy = threading.Lock()
        self.used = time.monotonic()
        self.load_ms = None
        self.memory_mb = 0         # the most memory the worker has used, as it last said (0: not known)
        self._answers: "queue.Queue[Optional[dict]]" = queue.Queue()
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)      # no console window on Windows
        self.process = start(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                             text=True, encoding="utf-8", bufsize=1, creationflags=flags)
        threading.Thread(target=self._read, daemon=True, name="piper-worker").start()

    def _read(self):
        try:
            for line in self.process.stdout:
                try:
                    self._answers.put(json.loads(line))
                except ValueError:
                    continue
        finally:
            self._answers.put(None)        # the worker has ended

    def _answer(self, seconds: float) -> dict:
        found = self._answers.get(timeout=seconds)
        if found is None:
            raise RuntimeError("the worker ended")
        return found

    def wait_ready(self, seconds: float = LOAD_SECONDS) -> None:
        if self.load_ms is None:
            ready = self._answer(seconds)
            if not ready.get("ready"):
                raise RuntimeError("the worker did not load the voice")
            self.load_ms = ready.get("ms")
            self.memory_mb = ready.get("mb") or 0

    def speak(self, text: str, output: str, seconds: float) -> dict:
        self.process.stdin.write(json.dumps({"text": text, "output": output}) + "\n")
        self.process.stdin.flush()
        answer = self._answer(seconds)
        if not answer.get("ok"):
            raise RuntimeError(answer.get("error") or "the worker could not speak")
        self.used = time.monotonic()
        self.memory_mb = answer.get("mb") or self.memory_mb
        return answer

    def alive(self) -> bool:
        return self.process.poll() is None

    def close(self) -> None:
        try:
            self.process.stdin.close()     # the worker ends by itself
            self.process.wait(timeout=5)
        except Exception:
            self.process.kill()


class Pool:
    def __init__(self, start: Callable = subprocess.Popen, clock: Callable = time.monotonic):
        self._start = start
        self._clock = clock
        self._lock = threading.Lock()
        self._workers: dict = {}
        self._failed: dict = {}            # key -> when its worker failed

    def _close_idle(self, now: float) -> None:
        for key, worker in list(self._workers.items()):
            if not worker.alive() or (now - worker.used > IDLE_SECONDS and not worker.busy.locked()):
                self._workers.pop(key).close()

    def _worker(self, key: tuple) -> Optional[Worker]:
        now = self._clock()
        with self._lock:
            self._close_idle(now)
            if now - self._failed.get(key, -RETRY_SECONDS) < RETRY_SECONDS:
                return None
            worker = self._workers.get(key)
            if worker is None:
                if len(self._workers) >= MAX_WORKERS:      # the voice unused the longest makes room
                    oldest = min(self._workers, key=lambda k: self._workers[k].used)
                    if self._workers[oldest].busy.locked():
                        return None
                    self._workers.pop(oldest).close()
                worker = self._workers[key] = Worker(list(key), self._start)
            return worker

    def _failed_now(self, key: tuple, worker: Optional[Worker]) -> None:
        with self._lock:
            self._failed[key] = self._clock()
            if worker is not None and self._workers.get(key) is worker:
                self._workers.pop(key)
        if worker is not None:
            worker.close()

    def speak(self, command: list, text: str, output: str, seconds: float, timing: Optional[dict] = None) -> bool:
        """Speaks `text` into `output` with the worker for `command`; False when it could not (then nothing is
        promised about `output`, and the caller speaks the part as before)."""
        key = tuple(command)
        worker = None
        try:
            worker = self._worker(key)
            if worker is None or not worker.busy.acquire(blocking=False):
                return False
            try:
                fresh = worker.load_ms is None
                worker.wait_ready()
                answer = worker.speak(text, output, seconds)
            finally:
                worker.busy.release()
            if timing is not None:
                timing.update(path="worker", loaded=fresh, load_ms=worker.load_ms if fresh else 0, speak_ms=answer.get("ms"),
                              worker_mb=worker.memory_mb)
            return True
        except Exception as error:
            logger.warning("Piper worker: %s; this part is spoken by a process of its own", type(error).__name__)
            self._failed_now(key, worker)
            return False

    def warm(self, command: list) -> bool:
        """Starts the worker for `command` and lets it load the voice in the background (Talk mode opens: the first
        answer is then heard sooner). False when there is no worker for it now."""
        key = tuple(command)
        worker = self._worker(key)
        if worker is None or not worker.busy.acquire(blocking=False):
            return False

        def load():
            try:
                worker.wait_ready()
            except Exception as error:
                logger.warning("Piper worker: %s while loading the voice", type(error).__name__)
                self._failed_now(key, worker)
            finally:
                worker.busy.release()
        threading.Thread(target=load, daemon=True, name="piper-worker-load").start()
        return True

    def close_all(self) -> None:
        with self._lock:
            workers, self._workers = list(self._workers.values()), {}
        for worker in workers:
            worker.close()


POOL = Pool()
atexit.register(POOL.close_all)
