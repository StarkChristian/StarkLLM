"""The language of a message (moved here from api/chat.py in 2.7 so the document search can use it too).

Latin-script languages are told apart by their common words (services/language_words.py). A message written mostly in another
script is named by its script: Arabic, Persian and Urdu by the letters only one of them uses, Japanese by its kana,
Chinese by Han characters without kana, and so on. Before 2.7 an Arabic or Japanese question had no language at all,
so the answer fell back to the interface language and came in English (scenario test §49, ar-03 and ja-01).
"""
import re
from typing import Dict, List, Optional, Tuple

from app.services.language_words import ENDING_FROM, ENDINGS, MARKS, OWN_LETTERS, WORDS

MIN_POINTS = 2   # common words (and marks, counted twice) before a language is named: one word is a coincidence
LEAD = 2         # points ahead of every other language
UNOPPOSED = 3    # ... or one point, when this many fit the language and nothing speaks for the other alone
LEAD_FACTOR = 1.5  # and this many times the points the other language has for itself

_WORD_LISTS = {lang: frozenset(words.split()) for lang, words in WORDS.items()}
_ENDINGS = {lang: tuple(endings.split("|")) for lang, endings in ENDINGS.items()}
_MARK_RES = {lang: re.compile(marks) for lang, marks in MARKS.items()}
_OWN_RES = {lang: re.compile(letters) for lang, letters in OWN_LETTERS.items()}
_ANY = frozenset().union(*_WORD_LISTS.values())
_ELISIONS = frozenset(w for words in _WORD_LISTS.values() for w in words if w.endswith("'"))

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
_ARABIC = re.compile(r"[\u0629\u0643\u064a\u0649]|(?<!\w)\u0627\u0644(?!\u0627\u0646|\u0628\u062a\u0647\b)")
# common Persian words Arabic does not have: is, in, from, with, this, for, how many, hour, today, you ... "What time is
# it in Tehran now?" begins with "now", in both languages written like a word with the Arabic article, and holds one
# Persian letter: it was taken for Arabic and answered in Arabic (qwen3:8b, 20 Dec 2026)
_PERSIAN_WORDS = re.compile(r"(?<!\w)(?:\u0627\u0633\u062a|\u0647\u0633\u062a|\u0646\u06cc\u0633\u062a|\u062f\u0631|\u0631\u0627|\u0627\u0632|\u0628\u0627|\u0627\u06cc\u0646|\u0628\u0631\u0627\u06cc|\u0686\u0646\u062f|\u0686\u0646\u062f\u0647|\u0686\u0647|\u0633\u0627\u0639\u062a|\u0627\u0645\u0631\u0648\u0632|\u0641\u0631\u062f\u0627|\u062f\u06cc\u0631\u0648\u0632|\u0634\u0645\u0627)(?!\w)")
_URDU = re.compile(r"[\u0679\u0688\u0691\u06ba\u06d2\u06be]")
_UKRAINIAN = re.compile(r"[іїєґ]")
# Cyrillic without those letters: a short Ukrainian or Bulgarian sentence often has none of them ("Дякую, все добре",
# "Благодаря, всичко е наред") and was taken for Russian. Told apart by the letters only Russian has (ы, э, ё), the
# Bulgarian vowel "ъ" and the word "е" (is), and by common words the other two languages do not have.
_RUSSIAN_LETTERS = re.compile(r"[ыэё]")
_BULGARIAN_MARKS = re.compile(r"(?<=[^\W\d_])ъ(?![еёюя])|(?<!\w)е(?!\w)")
_CYRILLIC_WORDS = {
    "Russian": frozenset("что это если когда уже еще есть был была было быть можно нужно спасибо пожалуйста здравствуйте "
                         "привет нет вы мы он она они мой ваш очень сегодня сейчас меня также тоже только который письмо "
                         "счет оплатить договор после чтобы потому здесь где кто почему какой хорошо добрый день и или "
                         "до от как мне нас вам".split()),
    "Ukrainian": frozenset("дякую це що як але або чи вже також добре немає треба коли хто щоб дуже зараз ви ми мене вона "
                           "вони цей ця якщо можу маю буде був була було будь ласка можна може рахунок сплатити доброго "
                           "ранку та до від який яка яке які чому скільки як де мій моя моє лист потрібно щодо".split()),
    "Bulgarian": frozenset("благодаря това този тази тези какво защо кога сте са ще няма има моля здравейте здравей днес "
                           "утре аз ние вие който която което след преди през трябва искам мога също сега защото ако "
                           "беше бяха се си че той тя го му може добре ден писмо сметка плащане всичко наред до от".split()),
}


# one of these is enough: neither Russian nor Bulgarian has them
_UKRAINIAN_ONLY = frozenset("що це який яка яке щоб дякую".split())
# Russian words that Ukrainian text does not use as well
_RUSSIAN_ONLY = _CYRILLIC_WORDS["Russian"] - _CYRILLIC_WORDS["Ukrainian"] - frozenset("вам нас ваш день до от".split())
# a capitalised word with a Ukrainian letter behind another word: a name ("Київ", "Київстар")
_UKRAINIAN_NAME = re.compile(r"(?<=[^\s.!?:]\s)[«\"„]?[А-ЯІЇЄҐ][\w’']*(?<=\w)")


