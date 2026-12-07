"""Web results that have nothing to do with the question are no source (2.8, Topol with dolphin3 and web search on).

The search engines answered a Persian question about today's news with nothing, and the fallback brought pages about
something else (huggingface.co, googlegroups, android.googlesource.com). They were given to the model and shown as source
chips under an answer that invented the news. A result now counts only when its title or text shares words with the
question: one word for a short question (one or two words that carry meaning), two for a longer one; for Chinese and
Japanese, one pair of characters. Small words ("the", "what", "today" stays) and the words of the instruction itself
("search the web") do not count. Rules only, no model call.

Arabic script in escapes (docs/RULES.md, R2).
"""
import re
import unicodedata
from typing import Dict, Iterable, List, Set

_CJK = "\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff"
_ARABIC = re.compile("[\u0600-\u06ff\u0750-\u077f\ufb50-\ufdff\ufe70-\ufefc]")
_MARKS = re.compile("[\u064b-\u065f\u0670\u0640\u200e\u200f]")
_FOLD = str.maketrans({"\u064a": "\u06cc", "\u0649": "\u06cc", "\u0643": "\u06a9", "\u0623": "\u0627", "\u0625": "\u0627",
                       "\u0622": "\u0627", "\u0629": "\u0647"})

# words without meaning of their own, and the words of "search the web for it", in the ten languages of the app
_STOP_LATIN = set("""
the a an and or of to in on at for from by with about is are was were be been am do does did what which who whom how
when where why that this these those it its me my you your our we i please tell show give can could would will should
any some there here have has had not no yes than then just also very much many more most
web search internet online google find look up lookup searching
der die das den dem des ein eine einen einem einer und oder von zu im in auf für mit über ist sind war was wer wie wo
wann warum welche welcher welches bitte mir mich ich du sie es gibt gib zeig sag kannst können suche such suchen
internet websuche
le la les un une des du de et ou est sont qui que quoi quel quelle quels quelles comment où quand pourquoi pour avec sur
dans ce cette ces il elle je moi vous nous recherche cherche chercher
el los las uno una unos unas y o es son qué cuál cuáles quién cómo dónde cuándo por para con sobre en este esta estos
estas yo me usted busca buscar búsqueda
il lo gli i una uno e è sono che chi cosa come dove quando perché per con su nel nella questo questa io mi lei cerca
cercare ricerca
bir ve veya bu şu ne neler nedir kim nasıl nerede ne zaman için ile mi mı mu mü ara arama araştır
""".split())
_STOP_ARABIC = {
    # Persian: from, and, in, to, that, this, the object mark, what, is, do, with, for, one, what (spoken), search, web,
    # internet, tell, me
    "\u0627\u0632", "\u0648", "\u062f\u0631", "\u0628\u0647", "\u06a9\u0647", "\u0627\u06cc\u0646", "\u0631\u0627",
    "\u0686\u0647", "\u0627\u0633\u062a", "\u0647\u0633\u062a", "\u06a9\u0646", "\u06a9\u0646\u06cc\u062f",
    "\u0628\u0627", "\u0628\u0631\u0627\u06cc", "\u06cc\u06a9", "\u0686\u06cc", "\u062c\u0633\u062a\u062c\u0648",
    "\u0648\u0628", "\u0627\u06cc\u0646\u062a\u0631\u0646\u062a", "\u0628\u06af\u0648", "\u0645\u0646",
    "\u0686\u06cc\u0633\u062a", "\u06a9\u062c\u0627\u0633\u062a",
    # Arabic: what, what, in, from, to, on, about, is it, search, web, internet, the web
    "\u0645\u0627", "\u0645\u0627\u0630\u0627", "\u0641\u06cc", "\u0645\u0646", "\u0627\u0644\u06cc", "\u0639\u0644\u06cc",
    "\u0639\u0646", "\u0647\u0644", "\u0627\u0628\u062d\u062b", "\u0628\u062d\u062b", "\u0627\u0644\u0648\u06cc\u0628",
    "\u0627\u0644\u0627\u0646\u062a\u0631\u0646\u062a", "\u0647\u0648", "\u0647\u06cc",
}
_STOP_CJK = {"什么", "怎么", "一下", "有什", "是什", "请问", "搜索", "网上", "查一", "です", "ます", "して", "くだ", "ださ",
             "さい", "何で", "検索", "教え", "えて", "てく"}


def _normal(text: str) -> str:
    text = unicodedata.normalize("NFC", text or "").lower().replace("\u200c", " ")
    return _MARKS.sub("", text).translate(_FOLD)


def _arabic_stem(word: str) -> str:
    """A Persian or Arabic word without the article and a plural or ezafe ending, so "\u0627\u0644\u0627\u062e\u0628\u0627\u0631" finds "\u0627\u062e\u0628\u0627\u0631"."""
    if len(word) > 4 and word.startswith("\u0627\u0644"):
        word = word[2:]
    for end in ("\u0647\u0627\u06cc", "\u0647\u0627", "\u0627\u062a", "\u06cc"):
        if len(word) > len(end) + 2 and word.endswith(end):
            return word[: -len(end)]
    return word


def terms(query: str) -> Set[str]:
    """The words of the question that carry meaning: Latin and other words of three letters or more (cut to a stem of
    at least four), Persian and Arabic words of two or more, and pairs of Chinese or Japanese characters."""
    out = set()
    for word in re.findall(r"[^\W\d_]+", _normal(query)):
        if re.search(f"[{_CJK}]", word):
            for run in re.findall(f"[{_CJK}]+", word):
                out |= {run[i:i + 2] for i in range(len(run) - 1)} - _STOP_CJK
            rest = re.sub(f"[{_CJK}]+", " ", word).split()
        else:
            rest = [word]
        for w in rest:
            if _ARABIC.search(w):
                if len(w) >= 2 and w not in _STOP_ARABIC:
                    out.add(_arabic_stem(w))
            elif len(w) >= 3 and w not in _STOP_LATIN:
                out.add(w if len(w) <= 4 else w[:max(4, len(w) - 2)])
    return out


def _found(term: str, text: str) -> bool:
    if re.search(f"[{_CJK}]", term) or _ARABIC.search(term):
        return term in text
    return re.search(r"(?<![^\W\d_])" + re.escape(term), text) is not None


def shared(query_terms: Iterable[str], result: Dict) -> int:
    """How many words of the question the result's title and text hold."""
    text = _normal(f"{result.get('title', '')}\n{result.get('body', '')}\n{result.get('href', '')}")
    return sum(1 for t in query_terms if _found(t, text))


def relevant(query: str, results: List[Dict]) -> List[Dict]:
    """The results that have to do with the question (all of them for a question without words that carry meaning)."""
    words = terms(query)
    if not words:
        return list(results)
    cjk = any(re.search(f"[{_CJK}]", t) for t in words)
    need = 1 if cjk or len(words) <= 2 else 2
    return [r for r in results if shared(words, r) >= need]
