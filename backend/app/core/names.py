"""Account names: how two of them are compared, and what a new one may contain. (Names of older versions stay as they are.)"""
import unicodedata

HALF_SPACE = "\u200c"   # the Persian half-space (zero width non-joiner)
# the same sign of a word on a Persian and on an Arabic keyboard, joined in the key only: yeh (Arabic yeh, alef maksura as
# the final yeh), kaf, and the two sets of digits with the Latin ones. No other letters, and nothing between scripts.
SAME_SIGN = {0x064A: 0x06CC, 0x0649: 0x06CC, 0x0643: 0x06A9,
             **{0x0660 + d: 0x30 + d for d in range(10)}, **{0x06F0 + d: 0x30 + d for d in range(10)}}
HIDDEN = ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")


def invisible(c: str) -> bool:
    return unicodedata.category(c) in HIDDEN


def name_key(name: str) -> str:
    """What two account names are compared by, when one is created and when somebody signs in: one form of each letter, no
    case, nothing that cannot be seen, one sign for Persian and Arabic yeh, kaf and digits (SAME_SIGN). Two names that
    differ only in half-spaces have the same key; a space is a letter of the key like any other."""
    text = unicodedata.normalize("NFKC", name or "")
    text = "".join(c for c in text if not invisible(c)).strip().casefold()
    return unicodedata.normalize("NFKC", unicodedata.normalize("NFKC", text).translate(SAME_SIGN))


def _arabic_letter(c: str) -> bool:
    return unicodedata.category(c) == "Lo" and unicodedata.name(c, "").startswith("ARABIC LETTER ")


def stored_form(name: str) -> str:
    """The form in which a new name is stored."""
    return unicodedata.normalize("NFKC", name or "").strip()


def may_be_new(name: str) -> bool:
    """Whether a stored_form may be a new name: nothing invisible, but a half-space between two letters of Arabic script."""
    if not name_key(name):
        return False
    for i, c in enumerate(name):
        if not invisible(c):
            continue
        if c != HALF_SPACE or i == 0 or i == len(name) - 1 or not (_arabic_letter(name[i - 1]) and _arabic_letter(name[i + 1])):
            return False
    return True
