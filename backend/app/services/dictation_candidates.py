"""Dictation: which languages a user may be speaking while they have chosen none ("Languages I speak").

With the language of the app alone, Persian spoken to a German app was written as German words. So until a choice was
made the candidates are, in this order: the language of the app, the languages of the phone a dictation comes from, the
languages and keyboards set up in this computer, and the languages of the user's own recent chat messages. All of it is
read at the moment it is needed, on this computer; nothing is written anywhere and nothing is sent. Only the user's
choice is stored (services/dictation.py)."""
import locale
import logging
import os
import plistlib
import sys
import time
from typing import Dict, List, Optional

from app.services.dictation import codes_of
from app.services.language_detect import language_of, script_language

logger = logging.getLogger(__name__)

MOST = 12               # languages taken from one source
MESSAGES = 40           # recent messages of the user that are looked at
LONGEST = 500           # a longer message is a pasted text, not how the user writes
KEEP_SECONDS = 60       # the system is asked again after this

_CODES = {"German": "de", "English": "en", "Turkish": "tr", "French": "fr", "Spanish": "es", "Italian": "it", "Dutch": "nl",
          "Polish": "pl", "Portuguese": "pt", "Russian": "ru", "Arabic": "ar", "Persian": "fa", "Urdu": "ur",
          "Ukrainian": "uk", "Japanese": "ja", "Chinese": "zh", "Korean": "ko", "Hebrew": "he", "Greek": "el",
          "Thai": "th", "Hindi": "hi"}

# Keyboards of macOS by the start of their name. "ABC" and "U.S." are missing on purpose: macOS adds one of them beside
# every Persian, Arabic or Japanese keyboard, so they say nothing about English.
_MAC_KEYBOARDS = {"Persian": "fa", "Arabic": "ar", "German": "de", "Austrian": "de", "Swiss German": "de", "French": "fr",
                  "Swiss French": "fr", "Canadian French": "fr", "British": "en", "Australian": "en", "Irish": "en",
                  "Spanish": "es", "Italian": "it", "Turkish": "tr", "Dutch": "nl", "Polish": "pl", "Portuguese": "pt",
                  "Brazilian": "pt", "Russian": "ru", "Ukrainian": "uk", "Urdu": "ur", "Hebrew": "he", "Greek": "el",
                  "Thai": "th", "Devanagari": "hi", "Hindi": "hi", "Swedish": "sv", "Norwegian": "no", "Danish": "da",
                  "Finnish": "fi", "Czech": "cs", "Hungarian": "hu", "Romanian": "ro", "Croatian": "hr",
                  "Serbian": "sr", "Bulgarian": "bg", "Vietnamese": "vi"}
_MAC_METHODS = {"SCIM": "zh", "TCIM": "zh", "TYIM": "zh", "Kotoeri": "ja", "Korean": "ko", "VietnameseIM": "vi"}


# ------------------------------------------------------------------------------------------------ the system

def _windows() -> List[str]:
    """The preferred languages of Windows and its installed keyboards (registry of the user, read only)."""
    import winreg
    out: List[str] = []
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Control Panel\International\User Profile") as key:
            out += list(winreg.QueryValueEx(key, "Languages")[0] or [])
    except OSError:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Keyboard Layout\Preload") as key:
            for i in range(winreg.QueryInfoKey(key)[1]):
                out.append(windows_keyboard(winreg.EnumValue(key, i)[1]) or "")
    except OSError:
        pass
    return out


def windows_keyboard(layout: str) -> Optional[str]:
    """"00000429" -> "fa_IR": the last four digits name the language."""
    try:
        return locale.windows_locale.get(int(str(layout)[-4:], 16))
    except ValueError:
        return None


def _mac() -> List[str]:
    """The languages and input sources of macOS (the settings files of the user, read only)."""
    found: List[Dict] = []
    for name in (".GlobalPreferences.plist", "com.apple.HIToolbox.plist"):
        try:
            with open(os.path.join(os.path.expanduser("~/Library/Preferences"), name), "rb") as f:
                found.append(plistlib.load(f))
        except Exception:
            found.append({})
    return list(found[0].get("AppleLanguages") or []) + mac_keyboards(found[1].get("AppleEnabledInputSources") or [])


def mac_keyboards(sources: List[Dict]) -> List[str]:
    out = []
    for s in sources:
        name = str(s.get("KeyboardLayout Name") or "")
        out += [code for start, code in _MAC_KEYBOARDS.items() if name.startswith(start)]
        out += [code for part, code in _MAC_METHODS.items() if part in str(s.get("Bundle ID") or "").split(".")]
    return out


_system = {"at": 0.0, "languages": []}


def system_languages() -> List[str]:
    """The languages set up in this computer, with those of its keyboards. Empty when they cannot be read (the engine
    in Docker, Linux)."""
    if not _system["at"] or time.monotonic() - _system["at"] > KEEP_SECONDS:
        try:
            found = _windows() if sys.platform == "win32" else _mac() if sys.platform == "darwin" else []
        except Exception as e:
            logger.info(f"Dictation: the languages of the system could not be read ({type(e).__name__})")
            found = []
        _system.update(at=time.monotonic(), languages=codes_of([str(v) for v in found])[:MOST])
    return list(_system["languages"])


# ------------------------------------------------------------------------------------------------ the chats

def languages_written(texts: List[str]) -> List[str]:
    """The languages of the user's own messages, the most used first. One message is enough in a script of its own
    (Persian, Japanese); languages in Latin letters are guessed from common words and need two."""
    counts: Dict[str, int] = {}
    sure = set()
    for text in texts:
        text = text or ""
        if not text.strip() or len(text) > LONGEST:
            continue
        code = _CODES.get(language_of(text) or "")
        if code:
            counts[code] = counts.get(code, 0) + 1
            if script_language(text):
                sure.add(code)
    return sorted((c for c, n in counts.items() if n > 1 or c in sure), key=lambda c: -counts[c])


def chat_languages(db, user_id: int) -> List[str]:
    """From the account's own chats only. Empty while the chats are locked."""
    from app.db import models
    try:
        rows = (db.query(models.Message.content).join(models.Chat, models.Message.chat_id == models.Chat.id)
                .filter(models.Chat.user_id == user_id, models.Message.role == "user")
                .order_by(models.Message.id.desc()).limit(MESSAGES).all())
        return languages_written([r[0] for r in rows])[:MOST]
    except Exception as e:
        logger.info(f"Dictation: the languages of the chats are not known ({type(e).__name__})")
        return []


def candidates(db, user_id: int, profile: Dict, app_language: Optional[str], phone: Optional[str] = None) -> List[str]:
    """The languages among which a recording's language is looked for: the chosen ones, else all that speak for
    themselves (see above)."""
    if profile["chosen"]:
        return list(profile["chosen"])
    return codes_of([app_language or ""] + codes_of(phone)[:MOST] + system_languages() + chat_languages(db, user_id))
