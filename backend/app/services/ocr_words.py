"""Words of a scan with digits for letters, as the search reads them (2.8.1).

OCR takes a letter O for a zero and a small l for a one: the October payslip of the everyday-v1 kit, a scan, reads
"Abrechnungsm0nat: 0ktober 2026", "NETT0VERDIENST", "Geha1t", "Ju1ia"; in capitals it takes an I for a small l, as the
Spanish one: "REClB0 lNDlVlDUAL ... (N0MlNA)". The text is readable and holds every amount,
but no search found it: the question's "Oktober" is not "0ktober" for the keyword search, and the embedding of a
piece full of such words is far from the question's. Only the last piece of the scan ("gescannt am 02.11.2026")
reached the 24 pieces of "Wie viel mehr netto habe ich im November bekommen als im Oktober?" (MSI, 2.8.1-beta.3),
and the model said the October payslip was "nur als unlesbarer Scan" without any figures.

`readable` gives the text with such words spelled with letters, for the embedding and the keyword search only. The
document keeps its text as it was read: the model and the user see the scan as it is, amounts and codes untouched.

A word counts when it is made of letters with a zero or a one among them, at least three letters and twice as many
letters as these digits ("0ktober", "NETT0", "Persona1"), or of at least three capitals with no small letter but l
("lNDlVlDUAL", "MARTlN"). Numbers, amounts ("29O,70"), codes ("RE-718820", "DE89", "H20261") and words with other
digits are left as they are.
"""
import re

# letters and the digits 0 and 1 as one word, with at least one of each; nothing of a longer number or code around it
_WORD = re.compile(r"(?<![\w])[^\W\d_]*[01][^\W_]*(?![\w])")
# capitals with a small l among them
_CAPS_L = re.compile(r"(?<![\w])(?=[^\W\d_]*l)(?=(?:[^\W\d_]*[^\W\d_l]){3})[^\W\d_]+(?![\w])")
MIN_LETTERS = 3


def _spelled(word: str) -> str:
    if any(c.isdigit() and c not in "01" for c in word):
        return word
    letters = sum(c.isalpha() for c in word)
    digits = len(word) - letters
    if letters < MIN_LETTERS or letters < 2 * digits:
        return word
    out = []
    for i, c in enumerate(word):
        if c not in "01":
            out.append(c)
            continue
        # a small l beside it may be a capital I itself ("SALARl0S"): it says nothing of the case
        near = [x for x in (word[i - 1] if i else "", word[i + 1] if i + 1 < len(word) else "") if x.isalpha() and x != "l"]
        upper = bool(near) and all(x.isupper() for x in near)
        if i == 0 and c == "0" and near and near[0].islower():
            upper = True  # "0ktober": the first letter of a noun
        out.append(("O" if upper else "o") if c == "0" else ("L" if upper else "l"))
    return "".join(out)


def _capital(word: str) -> str:
    others = [c for c in word if c != "l"]
    if len(others) >= 3 and all(c.isupper() for c in others):
        return word.replace("l", "I")
    return word


def readable(text: str) -> str:
    """The text with OCR words of digits for letters spelled with letters ("0ktober" -> "Oktober", "lNDlVlDUAL" ->
    "INDIVIDUAL"); the same text when there are none."""
    if not text:
        return ""
    if any(c in "01" for c in text):
        text = _WORD.sub(lambda m: _spelled(m.group(0)), text)
    if "l" in text:
        text = _CAPS_L.sub(lambda m: _capital(m.group(0)), text)
    return text
