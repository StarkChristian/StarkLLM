"""The fit stage of the answer moved from api/chat.py to api/chat_fit.py (split plan for 2.11, step 7): chat() still
runs the same functions, the old imports give them, and the moved module does not import chat."""
import inspect
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import chat, chat_fit  # noqa: E402


def test_the_old_imports_give_the_moved_functions():
    for name in ("_fit_sections", "_fit_mode", "_fit_tools", "_fit_prompt", "_fit_messages"):
        assert getattr(chat, name) is getattr(chat_fit, name), name


def test_chat_still_runs_the_fit_stage():
    source = inspect.getsource(chat.chat)
    assert all(name in source for name in ("_fit_sections", "_fit_mode", "_fit_tools", "_fit_prompt", "_fit_messages"))


def test_the_moved_module_does_not_import_chat():
    assert "app.api.chat import" not in inspect.getsource(chat_fit).replace("app.api.chat_", "")
