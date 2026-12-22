"""The words of a text for the keyword search, in scripts the plain word split does not handle (2.7.2).

The keyword search split every text at word boundaries. That works for Latin, Cyrillic or Greek text. It failed for:

* Japanese and Chinese: there are no spaces, so a whole clause was one "word" and a question never shared a word with
  a letter. Runs of kanji and kana are now cut into pairs of characters ("家賃は" gives "家賃" and "賃は"); pairs of
  hiragana alone ("です", "ます", "から") are endings and particles and are left out.
* Arabic and Persian: the two keyboards type kaf and yeh as different letters, digits have their own signs, and Arabic
  writes the article in one word with the noun. These are folded, and the article is taken off.

`own_language_match` answers one question for the query bridge (query_bridge.py): does the collection hold a passage in
the question's own language that shares enough of its words? Then the question is searched as it was written.

A reference number the question quotes ("ZK-4103") counts like enough words: a short Arabic or Persian question about
"the due date of letter ZK-4103" shares no word with its letter ("to be paid by ..."), the number it shares for sure
(`reference_codes`, `holds_code`).
"""
import math
import re
import unicodedata
from typing import Iterable, List, Set

# kanji (with the iteration mark) and kana (with the long-vowel mark); half-width kana are folded by NFKD before
_CJK = "々㐀-䶿一-鿿豈-﫿ぁ-ゖァ-ヺー"
_CJK_RUN = re.compile(f"[{_CJK}]+")
_PIECE = re.compile(f"[{_CJK}]+|[^{_CJK}]+")
_HIRAGANA = re.compile("[ぁ-ゖ]")
_HIRAGANA_ONLY = re.compile("[ぁ-ゖー]+")
_ARABIC_LETTER = re.compile("[\u0620-\u064a\u066e-\u06d3]")
_WORD = re.compile(r"\b\w+\b")
# kaf and yeh as the Arabic and the Persian keyboard type them, alif maqsura; the tatweel and the joiners are no letters
_ARABIC_FOLD = {0x0643: "\u06a9", 0x064a: "\u06cc", 0x0649: "\u06cc", 0x0640: None, 0x200d: None, 0x200c: " "}
# the Arabic article, alone or after a one-letter particle (wa-, bi-, ka-, fa-), and li- with it; folded forms
_ARTICLE = re.compile("^(?:[\u0648\u0628\u06a9\u0641]?\u0627\u0644|\u0644\u0644)(?=.{3})")
# question words, prepositions and pronouns of Arabic and Persian (folded): they say nothing about the subject
ARABIC_SCRIPT_STOP_WORDS = set((
    "\u0645\u0646 \u0641\u06cc \u0639\u0644\u06cc \u0627\u0644\u06cc \u0639\u0646 \u0645\u0639 \u0647\u0644 \u0645\u0627 "
    "\u0645\u0627\u0630\u0627 \u0645\u062a\u06cc \u0627\u06cc\u0646 \u06a9\u0645 \u06a9\u06cc\u0641 \u0644\u0645\u0627\u0630\u0627 "
    "\u0647\u0630\u0627 \u0647\u0630\u0647 \u0630\u0644\u06a9 \u062a\u0644\u06a9 \u0627\u0644\u0630\u06cc \u0627\u0644\u062a\u06cc "
    "\u0647\u0648 \u0647\u06cc \u0627\u0646\u0627 \u0627\u0646 \u0627\u0648 \u062b\u0645 \u0642\u062f \u0644\u0627 \u0644\u0645 "
    "\u0644\u0646 \u06a9\u0644 \u0628\u0639\u062f \u0642\u0628\u0644 \u062d\u062a\u06cc \u0648\u0645\u0646 \u0648\u0645\u0627 "
    "\u0648\u0647\u0644 \u0648\u0641\u06cc \u06cc\u062c\u0628 "
    "\u0627\u0632 \u0628\u0647 \u062f\u0631 \u0628\u0627 \u0631\u0627 \u06a9\u0647 \u0686\u0647 \u0686\u0631\u0627 \u0686\u0642\u062f\u0631 "
    "\u0686\u0646\u062f \u06a9\u062c\u0627 \u06a9\u06cc \u0627\u06cc\u0627 \u0627\u0633\u062a \u0647\u0633\u062a \u0628\u0648\u062f "
    "\u0634\u062f \u0645\u06cc \u0646\u0645\u06cc \u0628\u0631\u0627\u06cc \u062a\u0627 \u06cc\u0627 \u0647\u0645 "
    "\u0647\u0627\u06cc \u0647\u0627 \u0628\u0627\u06cc\u062f \u0686\u06cc\u0633\u062a \u06a9\u062f\u0627\u0645 "
    # every, one, you, they, if, no, but, because, all, self; Arabic or, if, was, you, we, which (2.8.1, same_lang eval)
    "\u0647\u0631 \u06cc\u06a9 \u062a\u0648 \u0634\u0645\u0627 \u0627\u0646\u0647\u0627 \u0627\u06af\u0631 \u0646\u0647 \u0627\u0645\u0627 \u0648\u0644\u06cc \u0686\u0648\u0646 \u0647\u0645\u0647 \u062e\u0648\u062f "
    "\u0627\u0645 \u0627\u0630\u0627 \u06a9\u0627\u0646 \u06a9\u0627\u0646\u062a \u0627\u0646\u062a \u0646\u062d\u0646 \u0627\u06cc"
).split())

