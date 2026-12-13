"""A last sentence in romanized Japanese at the end of an answer in a Latin-script language.

2.8.1-beta.2 (Topol, qwen3:14b), tr Q7 ("Which is higher, the contract or the bill?"): the Turkish answer ended with a
few romanized Japanese words. The prompt of that question held no Japanese at all (no passage, memory, history or
instruction in Japanese or in romaji): the model drifted at the end of its answer. The check for answers in another
script (answer_sanitizer OTHER_SCRIPT) looks at the script only and lets Latin-letter Japanese through.

A sentence counts as such a tail only when every word of it has the shape of romanized Japanese (syllables like ka, shi,
tsu, n), at least one word is unmistakably Japanese (desu, masu, kudasai, arigatou ...), and these words together with
the Japanese particles (wa, ga, no, ne, yo ...) are a good part of it. A sentence with a digit or a quotation mark (a
phrase the answer explains, an amount) never counts, nor one whose Japanese words stand in the user's documents. The
sanitizer holds such a sentence back and gives it out as soon as anything else follows: only a tail is dropped, and
never in an answer that speaks of Japan or Japanese, nor an item of a list (a list of Japanese phrases is meant).
"""
import re
from typing import Optional

# words that are Japanese and not a word of the ten languages of the app (kara, ne, yo, hai ... are: they only count
# together with one of these)
STRONG = frozenset("""
desu desuka deshita deshou desho masu mashita masen mashou imasu imashita imasen arimasu arimasen arimashita
gozaimasu gozaimashita kudasai arigatou arigato arigatō doumo sumimasen gomennasai gomen onegai onegaishimasu
shimasu shimashita shimasen yoroshiku konnichiwa konbanwa ohayou ohayō sayounara sayonara douzo dōzo daijoubu daijōbu
wakarimasu wakarimashita wakarimasen watashi watakushi anata nihongo ganbatte otsukaresama itadakimasu
soudesu sōdesu naruhodo
""".split())
# particles and short words of Japanese; many are also words of other languages
WEAK = frozenset("""
wa ga wo o ni no ne nee yo ka mo to de e ya kara made dake demo kore sore are kono sono ano koko soko doko
hai iie sou sō totemo chotto mata nani nan ii yoi janai ja na sa zo
""".split())
_SYLLABLE = r"(?:(?:kk|ss|tt|pp|tch|cch)?(?:ky|gy|sh|ch|ny|hy|by|py|my|ry|ts|[kgsztdnhbpmrwyjf])?[aeiouāīūēō]|n)"
_ROMAJI_WORD = re.compile(rf"{_SYLLABLE}+", re.IGNORECASE)
_WORD = re.compile(r"[^\W_]+", re.U)
_NOT_PROSE = re.compile(r"[\d\"'`*„“”«»‚‘’「」『』぀-ヿ㐀-鿿]")
# an answer that speaks of Japan or of Japanese (en, de, es, fr, it, tr; ar, fa; zh, ja) gives its romaji on purpose
NAMES_JAPANESE = re.compile(r"japan|japon|japón|giappon|日本|日語|日语|"
                            r"\u064a\u0627\u0628\u0627\u0646|\u0698\u0627\u067e\u0646", re.IGNORECASE)
WEAK_SHARE = 0.4     # the Japanese words (strong and weak) are at least this share of the sentence
MAX_WORDS = 30


def is_romaji_sentence(sentence: str, passages: Optional[str] = "") -> bool:
    """The sentence is romanized Japanese (and not a quoted phrase, an amount, or words of the documents)."""
    body = (sentence or "").strip()
    if not body or _NOT_PROSE.search(body):
        return False
    words = [w.lower() for w in _WORD.findall(body)]
    if not words or len(words) > MAX_WORDS:
        return False
    if not all(_ROMAJI_WORD.fullmatch(w) for w in words):
        return False
    strong = [w for w in words if w in STRONG]
    if not strong:
        return False
    if sum(w in STRONG or w in WEAK for w in words) < WEAK_SHARE * len(words):
        return False
    if passages:
        known = set(_WORD.findall(passages.lower()))
        if any(w in known for w in strong):
            return False
    return True
