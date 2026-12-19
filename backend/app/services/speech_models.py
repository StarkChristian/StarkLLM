"""The speech models of dictation: which there are, which one this PC uses, when they are in memory, what they cost.

* "base" comes with the first dictation (a one-time download, as always). A larger model understands more, needs a
  bigger download and a faster PC: it is offered with its size and fetched only when the user says yes (`download`).
* "auto" (until the user chooses) is the best model that is on this PC already and that this PC is quick enough for.
* Loading takes seconds, so it starts when the microphone button is pressed (`prepare`), while the user still speaks.
  A model nobody used for KEEP_SECONDS leaves memory.
* Everything runs on the processor. The graphics card would need libraries from NVIDIA that StarkLLM does not bring
  (ctranslate2 ends the whole program when one of them is missing), and there is no support for the card of a Mac.

Numbers: docs/dictation-languages.md (measured with tools/measure_speech_models.py).
"""
import logging
import os
import threading
import time
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

GB = 1024 ** 3
KEEP_SECONDS = 15 * 60     # a model stays in memory this long after its last use
AUTOMATIC = ("small", "base")   # the most exact first; "large" only by the user's choice: on a processor it takes many seconds
# size: the download in MB; memory and cores: what the PC needs so that it is quick and the chat model still fits
CATALOG: Dict[str, Dict] = {
    "base": {"whisper": "base", "size_mb": 148, "memory_gb": 0, "cores": 0},
    "small": {"whisper": "small", "size_mb": 486, "memory_gb": 7, "cores": 4},
    "large": {"whisper": "large-v3-turbo", "size_mb": 1620, "memory_gb": 15, "cores": 12},
}
CHOICES = ("auto",) + tuple(CATALOG)


class NoModel(RuntimeError):
    """The speech model is not on this PC and cannot be fetched now, or it cannot be loaded."""


_loaded: Dict[str, Dict] = {}      # name -> {"model", "used"}
_failed: Dict[str, str] = {}
_locks: Dict[str, threading.Lock] = {name: threading.Lock() for name in CATALOG}
_lock = threading.Lock()
_download: Dict = {}               # the download that runs or ran last: {"model", "state", "error"}


def whisper_name(name: str) -> str:
    """The name faster-whisper knows. "large" is the model for recordings, which can be set (STARKLLM_RECORDING_MODEL)."""
    if name == "large":
        from app.services import recordings
        other = recordings.RECORDING_MODEL
        return "" if (not other or other == "base") else other
    return CATALOG[name]["whisper"]


# ------------------------------------------------------------------------------------------------ this PC

def cores() -> int:
    return os.cpu_count() or 1


def memory_gb() -> float:
    from app.services import model_fit
    try:
        return model_fit._memory()[0] / GB
    except Exception:
        return 0.0


