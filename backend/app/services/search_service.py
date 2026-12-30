"""Web search with the user's own key of an official search service (docs/search-key.md).

Two services, each through its documented interface for programs: the Brave Search API and the Mojeek Web Search API. Only
the words of the question and the key are sent. What their terms ask for is kept here and in api/chat.py: the results go
to the answer and to the screen once and are never written to the disk (neither with the chat nor in a log).

An error is a SearchError with one of REASONS; it never holds the key, an address or the question.
"""
import html
import logging
import re
from typing import Dict, List, Optional

import requests

from app.core import netguard

FEATURE = "web_search_key"
PURPOSE = "Web search with the user's own key of a search service"
AGENT = "StarkLLM (https://starkllm.com)"
MAX_RESULTS = 5
TIMEOUT = 12
# why it did not work: the service refused the key; nothing is left of what it allows; too many questions at once; it could
# not be reached; anything else
REASONS = ("key", "quota", "busy", "unreachable", "failed")


class SearchError(Exception):
    def __init__(self, reason: str):
        self.reason = reason if reason in REASONS else "failed"
        super().__init__(self.reason)


class _NoKeyInTheLog(logging.Filter):
    """Mojeek takes the key in the address, and the HTTP library writes addresses to its log when that is set to debug."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "api_key=" not in record.getMessage()


logging.getLogger("urllib3.connectionpool").addFilter(_NoKeyInTheLog())


def _text(value) -> str:
    """plain text of a title or a description: no marks around the words found"""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]{0,200}>", "", str(value or "")))).strip()


def _results(rows, body: str) -> List[Dict]:
    found = []
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and str(row.get("url", "")).startswith(("https://", "http://")):
            found.append({"title": _text(row.get("title")) or "Unknown", "href": str(row["url"]), "body": _text(row.get(body))})
    return found[:MAX_RESULTS]


def _ask(url: str, params: Dict, headers: Optional[Dict] = None):
    try:
        return netguard.get(url, feature=FEATURE, purpose=PURPOSE, params=params, timeout=TIMEOUT, allow_redirects=False,
                            headers={"Accept": "application/json", "User-Agent": AGENT, **(headers or {})})
    except netguard.OfflineBlocked:
        raise
    except requests.exceptions.RequestException:
        raise SearchError("unreachable") from None   # its text would hold the address


def _json(resp) -> Dict:
    try:
        data = resp.json()
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


# The languages of the app that Brave's search_lang knows; another language (Indonesian, Persian) is left out: the
# service then finds it itself (tests/test_brave_search_languages.py).
_BRAVE_LANGUAGES = {"en": "en", "de": "de", "es": "es", "fr": "fr", "it": "it", "pt": "pt-br", "ru": "ru", "uk": "uk", "hi": "hi", "tr": "tr", "zh": "zh-hans", "ja": "ja", "ar": "ar"}


def _brave(query: str, language: str, key: str) -> List[Dict]:
    params = {"q": " ".join(query.split()[:75])[:400], "count": MAX_RESULTS, "country": "ALL", "result_filter": "web",
              "text_decorations": "false"}
    if language in _BRAVE_LANGUAGES:
        params["search_lang"] = _BRAVE_LANGUAGES[language]
    resp = _ask("https://api.search.brave.com/res/v1/web/search", params, {"X-Subscription-Token": key})
    data = _json(resp)
    if resp.status_code == 200:
        return _results((data.get("web") or {}).get("results"), "description")
    error = data.get("error")
    code = str(error.get("code", "")) if isinstance(error, dict) else ""
    if code in ("QUOTA_LIMITED", "USAGE_LIMIT_EXCEEDED", "CREDIT_EXHAUSTED") or resp.status_code == 402:
        raise SearchError("quota")
    if resp.status_code == 429:
        raise SearchError("busy")
    if resp.status_code in (401, 403) or code.startswith("SUBSCRIPTION_") or code in ("OPTION_NOT_IN_PLAN", "RESOURCE_NOT_ALLOWED"):
        raise SearchError("key")
    raise SearchError("failed")


def _mojeek(query: str, language: str, key: str) -> List[Dict]:
    params = {"q": query, "api_key": key, "fmt": "json", "t": MAX_RESULTS, "safe": 1}
    if re.fullmatch(r"[a-z]{2}", language):
        params.update(lb=language.upper(), lbb=100)
    resp = _ask("https://api.mojeek.com/search", params)
    data = _json(resp).get("response")
    data = data if isinstance(data, dict) else {}
    status = str(data.get("status", ""))
    if resp.status_code == 200 and status == "OK":
        return _results(data.get("results"), "desc")
    if re.search(r"limit|quota|credit", status, re.I) or resp.status_code == 402:
        raise SearchError("quota")
    if resp.status_code == 429:
        raise SearchError("busy")
    if resp.status_code in (401, 403) or re.search(r"key|auth|access|account|denied", status, re.I):
        raise SearchError("key")
    raise SearchError("failed")


SERVICES = {"brave": _brave, "mojeek": _mojeek}


def search(service: str, key: str, query: str, language: Optional[str] = None) -> List[Dict]:
    """Up to MAX_RESULTS results [{title, href, body}] of this service for one question. Raises SearchError, or
    netguard.OfflineBlocked while the privacy switch is not on Connected."""
    return SERVICES[service](query, (language or "").lower(), key)
