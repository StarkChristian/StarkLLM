"""The web search of a chat answer: DuckDuckGo first, other engines and Wikipedia when it does not answer
(moved from app/api/chat.py, issue #564)."""
import re
import logging
from app.core import netguard
try:
    from ddgs import DDGS
except ImportError:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        DDGS = None

logger = logging.getLogger("app.api.chat")


# Web search: one engine at a time, the next only when one fails (the library's "auto" asks several at once).
# DuckDuckGo first; Startpage (privacy search) and Mojeek (own index) when it does not answer. Engines the library does not
# know are never named: it then asks several engines at once ("mullvad_brave" was removed from it, MSI §43).
WEB_SEARCH_ENGINES = [("duckduckgo", "duckduckgo.com"), ("startpage", "startpage.com"), ("mojeek", "mojeek.com")]
WIKIPEDIA_AGENT = "StarkLLM/2.6 (https://starkllm.com; local document assistant)"
_SEARCH_REGIONS = {"German": "de-de", "Spanish": "es-es", "French": "fr-fr", "Italian": "it-it", "Turkish": "tr-tr",
                   "Portuguese": "pt-pt", "Dutch": "nl-nl", "Polish": "pl-pl", "Russian": "ru-ru"}


def search_regions(language):
    """the results of the question's language first, then without a region (English: only the library's default)"""
    r = _SEARCH_REGIONS.get(language or "")
    return [r, "wt-wt"] if r else ["us-en", "uk-en"]


_QUESTION_WORDS = set("""
what which who whom whose when where why how is are was were do does did can could should would will the a an of in on at
to for from by with about and or me my i you your it its this that there current currently today now please tell
was wer wie wo wann warum welche welcher welches ist sind war waren der die das den dem des ein eine einer einen in im
am an auf aus bei mit von zu zum zur und oder ich mir mein du dein es gibt hoch viel viele aktuell aktuelle aktuellen
heute derzeit bitte sag sagen
que quel quelle quels quelles qui quoi quand où comment pourquoi est sont le la les un une des du de en au aux et ou je
me mon il elle actuel actuelle aujourd'hui
qué cuál cuáles quién cuándo dónde cómo por es son el la los las un una del de en y o yo mi actual hoy
che quale quali chi quando dove come perché è sono il lo la gli le un una del della di in e o io mio attuale oggi
ne nedir nasıl nerede ne zaman kim hangi bir ve veya bu şu güncel bugün
o a os as um uma do da de em e ou eu meu qual quais quem quando onde como atual hoje
wat welke wie wanneer waar waarom hoe is zijn de het een van in en of ik mijn huidige vandaag
""".split())


def wiki_keywords(query: str) -> str:
    """the words of a question that Wikipedia's search can match (no question words, articles or marks)"""
    words = re.findall(r"[\w'’-]+", query or "")
    kept = [w for w in words if w.lower() not in _QUESTION_WORDS]
    return " ".join(kept or words)[:300]


def wikipedia_search(query: str, lang: str, get=None) -> list:
    """Wikipedia's public search API (no account, no key, an official interface for programs): the intros of the
    three best articles, as web results. The last resort when no search engine answers."""
    lang = lang if re.fullmatch(r"[a-z]{2,3}", lang or "") else "en"
    host = f"{lang}.wikipedia.org"
    params = {"action": "query", "generator": "search", "gsrsearch": wiki_keywords(query), "gsrlimit": 3, "prop": "extracts|info",
              "exintro": 1, "explaintext": 1, "exsentences": 8, "inprop": "url", "format": "json", "formatversion": 2}
    get = get or (lambda url, **kw: netguard.get(url, feature="web_search",
                                                 purpose="Web search the user switched on for this question", **kw))
    resp = get(f"https://{host}/w/api.php", params=params, headers={"User-Agent": WIKIPEDIA_AGENT}, timeout=15)
    resp.raise_for_status()
    pages = sorted(((resp.json().get("query") or {}).get("pages") or []), key=lambda p: p.get("index", 99))
    return [{"title": p.get("title", "Wikipedia"), "href": p.get("fullurl") or f"https://{host}/wiki/{p.get('title', '')}",
             "body": (p.get("extract") or "")[:1500]} for p in pages if (p.get("extract") or "").strip()]


def search_query(message: str) -> str:
    """the question as a search query: one line, without the marks that some engines read as part of a word"""
    q = re.sub(r"[¿¡«»“”„]", " ", str(message or ""))
    return re.sub(r"\s+", " ", q).strip()[:400]
