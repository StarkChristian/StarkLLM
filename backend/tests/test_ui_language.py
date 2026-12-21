"""The interface language the user chose is kept by the engine too (data/ui_language.json), so the page finds it again
when its own storage is empty (the address of the app changed). Only a signed-in user reads or writes it."""
import os
import sys

import pytest
from fastapi import HTTPException

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.api.auth import get_current_user  # noqa: E402
from app.api.ui_language import Choice, get_ui_language, put_ui_language, router  # noqa: E402
from app.core import ui_language  # noqa: E402


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(ui_language, "DATA_DIR", str(tmp_path))
    return tmp_path


def test_no_choice_yet(store):
    assert get_ui_language(current_user=None) == {"language": None}


def test_a_choice_is_kept_and_read_again(store):
    assert put_ui_language(Choice(language="fa"), current_user=None) == {"language": "fa"}
    assert (store / "ui_language.json").exists()
    assert get_ui_language(current_user=None) == {"language": "fa"}
    put_ui_language(Choice(language="pt-BR"), current_user=None)
    assert ui_language.saved() == "pt-BR"


@pytest.mark.parametrize("bad", ["", "x", "../../etc", "de;rm", "DE", "a" * 12, "de\n"])
def test_what_is_not_a_language_code_is_refused(store, bad):
    with pytest.raises(HTTPException) as e:
        put_ui_language(Choice(language=bad), current_user=None)
    assert e.value.status_code == 422
    assert ui_language.saved() is None


def test_a_broken_file_means_no_choice(store):
    (store / "ui_language.json").write_text("{not json", encoding="utf-8")
    assert ui_language.saved() is None
    (store / "ui_language.json").write_text('{"language": "<script>"}', encoding="utf-8")
    assert ui_language.saved() is None
    (store / "ui_language.json").write_text('["de"]', encoding="utf-8")
    assert ui_language.saved() is None


def test_both_routes_exist_and_need_a_signed_in_user():
    assert sorted(m for r in router.routes for m in r.methods) == ["GET", "PUT"]
    for r in router.routes:
        assert get_current_user in [d.call for d in r.dependant.dependencies]
    with open(os.path.join(os.path.dirname(__file__), "..", "app", "api", "__init__.py"), encoding="utf-8") as f:
        assert 'include_router(ui_language.router, prefix="/system/ui-language"' in f.read()
