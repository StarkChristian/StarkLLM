"""Reading aloud: one voice package per language (docs/reading-aloud.md). Nothing is fetched by itself: the user clicks
on a button that shows the size, the files come from one pinned revision and are checked against their SHA-256, and
Settings > Language removes them again.

A voice is only in this list when its recordings, and the voice it was trained on from, may be used in a free app and
commercially. The model card with the source and the licence is part of every package.
"""
import logging
import os
import shutil
import threading
from typing import Callable, Dict, List, Optional

from app.core import pinned_download
from app.services import voice_service

logger = logging.getLogger(__name__)

FEATURE = "voice_download"
# Where the files come from: the places are tried in this order, and every file is checked against its SHA-256 whatever
# the place. First the page of the people who made the voice, then a release of ours (empty until the owner publishes
# one; to make it the first, change the order here). STARKLLM_VOICES_URL replaces both, for a mirror.
PLACES = ("https://huggingface.co/{repo}/resolve/{revision}/{path}",
          "https://github.com/StarkChristian/StarkLLM/releases/download/voices/{name}")
if os.getenv("STARKLLM_VOICES_URL"):
    PLACES = (os.environ["STARKLLM_VOICES_URL"],)
CARD_URL = "https://huggingface.co/{repo}/blob/{revision}/{path}"
PIPER = "rhasspy/piper-voices"
REVISION = "c6f97394e50f7b497d4c739188a49a0f1b532767"
BUILT_IN_REVISION = "4564f994a916fb1ff316c1024ecabd80283247ab"     # German and English: the files of the setup
MODEL_BYTES = 63221984       # the voice itself: the same size in every "medium" package of one speaker


def _package(voice: str, licence: str, credit: str, model: str, config: tuple, card: tuple, revision: str = REVISION,
             offered: bool = True) -> Dict:
    region, name, quality = voice.split("-")
    folder = f"{region.split('_')[0]}/{region}/{name}/{quality}/"
    files = [{"name": voice + ".onnx.json", "path": folder + voice + ".onnx.json", "size": config[0], "sha256": config[1]},
             {"name": voice + ".MODEL_CARD", "path": folder + "MODEL_CARD", "size": card[0], "sha256": card[1]},
             {"name": voice + ".onnx", "path": folder + voice + ".onnx", "size": MODEL_BYTES, "sha256": model}]
    return {"voice": voice, "licence": licence, "credit": credit, "files": files, "repo": PIPER, "revision": revision,
            "offered": offered}


def _from_its_maker(voice: str, licence: str, credit: str, repo: str, revision: str, files: tuple,
                    offered: bool = True, more: tuple = ()) -> Dict:
    """A voice that is not in Piper's own collection. files: (path, size, sha256) of the settings, the card, the voice.
    more: further files it needs, each with the page it comes from; they are fetched before the voice, which comes last."""
    names = (voice + ".onnx.json", voice + ".MODEL_CARD", voice + ".onnx")
    found = [{"name": n, "path": path, "size": size, "sha256": digest} for n, (path, size, digest) in zip(names, files)]
    return {"voice": voice, "licence": licence, "credit": credit, "repo": repo, "revision": revision, "offered": offered,
            "files": [*found[:2], *more, found[2]]}


