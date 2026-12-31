"""The two pieces of the answer that read the inbox's letters moved from api/chat.py to api/chat_letters.py (split plan
for 2.11, step 4): the old imports give the same functions, and a replacement through patch_chat reaches the answer."""
import os

os.environ.setdefault("SECRET_KEY", "tests-" + "0" * 58)

from app.api import chat, chat_letters, web_pages  # noqa: E402
from chat_code import patch_chat  # noqa: E402


def test_the_old_imports_give_the_moved_functions():
    assert chat._dates_section is chat_letters._dates_section
    assert chat._flagged_letters is chat_letters._flagged_letters
    assert web_pages._flagged_letters is chat_letters._flagged_letters


def test_a_replacement_reaches_the_module_the_answer_reads(monkeypatch):
    patch_chat(monkeypatch, "_flagged_letters", lambda *a, **k: ["replaced"])
    assert chat._flagged_letters() == ["replaced"] and chat_letters._flagged_letters() == ["replaced"]
