"""May StarkLLM use the web for this account? The rows "Search the web" and "Read web pages" of the permissions page
(docs/design/safe-agent.md 5.1). The desktop app keeps them with the other levels and gives them to the engine
(api/privacy.py, PUT /privacy/web-access/desktop); deep research (design #986) asks here before it offers the web.

"allow" only means the web is offered: the search words are still shown to the user before anything is sent.
Whatever the rows say, nothing goes to the web unless the privacy level is "connected"."""
from app.core import netguard
from app.db import models
from app.db.session import SessionLocal

LEVELS = ("never", "ask", "allow")
WHAT = ("search", "read")
DEFAULT = "ask"


def _stored(user_id) -> dict:
    db = SessionLocal()
    try:
        row = db.get(models.WebAccess, user_id) if user_id else None
        return {w: (getattr(row, w) if row is not None and getattr(row, w) in LEVELS else DEFAULT) for w in WHAT}
    finally:
        db.close()


def level(user_id, what: str) -> str:
    """"never", "ask" or "allow" for "search" or "read"; "never" when the privacy level is not "connected"."""
    if what not in WHAT or netguard.level() != "connected":
        return "never"
    try:
        return _stored(user_id)[what]
    except Exception:
        return "never"


def research_web_allowed(user_id) -> str:
    """The stricter of the two rows: research with the web both searches and reads."""
    a, b = level(user_id, "search"), level(user_id, "read")
    return a if LEVELS.index(a) <= LEVELS.index(b) else b


def store(db, user_id: int, search: str, read: str) -> dict:
    """Keep the levels the desktop app sent. The app decided them (a loosening there needs its own dialog)."""
    if search not in LEVELS or read not in LEVELS:
        raise ValueError("unknown level")
    row = db.get(models.WebAccess, user_id)
    if row is None:
        row = models.WebAccess(user_id=user_id)
        db.add(row)
    row.search, row.read = search, read
    db.commit()
    return {"search": search, "read": read}
