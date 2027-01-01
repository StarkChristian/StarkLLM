"""TinyASR: speech to text on this computer with small per-language packs (2.11, docs/tinyasr.md).

The library (github.com/dkaraush/tinyasr at a pinned commit, Apache-2.0) is built from its source with the engine
package and loaded here with ctypes; no Python package comes with it. The packs come from services/speech_packs.py.

* `available()`: the library loads. When it is missing or does not load, dictation uses whisper as before: a load
  error never stops the engine.
* `write(audio, language)`: the whole recording after letting go, as text.
* `language_of(audio, candidates)`: which of the user's languages was spoken (tinylid), with its probability.
* A pack stays in memory KEEP_SECONDS after its last use, as the whisper models do (speech_models.release_unused).

Tests use a fake library (`use_library`): CI has neither the library nor the packs.
"""
import ctypes
import json
import logging
import os
import sys
import threading
import time
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

RATE = 16000
API_VERSION = 10               # the library's tinyasr_version() at the pinned commit
BEAM = 4                       # as measured (tools/measure_tinyasr.py)
KEEP_SECONDS = 15 * 60
NAMES = {"win32": "tinyasr.dll", "darwin": "libtinyasr.dylib"}

_lib = None                    # the loaded library, False once it failed
_lid = None                    # the language finder, loaded with the first use
_packs: Dict[str, Dict] = {}   # pack -> {"handle", "used"}
_lock = threading.RLock()


class TinyAsrError(RuntimeError):
    """The library or a pack could not be used for this recording; dictation then uses whisper."""


def library_name() -> str:
    return NAMES.get(sys.platform, "libtinyasr.so")


def library_path() -> Optional[str]:
    """STARKLLM_TINYASR_LIB, else the library next to the engine (the package puts it into native/)."""
    chosen = os.getenv("STARKLLM_TINYASR_LIB")
    if chosen:
        return chosen if os.path.isfile(chosen) else None
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in (os.path.join(here, "..", "..", "native"), os.path.dirname(sys.executable)):
        path = os.path.abspath(os.path.join(folder, library_name()))
        if os.path.isfile(path):
            return path
    return None


def _signatures(lib) -> None:
    p, s, u32, size = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32, ctypes.c_size_t
    floats = ctypes.POINTER(ctypes.c_float)
    table = {
        "tinyasr_version": (u32, []),
        "tinyasr_load_file": (p, [s, s, ctypes.c_char_p, size]),
        "tinyasr_set_threads": (None, [p, u32]),
        "tinyasr_free": (None, [p]),
        "tinyasr_file_new": (p, [p, s, u32, ctypes.c_char_p, size]),
        "tinyasr_file_push": (None, [p, floats, size]),
        "tinyasr_file_finish": (None, [p]),
        "tinyasr_file_next": (s, [p]),
        "tinyasr_file_free": (None, [p]),
        "tinylid_load": (p, [ctypes.c_char_p, size]),
        "tinylid_set_vad": (ctypes.c_int32, [p, ctypes.c_char_p, size]),
        "tinylid_set_threads": (None, [p, u32]),
        "tinylid_detect": (ctypes.c_int32, [p, floats, size, s, ctypes.c_char_p, size, ctypes.POINTER(ctypes.c_float)]),
        "tinylid_free": (None, [p]),
    }
    for name, (result, args) in table.items():
        fn = getattr(lib, name)
        fn.restype, fn.argtypes = result, args


def use_library(lib) -> None:
    """For tests: a library object with the same functions (or None to look again)."""
    global _lib, _lid
    with _lock:
        _lib, _lid = lib, None
        _packs.clear()


def library():
    """The library, or None when it is not here or does not load (logged once)."""
    global _lib
    with _lock:
        if _lib is None:
            path = library_path()
            if not path:
                _lib = False
            else:
                try:
                    lib = ctypes.CDLL(path)
                    _signatures(lib)
                    version = lib.tinyasr_version()
                    if version != API_VERSION:
                        raise TinyAsrError(f"API version {version}, expected {API_VERSION}")
                    _lib = lib
                except Exception as e:
                    logger.warning("TinyASR: the library did not load (%s: %s); whisper is used", type(e).__name__, e)
                    _lib = False
        return _lib or None


def available() -> bool:
    return library() is not None


def threads() -> int:
    """The cores of a dictation, at most four (the measured speed does not grow beyond that)."""
    from app.services import speech_models
    return max(1, min(4, speech_models.threads()))


