"""Which languages the OCR (Tesseract) reads, chosen by the user, and extra language packs.

The engine packages for Windows and macOS (and the Docker image) bring the reading files of the fourteen languages of the
app's interface (BUNDLED): a letter in one of them is read without a download. Pages in the Arabic and the Chinese and
Japanese scripts are read with their installed languages even when they are not chosen (ocr_service.script_languages).
A user can pick other languages in Settings and, when a pack is not installed, ask for it: only then it is downloaded
(one file of a few MB, from the official Tesseract language data, nothing about the user or the documents is sent)
into the data folder. The bundled data are never changed: reading with a downloaded pack uses a folder that also holds
links to the bundled files.

    languages the user wants -> data/ocr_settings.json    (else OCR_LANGUAGES of the environment, "eng+deu")
    downloaded packs         -> data/tessdata/<code>.traineddata and data/tessdata/installed.json
"""
import functools
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
from typing import Callable, Dict, List, Optional

import requests

from app.core import netguard
from app.core.config import settings
from app.services import ocr_pack_pins

logger = logging.getLogger(__name__)

# Tesseract language codes that can be chosen (English names; the UI shows them next to the code).
# The order is the order of the list in Settings (owner's decision of 2 Dec 2026): languages with a figure by their total
# number of speakers (first and second language together), largest first; the others after them by their English name.
# Millions of speakers from Ethnologue 2026, "What are the top 200 most spoken languages?"
# (ethnologue.com/insights/ethnologue200), as tabled in Wikipedia, "List of languages by total number of speakers" (read
# 2 Dec 2026), which lists the languages with 50 million speakers or more. Chinese is Mandarin Chinese, in both ways of
# writing it; Arabic is Modern Standard Arabic, German is Standard German, Persian is Iranian Persian. Malay has no
# figure there (a macrolanguage). The interface languages use the same source (frontend/src/i18n/locales.js).
TOTAL_SPEAKERS_MILLIONS: Dict[str, int] = {
    "eng": 1493, "chi_sim": 1183, "chi_tra": 1183, "hin": 611, "spa": 561, "ara": 335, "fra": 334, "ben": 274,
    "por": 269, "ind": 255, "urd": 246, "rus": 210, "deu": 133, "jpn": 126, "vie": 97, "tur": 94, "fas": 82,
    "kor": 82, "tha": 71, "ita": 66,
}
CATALOG: Dict[str, str] = {
    "eng": "English", "chi_sim": "Chinese (simplified)", "chi_tra": "Chinese (traditional)", "hin": "Hindi",
    "spa": "Spanish", "ara": "Arabic", "fra": "French", "ben": "Bengali", "por": "Portuguese", "ind": "Indonesian",
    "urd": "Urdu", "rus": "Russian", "deu": "German", "jpn": "Japanese", "vie": "Vietnamese", "tur": "Turkish",
    "fas": "Persian", "kor": "Korean", "tha": "Thai", "ita": "Italian",
    # no figure in that table: by English name
    "sqi": "Albanian", "bul": "Bulgarian", "cat": "Catalan", "hrv": "Croatian", "ces": "Czech", "dan": "Danish",
    "nld": "Dutch", "est": "Estonian", "fin": "Finnish", "ell": "Greek", "heb": "Hebrew", "hun": "Hungarian",
    "lav": "Latvian", "lit": "Lithuanian", "msa": "Malay", "nor": "Norwegian", "pol": "Polish", "ron": "Romanian",
    "srp": "Serbian", "slk": "Slovak", "slv": "Slovenian", "swe": "Swedish", "ukr": "Ukrainian",
}
# delivered with the program, the languages of the app's interface (frontend/src/i18n/locales.js); osd (page orientation)
# comes with them. Where Tesseract's folder has a file, it counts as installed and is not offered for download
# (native-engine-package.yml, packaging/macos/build-tesseract.sh, backend/Dockerfile).
BUNDLED = ("eng", "deu", "fra", "spa", "ita", "por", "rus", "ukr", "hin", "ind", "tur", "ara", "fas", "chi_sim", "jpn")
MAX_PACK_BYTES = 80 * 1024 * 1024
MIN_PACK_BYTES = 50 * 1024
MAX_LANGUAGES = 4  # more languages at once make reading slow and less sure

# official "fast" language data of the Tesseract project at a fixed commit; OCR_PACK_URL can point to a mirror ({code}
# is replaced). Wherever it comes from, a pack is used only when it is exactly the pinned file (ocr_pack_pins).
PACK_URL = os.getenv("OCR_PACK_URL", ocr_pack_pins.URL)


def data_dir() -> str:
    return os.path.abspath(os.getenv("OCR_DATA_DIR", "data/tessdata"))


def _settings_file() -> str:
    return os.path.join(os.path.dirname(data_dir()), "ocr_settings.json")