OWN_LANGUAGE_SHARE = 0.3    # of the question's words that one passage must hold (at least two, when it has two)
OWN_LANGUAGE_MIN_CHARS = 3  # an Arabic or Persian word shorter than this is found inside too many other words
OWN_SCRIPT_LETTERS = 12     # a passage with this many letters of the question's script is written in it

# a reference number as a question quotes it: letters and digits, in parts joined by - / . _ ("zk-4103", "a-20417")
_CODE = re.compile(r"(?<![a-z0-9])[a-z0-9]+(?:[-/._][a-z0-9]+)*(?![a-z0-9])")
_CODE_START = re.compile(r"(?<![a-z0-9])([a-z]{1,8}) (?=[0-9]{3,}(?![a-z0-9]))")   # "zk 4103"
_CODE_PART = re.compile("[a-z]+|[0-9]+")
_CJK_LETTER = re.compile(f"[{_CJK}]")


def fold_scripts(text: str) -> str:
    """Arabic and Persian letters in one form, every digit as 0-9. Text without them comes back unchanged."""
    if not text or text.isascii():
        return text or ""
    text = text.translate(_ARABIC_FOLD)
    if any(c.isdigit() and not c.isascii() for c in text):
        text = "".join(str(unicodedata.digit(c)) if c.isdigit() and unicodedata.digit(c, None) is not None else c
                       for c in text)
    return text


def _pairs(run: str) -> List[str]:
    """A run of kanji and kana as pairs of characters, without the pairs of hiragana alone."""
    if len(run) == 1:
        return [] if _HIRAGANA_ONLY.fullmatch(run) else [run]
    return [p for p in (run[i:i + 2] for i in range(len(run) - 1)) if not _HIRAGANA_ONLY.fullmatch(p)]


def tokens(folded: str) -> List[str]:
    """The search words of a text that is already lower case (rag_service._fold). Latin text gives exactly the words
    it gave before."""
    if not folded:
        return []
    if folded.isascii():
        return _WORD.findall(folded)
    out = []
    for word in _WORD.findall(fold_scripts(folded)):
        if word.isascii():
            out.append(word)
        elif _CJK_RUN.search(word):
            for piece in _PIECE.findall(word):
                out.extend(_pairs(piece) if _CJK_RUN.fullmatch(piece) else [piece])
        elif _ARABIC_LETTER.match(word):
            out.append(_ARTICLE.sub("", word))
        else:
            out.append(word)
    return out


