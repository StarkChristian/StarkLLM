"""Downloading the speech models before they are needed (Settings > Privacy & network > Prepare). Without this they are
downloaded at the first dictation or recording (voice_service.py, recordings.py); the files are the same."""
import logging
import threading
from typing import Callable, Dict, Optional

from app.core import netguard
from app.services.what_works import SPEECH, speech_model_here

logger = logging.getLogger(__name__)

_lock = threading.Lock()
_jobs: Dict[str, Dict] = {}


def status() -> Dict[str, Dict]:
    """{key: {"present", "state": "idle" | "downloading" | "failed", "error": "" | "offline" | "download_failed"}}"""
    with _lock:
        return {key: {"present": speech_model_here(name), **_jobs.get(key, {"state": "idle", "error": ""})}
                for key, (name, _) in SPEECH.items()}


def _fetch(name: str) -> None:
    from faster_whisper.utils import download_model  # its own rules which files a model has; nothing is loaded
    download_model(name)


def download(key: str, fetch: Optional[Callable[[str], None]] = None) -> None:
    """Download one model (blocking); the state says how it went."""
    name, _ = SPEECH[key]
    try:
        with netguard.external("speech_model_download", "huggingface.co",
                               purpose=f"Download of the speech model {name} the user asked for"):
            (fetch or _fetch)(name)
        result = {"state": "idle", "error": ""}
    except netguard.OfflineBlocked:
        result = {"state": "failed", "error": "offline"}
    except Exception as e:
        logger.warning(f"Speech model {name}: download failed: {type(e).__name__}: {e}")
        result = {"state": "failed", "error": "download_failed"}
    with _lock:
        _jobs[key] = result


def start(key: str, fetch: Optional[Callable[[str], None]] = None) -> bool:
    """Download in the background; False when it is already on its way or here."""
    with _lock:
        if _jobs.get(key, {}).get("state") == "downloading" or speech_model_here(SPEECH[key][0]):
            return False
        _jobs[key] = {"state": "downloading", "error": ""}
    threading.Thread(target=download, args=(key, fetch), name=f"speech-model-{key}", daemon=True).start()
    return True
