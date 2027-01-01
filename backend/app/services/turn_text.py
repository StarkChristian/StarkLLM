"""Does the sentence look finished? (J10, docs/design/live-voice.md section 3; Line N's research on turn ends.) The
live text of what the user says so far: finished() is 1.0 when the text ends like a sentence and its last word does not
lead on ("and", "because", ...).

Since 2.10 Talk does not end a turn on it: whisper puts a full stop into its partial text at almost any pause, so the
check said "finished" at about half of the thinking pauses inside a sentence as often as at real ends (measured on
672 recordings in 14 languages, 31 Dec 2026). A turn ends only on the long pause (end_pause), the same for every
language unless END_PAUSE_FOR says otherwise. finished() stays for an end-of-turn model to be measured against.
The words are per language; non-Latin letters are written as escapes (scripts/check-languages.py)."""
import re
from typing import Dict, Optional, Tuple

from app.services import turn_detection

ENDS = ".?!\u061f\u3002\uff1f\uff01\u2026"     # . ? ! and the Arabic, CJK and ellipsis forms
TRAILING = "\"'\u201d\u2019\u00bb)]\u300d\u300f "   # closing quotes and brackets after the mark

# words that lead on to more: a sentence that ends with one of them is not finished, whatever its punctuation.
# Joining words, articles, prepositions and particles; none that often ends a real sentence (reviewed by line D).
LEAD_ON: Dict[str, Tuple[str, ...]] = {
    "de": ("und", "aber", "oder", "dass", "weil", "wenn", "ob", "sondern", "also", "der", "ein", "eine", "mit", "zu",
           "f\u00fcr", "von", "im"),
    "en": ("and", "but", "or", "so", "because", "if", "when", "than", "the", "a", "an", "to", "of", "with", "for",
           "my", "your"),
    "fr": ("et", "mais", "ou", "donc", "car", "que", "parce", "si", "quand", "comme", "le", "la", "les", "un", "une",
           "de", "du", "des", "\u00e0", "pour", "avec"),
    "es": ("y", "o", "pero", "porque", "que", "si", "cuando", "como", "pues", "ni", "el", "la", "los", "las", "un",
           "una", "de", "del", "a", "con", "para", "en"),
    "it": ("e", "ma", "o", "perch\u00e9", "che", "se", "quando", "come", "per\u00f2", "quindi", "il", "lo", "la",
           "gli", "un", "una", "di", "del", "a", "con", "per", "in"),
    "pt": ("e", "mas", "ou", "porque", "que", "se", "quando", "como", "pois", "o", "a", "os", "as", "um", "uma",
           "de", "do", "da", "em", "com", "para"),
    "tr": ("ve", "ama", "veya", "\u00e7\u00fcnk\u00fc", "fakat", "yani", "e\u011fer", "hem", "ile", "ancak"),
    "fa": ("\u0648", "\u06a9\u0647", "\u0627\u0645\u0627", "\u0648\u0644\u06cc", "\u0686\u0648\u0646",
           "\u062a\u0627", "\u06cc\u0627", "\u0627\u06af\u0631", "\u0648\u0642\u062a\u06cc",
           "\u0628\u0644\u06a9\u0647", "\u0631\u0627", "\u0628\u0647", "\u0627\u0632", "\u0628\u0627",
           "\u062f\u0631", "\u0628\u0631\u0627\u06cc"),
    "ar": ("\u0648", "\u0644\u0643\u0646", "\u0623\u0648", "\u0644\u0623\u0646", "\u0623\u0646", "\u062b\u0645",
           "\u062d\u062a\u0649", "\u0625\u0630\u0627", "\u0639\u0646\u062f\u0645\u0627", "\u0628\u0644",
           "\u0641\u064a", "\u0645\u0646", "\u0639\u0644\u0649", "\u0625\u0644\u0649", "\u0645\u0639"),
}
# Japanese and Chinese have no spaces: the end of the text is compared
LEAD_ON_ENDINGS: Dict[str, Tuple[str, ...]] = {
    "ja": ("\u3051\u3069", "\u3051\u308c\u3069", "\u304b\u3089", "\u306e\u3067", "\u304c", "\u3057", "\u306e\u306b",
           "\u3092", "\u306b", "\u306f"),
    "zh": ("\u548c", "\u4f46\u662f", "\u56e0\u4e3a", "\u6240\u4ee5", "\u800c\u4e14", "\u7136\u540e", "\u6216\u8005",
           "\u5982\u679c", "\u53ef\u662f", "\u8fd8\u6709", "\u8ddf", "\u800c", "\u4e0d\u8fc7", "\u5c31\u662f"),
}
END_PAUSE_FOR: Dict[str, float] = {}     # a language that needs another long pause (Persian's 1.2 s is now everyone's)


def end_pause(language: Optional[str]) -> float:
    """The pause that always ends a turn in this language; never shorter than the short pause."""
    code = (language or "").lower().split("-")[0]
    return max(turn_detection.SHORT_PAUSE, END_PAUSE_FOR.get(code, turn_detection.END_PAUSE))


def finished(text: str, language: Optional[str]) -> float:
    """1.0 when the text looks like a finished sentence in this language, else 0.0 (an ender's answer)."""
    code = (language or "").lower().split("-")[0]
    body = (text or "").rstrip(TRAILING)
    if not body or body[-1] not in ENDS:
        return 0.0
    body = body.rstrip(ENDS + TRAILING)
    if code in LEAD_ON_ENDINGS:
        return 0.0 if body.endswith(LEAD_ON_ENDINGS[code]) else 1.0
    words = re.findall(r"\w+", body.lower())
    if not words:
        return 0.0
    return 0.0 if words[-1] in LEAD_ON.get(code, ()) else 1.0
