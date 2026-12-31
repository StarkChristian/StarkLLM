"""The routes around an answer moved from api/chat.py to api/chat_extras.py (split plan for 2.11, step 2): same paths
and methods, served once, right before the answer route as before, and the old imports and patches still work."""
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import api_router, chat, chat_extras  # noqa: E402
from chat_code import patch_chat  # noqa: E402

MOVED = [
    ("/chat/web-task", "POST"), ("/chat/export/docx", "POST"), ("/chat/image", "POST"),
    ("/chat/session/{chat_id}/keep-answer", "POST"), ("/chat/save-partial", "POST"), ("/chat/stop", "POST"),
]


def test_every_moved_route_is_served_once_and_in_the_old_order():
    served = [(route.path, method) for route in api_router.routes for method in sorted(getattr(route, "methods", None) or [])]
    for path_method in MOVED:
        assert served.count(path_method) == 1, path_method
    places = [served.index(path_method) for path_method in MOVED]
    assert places == sorted(places)
    assert served.index(("/chat/", "POST")) > places[-1], "the answer route comes after them, as before"


def test_no_route_is_in_both_routers():
    of_chat = {(r.path, m) for r in chat.router.routes for m in r.methods}
    of_extras = {(r.path, m) for r in chat_extras.router.routes for m in r.methods}
    assert not of_chat & of_extras


def test_the_old_imports_and_patches_still_work(monkeypatch):
    from app.api.chat import SavePartialRequest, image_question
    assert SavePartialRequest is chat_extras.SavePartialRequest and image_question is chat_extras.image_question
    patch_chat(monkeypatch, "_ollama_show", lambda model: {"replaced": model})
    assert chat_extras._ollama_show("m") == {"replaced": "m"}
