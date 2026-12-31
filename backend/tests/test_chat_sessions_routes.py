"""The routes of chat sessions and messages moved from api/chat.py to api/chat_sessions.py (split plan for 2.11, step 1):
same paths and methods, served once, right after the answer routes, and the old imports still work."""
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import api_router, chat, chat_sessions  # noqa: E402

MOVED = {
    ("/chat/session/{chat_id}/summarize", "POST"), ("/chat/summarize/{workspace_id}", "POST"),
    ("/chat/sessions/{workspace_id}", "GET"), ("/chat/sessions/{workspace_id}", "POST"),
    ("/chat/session/{chat_id}", "GET"), ("/chat/session/{chat_id}", "DELETE"), ("/chat/session/{chat_id}", "PATCH"),
    ("/chat/session/{chat_id}/pin", "PATCH"), ("/chat/truncate", "POST"), ("/chat/message", "POST"),
    ("/chat/messages/{chat_id}", "GET"), ("/chat/message/{message_id}/feedback", "PATCH"),
    ("/chat/message/{message_id}/content", "PATCH"),
}


def _served():
    return [(route.path, method) for route in api_router.routes for method in sorted(getattr(route, "methods", None) or [])]


def test_every_moved_route_is_served_once():
    served = _served()
    for path_method in MOVED:
        assert served.count(path_method) == 1, path_method


def test_the_moved_routes_come_right_after_the_answer_routes():
    paths = [route.path for route in api_router.routes]
    last_answer = max(i for i, route in enumerate(api_router.routes) if route.endpoint is chat.chat)
    first_session = paths.index("/chat/session/{chat_id}/summarize")
    assert first_session > last_answer
    between = [route for route in api_router.routes[last_answer + 1:first_session]]
    assert all(route.endpoint.__module__ == "app.api.chat" for route in between), "nothing else between them"


def test_no_route_is_in_both_routers():
    of_chat = {(r.path, m) for r in chat.router.routes for m in r.methods}
    of_sessions = {(r.path, m) for r in chat_sessions.router.routes for m in r.methods}
    assert not of_chat & of_sessions


def test_the_old_imports_still_work():
    from app.api.chat import TruncateRequest, get_session, list_chats
    assert TruncateRequest is chat_sessions.TruncateRequest
    assert get_session is chat_sessions.get_session and list_chats is chat_sessions.list_chats
