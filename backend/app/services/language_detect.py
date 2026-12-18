"""The language of a message (moved here from api/chat.py in 2.7 so the document search can use it too).

Latin-script languages are told apart by their common words (`_LANGUAGE_HINTS`). A message written mostly in another
script is named by its script: Arabic, Persian and Urdu by the letters only one of them uses, Japanese by its kana,
Chinese by Han characters without kana, and so on. Before 2.7 an Arabic or Japanese question had no language at all,
so the answer fell back to the interface language and came in English (scenario test §49, ar-03 and ja-01).
"""
import re
from typing import Dict, Optional

# The instructions and many documents are in English or German; a small model then often answers in their language
# instead of the user's. The language of the message is named at the end of the prompt, where it weighs most.
_LANGUAGE_HINTS = {
    # (function words, letters/marks counted twice). Words shared by several Romance languages ("la", "en") are left
    # out: in "La lettera del pacco è autentica?" the French "la" and "è" outweighed Italian (N52). "è" alone is
    # Italian (French writes "est"); French "ç" only before a/o/u, Turkish "ç" anywhere ("gerçek").
    "German": (r"\b(ich|du|wer|hallo|und|der|die|das|ist|nicht|mein\w*|wie|was|wann|bis|kann|muss|habe|bitte|für|mir|"
               r"mich|ein\w*|im|von|mit|zu|echt|bezahlen|"
               # §52: "Welche Dateien liegen in dem Ordner?" had none of the words above and was answered in English
               r"welch\w*|dem|den|sind|gibt|liegt|liegen|auf|oder|noch|auch|zum|zur|warum|wo|dies\w*)\b", r"[äöüß]"),
    "English": (r"\b(i|the|and|is|my|what|when|how|can|do|does|have|please|you|to|of|by|which|until|are|it|will|this|that|these|those|summari[sz]e|show|tell|letter|bill|invoice)\b",
                None),
    "Turkish": (r"\b(ve|bir|bu|ne|nedir|zaman|mı|mi|mu|mü|için|ile|benim|gitmezsem|olur|nasıl|kadar|gerekiyor|"
                r"edebilirim|var|yok|geç|hangi|neler|nerede|içinde)\b", r"[çğışöü]"),
    "French": (r"\b(je|j|le|les|est|et|mon|ma|mes|quand|comment|pourquoi|que|qu|une|des|pour|du|dois|puis|peux|elle|"
               r"au|aux|jusqu|où|quel|quelle|cette|avec|ici|ce|ces|quoi|combien|facture|résume)\b", r"[êâîûœë]|ç[aou]|(?<!\w)à(?!\w)"),
    "Spanish": (r"\b(yo|el|los|las|es|y|mi|cuándo|cómo|qué|una|para|tengo|puedo|del|hasta|cuánto|cuál|dónde|por|"
                r"con|está|debo|año|este|esta|estos|cuánta|cuántos|cuántas|factura|dame|todos|todas|mis|documentos|resumen)\b", r"[ñ¿¡]"),
    "Italian": (r"\b(io|il|lo|gli|è|e|mio|mia|quando|come|che|una|per|ho|posso|del|della|dello|delle|sono|entro|cosa|"
                r"devo|non|questo|questa|quale|perché|quanto|quanta|quanti|bolletta|lettera|scadenza|riassumi|"
                # Topol 2.8.1-beta.4: "Dammi una breve panoramica di tutti i miei documenti." had only "una" (also
                # Spanish), so no language, and the German interface answered it in German
                r"dammi|di|tutti|tutte|miei|dei|degli|nel|nella|documenti|panoramica)\b", r"(?<!\w)è(?!\w)|\w[àìò](?!\w)"),
    "Dutch": (r"\b(ik|het|een|en|is|mijn|wanneer|hoe|wat|niet|moet|kan)\b", None),
    "Polish": (r"\b(ja|jest|i|mój|moja|kiedy|jak|co|nie|czy|muszę)\b", r"[ąęłńśźż]"),
    "Portuguese": (r"\b(eu|os|as|meu|minha|quando|como|uma|para|tenho|posso|não|você|está)\b", r"[ãõ]"),
    "Russian": (r"\b(я|что|как|когда|мой|моя|это|не|есть|надо|нужно|сколько)\b", r"[а-яё]"),
}

