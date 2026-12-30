"""A web page the user wants to read in the chat (docs/open-website-from-chat.md): "Was steht auf example.com?".

Nothing here opens a page by itself. The page of the app recognises the address and the wish
(frontend/src/utils/openSite.js) and shows a button; only its click asks the engine to read the page (read), or hands
over the text of the page that StarkLLM's own browser window shows. The text then goes with the question as
ChatRequest.page and stands in the prompt where the web results stand.
"""
import html as entities
import re
from typing import Iterable, Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field, model_validator

from app.core import netguard
from app.services import document_checks, scam_contacts, untrusted

MAX_TEXT = 60_000        # of a page, as it comes with the question
IN_PROMPT = 6_000        # of it in the prompt
IN_PROMPT_CJK = 3_000    # Chinese and Japanese: about one token per character
PARAGRAPH = 500
_CJK = re.compile("[\u3040-\u30ff\u3400-\u9fff]")


class PageProblem(Exception):
    """The page cannot be read; code: "address", "unreachable", "no_text"."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class Page(BaseModel):
    url: str = Field(..., max_length=2000, pattern=r"^https?://\S+$")
    title: str = Field("", max_length=300)
    text: str = Field(..., min_length=1, max_length=MAX_TEXT)


class WithPage(BaseModel):
    """What a chat question may carry about web pages."""
    page: Optional[Page] = None
    # this client shows a button for "open <address>" (not the phone apps): the model may tell the user about it
    opens_pages: bool = False

    @model_validator(mode="after")
    def _page_is_the_web_source(self):
        if self.page is not None:
            self.use_web_search = True  # the page takes the place of the results; no search is made (context)
        return self


def host_of(url: str) -> str:
    """The host of a web address on the internet, in lower case; "" for anything else (this PC, the home network, an
    address with a user name in front, which shows one site and leads to another)."""
    try:
        parts = urlparse((url or "").strip())
        host = (parts.hostname or "").lower().rstrip(".")
        if parts.scheme not in ("http", "https") or parts.username is not None or "." not in host:
            return ""
    except ValueError:
        return ""
    return host if netguard.classify(host) == "internet" else ""


def read(url: str) -> Page:
    """The text of the page at url, read now. Raises PageProblem, or netguard.OfflineBlocked while offline."""
    host = host_of(url)
    if not host:
        raise PageProblem("address")
    try:
        got = netguard.fetch(url.strip(), feature="web_import", purpose="Web page the user asked to read in the chat",
                             headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) StarkLLM-Reader/1.0"},
                             timeout=20)
    except netguard.OfflineBlocked:
        raise
    except netguard.FetchLimit as e:
        # fetch connects only to addresses of the internet, also when a name or a redirect leads elsewhere
        raise PageProblem("address" if str(e) == netguard.NOT_ON_THE_INTERNET else "unreachable") from e
    except Exception as e:
        raise PageProblem("unreachable") from e
    return from_html(got.url, got.content, host)


def from_html(url: str, content: bytes, host: str = "") -> Page:
    from app.services.rag_service import HTMLTextExtractor
    if b"\x00" in content[:2000] or content[:5] == b"%PDF-":
        raise PageProblem("no_text")  # a picture, a program, a PDF: the browser can show it
    named = re.search(rb"charset=[\"']?([A-Za-z0-9_-]+)", content[:3000])
    try:
        html = content.decode(named.group(1).decode() if named else "utf-8", errors="replace")
    except LookupError:
        html = content.decode("utf-8", errors="replace")
    title = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    extractor = HTMLTextExtractor()
    extractor.feed(html)
    text = extractor.get_data().strip()
    if len(text) < 30:
        raise PageProblem("no_text")  # a page that builds itself with scripts: only a browser window shows it
    name = " ".join(entities.unescape(title.group(1)).split())[:300] if title else ""
    return Page(url=url, title=name or host, text=text[:MAX_TEXT])


def _pieces(text: str) -> list:
    """The text in pieces of about a paragraph, cut at sentence ends."""
    out, now = [], ""
    for part in re.split(r"(?<=[.!?\u3002\uff01\uff1f\u061f])\s+|\n+", text):
        while len(part) > PARAGRAPH:
            out, now, part = out + ([now] if now else []) + [part[:PARAGRAPH]], "", part[PARAGRAPH:]
        if now and len(now) + len(part) > PARAGRAPH:
            out, now = out + [now], ""
        now = f"{now} {part}".strip()
    return out + ([now] if now else [])


def excerpt(text: str, question: str) -> str:
    """The text for the prompt: whole when it fits; of a long page its beginning and, in the order of the page, the
    pieces that share the most words with the question."""
    room = IN_PROMPT_CJK if len(_CJK.findall(text[:2000])) > 400 else IN_PROMPT
    if len(text) <= room:
        return text
    pieces = _pieces(text)
    words = {w for w in re.findall(r"\w{4,}", question.lower())}
    chosen, used = set(), 0
    for k in range(len(pieces)):  # the beginning: a third of the room
        if used + len(pieces[k]) > room // 3:
            break
        chosen.add(k)
        used += len(pieces[k])
    by_words = sorted(range(len(pieces)), key=lambda k: (-sum(w in pieces[k].lower() for w in words), k))
    for k in by_words:
        if k not in chosen and used + len(pieces[k]) <= room:
            chosen.add(k)
            used += len(pieces[k])
    return "\n".join(pieces[k] for k in sorted(chosen)) + "\n[The page is longer; this is a part of it.]"


def context(page: Page, question: str):
    """(sources, addresses, context) like the web search of the chat, from this one page."""
    title = untrusted.sanitize_passage(page.title or host_of(page.url) or page.url)
    if untrusted.addressed_to_ai(f"{title}\n{page.text}"):
        return [], [], f"[Web page {host_of(page.url)}] The text of this page speaks to AI assistants and was left out. Tell the user."
    text = untrusted.sanitize_passage(excerpt(page.text, question))
    return [title], [page.url], (f"[Source 1: {title}]\nURL: {page.url}\nThe user asked StarkLLM to read this page. "
                                 f"Its text:\n{text}")


def for_answer(req):
    """The web part of an answer without a search: the page of the question, or nothing (also while offline, where the
    chat has switched use_web_search off)."""
    return context(req.page, req.message) if req.page is not None and req.use_web_search else ([], [], "")


def failure(ct) -> str:
    """Why the web search of this answer gave nothing, for the page of the app ("X-Web-Failed"): "blocked_by_check",
    "no_results", "unreachable"; "" when it gave something or was not made."""
    if not ct.req.use_web_search or ct.req.page is not None or ct.web_context:
        return ""
    reason = ct.web_failed[0]
    return reason if isinstance(reason, str) and reason else "unreachable" if reason else "no_results"


_FACT = """
WEB PAGES: StarkLLM can open a web page for the user. The user writes "open" and the address, and a button opens it. You
yourself have not seen the page the user names, unless its text stands above. Never say that you have no internet access or
that a page cannot be opened; say in one sentence that the user can write for example "{open} {site}", and answer what you can.
"""
_OPEN = {"de": "\u00d6ffne", "fr": "Ouvre", "es": "Abre", "it": "Apri", "pt": "Abra", "ru": "\u041e\u0442\u043a\u0440\u043e\u0439\u0442\u0435", "uk": "Відкрийте", "tr": "A\u00e7", "zh": "\u6253\u5f00", "ja": "\u958b\u3044\u3066", "hi": "खोलें", "id": "Buka",
         "ar": "\u0627\u0641\u062a\u062d", "fa": "\u0628\u0627\u0632 \u06a9\u0646"}


def prompt_fact(req, language: Optional[str] = None) -> str:
    """What the model is told when the question names a web address and this app can open pages."""
    if not req.opens_pages or req.page is not None or netguard.is_offline():
        return ""
    sites = [c[4:] for c in scam_contacts.contacts(req.message) if c.startswith("web:")]
    if not sites or document_checks.scam_signs(req.message):
        return ""
    return _FACT.format(open=_OPEN.get((language or "en").split("-")[0], "Open"), site=sites[0])


def suspicious(url: str, message: str, letters: Iterable[dict], earlier: Iterable[str] = ()) -> Optional[str]:
    """The reason not to offer this address: the name of the letter marked as a scam that has it, "" when the question
    itself or an earlier message of the chat looks like a scam with it; None when nothing speaks against it."""
    host = host_of(url)

    def names(text: str) -> bool:
        return scam_contacts._bad("web", host, {c for c in scam_contacts.contacts(text) if c.startswith("web:")})

    if document_checks.scam_signs(message):
        return ""
    for letter in letters:
        if names(letter.get("text") or ""):
            return letter.get("file") or ""
    for text in earlier:
        if names(text) and sum(s["weight"] for s in document_checks.scam_signs(text)) >= document_checks.SCAM_THRESHOLD:
            return ""
    return None