PACKAGES: Dict[str, Dict] = {
    "en": _package("en_US-mike-medium", "CC0-1.0", "Open Home Foundation",
                   "6876866e3dfadc7f044bc5e4fbac16c47b5a1e79eaec04e3bb0c2c6e9da8a857",
                   (6282, "8c6e040667a91624501e4b30c460ef389ad3c995164788c89dd9522151ecbc4c"),
                   (424, "ea592884aef014bdb262cd40f8dc1bbdfa34872de4c444b3c3a56c4cdaa8dcb2"), BUILT_IN_REVISION),
    "de": _package("de_DE-thorsten-medium", "CC0-1.0", "Thorsten M\u00fcller, Dominik Kreutz",
                   "fd270eb3d1ebf91d763f8a0f949b1b1bebdfefaea18c3aaf8577dd34536e064f",
                   (6455, "e5bb7410dcbbcc0be6f4544f6bc66612b315ab5cb3099ec44bb46d860bc7cca9"),
                   (427, "c638118fb06eb07d59e60270097c250cf2de81a037320a8a6306fec652ad13b0"), BUILT_IN_REVISION),
    "zh": _package("zh_CN-chaowen-medium", "CC0-1.0", "Open Home Foundation; Hi-Fi TTS, NVIDIA (CC BY 4.0)",
                   "83a5268616ad0aa2d3e2b67158824b5e23b24e0973473ce28859c059457b824e",
                   (4360, "48477042ba5f07dc1f10ac535a25f21bb6a0f9c40581d2f6d0ce5f51a1d347a6"),
                   (472, "4f9386b738601ccfdcca09ba34deef9b976e60930a010c7d5444716d3cfdb0ef")),
    "es": _package("es_ES-davefx-medium", "CC0-1.0", "Open Home Foundation",
                   "d2c9224e122321aac3c33343957fff4d0f465226cb74c66b0f520ca3f8c0dd07",
                   (6175, "7d82d069eccca0f87963bd23c33166fe1ef6d24a6b231543931bfe692397f256"),
                   (418, "2d55d0d84100cde9d9ed88866c2625c89d333a45507d88aa8bae40f6de94c134")),
    "ar": _package("ar_JO-clartts-medium", "CC BY 4.0", "ClArTTS, MBZUAI",
                   "51b34b7b88800a6c76ec6e7ea9a6f968b7c8a76803ca7cf4410b0fc801bc8a09",
                   (6064, "45a33261eefcb92547bda8a2dd3b3071dc3be1b55a9bdaed266a0dd2deb189bd"),
                   (546, "68b981cddd95b10f36f71ae395d7c6210d844111073fee309381e1ed023ac1f7")),
    "fr": _package("fr_FR-siwis-medium", "CC BY 4.0", "SIWIS, University of Edinburgh; Hi-Fi TTS, NVIDIA (CC BY 4.0)",
                   "b1d946fd68d0347155fa59bce0a018924abbef3c1561181db45ca463d83963ef",
                   (6369, "3b3efdbcdcae930c40d8255527170ec5c87bf05e510b67f53d75fd028df40f43"),
                   (502, "f75d76ec577b5e7a49a7462883d31ef65383022387818a9a0b75bdaf90b9010c")),
    "it": _package("it_IT-paola-medium", "CC0-1.0", "Open Home Foundation; Hi-Fi TTS, NVIDIA (CC BY 4.0)",
                   "f9b8658aa8c01f8280aa88488f6e7643a639b6225a81514c40440a01f6364a20",
                   (6114, "10e46e8534dd2d4051f1534ba6542f189f854454acea44a6d45ff464a83260fa"),
                   (452, "5213acedfdf04bacd511b8635697741a753aac40b769e64d9c52a58b56f78950")),
    "tr": _from_its_maker("tr_TR-antalia-medium", "CC BY 4.0", "Antalia (Patientdesk.ai)", "ozgurguler/piper-tr-antalia-medium",
                          "22b2a016887632416c2a5fb2de515c3957077e47", (
                              ("tr_TR-antalia-medium.onnx.json", 5259, "e6ff7446c60e0f7e62fc972bd99f3c68a9f0a45ee48d3f508dcde764e8501f3f"),
                              ("MODEL_CARD.md", 5030, "954eb246bb8e6e53b39af88537a5e6d568ca90abacd8f92c901aace888bad4ab"),
                              ("tr_TR-antalia-medium.onnx", 63516050, "8da26b23b8855ce9fcd600a8756dc2cbeed6f9014e899d90df637c899e03cdf4"))),
    # The Persian voice "mana" of tiny-ava with its reader of the letters (services/speak_persian.py). Not offered until
    # the choice of the voice is made (docs/reading-aloud.md).
    "fa": _from_its_maker("fa_IR-mana-tinyava", "CC BY 4.0", "Powered by tiny-ava (Mehdi Allahyari / OncillaAI)", "mehdi-hf/tiny-ava",
                          "3640815e1b1b428421b48f4a4b760e678f27dd39", (
                              ("onnx/tiny-ava-v2.json", 1146, "a7dbdd2752ca4052431d2bd4bfb710f0decc8095b435c78893f8a0f64e70ea8c"),
                              ("README.md", 7351, "623da48a174ae4733e9361e0090e50c74e5f0245092e9353c55bae6a63c466b5"),
                              ("onnx/tiny-ava-v2.onnx", 36034045, "ee49d4f51882cd7acbcd28ce7ace570e47897018d03db410b6b883bcc818bed2")),
                          offered=False, more=(
                              {"name": "fa_IR-mana-tinyava.reader.safetensors", "path": "model.safetensors", "size": 33062296,
                               "sha256": "ae2161d5062610ad9d12071cb6fc98c54c92703c31944fce04e0a3cea0a8158f",
                               "repo": "mehdi-hf/persian-g2p-tiny", "revision": "3f6994c82e52628fe948102a7009d281fc9aa99d"},
                              {"name": "fa_IR-mana-tinyava.reader.MODEL_CARD", "path": "README.md", "size": 7101,
                               "sha256": "381f0e4c8c6478a5a0b86efb755a6e2456d6570b3ace86894afc68a7858ce44d",
                               "repo": "mehdi-hf/persian-g2p-tiny", "revision": "3f6994c82e52628fe948102a7009d281fc9aa99d"})),
}
# Japanese needs a native library the setup does not have (OpenJTalk): the voice of the computer reads it, if there is one.

_lock = threading.RLock()
_jobs: Dict[str, Dict] = {}


def size_of(language: str) -> int:
    return sum(f["size"] for f in PACKAGES[language]["files"])


def _path(file: Dict) -> str:
    return os.path.join(voice_service.packages_dir(), file["name"])


