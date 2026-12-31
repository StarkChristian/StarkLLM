"""The retrieve stage of the answer moved from api/chat.py to api/chat_retrieve.py (split plan for 2.11, step 9): chat()
still runs the same functions, the old imports give them, and every name the tests replace reaches the stage."""
import inspect
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import chat, chat_retrieve  # noqa: E402
from chat_code import patch_chat  # noqa: E402

REPLACED_BY_TESTS = ("_with_neighbours", "_mark_replaced", "_document_heads", "_flagged_letters", "DDGS",
                     "wikipedia_search")


def test_the_old_imports_give_the_moved_functions():
    for name in ("_retrieve_documents", "_retrieve_web", "_retrieve", "_retrieve_checks", "DDGS"):
        assert getattr(chat, name) is getattr(chat_retrieve, name), name


def test_chat_still_runs_the_retrieve_stage():
    source = inspect.getsource(chat.chat)
    assert "_retrieve," in source and "_retrieve_checks" in source


def test_every_name_the_tests_replace_reaches_the_stage(monkeypatch):
    for name in REPLACED_BY_TESTS:
        marker = object()
        patch_chat(monkeypatch, name, marker)
        assert getattr(chat_retrieve, name) is marker, name


def test_the_moved_module_does_not_import_chat():
    assert "app.api.chat import" not in inspect.getsource(chat_retrieve).replace("app.api.chat_", "")
