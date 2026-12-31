"""The last stage of the answer moved from api/chat.py to api/chat_call.py (split plan for 2.11, step 6): chat() still
calls the same functions, and the old imports give them."""
import inspect
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import chat, chat_call  # noqa: E402


def test_the_old_imports_give_the_moved_functions():
    for name in ("_call_prepare", "_call_streamed", "_call_json", "_post_json"):
        assert getattr(chat, name) is getattr(chat_call, name), name


def test_chat_still_runs_the_call_stage():
    source = inspect.getsource(chat.chat)
    assert "_call_prepare" in source and "_call_streamed(ct)" in source and "_call_json(ct)" in source


def test_the_moved_module_does_not_import_chat():
    assert "app.api.chat import" not in inspect.getsource(chat_call).replace("app.api.chat_", "")
