"""TinyASR's speech packs (2.11, docs/tinyasr.md): one pack per language group, about 30-39 MB each, fetched only after
the user said yes to its size, from one place only (owner, 31 Dec 2026): Hugging Face, TelegramMessenger/TinyASR at a
pinned revision. Every file is checked against its size and SHA-256 before it is unpacked; a file that does not match
is never used. Settings removes them again. Nothing here is fetched by itself.

The first pack also brings the shared files: the speech finder (Silero VAD, MIT) and the language finder (tinylid).
Licence of the library and its model files: Apache-2.0; the packs were trained on YODAS v3 (CC BY 3.0): CREDITS.
"""
import gzip
import logging
import os
import shutil
import threading
from typing import Callable, Dict, List, Optional

from app.core import pinned_download

logger = logging.getLogger(__name__)

FEATURE = "speech_pack_download"
REPO = "TelegramMessenger/TinyASR"
REVISION = "0b8ad96c026b90e3d47e20fa2b3d7b0c87a68239"
PLACE = "https://huggingface.co/{repo}/resolve/{revision}/models/{name}"
CARD = f"https://huggingface.co/{REPO}/tree/{REVISION}"
# Shown with every pack (Settings, the offer, the licences page) and listed in NOTICE and THIRD-PARTY.md; the training
# data's licence (CC BY 3.0) asks for its authors, the source and the licence wherever the packs are used.
CREDITS = [
    {"name": "TinyASR", "by": "tinyasr (github.com/dkaraush/tinyasr), models by TelegramMessenger", "licence": "Apache-2.0",
     "link": f"https://huggingface.co/{REPO}/blob/{REVISION}/README.md"},
    {"name": "YODAS v3", "by": "ESPnet: William Chen, Shinnosuke Takamichi, Sayaka Shiota, Satoru Fukayama, Samuele Cornell, "
                               "Shinji Watanabe (Interspeech 2026, doi:10.21437/Interspeech.2026-386)",
     "licence": "CC BY 3.0", "licence_link": "https://creativecommons.org/licenses/by/3.0/",
     "link": "https://huggingface.co/datasets/espnet/yodas3", "what": "training data"},
    {"name": "Silero VAD", "by": "Silero Team", "licence": "MIT", "link": "https://github.com/snakers4/silero-vad"},
]


def _file(name: str, size: int, sha256: str) -> Dict:
    return {"name": name, "size": size, "sha256": sha256}


# Shared by every pack (sizes and SHA-256 of the .gz at REVISION)
SHARED = [
    _file("silero_vad.onnx.gz", 1936861, "4f4fd094f7d05a852d037c5c190c91fd2c0b87047f4f788da63ad7322e7fbc13"),
    _file("tinylid.bin.gz", 3877996, "40237963d6012b31ac8a62a3efe887f0a1a1a07ed6dd99bf0b3e48b739029876"),
]
# The packs for the app's languages: the languages each one writes, and its file
PACKS: Dict[str, Dict] = {
    "en-es-it-pt": {"languages": ("en", "es", "it", "pt"),
                    "file": _file("en-es-it-pt.tzf.gz", 32201841, "7f2dcfcf16abd076769291aff538afa48ae08697c1ec69b90c7b9896f28b2e20")},
    "fr-de": {"languages": ("fr", "de"),
              "file": _file("fr-de.tzf.gz", 32274593, "bad824503ae2250abab9004e36e863746e540209e01200a2294314e185a6b226")},
    "ar": {"languages": ("ar",), "file": _file("ar.tzf.gz", 31288180, "ab77dcb6a17fd2b4b0d0ecf1534f6b1147ab28dbabcd6e5a4c4340bdd5eeb4e3")},
    "fa": {"languages": ("fa",), "file": _file("fa.tzf.gz", 35815690, "88dce8f9af55e337f325834222808017fe5764a35e5a8ac52375b4779808e71f")},
    "hi-mr-ur": {"languages": ("hi", "mr", "ur"),
                 "file": _file("hi-mr-ur.tzf.gz", 31845582, "e3e961db0dfb0fc7508b70015280a1e7aae97d5a458840ca08b7d475e59a94ed")},
    "id-ms": {"languages": ("id", "ms"),
              "file": _file("id-ms.tzf.gz", 31307736, "5f4dc3a9a59b4ffbac3dfcef3cbd487c1859cb3967f38c1400e7a85230ae7eac")},
    "ja": {"languages": ("ja",), "file": _file("ja.tzf.gz", 38764152, "a45ae9ceefd835f445129186d305162ee40a2c7603b2c8bd762e4a51cbb303d7")},
    "en-ru-uk": {"languages": ("en", "ru", "uk"),
                 "file": _file("en-ru-uk.tzf.gz", 33400935, "5215d4e6c90b9c119f1267862d83833ba5b6ea9c28c5df4ebefe4265e26f2f53")},
    "tr-az": {"languages": ("tr", "az"),
              "file": _file("tr-az.tzf.gz", 31313496, "8c24de3262e4615cb0734a32be7ebf9e48eaddf60d9a9bfd4f95d16bb0691a78")},
    "zh": {"languages": ("zh",), "file": _file("zh.tzf.gz", 37248428, "533cd1ccf30fc6f4e0308dfa81f80f0323bacc51a927c1850a24e7a8e176bb59")},
}

_jobs: Dict[str, Dict] = {}     # pack -> {"state": downloading | idle | failed, "done", "error"}
_lock = threading.Lock()


