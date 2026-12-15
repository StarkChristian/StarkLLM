"""The keyword half of the hybrid search: which pieces share the question's words, best first (2.8.1).

rag_service._keyword_query reads the pieces and adds the exact codes; this module ranks them by the question's words.

Until 2.8.1 a piece scored sum(count / words of the piece x idf) over the question's words that were not an English,
German or Latin stop word. The MSI model comparison of 12 Dec 2026 (2.8.1-beta.1, nomic-embed-text) asked in Persian
"for each of the five SMS: scam or not, why, what should I do?". 04-sms.md is three pieces; the third (SMS 4 and 5, a
bank statement and numbers) ranked 29th of 38 and did not reach the 24 pieces of the answer. In German it did. The
eval of all ten app languages (eval/retrieval/same_lang.py) found the same in Arabic and Turkish, and three faults
that are not Persian ones:

* Stop words of the question counted as search words. The Arabic and Persian ones were not in the list at all, so
  "of", "is", "and", "what", "must" of a Persian question gave the points, and a long contract piece full of them
  ranked above the SMS. The Latin lists were written with accents ("için", "où", "perché", "não") but compared with
  the folded text ("icin", "ou"), so they never matched either. Now one folded list for all (`stop_words`).
* A piece full of numbers was punished: "2,350,000 rial" are three words, a date five, and the count of words divided
  the score. The length is now the piece's words without the numbers (`length`), against the average piece (BM25).
* A word with another ending did not count: Turkish "mesaja" (to the message) found no "mesaj", Persian "payamakha"
  (written together) no "payamak", German "Nachrichten" no "Nachricht". A word that shares its start with a word of the
  question and differs only in a short ending now counts as a variant, with less weight (`variants`). It needs no list
  of endings per language, so it works for every language with endings at the end of the word; pairs of kanji and kana
  are too short for it and are compared as they are. (Persian "payamak-ha" with the zero-width non-joiner was already
  two words, search_words.fold_scripts.)

The score is BM25 (K1, B): a word found twice counts more than once, but not twice as much, and a short piece is not
preferred beyond its share of the question's words. Only the order matters: the hybrid search fuses ranks.
"""
import math
from collections import Counter
from typing import Dict, Iterable, List, Sequence, Set, Tuple

K1 = 1.2
B = 0.75
VARIANT_WEIGHT = 0.5   # a word with another ending counts half
MIN_STEM = 4           # characters a variant shares with the question's word at its start, at least
MAX_ENDING = 3         # characters it may add or drop at the end, at most


def stop_words(fold, *lists: Iterable[str]) -> Set[str]:
    """The stop word lists as the search compares them: folded like the text (fold), "für" as "fuer"."""
    out = set()
    for words in lists:
        for w in words:
            out.add(w)
            out.add(fold(w))
    return out


def is_number(word: str) -> bool:
    return word.isdigit()


def question_words(words: Sequence[str], stop: Set[str]) -> List[str]:
    """The question's search words, once each: no stop word, no single character; all of them when nothing is left."""
    found = [w for w in words if len(w) > 1 and w not in stop]
    return list(dict.fromkeys(found or [w for w in words if len(w) > 1]))


def length(words: Sequence[str]) -> int:
    """A piece's length for the score: its words without the numbers (amounts, dates, phone numbers)."""
    return max(1, sum(1 for w in words if not is_number(w)))


def variants(term: str, vocabulary: Iterable[str]) -> Dict[str, float]:
    """The words of the pieces that count for one word of the question, with their weight: the word itself (1), and
    the words that are it with a short ending, or it without one ("mesaj" for "mesaja", "messages" for "message"), with
    VARIANT_WEIGHT. The shorter of the two has at least MIN_STEM characters. Numbers only as they are.
    Two endings on one stem ("mesaja" and "mesajlar") do not count: in the eval that matched more wrong words than
    right ones (Spanish, French and Arabic lost needed pieces)."""
    out = {term: 1.0}
    if is_number(term) or len(term) < MIN_STEM:
        return out
    for word in vocabulary:
        if word == term or is_number(word):
            continue
        short, long_ = (term, word) if len(term) <= len(word) else (word, term)
        if len(short) >= MIN_STEM and len(long_) - len(short) <= MAX_ENDING and long_.startswith(short):
            out[word] = VARIANT_WEIGHT
    return out


def rank(terms: Sequence[str], pieces: Sequence[Sequence[str]]) -> List[Tuple[float, int]]:
    """(score, index) of the pieces that hold a word of the question, best first. pieces: the words of each piece."""
    if not terms or not pieces:
        return []
    counts = [Counter(words) for words in pieces]
    lengths = [length(words) for words in pieces]
    average = sum(lengths) / len(lengths)
    starts: Dict[str, Set[str]] = {}  # the pieces' words by their first MIN_STEM characters
    for c in counts:
        for w in c:
            if len(w) >= MIN_STEM:
                starts.setdefault(w[:MIN_STEM], set()).add(w)
    n = len(pieces)
    scores = [0.0] * n
    for term in terms:
        weights = variants(term, starts.get(term[:MIN_STEM], ()))
        tf = [sum(c.get(w, 0) * x for w, x in weights.items()) for c in counts]
        df = sum(1 for x in tf if x > 0)
        if not df:
            continue
        idf = math.log(1.0 + (n - df + 0.5) / (df + 0.5))
        for i, x in enumerate(tf):
            if x > 0:
                scores[i] += idf * x * (K1 + 1) / (x + K1 * (1 - B + B * lengths[i] / average))
    return sorted(((s, i) for i, s in enumerate(scores) if s > 0), key=lambda p: (-p[0], p[1]))
