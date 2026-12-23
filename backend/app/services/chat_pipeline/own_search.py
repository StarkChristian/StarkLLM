"""The web search of an answer with the user's own key (docs/search-key.md), and the web part of the answer's headers.

The terms of the search services allow showing the pages found, not keeping them: they go to the page with the answer and
are left out of what is saved with the chat.
"""
import json
import logging
import urllib.parse
from typing import List, Optional

from app.services import search_keys, search_service

logger = logging.getLogger("app.api.chat")


def first(ct, query: str, language: Optional[str]) -> Optional[List[dict]]:
    """The results of the service the account has a key for, or None: no key, or the service did not answer, and the
    usual web search comes next. ct.own_search says which one was asked and why it did not work."""
    service, key = search_keys.of(ct.current_user.id)
    if not service:
        return None
    ct.own_search = {"service": service}
    try:
        return search_service.search(service, key, query, language)
    except search_service.SearchError as e:
        logger.warning("Web search with the user's own key did not work (%s: %s); the usual web search is used", service, e.reason)
        ct.own_search["reason"] = e.reason
        return None


def used(ct) -> Optional[dict]:
    """{"service", "reason", "found"} when a service was asked with the user's key, else None."""
    own = getattr(ct, "own_search", None)
    return {"service": own["service"], "reason": own.get("reason", ""), "found": 0 if own.get("reason") else len(ct.web_sources)} if own else None


def pages(ct) -> List[dict]:
    return [{"title": t, "url": (ct.web_source_urls[i] if i < len(ct.web_source_urls) else "")} for i, t in enumerate(ct.web_sources)]


def saved(ct) -> dict:
    """The web part of the sources saved with the answer: never the pages of a service asked with the user's key."""
    own = used(ct)
    return {"web": pages(ct) if not own or own["reason"] else [], **({"web_service": own} if own else {})}


def headers(ct) -> dict:
    quote, own = urllib.parse.quote, used(ct)
    return {"X-Web-Sources": quote(",".join(ct.web_sources)), "X-Web-Sources-Urls": quote(",".join(ct.web_source_urls)),
            "X-Web-Sources-Json": quote(json.dumps(pages(ct))), **({"X-Web-Service": quote(json.dumps(own))} if own else {})}