def _russian_with_names(text: str) -> bool:
    """Russian text that quotes Ukrainian words or names them: without quotes and names, more speaks for Russian."""
    own = _QUOTED.sub(" ", text)
    own = _UKRAINIAN_NAME.sub(lambda m: " " if _UKRAINIAN.search(m.group(0).lower()) else m.group(0), own).lower()
    words = _TOKEN.findall(own)
    russian = len(_RUSSIAN_LETTERS.findall(own)) + sum(w in _RUSSIAN_ONLY for w in words)
    ukrainian = len(_UKRAINIAN.findall(own)) + sum(w in _CYRILLIC_WORDS["Ukrainian"] - _CYRILLIC_WORDS["Russian"] for w in words)
    return russian > ukrainian


def cyrillic_language(text: str) -> Optional[str]:
    """"Ukrainian" or "Bulgarian" for Cyrillic text that clearly is one of them; None for Russian and for text that
    does not tell (a name, one word of all three): then it counts as Russian, as before."""
    if _UKRAINIAN.search((text or "").lower()):
        return None if _russian_with_names(text) else "Ukrainian"
    text = (text or "").lower()
    if _RUSSIAN_LETTERS.search(text):
        return None
    words = _TOKEN.findall(text)
    score = {name: sum(w in known for w in words) for name, known in _CYRILLIC_WORDS.items()}
    score["Bulgarian"] += 2 * len(_BULGARIAN_MARKS.findall(text))
    if not score["Russian"] and not _BULGARIAN_MARKS.search(text) and not _UKRAINIAN_ONLY.isdisjoint(words):
        return "Ukrainian"
    for name, other in (("Ukrainian", "Bulgarian"), ("Bulgarian", "Ukrainian")):
        if score[name] >= 2 and score[name] > score["Russian"] and score[name] > score[other]:
            return name
    return None
# Devanagari is the script of Hindi, Marathi, Nepali and Sanskrit. Marathi has a letter of its own ("ळ") and other
# little words ("आहे", "आणि", "नाही"), Nepali too ("छ", "हो", "र", "लाई"). Only a text that clearly is one of the two is
# named so; a name, one word or anything unclear counts as Hindi, as before. Sanskrit, Konkani, Maithili, Bhojpuri and
# Hindi written in Latin letters are not told apart at all.
_DEVANAGARI_WORD = re.compile("[\u0900-\u0963\u0971-\u097f]+")
_DEVANAGARI_WORDS = {
    "Hindi": frozenset("है हैं का की के में और नहीं को से यह वह आप था थी थे हूँ हूं पर भी कि या लिए क्या कब कैसे कृपया धन्यवाद "
                       "नमस्ते तक करें होगा होगी".split()),
    "Marathi": frozenset("आहे आहेत आणि नाही नाहीत मला तुम्ही तुमचे तुमचा तुमची माझे माझा माझी काय कधी कसे हे ही ते होते होता "
                         "साठी पण किंवा धन्यवाद कृपया करा झाले पाहिजे चा ची चे ला".split()),
    "Nepali": frozenset("छ छन् छु हो होइन र लाई तपाईं तपाईंको मेरो हाम्रो के कहिले कसरी यो त्यो थियो भयो गर्नु गर्नुहोस् पनि "
                        "तर वा धन्यवाद कृपया हुन्छ भएको लागि मा बाट मैले पर्छ कस्तो छैन सक्छु हुनुहुन्छ".split()),
}


def devanagari_language(text: str) -> str:
    """"Marathi" or "Nepali" for Devanagari text that clearly is one of them, else "Hindi"."""
    words = _DEVANAGARI_WORD.findall(text or "")
    score = {name: sum(w in known for w in words) for name, known in _DEVANAGARI_WORDS.items()}
    score["Marathi"] += 2 * (text or "").count("ळ")
    for name, other in (("Marathi", "Nepali"), ("Nepali", "Marathi")):
        if score[name] >= 2 and score[name] > score["Hindi"] and score[name] > score[other]:
            return name
    return "Hindi"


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
        return "Persian" if persian + len(_PERSIAN_WORDS.findall(text)) > arabic else "Arabic"
    if script == "Cyrillic":
        return cyrillic_language(text)  # None for Russian: language_of and written_language say it
    if script == "Devanagari":
        return devanagari_language(text)
    return {"Han": "Chinese", "Hangul": "Korean", "Hebrew": "Hebrew", "Greek": "Greek", "Thai": "Thai"}.get(script)


# what stands in a message without being its language: quoted text, file names, addresses, and words with a digit
# ("TEST-en-3" made "Switch on TEST-en-3" Dutch, real n8n, 16 Dec 2026)
_QUOTED = re.compile("\"[^\"\\n]*\"|[\u201c\u201e\u201d][^\u201c\u201d\\n]*[\u201c\u201d]|\u00ab[^\u00bb\\n]*\u00bb|`[^`\\n]*`")
_NO_WORDS = re.compile(r"https?://\S+|\S+@\S+|[\w-]+(?:\.[\w-]+)*\.(?:pdf|txt|docx?|xlsx?|pptx?|csv|md|eml|png|jpe?g|json|html?|"
                       r"zip|py|js|odt|ods|rtf|log|ics|com|org|net)\b|\S*[\d_\\]\S*|(?<!\S)/\S+|\be-(?=\w)", re.IGNORECASE)