def _own_script(token: str) -> bool:
    return bool(_CJK_RUN.fullmatch(token)) or bool(_ARABIC_LETTER.match(token))


def strong_pairs(folded: str) -> List[str]:
    """Pairs of kanji or katakana (no hiragana in them): the nouns of a Japanese or Chinese text, for the check of
    shared words (source_quality.py)."""
    return list(dict.fromkeys(t for t in tokens(folded)
                              if len(t) == 2 and _CJK_RUN.fullmatch(t) and not _HIRAGANA.search(t)))


def question_terms(folded_question: str) -> Set[str]:
    """The question's words in Arabic script, kanji or kana, without the words that carry no subject."""
    return {t for t in tokens(folded_question)
            if _own_script(t) and t not in ARABIC_SCRIPT_STOP_WORDS
            and (_CJK_RUN.fullmatch(t) or len(t) >= OWN_LANGUAGE_MIN_CHARS)}


def reference_codes(folded_question: str) -> List[str]:
    """The reference numbers a question quotes: letters with two or more digits ("zk-4103", "h20261"; "zk 4103" too),
    or five and more digits in a row. Not a year, a day or an amount. Digits of any script come back as 0-9."""
    text = _CODE_START.sub(r"\1-", fold_scripts(folded_question or ""))
    out = []
    for code in _CODE.findall(text):
        digits = sum(c.isdigit() for c in code)
        if (digits >= 2 and any(c.isalpha() for c in code)) or re.search("[0-9]{5}", code):
            out.append(code)
    return list(dict.fromkeys(out))


def code_patterns(folded_question: str) -> list:
    """One pattern per reference number of the question. It finds the number written together, apart or with another
    hyphen ("zk4103", "zk 4103", a mark of the writing direction in between), not inside a longer number."""
    return [re.compile("(?<![a-z0-9])" + "[^a-z0-9]{0,3}".join(_CODE_PART.findall(code)) + "(?![a-z0-9])")
            for code in reference_codes(folded_question)]


def holds_code(patterns: list, folded_passage: str) -> bool:
    """Does the passage hold one of the question's reference numbers (code_patterns)?"""
    if not patterns or not folded_passage:
        return False
    passage = fold_scripts(folded_passage)
    return any(p.search(passage) for p in patterns)


def in_script_of(folded_question: str, folded_passage: str) -> bool:
    """Is the passage written in the script of the question (Arabic script; kanji and kana)? False for a Latin
    question. A Latin letter that quotes one name in the other script is not."""
    terms = question_terms(folded_question)
    if not terms or not folded_passage or folded_passage.isascii():
        return False
    letter = _ARABIC_LETTER if any(_ARABIC_LETTER.match(t) for t in terms) else _CJK_LETTER
    found = 0
    for _ in letter.finditer(folded_passage):
        found += 1
        if found >= OWN_SCRIPT_LETTERS:
            return True
    return False


def own_language_match(folded_question: str, folded_passages: Iterable[str]) -> bool:
    """Does one passage hold enough of the question's own-script words: OWN_LANGUAGE_SHARE of them, at least two (one
    when the question has only one)? Compared as parts of the text, so a word with an ending or a particle counts.
    A passage in the question's script that holds a reference number of the question is enough too.
    Always False for a Latin question."""
    terms = question_terms(folded_question)
    if not terms:
        return False
    need = min(len(terms), max(2, math.ceil(len(terms) * OWN_LANGUAGE_SHARE)))
    codes = code_patterns(folded_question)
    for passage in folded_passages:
        if not passage or passage.isascii():
            continue
        passage = fold_scripts(passage)
        if codes and holds_code(codes, passage) and in_script_of(folded_question, passage):
            return True
        found = 0
        for term in terms:
            if term in passage:
                found += 1
                if found >= need:
                    return True
    return False