# Scripts by Unicode block. Han and kana are counted twice: one character carries about as much as a short Latin word,
# so "“National Tax Recovery Unit”寄来的信是真的吗？" is a Chinese question, not an English one.
SCRIPTS = {
    "Latin": (r"[A-Za-zÀ-ɏ]", 1),
    "Arabic": (r"[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufeff]", 1),
    "Hebrew": (r"[֐-׿]", 1),
    "Cyrillic": (r"[Ѐ-ӿ]", 1),
    "Greek": (r"[Ͱ-Ͽ]", 1),
    "Han": (r"[㐀-䶿一-鿿豈-﫿]", 2),
    "Kana": (r"[぀-ヿㇰ-ㇿ]", 2),
    "Hangul": (r"[가-힯ᄀ-ᇿ㄰-㆏]", 2),
    "Thai": (r"[฀-๿]", 1),
    "Devanagari": (r"[ऀ-ॿ]", 1),
}
_SCRIPT_RE = {name: re.compile(pattern) for name, (pattern, _) in SCRIPTS.items()}

# letters only Persian uses (peh, tcheh, zheh, gaf, Persian kaf U+06A9 and Farsi yeh U+06CC) or only Arabic
# (ta marbuta, Arabic kaf U+0643 and yeh U+064A, alif maqsura, the article al-);
# Urdu has its own (tteh, ddal, rreh, noon ghunna, yeh barree, heh doachashmee)
_PERSIAN = re.compile(r"[\u067e\u0686\u0698\u06af\u06a9\u06cc]")
_ARABIC = re.compile(r"[\u0629\u0643\u064a\u0649]|(?<!\w)\u0627\u0644")
_URDU = re.compile(r"[\u0679\u0688\u0691\u06ba\u06d2\u06be]")
_UKRAINIAN = re.compile(r"[іїєґ]")
# kana proper: hiragana and katakana without the middle dot (U+30FB) and the long-vowel mark (U+30FC), which Chinese
# text uses too ("迈克尔・杰克逊")
_KANA = re.compile("[ぁ-ゖゝゞァ-ヺヽヾㇰ-ㇿ]")


def script_weights(text: str) -> Dict[str, int]:
    """Weighted letter count per script ({"Latin": 24, "Han": 18})."""
    out = {}
    for name, (_, weight) in SCRIPTS.items():
        n = len(_SCRIPT_RE[name].findall(text or ""))
        if n:
            out[name] = n * weight
    return out


def main_script(text: str) -> Optional[str]:
    """The script most of the text is written in; Han with kana is "Japanese" (kanji and kana), else "Han"."""
    weights = script_weights(text)
    if not weights:
        return None
    if "Kana" in weights:
        weights["Kana"] += weights.pop("Han", 0)
    name = max(weights, key=weights.get)
    return "Japanese" if name == "Kana" else name


def script_language(message: str) -> Optional[str]:
    """The language of a message written mostly in a non-Latin script, by its letters; None for Latin text or when
    the other script is only a quoted name (under a third of the weighted letters). Any kana makes it Japanese, also
    in a question of mostly kanji or with English names (§53, ja-02 was answered in Chinese once)."""
    if _KANA.search(message or ""):
        return "Japanese"
    weights = script_weights(message)
    total = sum(weights.values())
    if not total:
        return None
    other = {k: v for k, v in weights.items() if k != "Latin"}
    if not other or sum(other.values()) < total / 3:
        return None
    other.pop("Kana", None)  # only the middle dot or the long-vowel mark (kana proper returned above)
    if not other:
        return None
    script = max(other, key=other.get)
    text = message or ""
    if script == "Arabic":
        persian, arabic, urdu = len(_PERSIAN.findall(text)), len(_ARABIC.findall(text)), len(_URDU.findall(text))
        if urdu > max(persian, arabic) / 2 and urdu >= 2:
            return "Urdu"
        return "Persian" if persian > arabic else "Arabic"
    if script == "Cyrillic":
        return "Ukrainian" if _UKRAINIAN.search(text.lower()) else None  # Russian: by its words below
    return {"Han": "Chinese", "Hangul": "Korean", "Hebrew": "Hebrew", "Greek": "Greek", "Thai": "Thai",
            "Devanagari": "Hindi"}.get(script)


def hint_scores(message: str) -> Dict[str, int]:
    """How many common words (and marks, counted twice) of each Latin-script language the message holds. A word with a
    digit in it is a name or a number, never a common word: "TEST-en-3" made "Switch on TEST-en-3" Dutch (real n8n,
    16 Dec 2026), and the English chat was answered in the interface language."""
    text = re.sub(r"\S*\d\S*", " ", (message or "").lower())
    scores = {}
    for lang, (words, letters) in _LANGUAGE_HINTS.items():
        score = len(re.findall(words, text)) + (2 * len(re.findall(letters, text)) if letters else 0)
        if score:
            scores[lang] = score
    return scores


def language_of(message: str):
    """The language of a short message: by its script when that is not Latin, else by its common words; None when
    unclear."""
    by_script = script_language(message)
    if by_script:
        return by_script
    scores = hint_scores(message)
    if not scores:
        return None
    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    if len(ranked) > 1 and ranked[0][1] < ranked[1][1] * 1.5:
        return None
    return ranked[0][0]