_TOKEN = re.compile(r"[^\W\d_]+")


def _own_text(message: str) -> str:
    """The message in lower case without quoted text, file names and numbers; with its quoted text when no word is left
    without it."""
    text = (message or "").replace("\u2019", "'").replace("\u0130", "i").lower()
    outside = _QUOTED.sub(" ", text)
    if len(_TOKEN.findall(_NO_WORDS.sub(" ", outside))) >= 1:
        text = outside
    return _NO_WORDS.sub(" ", text)


def _tokens(text: str) -> List[str]:
    """The words; an elision keeps its apostrophe ("l'"), and so does an ending behind a name ("'de", the English 's)."""
    out, ending = [], False
    for m in _TOKEN.finditer(text):
        word = ("'" if ending else "") + m.group(0)
        joined = text[m.end():m.end() + 1] == "'" and text[m.end() + 1:m.end() + 2].isalpha()
        elision = joined and word + "'" in _ELISIONS
        out.append(word + "'" if elision else word)
        ending = joined and not elision
    return out


def _has_ending(word: str, lang: str) -> bool:
    return len(word) >= ENDING_FROM and word not in _ANY and word.endswith(_ENDINGS[lang])


def _points(message: str) -> Dict[str, List[float]]:
    """{language: its points for each word and each mark of the message}: every list has the same places, so two
    languages can be compared without what they share. A word of one letter ("a", "o", "i") counts half."""
    text = _own_text(message)
    words = _tokens(text)
    marks = {lang: {m.start() for m in rule.finditer(text)} for lang, rule in _MARK_RES.items()}
    places = sorted(set().union(*marks.values()))
    out = {}
    for lang, known in _WORD_LISTS.items():
        row = [(0.5 if len(w) == 1 else 1) if w in known or _has_ending(w, lang) else 0 for w in words]
        if not known.isdisjoint(words) or (lang in _OWN_RES and _OWN_RES[lang].search(text)):  # a Swedish "för" is not German
            out[lang] = row + [2 if p in marks.get(lang, ()) else 0 for p in places]
    return out


def hint_scores(message: str) -> Dict[str, float]:
    """How many common words (and marks, counted twice) of each Latin-script language the message holds. Words of
    several languages count for each of them: compare two languages with apart()."""
    return {lang: sum(row) for lang, row in _points(message).items()}


def apart(message: str, one: str, other: str) -> Tuple[float, float]:
    """What speaks for one of two languages and not for the other: (points of one, points of the other)."""
    points = _points(message)
    none = [0] * max([len(row) for row in points.values()] or [0])
    a, b = points.get(one, none), points.get(other, none)
    return sum(max(0, x - y) for x, y in zip(a, b)), sum(max(0, y - x) for x, y in zip(a, b))


def words_apart(message: str, one: str, other: str) -> int:
    """How many different common words of one language, none of the other, the message holds (no endings, no letters)."""
    return len((_WORD_LISTS[one] - _WORD_LISTS.get(other, frozenset())).intersection(_tokens(_own_text(message))))


def latin_language(message: str) -> Optional[str]:
    """The Latin-script language of the message by its common words: the one ahead of all others (LEAD, LEAD_FACTOR),
    None when no language is. No language is better than a wrong one: then the chat's or the app's language counts."""
    points = _points(message)
    if not points:
        return None
    best = max(points, key=lambda lang: sum(points[lang]))
    mine = points[best]
    if sum(mine) < MIN_POINTS:
        return None
    for lang, row in points.items():
        if lang == best:
            continue
        own = sum(max(0, x - y) for x, y in zip(mine, row))
        its = sum(max(0, y - x) for x, y in zip(mine, row))
        ahead = own - its >= LEAD or (own and not its and sum(mine) >= UNOPPOSED)
        if not ahead or own < LEAD_FACTOR * its:
            return None
    return best


def written_language(text: str) -> Optional[str]:
    """script_language, and "Russian" for text mostly in Cyrillic that is neither Ukrainian nor Bulgarian."""
    found = script_language(text)
    if found:
        return found
    weights = script_weights(text)
    other = {k: v for k, v in weights.items() if k != "Latin"}
    cyrillic = other.get("Cyrillic", 0)
    if cyrillic and cyrillic == max(other.values()) and cyrillic >= sum(weights.values()) / 3 and not cyrillic_language(text):
        return "Russian"
    return None


def language_of(message: str):
    """The language of a message: by its script when that is not Latin, else by its common words; None when unclear."""
    by_script = script_language(message)
    if by_script:
        return by_script
    if main_script(message) == "Cyrillic":  # not Ukrainian (script_language)
        return "Russian"
    return latin_language(message)
