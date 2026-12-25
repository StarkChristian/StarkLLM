"""The Model Hub saves only the chat model (default_model); the account's other answer settings stay as they are.
Settings sends all four values, and a value sent as null is still cleared."""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.auth import UpdateGenerationSettingsRequest, update_generation_settings


class _Db:
    def commit(self):
        pass

    def refresh(self, _):
        pass


def _user():
    return SimpleNamespace(default_model="llama3.1:latest", temperature=0.3, top_p=0.5, max_tokens=900)


def test_only_the_model_is_saved_when_only_the_model_is_sent():
    user = _user()
    update_generation_settings(UpdateGenerationSettingsRequest(default_model="qwen3:8b"), user, _Db())
    assert user.default_model == "qwen3:8b"
    assert (user.temperature, user.top_p, user.max_tokens) == (0.3, 0.5, 900)


def test_all_four_values_are_saved_as_before_and_null_clears():
    user = _user()
    req = UpdateGenerationSettingsRequest.model_validate(
        {"default_model": "gemma3:4b", "temperature": 0.9, "top_p": 0.8, "max_tokens": None})
    update_generation_settings(req, user, _Db())
    assert (user.default_model, user.temperature, user.top_p, user.max_tokens) == ("gemma3:4b", 0.9, 0.8, None)
