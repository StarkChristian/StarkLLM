"""The web search of a chat answer: DuckDuckGo first, other engines and Wikipedia when it does not answer
(moved from app/api/chat.py, issue #564)."""
import re
import logging
import time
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

# Why a service gave nothing. A page that asks for a human is never answered or worked around: the service gets no more
# questions for a while, and the user is told (services/web_failed_notice.py).
# UNREACHABLE: no connection, or an answer that is no result page.
BLOCKED, NOTHING, UNREACHABLE = "blocked_by_check", "no_results", "unreachable"
PAUSE_SECONDS = 15 * 60
_CHECK_PAGES = {
    "duckduckgo.com": re.compile(r"anomaly-modal|complete the following challenge", re.I),
    "startpage.com": re.compile(r"Verifying your request|Anubis could not load", re.I),
    "mojeek.com": re.compile(r"<title>\s*Captcha\b.*JavaScript is required", re.I | re.S),
}
_CHECK_STATUS = {"duckduckgo.com": {202}}
_REFUSED = {403, 429}
_paused: dict = {}


def watch(ddgs, backend: str) -> list:
    """The answers (status, page) the search library gets, filled while it searches. It turns every page without results
    into "No results found", so a page that asks for a human looks like an empty search."""
    pages = []
    try:
        for engine in ddgs._get_engines("text", backend):  # kept by the library and used again by its text()
            def request(*a, _real=engine.http_client.request, **kw):
                answer = _real(*a, **kw)
                pages.append((answer.status_code, answer.text))
                return answer
            engine.http_client.request = request
    except Exception as e:
        logger.debug(f"the search library has changed, its answers are not seen: {type(e).__name__}")
    return pages


def why_nothing(host: str, pages: list, error=None) -> str:
    """BLOCKED, NOTHING or UNREACHABLE for a search without results."""
    marks = _CHECK_PAGES.get(host)
    for status, page in pages:
        if status in _CHECK_STATUS.get(host, ()) or (marks and marks.search(page or "")):
            return BLOCKED
    if error is not None and "no results found" not in str(error).lower():
        return UNREACHABLE
    return UNREACHABLE if pages and pages[-1][0] != 200 else NOTHING


def note_failure(host: str, region: str, pages: list, error=None) -> str:
    """Logs why a service gave nothing, never with the question (an error of the library can hold the address with it),
    and pauses a service that asks for a human. Returns the reason."""
    reason = why_nothing(host, pages, error)
    status = f", HTTP {pages[-1][0]}" if pages else ""
    kind = f", {type(error).__name__}" if error is not None and reason == UNREACHABLE else ""
    logger.warning(f"Web search with {host} ({region}) gave nothing: {reason}{status}{kind}")
    if reason == BLOCKED or (pages and pages[-1][0] in _REFUSED):
        _paused[host] = time.monotonic() + PAUSE_SECONDS
    return reason


def is_paused(host: str) -> bool:
    return time.monotonic() < _paused.get(host, float("-inf"))


def overall(reasons: list):
    """What to tell the user when nothing was found: NOTHING when every service searched and found nothing, False when
    only some did (one really searched), else BLOCKED or UNREACHABLE."""
    if NOTHING in reasons:
        return NOTHING if all(r == NOTHING for r in reasons) else False
    return BLOCKED if BLOCKED in reasons else UNREACHABLE


WIKIPEDIA_AGENT = "StarkLLM/2.6 (https://starkllm.com; local document assistant)"
_SEARCH_REGIONS = {"German": "de-de", "Spanish": "es-es", "French": "fr-fr", "Italian": "it-it", "Turkish": "tr-tr",
                   "Portuguese": "pt-pt", "Dutch": "nl-nl", "Polish": "pl-pl", "Russian": "ru-ru",
                   "Arabic": "xa-ar", "Chinese": "cn-zh", "Japanese": "jp-jp"}
WORLDWIDE = "wt-wt"


def search_regions(language):
    """The region of the question's language first, then no region. A language without a region of its own (Persian) and an
    unknown one: no region, never the United States (2.8.1: Persian questions were asked in us-en and uk-en)."""
    if language == "English":
        return ["us-en", "uk-en"]
    r = _SEARCH_REGIONS.get(language or "")
    return [r, WORLDWIDE] if r else [WORLDWIDE]


def region_for(backend: str, region: str) -> str:
    """The region as the library wants it for this service: DuckDuckGo has codes of its own, the others get the part behind
    the hyphen as the language, and "jp" is no language."""
    return "jp-ja" if region == "jp-jp" and backend != "duckduckgo" else region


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
