"""The gather stage of the answer moved from api/chat.py to api/chat_gather.py (split plan for 2.11, step 8): chat()
still runs the same functions, the old imports give them, and a replaced _dates_section reaches the stage."""
import inspect
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import chat, chat_gather  # noqa: E402
from chat_code import patch_chat  # noqa: E402


def test_the_old_imports_give_the_moved_functions():
    for name in ("_gather_chat", "_gather_turn", "_gather_documents"):
        assert getattr(chat, name) is getattr(chat_gather, name), name


def test_chat_still_runs_the_gather_stage():
    source = inspect.getsource(chat.chat)
    assert all(name in source for name in ("_gather_chat", "_gather_turn", "_gather_documents"))


def test_a_replaced_dates_section_reaches_the_gather_stage(monkeypatch):
    patch_chat(monkeypatch, "_dates_section", lambda *a, **k: ("replaced", []))
    assert chat_gather._dates_section() == ("replaced", [])


def test_the_moved_module_does_not_import_chat():
    assert "app.api.chat import" not in inspect.getsource(chat_gather).replace("app.api.chat_", "")
