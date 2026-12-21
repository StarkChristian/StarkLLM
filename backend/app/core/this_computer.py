"""The word for the computer StarkLLM runs on: the engine's own texts say "PC", on a Mac they say "Mac".

The desktop app tells the engine (STARKLLM_COMPUTER, desktop/native-engine.js); without that every text stays as it is.
The app's own texts follow the same rule in desktop/this-computer.js and frontend/src/i18n/thisComputer.js. An error
text of the engine keeps "PC": the app finds its translation by it, and changes the word when it shows it.
"""
import os
import re

_WORD = re.compile(r"(?<![A-Za-z])PC(?![A-Za-z])")


def named(text: str) -> str:
    """A text of the app (not what a user or a document wrote) with the right word for this computer."""
    return _WORD.sub("Mac", text) if os.environ.get("STARKLLM_COMPUTER") == "Mac" else text


def either(pattern: str) -> str:
    """A pattern that finds a text of the app with both words: a chat may have come from the other kind of computer."""
    return _WORD.sub("(?:PC|Mac)", pattern)