def _floats(audio):
    import numpy as np
    keep = np.ascontiguousarray(audio, dtype=np.float32)
    return keep, keep.ctypes.data_as(ctypes.POINTER(ctypes.c_float))


def _load(pack: str):
    from app.services import speech_packs
    lib = library()
    if lib is None:
        raise TinyAsrError("no library")
    model, vad = speech_packs.model_path(pack), speech_packs.shared_path("silero_vad.onnx")
    if not (model and vad):
        raise TinyAsrError(f"pack {pack} is not here")
    err = ctypes.create_string_buffer(512)
    handle = lib.tinyasr_load_file(model.encode(), vad.encode(), err, len(err))
    if not handle:
        raise TinyAsrError(f"pack {pack}: {err.value.decode(errors='replace')}")
    lib.tinyasr_set_threads(handle, threads())
    return handle


def pack_handle(pack: str):
    """The loaded pack, loaded now when it is not in memory."""
    with _lock:
        entry = _packs.get(pack)
        if entry is None:
            started = time.monotonic()
            entry = _packs[pack] = {"handle": _load(pack), "used": 0.0}
            logger.info("TinyASR: pack %s loaded in %.1f s", pack, time.monotonic() - started)
        entry["used"] = time.monotonic()
        return entry["handle"]


def write(audio, language: str) -> str:
    """The text of a whole recording (16 kHz mono floats) in this language."""
    from app.services import speech_packs
    pack = speech_packs.pack_for(language)
    if not pack:
        raise TinyAsrError(f"no pack here for {language}")
    lib = library()
    with _lock:
        handle = pack_handle(pack)
        err = ctypes.create_string_buffer(512)
        f = lib.tinyasr_file_new(handle, language.encode(), BEAM, err, len(err))
        if not f:
            raise TinyAsrError(err.value.decode(errors="replace"))
        try:
            keep, ptr = _floats(audio)
            lib.tinyasr_file_push(f, ptr, len(keep))
            lib.tinyasr_file_finish(f)
            parts: List[str] = []
            while True:
                out = lib.tinyasr_file_next(f)
                if out is None:
                    break
                parts += [piece.get("text", "") for piece in json.loads(out.decode())]
        finally:
            lib.tinyasr_file_free(f)
    return " ".join(t.strip() for t in parts if t.strip())


def _finder():
    global _lid
    from app.services import speech_packs
    lib = library()
    if lib is None:
        raise TinyAsrError("no library")
    if _lid is None:
        blob_path, vad_path = speech_packs.shared_path("tinylid.bin"), speech_packs.shared_path("silero_vad.onnx")
        if not (blob_path and vad_path):
            raise TinyAsrError("the language finder is not here")
        with open(blob_path, "rb") as f:
            blob = f.read()
        lid = lib.tinylid_load(blob, len(blob))
        if not lid:
            raise TinyAsrError("the language finder did not load")
        with open(vad_path, "rb") as f:
            vad = f.read()
        lib.tinylid_set_vad(lid, vad, len(vad))
        lib.tinylid_set_threads(lid, threads())
        _lid = lid
    return _lid


def language_of(audio, candidates: List[str]) -> Optional[Tuple[str, float]]:
    """(language, probability) among the candidates, or None when no speech was found."""
    if not candidates:
        return None
    lib = library()
    with _lock:
        lid = _finder()
        keep, ptr = _floats(audio)
        out, p = ctypes.create_string_buffer(32), ctypes.c_float(0)
        ok = lib.tinylid_detect(lid, ptr, len(keep), ",".join(candidates).encode(), out, len(out), ctypes.byref(p))
    if ok != 1:
        return None
    code = out.value.decode(errors="replace").split("-")[0].lower()
    return (code, float(p.value)) if code in candidates else None


def release_unused(now: Optional[float] = None) -> List[str]:
    """Packs nobody used for KEEP_SECONDS leave memory. Returns them."""
    now = time.monotonic() if now is None else now
    lib = library()
    with _lock:
        gone = [p for p, e in _packs.items() if now - e["used"] >= KEEP_SECONDS]
        for pack in gone:
            entry = _packs.pop(pack)
            if lib is not None:
                lib.tinyasr_free(entry["handle"])
    return gone


def forget(pack: str) -> None:
    """Before a pack's files are removed: out of memory."""
    lib = library()
    with _lock:
        entry = _packs.pop(pack, None)
        if entry is not None and lib is not None:
            lib.tinyasr_free(entry["handle"])