def _manifest_file() -> str:
    return os.path.join(data_dir(), "installed.json")


def _read_json(path: str, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _write_json(path: str, value) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def valid_code(code: str) -> bool:
    return bool(re.fullmatch(r"[a-z]{3}(_[a-z]{3})?", code or "")) and code in CATALOG


def clean(languages) -> List[str]:
    """Codes in order, without duplicates, only known ones."""
    out: List[str] = []
    for code in languages:
        code = (code or "").strip().lower()
        if valid_code(code) and code not in out:
            out.append(code)
    return out


# The reading language of each language of the app; all of them come with the program (BUNDLED).
OF_APP = {"en": "eng", "de": "deu", "fr": "fra", "es": "spa", "it": "ita", "pt": "por", "ru": "rus", "uk": "ukr", "hi": "hin", "id": "ind", "tr": "tur", "ar": "ara", "fa": "fas",
          "zh": "chi_sim", "ja": "jpn"}


def configured() -> List[str]:
    """The languages to read with: the user's choice, else the environment's OCR_LANGUAGES, else English and German with
    the language of the app before them. German stays for everybody: without it a German bill loses its umlauts, and many
    who use the app in another language get German letters."""
    stored = _read_json(_settings_file(), {})
    saved = clean(stored.get("languages", []))
    if saved:
        return saved[:MAX_LANGUAGES]
    standard = clean((settings.OCR_LANGUAGES or "").split("+")) or ["eng", "deu"]
    own = OF_APP.get(stored.get("app_language") or "")
    if os.getenv("OCR_LANGUAGES") or not own or own in standard:  # the environment's list is a choice too
        return standard
    return [own] + standard[:MAX_LANGUAGES - 1]


def follow_app(language: str) -> bool:
    """Keeps the language of the app for configured(), only while the user has chosen no reading languages. True when
    the reading languages are others now."""
    code = (language or "").strip().lower().split("-")[0]
    stored = _read_json(_settings_file(), {})
    if code not in OF_APP or clean(stored.get("languages", [])) or stored.get("app_language") == code:
        return False
    before = configured()
    _write_json(_settings_file(), {**stored, "app_language": code})
    return configured() != before


# Languages that share a script and are read together: a Persian page read with the Arabic data alone loses the
# Persian letters (pe, che, zhe, gaf) and digits, a Chinese page read with the Japanese data alone many simplified
# characters, and the other way round. When the user chose one of a pair, the other is read along with it, if its data
# is here (bundled with the engine; never downloaded for it).
PARTNERS = {"ara": "fas", "fas": "ara", "jpn": "chi_sim", "chi_sim": "jpn"}


def with_partners(languages: List[str], installed) -> List[str]:
    """The chosen languages, each followed by its partner (PARTNERS) when that is installed and not chosen; at most
    MAX_LANGUAGES, the chosen ones first."""
    installed = set(installed or ())
    out = list(languages or [])
    for code in list(out):
        partner = PARTNERS.get(code)
        if partner and partner in installed and partner not in out and len(out) < MAX_LANGUAGES:
            out.insert(out.index(code) + 1, partner)
    return out


def save(languages) -> List[str]:
    codes = clean(languages)[:MAX_LANGUAGES]
    if not codes:
        raise ValueError("Choose at least one language.")
    _write_json(_settings_file(), {"languages": codes})
    return codes


_verified: Dict[str, tuple] = {}   # path -> (size, mtime_ns) of a pack file that matched its pin


def _pack_is_pinned(code: str, path: str) -> bool:
    """Checked before every use, not only after the download: a pack that is not exactly the pinned file (one from an
    older version that took the newest file, or one changed on the disk later) is never read. Measured once per file
    and date (size, time of the last change)."""
    try:
        st = os.stat(path)
    except OSError:
        return False
    stamp = (st.st_size, st.st_mtime_ns)
    if _verified.get(path) == stamp:
        return True
    pin = ocr_pack_pins.PINS.get(code)
    if pin is None or st.st_size != pin[0]:
        return False
    try:
        with open(path, "rb") as f:
            ok = ocr_pack_pins.matches(code, f.read(MAX_PACK_BYTES + 1))
    except OSError:
        return False
    if ok:
        _verified[path] = stamp
    return ok


def downloaded() -> List[str]:
    """Packs the user asked for (their files are in data_dir()), each the exact pinned file. A file that does not match
    is removed: Tesseract would otherwise still read it from this folder (it can be downloaded again)."""
    names = []
    for c in clean(_read_json(_manifest_file(), [])):
        path = os.path.join(data_dir(), c + ".traineddata")
        if not os.path.exists(path) or os.path.islink(path):
            continue
        if _pack_is_pinned(c, path):
            names.append(c)
            continue
        logger.warning(f"OCR: language pack {c} is not the expected file and is not used")
        try:
            os.remove(path)
        except OSError:
            pass
    return names


@functools.lru_cache(maxsize=4)
def bundled_dir(tesseract_cmd: str = "tesseract") -> Optional[str]:
    """The folder of the language data that comes with Tesseract ("tesseract --list-langs" names it)."""
    try:
        out = subprocess.run([tesseract_cmd, "--list-langs"], capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r'languages.*?"([^"]+)"', (out.stdout or "") + (out.stderr or ""))
    return m.group(1).rstrip("/\\") if m and os.path.isdir(m.group(1)) else None


def _link_or_copy(src: str, dst: str) -> None:
    if os.path.lexists(dst):
        return
    try:
        os.symlink(src, dst)
    except (OSError, NotImplementedError):
        shutil.copyfile(src, dst)  # Windows without the right to make links


def tessdata_arg(tesseract_cmd: str = "tesseract") -> Optional[str]:
    """The folder to read with when the user downloaded packs, else None (Tesseract then uses its own folder, as
    always). The folder also holds the bundled data, so English and German keep working."""
    if not downloaded():
        return None
    folder = data_dir()
    base = bundled_dir(tesseract_cmd)
    if base:
        for name in os.listdir(base):
            if name.endswith(".traineddata"):
                _link_or_copy(os.path.join(base, name), os.path.join(folder, name))
    return folder


FETCH_TRIES = 4     # as .github/scripts/download.ps1: a busy server (503) or a cut connection is tried again
FETCH_WAIT = 15.0   # seconds before the second try, doubled before each further one


def _worth_another_try(e: Exception) -> bool:
    """A server error (5xx) or a network failure may pass; a missing file (404) or fully offline mode does not."""
    if isinstance(e, netguard.OfflineBlocked):
        return False
    if isinstance(e, requests.exceptions.HTTPError):
        return e.response is not None and e.response.status_code >= 500
    return isinstance(e, (requests.exceptions.ConnectionError, requests.exceptions.Timeout,
                          requests.exceptions.ChunkedEncodingError))


def fetch(url: str, sleep: Callable[[float], None] = time.sleep) -> bytes:
    """Download one language pack, with a few tries when the server is busy or the connection breaks (the pinned
    checksum in install() checks the result either way)."""
    for attempt in range(1, FETCH_TRIES + 1):
        try:
            return _fetch_once(url)
        except Exception as e:
            if attempt == FETCH_TRIES or not _worth_another_try(e):
                raise
            wait = FETCH_WAIT * 2 ** (attempt - 1)
            logger.warning(f"OCR: language pack download try {attempt} of {FETCH_TRIES} failed ({type(e).__name__}); "
                           f"next try in {wait:.0f} s")
            sleep(wait)
    raise AssertionError("unreachable")


def _fetch_once(url: str) -> bytes:
    """Download one language pack (a plain GET through the network layer, which records it and refuses it while the
    app is fully offline; nothing about the user or the documents is sent)."""
    resp = netguard.request("GET", url, feature="ocr_language_pack", timeout=120, stream=True,
                            headers={"User-Agent": "StarkLLM-language-pack"})
    try:
        resp.raise_for_status()
        data = b""
        for chunk in resp.iter_content(1024 * 1024):
            data += chunk
            if len(data) > MAX_PACK_BYTES:
                break
        return data
    finally:
        resp.close()


def install(code: str, fetcher: Optional[Callable[[str], bytes]] = None) -> str:
    """Download the pack of one language into the data folder. Raises ValueError for a language that is not offered
    and RuntimeError when the download does not give a language file."""
    code = (code or "").lower()
    if not valid_code(code):
        raise ValueError(f"Unknown OCR language: {code}")
    data = (fetcher or fetch)(PACK_URL.format(code=code))
    if not (MIN_PACK_BYTES <= len(data) <= MAX_PACK_BYTES):
        raise RuntimeError("The download did not give a language file (wrong size).")
    if not ocr_pack_pins.matches(code, data):
        raise RuntimeError("The download is not the expected language file (size or checksum).")
    folder = data_dir()
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".part")
    with os.fdopen(fd, "wb") as f:
        f.write(data)
    os.replace(tmp, os.path.join(folder, code + ".traineddata"))
    _write_json(_manifest_file(), sorted(set(downloaded()) | {code}))
    logger.info(f"OCR: language pack {code} installed")
    return code


def remove(code: str) -> None:
    """Delete a downloaded pack (never the bundled data)."""
    if code not in downloaded():
        raise ValueError("Only language packs that were downloaded can be removed.")
    path = os.path.join(data_dir(), code + ".traineddata")
    if os.path.exists(path) and not os.path.islink(path):
        os.remove(path)
    _write_json(_manifest_file(), [c for c in downloaded() if c != code])
    left = [c for c in configured() if c != code]
    if left != configured():
        save(left or ["eng", "deu"])