def folder() -> str:
    """In the data folder, so an update keeps the packs (as the voices: voice_service.packages_dir)."""
    return os.path.abspath(os.path.join("data", "models", "speech-packs"))


def _unpacked(file: Dict) -> str:
    return os.path.join(folder(), file["name"][:-3])


def _ready(file: Dict) -> bool:
    """Unpacked from a .gz that matched its SHA-256 (the mark next to it says which)."""
    path = _unpacked(file)
    try:
        with open(path + ".sha256", encoding="ascii") as f:
            return os.path.isfile(path) and f.read().strip() == file["sha256"]
    except OSError:
        return False


def shared_path(name: str) -> Optional[str]:
    """The unpacked shared file ("silero_vad.onnx", "tinylid.bin") when it is here."""
    file = next((f for f in SHARED if f["name"] == name + ".gz"), None)
    return _unpacked(file) if file and _ready(file) else None


def here(pack: str) -> bool:
    return pack in PACKS and _ready(PACKS[pack]["file"]) and all(_ready(f) for f in SHARED)


def model_path(pack: str) -> Optional[str]:
    return _unpacked(PACKS[pack]["file"]) if here(pack) else None


def packs_of(language: str) -> List[str]:
    code = (language or "").lower().split("-")[0]
    return [p for p, info in PACKS.items() if code in info["languages"]]


def pack_for(language: str) -> Optional[str]:
    """The pack here that writes this language (the first in PACKS when two do), or None."""
    return next((p for p in packs_of(language) if here(p)), None)


def offered_for(language: str) -> Optional[str]:
    """The pack to offer for this language when none is here (the first one that writes it)."""
    found = packs_of(language)
    return None if not found or pack_for(language) else found[0]


def size_of(pack: str) -> int:
    """What a download brings: the pack, and the shared files when they are not here yet."""
    return PACKS[pack]["file"]["size"] + sum(f["size"] for f in SHARED if not _ready(f))


def overview() -> List[Dict]:
    """Every pack with its languages, size, whether it is here and its download, for Settings and the offer."""
    out = []
    for pack, info in PACKS.items():
        with _lock:
            job = dict(_jobs.get(pack) or {"state": "idle", "done": 0, "error": ""})
        out.append({"pack": pack, "languages": list(info["languages"]), "size": size_of(pack), "here": here(pack),
                    "download": {**job, "total": size_of(pack)}, "credits": CREDITS})
    return out


def _unpack(file: Dict, gz_path: str) -> None:
    dest = _unpacked(file)
    with gzip.open(gz_path, "rb") as src, open(dest + ".part", "wb") as out:
        shutil.copyfileobj(src, out, 1024 * 1024)
    os.replace(dest + ".part", dest)
    with open(dest + ".sha256", "w", encoding="ascii") as f:
        f.write(file["sha256"])
    os.remove(gz_path)


def _get(file: Dict, fetch: Callable, progress: Callable[[int], None]) -> None:
    if _ready(file):
        progress(file["size"])
        return
    gz_path = os.path.join(folder(), file["name"])
    if not pinned_download.is_here(gz_path, file):
        fetch(PLACE.format(repo=REPO, revision=REVISION, name=file["name"]), gz_path, file, progress, FEATURE,
              "StarkLLM-speech-packs")
    _unpack(file, gz_path)


def download(pack: str, fetch: Optional[Callable] = None) -> None:
    """Fetch one pack and the shared files it needs (blocking). Raises on failure; the job says what happened."""
    if pack not in PACKS:
        raise LookupError("There is no speech pack of this name.")
    fetch = fetch or pinned_download.fetch

    def progress(n: int) -> None:
        with _lock:
            _jobs[pack]["done"] += n

    with _lock:
        _jobs[pack] = {"state": "downloading", "done": 0, "error": ""}
    try:
        os.makedirs(folder(), exist_ok=True)
        for file in SHARED + [PACKS[pack]["file"]]:
            _get(file, fetch, progress)
        with _lock:
            _jobs[pack]["state"] = "idle"
        logger.info("Speech pack %s installed", pack)
    except Exception as e:
        with _lock:
            _jobs[pack].update(state="failed", error=str(e)[:300])
        logger.warning("Speech pack %s: download failed: %s", pack, e)
        raise


def start_download(pack: str) -> bool:
    """Download in the background; False when this pack is already on its way."""
    if pack not in PACKS:
        raise LookupError("There is no speech pack of this name.")
    with _lock:
        if (_jobs.get(pack) or {}).get("state") == "downloading":
            return False
        _jobs[pack] = {"state": "downloading", "done": 0, "error": ""}

    def run():
        try:
            download(pack)
        except Exception:
            pass    # recorded in the job

    threading.Thread(target=run, name=f"speech-pack-{pack}", daemon=True).start()
    return True


def remove(pack: str) -> None:
    """Delete a pack; the shared files go with the last pack."""
    from app.services import tinyasr
    if pack not in PACKS:
        raise LookupError("There is no speech pack of this name.")
    with _lock:
        if (_jobs.get(pack) or {}).get("state") == "downloading":
            raise ValueError("The speech pack is being fetched; remove it when that has finished.")
        _jobs.pop(pack, None)
    tinyasr.forget(pack)
    files = [PACKS[pack]["file"]]
    if not any(here(p) for p in PACKS if p != pack):
        files += SHARED
    for file in files:
        for path in (_unpacked(file), _unpacked(file) + ".sha256", os.path.join(folder(), file["name"])):
            if os.path.exists(path):
                os.remove(path)
