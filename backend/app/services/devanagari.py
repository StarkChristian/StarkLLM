"""Hindi words in the rules that read what a user, a letter or an answer says. Three things differ from the other
languages of the app:

- \\w and \\b do not know the vowel signs of Devanagari: "\\bकरें\\b" finds nothing, and "[\\w]+" stops inside a word.
  word() puts the edges of a Devanagari word around a fragment; LETTERS is the class of what a word is made of (the
  danda "।" and the digits ०-९ are no part of a word).
- A letter with a dot below (nukta: फ़ाइल, ज़रूरी) is typed with the dot, without it, or as one character.
- The nasal sign over a vowel is typed as chandrabindu or as anusvara (हटाएँ, हटाएं).

A fragment is written with the dot and with the chandrabindu, as the app itself writes; spelt() reads every spelling.
"""
import re

LETTERS = "\u0900-\u0963\u0971-\u097f"
WORD = f"[{LETTERS}]+"
BEFORE, AFTER = f"(?<![{LETTERS}])", f"(?![{LETTERS}])"
SCRIPT = re.compile(f"[{LETTERS}]")
_ONE = {"\u0915": "\u0958", "\u0916": "\u0959", "\u0917": "\u095a", "\u091c": "\u095b", "\u0921": "\u095c",
        "\u0922": "\u095d", "\u092b": "\u095e", "\u092f": "\u095f"}
_DOTTED = re.compile("([" + "".join(_ONE) + "])\u093c")
_DIGITS = str.maketrans({chr(0x0966 + i): str(i) for i in range(10)})


def spelt(fragment: str) -> str:
    """The fragment for every spelling of its dotted letters and nasal signs."""
    out = _DOTTED.sub(lambda m: f"(?:{m.group(1)}\u093c?|{_ONE[m.group(1)]})", fragment)
    return out.replace("\u0901", "[\u0901\u0902]")


def word(fragment: str) -> str:
    """The fragment as whole Devanagari words, in every spelling."""
    return f"{BEFORE}(?:{spelt(fragment)}){AFTER}"


def digits(text: str) -> str:
    """The text with the digits ०-९ as 0-9; every other character stays where it was."""
    return (text or "").translate(_DIGITS)


def added(rule, words: str):
    """A compiled rule of the other languages that finds these Hindi words too."""
    return re.compile(f"{rule.pattern}|{word(words)}", rule.flags)
