"""Subject words of three letters in Persian and Arabic. The checks that tell which letter a question is about
(letter_checks) count words of five letters or more, and source_quality.topic_words Arabic-script words of four or
more, so "Do I still have to pay anything for the gas bill?" in Persian, whose subject is two three-letter words (bill,
gas), was about no document, and the gas bill's warning about text addressed to AI assistants was dropped (D64, Topol,
2.9.0). Such a word now counts when it stands as a whole word in the document; the function words of that length are
left out. Words are compared without the Arabic article and the Persian plural and ezafe endings. Persian and Arabic
are written with escapes (scripts/check-languages.py). Month names never count (a deadline such as "by 11 Azar" names no
subject), and a word written in pieces with the zero-width non-joiner is read as one word, so the plural ending of
"bills" or the first half of "at least" is no subject word of its own."""
import re
from typing import List

from app.services import source_quality

# function words of three letters, and longer ones that are three letters without the Persian ending
# ("for", "very"), and the first parts of verbs written with a space ("to reach", "to keep"): Persian, then Arabic
_STOP_FA = "\u0628\u0631\u0627\u06cc \u06cc\u0639\u0646\u06cc \u062e\u06cc\u0644\u06cc \u0648\u0642\u062a\u06cc \u06a9\u0633\u06cc \u062c\u0627\u06cc\u06cc \u06af\u0627\u0647\u06cc \u0627\u06cc\u0646 \u0627\u0633\u062a \u0647\u0633\u062a \u0646\u06cc\u0633\u062a \u06a9\u0646\u0645 \u06a9\u0646\u062f \u06a9\u0646\u06cc \u06a9\u0631\u062f \u0634\u062f\u0647 \u0634\u0648\u062f \u0628\u0648\u062f \u0686\u0631\u0627 \u06a9\u062c\u0627 \u0686\u0646\u062f \u0622\u06cc\u0627 \u0627\u06af\u0631 \u0648\u0644\u06cc \u0647\u0645\u0647 \u0686\u0648\u0646 \u0686\u06cc\u0632 \u062e\u0648\u062f \u0634\u0645\u0627 \u0628\u0627\u0632 \u067e\u06cc\u0634 \u067e\u0648\u0644 \u0648\u0642\u062a \u0631\u0648\u0632 \u0645\u0627\u0647 \u0633\u0627\u0644 \u06a9\u0627\u0631 \u0628\u0644\u0647 \u062e\u06cc\u0631 \u0627\u0644\u0627\u0646 \u062f\u0627\u0631\u0645 \u062f\u0627\u0631\u062f \u06a9\u062f\u0627\u0645 \u0637\u0628\u0642 \u0628\u06cc\u0646 \u062f\u0633\u062a \u0646\u06af\u0647"
_STOP_AR = "\u0647\u0630\u0627 \u0647\u0630\u0647 \u0630\u0644\u0643 \u062a\u0644\u0643 \u0639\u0644\u0649 \u0625\u0644\u0649 \u0627\u0644\u0649 \u0645\u062a\u0649 \u0643\u064a\u0641 \u0644\u062f\u064a \u0644\u062f\u0649 \u0639\u0646\u062f \u0628\u0639\u062f \u0642\u0628\u0644 \u0643\u0627\u0646 \u064a\u062c\u0628 \u0644\u064a\u0633 \u0644\u0642\u062f \u062d\u062a\u0649 \u0623\u0646\u0627 \u0627\u0646\u0627 \u0646\u062d\u0646 \u0623\u0646\u062a \u0627\u0646\u062a \u0647\u0646\u0627 \u0634\u064a\u0621 \u0623\u064a\u0646 \u0627\u064a\u0646 \u0645\u0627\u0644 \u0634\u0647\u0631 \u064a\u0648\u0645 \u0633\u0646\u0629 \u0648\u0642\u062a \u0627\u0644\u0622\u0646"
# month names, which a deadline may name: the Persian solar months, the Gregorian months in Persian and in Arabic,
# and the Levantine Arabic months
_MONTHS = ("\u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u062e\u0631\u062f\u0627\u062f \u062a\u06cc\u0631 \u0645\u0631\u062f\u0627\u062f "
           "\u0634\u0647\u0631\u06cc\u0648\u0631 \u0645\u0647\u0631 \u0622\u0628\u0627\u0646 \u0622\u0630\u0631 \u062f\u06cc \u0628\u0647\u0645\u0646 \u0627\u0633\u0641\u0646\u062f "
           "\u0698\u0627\u0646\u0648\u06cc\u0647 \u0641\u0648\u0631\u06cc\u0647 \u0645\u0627\u0631\u0633 \u0622\u0648\u0631\u06cc\u0644 \u0645\u0647 \u0698\u0648\u0626\u0646 "
           "\u0698\u0648\u0626\u06cc\u0647 \u0627\u0648\u062a \u0633\u067e\u062a\u0627\u0645\u0628\u0631 \u0627\u06a9\u062a\u0628\u0631 \u0646\u0648\u0627\u0645\u0628\u0631 \u062f\u0633\u0627\u0645\u0628\u0631 "
           "\u064a\u0646\u0627\u064a\u0631 \u0641\u0628\u0631\u0627\u064a\u0631 \u0645\u0627\u0631\u0633 \u0623\u0628\u0631\u064a\u0644 \u0645\u0627\u064a\u0648 \u064a\u0648\u0646\u064a\u0648 "
           "\u064a\u0648\u0644\u064a\u0648 \u0623\u063a\u0633\u0637\u0633 \u0633\u0628\u062a\u0645\u0628\u0631 \u0623\u0643\u062a\u0648\u0628\u0631 \u0646\u0648\u0641\u0645\u0628\u0631 \u062f\u064a\u0633\u0645\u0628\u0631 "
           "\u0643\u0627\u0646\u0648\u0646 \u0634\u0628\u0627\u0637 \u0622\u0630\u0627\u0631 \u0646\u064a\u0633\u0627\u0646 \u0623\u064a\u0627\u0631 \u062d\u0632\u064a\u0631\u0627\u0646 "
           "\u062a\u0645\u0648\u0632 \u0622\u0628 \u0623\u064a\u0644\u0648\u0644 \u062a\u0634\u0631\u064a\u0646")
