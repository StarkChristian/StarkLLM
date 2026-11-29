"""Settings > Document search: only the PC owner may download the reranker, and the page knows it beforehand
(2.7.0 rc1 test, report section 50: a non-admin account got a download button that answered 403 and showed nothing)."""
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from app.api import reranker as api


@pytest.fixture
def owner_is_one(monkeypatch):
    monkeypatch.setattr(api, "is_admin", lambda user, db: user.id == 1)
    monkeypatch.setattr(api.reranker, "status", lambda: {"installed": False, "download": {"state": "idle"}})
    monkeypatch.setattr(api.netguard, "is_offline", lambda: False)


def test_the_status_says_whether_this_account_may_download(owner_is_one):
    assert api.get_status(current_user=SimpleNamespace(id=1), db=None)["can_manage"] is True
    assert api.get_status(current_user=SimpleNamespace(id=2), db=None)["can_manage"] is False


def test_another_account_gets_a_reason_that_fits_the_reranker(owner_is_one):
    with pytest.raises(HTTPException) as e:
        api.require_owner(current_user=SimpleNamespace(id=2), db=None)
    assert e.value.status_code == 403
    assert "reranker" in e.value.detail and "backup" not in e.value.detail
    assert api.require_owner(current_user=SimpleNamespace(id=1), db=None).id == 1
