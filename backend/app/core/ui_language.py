"""The language of the interface the user chose, kept by the engine too (data/ui_language.json).

The page keeps the choice in the storage of the browser, which belongs to one address: when the address of the app
changes (another port), that storage is empty and the page would fall back to the language of the system. The page
then asks here (api/ui_language.py). One choice for this installation, like the privacy switch."""
import json
import logging
import os
import re
import threading
from typing import Optional

logger = logging.getLogger(__name__)

DATA_DIR = "data"
FILE = "ui_language.json"
# a language code as the page writes it: "de", "zh", "pt-BR"; which languages exist is the page's knowledge
_CODE = re.compile(r"^[a-z]{2,3}(-[A-Za-z0-9]{2,8})?$")
_lock = threading.Lock()


def clean(code) -> Optional[str]:
    """The code when it looks like a language code, else None."""
    return code if isinstance(code, str) and _CODE.fullmatch(code) else None


def _path() -> str:
    return os.path.join(DATA_DIR, FILE)


def saved() -> Optional[str]:
    """The saved choice, or None (no choice yet, or a file that cannot be read)."""
    try:
        with open(_path(), encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return clean(data.get("language")) if isinstance(data, dict) else None


def save(code: str) -> bool:
    """Keeps the choice; False when the code is not a language code or the file could not be written."""
    code = clean(code)
    if not code:
        return False
    with _lock:
        try:
            os.makedirs(DATA_DIR or ".", exist_ok=True)
            tmp = _path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"language": code}, f)
            os.replace(tmp, _path())
        except OSError as e:
            logger.warning("could not save the interface language: %s", e)
            return False
    return True