def threads() -> int:
    """Processor threads for a dictation: half of them, so the PC stays usable, but four where there are four (what
    the library takes by itself) and not more than eight (more does not make it faster)."""
    return max(min(4, cores()), min(8, cores() // 2))


def quick_enough(name: str) -> bool:
    need = CATALOG[name]
    return cores() >= need["cores"] and (not need["memory_gb"] or memory_gb() >= need["memory_gb"])


def here(name: str) -> bool:
    """Whether the model is on this PC already. Never downloads."""
    whisper = whisper_name(name)
    if not whisper:
        return False
    if name in _loaded:
        return True
    try:
        from app.core import onnx_quiet
        onnx_quiet.quiet()
        from faster_whisper.utils import download_model
        folder = download_model(whisper, local_files_only=True)
        return os.path.exists(os.path.join(folder, "model.bin"))
    except Exception:
        return False


def pick(choice: str) -> str:
    """The model a dictation uses. The user's choice when it is here; "auto": the most exact one that is here and that
    this PC is quick enough for."""
    if choice in CATALOG and choice != "base" and here(choice):
        return choice
    if choice == "auto":
        return next((n for n in AUTOMATIC if n != "base" and quick_enough(n) and here(n)), "base")
    return "base"


def offer() -> Optional[Dict]:
    """The model worth fetching on this PC, with its size: the most exact one of AUTOMATIC it is quick enough for, when
    it is not here yet. None when there is nothing better, or it is here already."""
    for name in AUTOMATIC:
        if name == "base" or not whisper_name(name) or not quick_enough(name):
            continue
        return None if here(name) else {"model": name, "size_mb": CATALOG[name]["size_mb"]}
    return None


def summary(choice: str = "auto") -> Dict:
    """For the settings and the message box: the models with their size, which one is used, what is worth fetching."""
    return {"choices": [{"model": n, "size_mb": CATALOG[n]["size_mb"], "here": here(n), "quick": quick_enough(n)}
                        for n in CATALOG if whisper_name(n)],
            "using": pick(choice), "offer": offer(), "download": downloading()}


# ------------------------------------------------------------------------------------------------ loading

def _whisper():
    """WhisperModel that does not listen to the same sound twice: finding the language and writing the text start with
    the same step, and that step is most of the work of a short dictation."""
    from app.core import onnx_quiet
    onnx_quiet.quiet()
    # imported here, not at the top: faster_whisper loads native libraries. If one of them cannot load (Windows
    # blocked it, a missing runtime), only voice input fails, not the engine.
    from faster_whisper import WhisperModel
    import numpy as np

    class Whisper(WhisperModel):
        _last = None    # (features, what the encoder made of them)

        def encode(self, features):
            last = self._last
            if last is not None and last[0].shape == features.shape and np.array_equal(last[0], features):
                return last[1]
            out = super().encode(features)
            self._last = (features.copy(), out)
            return out

        def forget_sound(self):
            self._last = None

    return Whisper


def _load(name: str):
    whisper = whisper_name(name)
    if not whisper:
        raise NoModel(name)
    options = dict(device="cpu", compute_type="int8", cpu_threads=threads())
    Whisper = _whisper()
    try:
        return Whisper(whisper, local_files_only=True, **options)     # on this PC: nothing is fetched at all
    except Exception:
        if name != "base":
            raise NoModel(name)       # a larger one is fetched only by download()
    # first use: a one-time download from huggingface.co, recorded, and refused while fully offline
    fetch(name, "One-time download of the speech recognition model")
    return Whisper(whisper, local_files_only=True, **options)


def fetch(name: str, purpose: str) -> None:
    """The download itself, recorded by the network guard and refused while fully offline; `downloading` follows it."""
    from app.core import netguard, onnx_quiet
    onnx_quiet.quiet()
    from faster_whisper.utils import download_model
    _download.clear()
    _download.update(model=name, state="running", error=None, since=time.time())
    try:
        with netguard.external("speech_model_download", "huggingface.co", purpose=purpose):
            download_model(whisper_name(name))
    except Exception as e:
        _download.update(state="failed", error="offline" if isinstance(e, netguard.OfflineBlocked) else "failed")
        raise
    _download.update(state="done")


def get(name: str = "base"):
    """The model, loaded when it is not in memory yet."""
    with _locks[name]:
        entry = _loaded.get(name)
        if entry is None:
            started = time.monotonic()
            try:
                model = _load(name)
            except Exception as e:
                _failed[name] = type(e).__name__
                logger.error(f"Speech model {name}: not loaded ({type(e).__name__}: {e})")
                raise
            _failed.pop(name, None)
            entry = _loaded[name] = {"model": model, "used": time.monotonic()}
            logger.info(f"Speech model {name}: loaded in {time.monotonic() - started:.1f} s, {threads()} threads")
        entry["used"] = time.monotonic()
    _later()
    return entry["model"]


def release_unused(now: Optional[float] = None) -> List[str]:
    """Models nobody used for KEEP_SECONDS leave memory. Returns their names."""
    now = time.monotonic() if now is None else now
    gone = [n for n, e in list(_loaded.items()) if now - e["used"] >= KEEP_SECONDS]
    for name in gone:
        _loaded.pop(name, None)      # a dictation that still runs keeps its own hold on the model
    return gone


_timer: Optional[threading.Timer] = None


def _later() -> None:
    global _timer
    with _lock:
        if _timer is not None and _timer.is_alive():
            return
        _timer = threading.Timer(KEEP_SECONDS + 5, _look_again)
        _timer.daemon = True
        _timer.start()


def _look_again() -> None:
    global _timer
    release_unused()
    with _lock:
        _timer = None
    if _loaded:
        _later()


def prepare(name: str) -> str:
    """Loads the model in the background, for the dictation that is being spoken. Returns its state."""
    if name not in _loaded and not _locks[name].locked():
        def work():
            try:
                get(name)
            except Exception:
                pass      # the dictation itself says what is wrong
        threading.Thread(target=work, name=f"speech-{name}", daemon=True).start()
        return "loading"
    return state(name)


def state(name: str) -> str:
    """"ready" (in memory), "loading", "failed" or "idle"."""
    if name in _loaded:
        return "ready"
    if _locks[name].locked():
        return "loading"
    return "failed" if name in _failed else "idle"


# ------------------------------------------------------------------------------------------------ a larger model

def _cache_bytes(whisper: str, since: float = 0.0) -> int:
    """What is on disk of a model, also while it comes in; parts left by a download that was cut off do not count."""
    from faster_whisper.utils import _MODELS
    from huggingface_hub import constants
    folder = os.path.join(constants.HF_HUB_CACHE, "models--" + _MODELS.get(whisper, whisper).replace("/", "--"), "blobs")
    if not os.path.isdir(folder):
        return 0
    total = 0
    for name in os.listdir(folder):
        try:
            found = os.stat(os.path.join(folder, name))
            if not name.endswith(".incomplete") or found.st_mtime >= since:
                total += found.st_size
        except OSError:
            pass
    return total


def download(name: str) -> Dict:
    """Fetches a model, only because the user said yes. Runs in the background; `downloading` says how far."""
    if name not in CATALOG or not whisper_name(name):
        raise NoModel(name)
    with _lock:
        if _download.get("state") == "running":
            return downloading()
        _download.clear()
        _download.update(model=name, state="running", error=None, since=time.time())

    def work():
        with _locks[name]:
            try:
                fetch(name, f"Download of a speech model for dictation (about {CATALOG[name]['size_mb']} MB), chosen by the user")
                _failed.pop(name, None)
            except Exception as e:
                logger.warning(f"Speech model {name}: download failed ({type(e).__name__}: {e})")

    threading.Thread(target=work, name="speech-download", daemon=True).start()
    return downloading()


def downloading() -> Optional[Dict]:
    """{"model", "state": running | done | failed, "error", "received_mb", "size_mb"} of the last download, or None."""
    if not _download:
        return None
    out = dict(_download)
    size, since = CATALOG[out["model"]]["size_mb"], out.pop("since", 0.0)
    try:
        got = _cache_bytes(whisper_name(out["model"]), since) // 1_000_000 if out["state"] == "running" else 0
    except Exception:
        got = 0
    out.update(size_mb=size, received_mb=size if out["state"] == "done" else min(got, size - 1))
    return out
