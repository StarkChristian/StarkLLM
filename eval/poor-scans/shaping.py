"""Joins Arabic and Persian letters (contextual forms) and puts a right-to-left line in visual order.

This Pillow has no raqm/harfbuzz, so letters would be drawn unjoined. The forms come from Unicode itself: the
presentation-form characters (U+FB50.., U+FE70..) name their base letter and their form in unicodedata.
"""
import unicodedata

# letters that do not join to the letter after them
NO_JOIN_AFTER = set("\u0621\u0622\u0623\u0624\u0625\u0627\u0629\u062f\u0630\u0631\u0632\u0648\u0698\u0671")
DIACRITICS = {chr(c) for c in range(0x064b, 0x0653)}
_FORMS = {}
for _cp in list(range(0xFB50, 0xFDFF)) + list(range(0xFE70, 0xFEFF)):
    _d = unicodedata.decomposition(chr(_cp))
    if not _d.startswith("<") or " " in _d.split(">", 1)[1].strip():
        continue
    _tag, _base = _d.strip("<").split(">", 1)
    _FORMS.setdefault(chr(int(_base.strip(), 16)), {})[_tag] = chr(_cp)
LAM_ALEF = {}
for _cp in range(0xFEF5, 0xFEFD):
    _d = unicodedata.decomposition(chr(_cp)).split()
    if len(_d) == 3:
        LAM_ALEF.setdefault(chr(int(_d[2], 16)), {})[_d[0].strip("<>")] = chr(_cp)


def _arabic(ch):
    return ch in _FORMS or ch in NO_JOIN_AFTER or ch in "\u0644"


def _joins_after(ch):
    return ch in _FORMS and ch not in NO_JOIN_AFTER


def shape(text):
    """Logical-order string -> string with presentation forms (still logical order)."""
    chars = [c for c in text]
    out = []
    for i, ch in enumerate(chars):
        if ch not in _FORMS:
            out.append(ch)
            continue
        prev = next((chars[j] for j in range(i - 1, -1, -1) if chars[j] not in DIACRITICS), "")
        nxt = next((chars[j] for j in range(i + 1, len(chars)) if chars[j] not in DIACRITICS), "")
        joined_before = _joins_after(prev) if prev else False
        joined_after = ch not in NO_JOIN_AFTER and nxt in _FORMS
        if ch == "\u0644" and nxt in LAM_ALEF:       # lam + alef ligature
            out.append("\0")
            continue
        if ch in LAM_ALEF and prev == "\u0644":
            lig = LAM_ALEF[ch]
            joined_lam = _joins_after(next((chars[j] for j in range(i - 2, -1, -1) if chars[j] not in DIACRITICS), ""))
            out[-1] = lig.get("final" if joined_lam else "isolated", ch)
            continue
        form = "medial" if joined_before and joined_after else "final" if joined_before else "initial" if joined_after else "isolated"
        out.append(_FORMS[ch].get(form) or _FORMS[ch].get("isolated") or ch)
    return "".join(c for c in out if c not in "\0\u200c")


_MIRROR = str.maketrans("()[]{}<>«»", ")(][}{><»«")


_DIGITS = "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"


def visual(text):
    """A right-to-left paragraph line in left-to-right drawing order: letters reversed, digit and Latin runs kept
    in their order (also with the spaces and separators between them)."""
    s = shape(text)
    kinds = ["ltr" if (c.isascii() and c.isalnum()) or c in _DIGITS else "rtl" if c.isalpha() else "neu" for c in s]
    for i, k in enumerate(kinds):
        if k != "neu":
            continue
        j = i - 1
        while j >= 0 and kinds[j] == "neu":
            j -= 1
        n = i + 1
        while n < len(s) and kinds[n] == "neu":
            n += 1
        both_ltr = j >= 0 and n < len(s) and kinds[j] == "ltr" and kinds[n] == "ltr"
        kinds[i] = "ltr" if both_ltr and s[i] in " .,/:-+%'" else "rtl"
    runs, cur, kind = [], "", None
    for ch, k in zip(s, kinds):
        if k != kind and cur:
            runs.append((kind, cur))
            cur = ""
        kind = k
        cur += ch
    if cur:
        runs.append((kind, cur))
    return "".join(run if kind == "ltr" else run[::-1].translate(_MIRROR) for kind, run in reversed(runs))
