"""The code of the chat answer, for tests that read its source or replace one of its names.

Today all of it is in api/chat.py. The split plan for 2.11 moves parts of it into modules api/chat_*.py; each move adds its
module to CHAT_MODULES, and these tests follow without a change. A name replaced through patch_chat() is replaced in every
chat module that has it, so the code that reads it in its new module sees the replacement too."""
import importlib
import inspect

CHAT_MODULES = (
    "app.api.chat", "app.api.chat_call", "app.api.chat_extras", "app.api.chat_fit", "app.api.chat_gather",
    "app.api.chat_letters", "app.api.chat_retrieve", "app.api.chat_sessions",
)


def chat_modules():
    return [importlib.import_module(name) for name in CHAT_MODULES]


def chat_source() -> str:
    """The source of every chat module, one after the other."""
    return "\n".join(inspect.getsource(module) for module in chat_modules())


def patch_chat(monkeypatch, name: str, value) -> None:
    """monkeypatch.setattr for a name of the chat, in every chat module that has it."""
    found = [module for module in chat_modules() if hasattr(module, name)]
    assert found, f"no chat module has {name}"
    for module in found:
        monkeypatch.setattr(module, name, value)