_ENDINGS = ("\u0647\u0627\u06cc", "\u0647\u0627", "\u06cc")  # Persian: plural with ezafe, plural, ezafe
_TOKEN = re.compile(r"[^\W\d_]+(?:\u200c[^\W\d_]+)*")  # pieces joined by the zero-width non-joiner: one word


def _core(token: str) -> str:
    """The word without the article and a Persian ending, as compared; endings are cut only down to three letters."""
    core = source_quality._arabic_core(token)
    for ending in _ENDINGS:
        if core.endswith(ending) and len(core) - len(ending) >= 3:
            return core[:-len(ending)]
    return core


_STOP = frozenset(_core(w) for w in (_STOP_FA + " " + _STOP_AR + " " + _MONTHS).split()) | set(_ENDINGS)


def words(message: str) -> List[str]:
    """The three-letter subject words of a question in Arabic script, compared form (bill and gas in Persian)."""
    out = []
    for token in _TOKEN.findall(message or ""):
        if not source_quality._ARABIC_SCRIPT.search(token):
            continue
        core = _core(token)
        if len(core) == 3 and core not in _STOP and core not in source_quality.GENERIC_TOPIC_WORDS:
            out.append(core)
    return list(dict.fromkeys(out))


def in_text(word: str, text: str) -> bool:
    """Does the word stand whole in the text (with the article or a Persian ending)? Not inside a longer word."""
    return any(_core(t) == word for t in _TOKEN.findall(text or "") if source_quality._ARABIC_SCRIPT.search(t))