def _wanted(language: str) -> Dict:
    package = PACKAGES.get(language)
    if not package or not package["offered"]:
        raise LookupError("There is no voice package for this language.")
    return package


def overview() -> List[Dict]:
    """The packages that are offered or here, for Settings and for the button under an answer."""
    here = {v["id"] for v in voice_service.available_voices()}
    found = []
    for language, package in PACKAGES.items():
        voice = package["voice"]
        if not package["offered"] and voice not in here:
            continue
        own = all(os.path.isfile(_path(f)) for f in package["files"])
        total = size_of(language)
        with _lock:
            job = dict(_jobs.get(language) or {"state": "idle", "done": 0, "error": ""})
        found.append({"language": language, "voice": voice, "size": total, "installed": voice in here,
                      "removable": own and not voice_service.came_with_the_setup(voice),
                      "licence": package["licence"], "credit": package["credit"],
                      "card": CARD_URL.format(repo=package["repo"], revision=package["revision"], path=package["files"][1]["path"]),
                      "download": {**job, "total": total}})
    return found


def _fetch_from_a_place(package: Dict, file: Dict, fetch: Callable, progress: Callable[[int], None]) -> None:
    """One file from the first place that has it. When none has it, the error of the first place is the one to show."""
    first: Optional[Exception] = None
    for place in PLACES:
        came = []

        def count(n: int) -> None:
            came.append(n)
            progress(n)
        try:
            return fetch(place.format(repo=file.get("repo", package["repo"]), revision=file.get("revision", package["revision"]), path=file["path"], name=file["name"]),
                         _path(file), file, count, FEATURE, "StarkLLM-voices")
        except Exception as e:
            progress(-sum(came))
            first = first or e
            logger.info("Voice file %s: %s", file["name"], e)
    raise first or RuntimeError("no place to fetch from")


def keep_the_voices_of_the_setup() -> List[str]:
    """Copies the voices that came with the setup to the data folder, once. An update replaces the folder of the engine:
    a later version may leave the two out of the setup, and they are still here. Returns what was copied."""
    copied = []
    for package in PACKAGES.values():
        source = voice_service.VOICE_MODELS.get(package["voice"])
        if not source or not os.path.isfile(source):
            continue
        for f in package["files"]:
            origin, dest = os.path.join(os.path.dirname(source), f["name"]), _path(f)
            if os.path.isfile(dest) and os.path.getsize(dest) == f["size"]:
                continue
            try:
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(origin, dest + ".part")
                if not pinned_download.is_here(dest + ".part", f):
                    raise RuntimeError("the copy is not the expected file")
                os.replace(dest + ".part", dest)
                copied.append(f["name"])
            except Exception as e:     # a full disk: the voice still comes from the setup, the next start tries again
                logger.warning("The voice file %s was not copied to the data folder: %s", f["name"], e)
                if os.path.exists(dest + ".part"):
                    os.remove(dest + ".part")
                break
    return copied


def download(language: str, fetch: Optional[Callable] = None) -> None:
    """Fetch one package (blocking). Raises on failure; the job says what happened."""
    package = _wanted(language)
    fetch = fetch or pinned_download.fetch

    def progress(n: int) -> None:
        with _lock:
            _jobs[language]["done"] += n

    with _lock:
        _jobs[language] = {"state": "downloading", "done": 0, "error": ""}
    try:
        os.makedirs(voice_service.packages_dir(), exist_ok=True)
        for f in package["files"]:
            if pinned_download.is_here(_path(f), f):
                progress(f["size"])
                continue
            _fetch_from_a_place(package, f, fetch, progress)
        with _lock:
            _jobs[language]["state"] = "idle"
        logger.info("Voice package %s installed", package["voice"])
    except Exception as e:
        with _lock:
            _jobs[language].update(state="failed", error=str(e)[:300])
        logger.warning("Voice package %s: download failed: %s", package["voice"], e)
        raise


def start_download(language: str) -> bool:
    """Download in the background; False when this package is already on its way."""
    _wanted(language)
    with _lock:
        if (_jobs.get(language) or {}).get("state") == "downloading":
            return False
        _jobs[language] = {"state": "downloading", "done": 0, "error": ""}

    def run():
        try:
            download(language)
        except Exception:
            pass  # recorded in the job

    threading.Thread(target=run, name=f"voice-{language}", daemon=True).start()
    return True


def remove(language: str) -> None:
    """Delete the files the user fetched. A voice that is in the setup stays, with its copy."""
    package = PACKAGES.get(language)
    if not package:
        raise LookupError("There is no voice package for this language.")
    with _lock:
        if (_jobs.get(language) or {}).get("state") == "downloading":
            raise ValueError("The voice is being fetched; remove it when that has finished.")
        _jobs.pop(language, None)
    if voice_service.came_with_the_setup(package["voice"]):
        return
    for f in package["files"]:
        if os.path.exists(_path(f)):
            os.remove(_path(f))
