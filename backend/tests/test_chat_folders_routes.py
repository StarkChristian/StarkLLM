"""The chat folder routes moved from api/chat.py to api/chat_folders.py: same paths, same methods, served once."""
from app.api import chat, chat_folders
from app.core.config import settings

MOVED = {
    ("get", "/folders/{workspace_id}"),
    ("post", "/folders/{workspace_id}"),
    ("put", "/folders/{folder_id}"),
    ("delete", "/folders/{folder_id}"),
    ("put", "/session/{chat_id}/move"),
}


def _pairs(router):
    return {(m.lower(), r.path) for r in router.routes for m in getattr(r, "methods", ())}


def test_the_folder_routes_live_in_the_new_module_only():
    assert _pairs(chat_folders.router) == MOVED
    assert not (_pairs(chat.router) & MOVED)


def test_the_app_still_serves_them_under_chat():
    from app.main import app
    paths = app.openapi()["paths"]
    for method, path in MOVED:
        assert method in paths.get(settings.API_V1_STR + "/chat" + path, {}), (method, path)
