"""The routes of chat sessions and messages moved from api/chat.py to api/chat_sessions.py (split plan for 2.11, step 1):
same paths and methods, served once, right after the answer routes, and the old imports still work."""
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

import inspect  # noqa: E402

import app.api as api_package  # noqa: E402
from app.api import chat, chat_sessions  # noqa: E402
from app.core.config import settings  # noqa: E402

MOVED = {
    ("/chat/session/{chat_id}/summarize", "POST"), ("/chat/summarize/{workspace_id}", "POST"),
    ("/chat/sessions/{workspace_id}", "GET"), ("/chat/sessions/{workspace_id}", "POST"),
    ("/chat/session/{chat_id}", "GET"), ("/chat/session/{chat_id}", "DELETE"), ("/chat/session/{chat_id}", "PATCH"),
    ("/chat/session/{chat_id}/pin", "PATCH"), ("/chat/truncate", "POST"), ("/chat/message", "POST"),
    ("/chat/messages/{chat_id}", "GET"), ("/chat/message/{message_id}/feedback", "PATCH"),
    ("/chat/message/{message_id}/content", "PATCH"),
}


def _included():
    """The routers api/__init__.py includes, in order (read from its source: how FastAPI keeps included routers
    differs between versions)."""
    lines = inspect.getsource(api_package).splitlines()
    return [line.split("include_router(")[1].split(",")[0] for line in lines if "include_router(" in line]


def test_every_moved_route_is_served_once():
    from app.main import app
    of_sessions = [(r.path, m) for r in chat_sessions.router.routes for m in r.methods]
    paths = app.openapi()["paths"]
    for path, method in MOVED:
        assert of_sessions.count((path.removeprefix("/chat"), method)) == 1, (path, method)
        assert method.lower() in paths.get(settings.API_V1_STR + path, {}), (path, method)


def test_the_moved_routes_come_right_after_the_answer_routes():
    included = _included()
    assert included[included.index("chat.router") + 1] == "chat_sessions.router"


def test_no_route_is_in_both_routers():
    of_chat = {(r.path, m) for r in chat.router.routes for m in r.methods}
    of_sessions = {(r.path, m) for r in chat_sessions.router.routes for m in r.methods}
    assert not of_chat & of_sessions


def test_the_old_imports_still_work():
    from app.api.chat import TruncateRequest, get_session, list_chats
    assert TruncateRequest is chat_sessions.TruncateRequest
    assert get_session is chat_sessions.get_session and list_chats is chat_sessions.list_chats
