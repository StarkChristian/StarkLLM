"""How much a request may bring. Without a session nothing large is read or written to disk at all; with one, every route has a
limit. Uploads have their own rules on top (documents.py, recordings.py ...)."""
import re

from fastapi.responses import JSONResponse
import jwt
from jwt import PyJWTError

from app.core.config import settings

MB = 1024 * 1024
NO_SESSION = 1 * MB
OTHER_PROGRAMS = 4 * MB                  # /v1 and /mcp: their access keys are checked in the route
NORMAL = 32 * MB                         # JSON, a part of a recording
ANY = None                               # a backup: as large as it is
ROUTES = (
    (re.compile(r"/api/v1/system/(restore|backup/restore|backup/verify)/?"), ANY),
    (re.compile(r"/api/v1/documents/\d+/upload/?"), 502 * MB),           # recordings.MAX_BYTES and the form around it
    # the photos of one letter (api/document_pages.py): as much as the phone link lets through (desktop/phonelink.js
    # MAX_UPLOAD), so the route itself answers too_large with the page it concerns (page_pdf.MAX_TOTAL_BYTES); the
    # pictures wait on the disk until they are read, one at a time and each at most page_pdf.MAX_PAGE_BYTES
    (re.compile(r"/api/v1/documents/\d+/upload-pages/?"), 110 * MB),
    (re.compile(r"/api/v1/voice/transcribe/?"), 502 * MB),
    (re.compile(r"/(v1|mcp)(/.*)?"), OTHER_PROGRAMS),
)


def _has_session(authorization: str) -> bool:
    """A session this engine signed that has not run out (the route checks the account; here only who may send much)."""
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer":
        return False
    try:
        jwt.decode(token.strip(), settings.SECRET_KEY, algorithms=["HS256"])
        return True
    except PyJWTError:
        return False


def limit_for(path: str, authorization: str):
    limit = next((n for r, n in ROUTES if r.fullmatch(path)), NORMAL)
    if limit == OTHER_PROGRAMS or _has_session(authorization):
        return limit
    return NO_SESSION


class TooLarge(Exception):
    pass


class BodyLimit:
    """ASGI: counts what comes in, whatever the request says about its length."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in ("GET", "HEAD", "OPTIONS"):
            return await self.app(scope, receive, send)
        headers = {k: v for k, v in scope["headers"] if k in (b"authorization", b"content-length")}
        limit = limit_for(scope["path"], headers.get(b"authorization", b"").decode("latin-1"))
        if limit is ANY:
            return await self.app(scope, receive, send)
        too_large = JSONResponse({"detail": "The request is too large."}, status_code=413)
        length = headers.get(b"content-length", b"")
        if length.isdigit() and int(length) > limit:
            return await too_large(scope, receive, send)
        got, over, answered = 0, False, False

        async def counted():
            nonlocal got, over
            message = await receive()
            if message["type"] == "http.request":
                got += len(message.get("body", b""))
                if got > limit:
                    over = True
                    raise TooLarge()
            return message

        async def answer(message):                       # whatever the route made of the broken-off body: 413
            nonlocal answered
            if not over:
                answered = answered or message["type"] == "http.response.start"
                await send(message)

        try:
            await self.app(scope, counted, answer)
        except Exception:
            if not over:
                raise
        if over and not answered:
            await too_large(scope, receive, send)
