"""Memory steps 3 and 4: the end-of-chat card with "Replace the old one?", suggestions only with "Use memory" on, a few
facts for all workspaces, facts that were replaced ("Earlier"), and "Still true?". Consent stays one click each: nothing
is deleted or overwritten on its own."""
import json
import urllib.parse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.db import models
from app.db.session import SessionLocal
from app.services import memory_extras
from app.services import memory_service as ms
from app.services.memory_service import memory_service
from tests.test_memory_safety import api, chat_env, embed, store  # noqa: F401  (the fixtures)

APP = Path(__file__).resolve().parents[1] / "app"
OLD = "I live in Graz, Hauptplatz 1."
NEW = "I moved to Vienna, Ringstrasse 5."


def _url(u, tail=""):
    return f"/api/v1/chat/memory/{u['ws']}{tail}"


def _put(store, id_, text, vec, ws, **meta):
    base = {"workspace_id": ws, "status": "active", "origin": "user", "created_at": "2026-12-01T10:00:00+00:00", "pinned": False}
    vec = list(vec) + [0.0] * (32 - len(vec))                 # the test embedding has 32 dimensions
    store.coll.add(ids=[id_], documents=[text], embeddings=[vec], metadatas=[{**base, **meta}])


def _suggest(store, api, id_, text, vec, **meta):
    _put(store, id_, text, vec, api.me["ws"], status="suggested", origin="suggestion", chat_id=api.me["chat"], **meta)


def _card(api, who="me", chat=None):
    u = getattr(api, who)
    r = api.client.post(_url(u, f"/card/{chat or u['chat']}"), headers=u["headers"])
    assert r.status_code == 200, r.text
    return r.json()


def _switch(api, **changes):
    r = api.client.put(_url(api.me, "/settings"), headers=api.me["headers"], json=changes)
    assert r.status_code == 200, r.text


def _user_id(api, who="me"):
    db = SessionLocal()
    try:
        return db.query(models.User.id).filter(models.User.username == getattr(api, who)["name"]).scalar()
    finally:
        db.close()


def _second_workspace(api):
    db = SessionLocal()
    try:
        ws = models.Workspace(name="Second", user_id=_user_id(api))
        db.add(ws)
        db.commit()
        return ws.id
    finally:
        db.close()


# ------------------------------------------------------------------------------------------------ step 3: no suggestions when off
def test_no_suggestions_are_made_when_memory_is_off(api, store, monkeypatch):
    asked = []
    monkeypatch.setattr(memory_service, "_extract_facts", lambda text, language=None, model=None: asked.append(text) or ["The user plays chess"])
    owner = (_user_id(api), api.me["ws"])
    _switch(api, memory=False)
    assert memory_service.suggest_from_conversation([("user", "I play chess every day")], api.me["ws"], api.me["chat"], owner=owner) == 0
    assert asked == [] and memory_service.get_suggestions(api.me["ws"]) == []     # not even the model was asked
    _switch(api, memory=True)
    assert memory_service.suggest_from_conversation([("user", "I play chess every day")], api.me["ws"], api.me["chat"], owner=owner) == 1
    assert len(asked) == 1


def test_the_chat_passes_the_owner_so_the_switch_is_checked_at_the_source():
    src = (APP / "api" / "chat.py").read_text(encoding="utf-8")
    assert src.count("memory_service.suggest_from_conversation") == 2 and src.count("owner=(current_user.id") == 2


# ------------------------------------------------------------------------------------------------ step 3: the card
def test_the_card_lists_the_suggestions_of_the_chat_once_and_never_when_empty(api, store):
    assert _card(api) == {"items": [], "total": 0}                                  # nothing: no card
    _suggest(store, api, "s1", "The user plays chess", [0, 1, 0])
    card = _card(api)
    assert [i["content"] for i in card["items"]] == ["The user plays chess"] and card["items"][0]["similar"] is None
    assert _card(api) == {"items": [], "total": 0}                                  # once per chat
    # the suggestion itself is still there for the panel: nothing was kept or dropped by showing the card
    assert [s["id"] for s in memory_service.get_suggestions(api.me["ws"])] == ["s1"]


def test_the_card_stays_away_with_memory_off_and_for_other_accounts_chats(api, store):
    _suggest(store, api, "s1", "The user plays chess", [0, 1, 0])
    _switch(api, memory=False)
    assert _card(api)["items"] == []
    _switch(api, memory=True)
    r = api.client.post(_url(api.me, f"/card/{api.other['chat']}"), headers=api.me["headers"])
    assert r.status_code == 404
    assert api.client.post(_url(api.me, f"/card/{api.me['chat']}"), headers=api.other["headers"]).status_code == 404
    assert len(_card(api)["items"]) == 1                                            # it was not used up by the refusals


def test_the_card_has_at_most_five_things(api, store):
    for i in range(7):
        _suggest(store, api, f"s{i}", f"Fact {i}", [0, 1, 0.0 + i / 100])
    card = _card(api)
    assert len(card["items"]) == 5 and card["total"] == 7


def test_dedupe_drops_what_a_memory_says_and_asks_about_what_is_close(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"], origin="user")
    _suggest(store, api, "same", "I live in Graz.", [1, 0.05, 0])        # cosine ~0.999: already known
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])                    # cosine 0.8: close to the old address
    _suggest(store, api, "other", "My dog is Bruno", [0, 0, 1])          # nothing like it
    card = _card(api)
    by = {i["id"]: i for i in card["items"]}
    assert set(by) == {"moved", "other"}
    assert by["moved"]["similar"]["id"] == "m1" and by["moved"]["similar"]["content"] == OLD and by["other"]["similar"] is None
    assert {s["id"] for s in memory_service.get_suggestions(api.me["ws"])} == {"moved", "other"}   # only the duplicate went
    assert [m["id"] for m in memory_service.get_memories(api.me["ws"])] == ["m1"]                  # the memory is untouched


def test_the_thresholds_are_ordered():
    assert 0 < memory_extras.SIMILAR < memory_extras.SAME < 1 and memory_extras.BLOCK_SIMILAR < memory_extras.SAME


# ------------------------------------------------------------------------------------------------ step 3 + 4: replace, earlier
def _replace(api, new_id, old_id):
    return api.client.post(_url(api.me, f"/{new_id}/replace"), headers=api.me["headers"], json={"old_id": old_id})


def test_replace_keeps_the_old_fact_as_earlier_and_answers_use_the_new_one(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"], pinned=True)
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    r = _replace(api, "moved", "m1")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active" and r.json()["pinned"] is True and r.json()["valid_to"] is None
    used = [m["content"] for m in memory_service.retrieve("Where do I live?", api.me["ws"])]
    assert used == [NEW]                                                          # valid_to: never in an answer
    earlier = api.client.get(_url(api.me, "/earlier"), headers=api.me["headers"]).json()
    assert [(e["id"], e["content"], e["status"]) for e in earlier] == [("m1", OLD, "earlier")] and earlier[0]["valid_to"]
    assert [m["content"] for m in api.client.get(_url(api.me), headers=api.me["headers"]).json()] == [NEW]
    exported = api.client.get(_url(api.me, "/export"), headers=api.me["headers"]).json()
    assert [e["id"] for e in exported["earlier"]] == ["m1"]


def test_an_earlier_fact_can_be_restored_or_deleted_by_the_user(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    _replace(api, "moved", "m1")
    r = api.client.post(_url(api.me, "/m1/restore"), headers=api.me["headers"])
    assert r.status_code == 200 and r.json()["status"] == "active" and r.json()["valid_to"] is None
    assert {m["content"] for m in memory_service.retrieve("Where do I live?", api.me["ws"])} == {OLD, NEW}
    assert api.client.post(_url(api.me, "/m1/restore"), headers=api.me["headers"]).status_code == 404    # not earlier any more
    _suggest(store, api, "again", "I moved to Linz.", [0.7, 0.7, 0])
    _replace(api, "again", "m1")
    assert api.client.delete(_url(api.me, "/m1"), headers=api.me["headers"]).status_code == 200
    assert api.client.get(_url(api.me, "/earlier"), headers=api.me["headers"]).json() == []


def test_replace_needs_a_suggestion_and_a_memory_of_this_account(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    _put(store, "o1", "Other's fact", [1, 0, 0], api.other["ws"])
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    assert _replace(api, "moved", "o1").status_code == 404                        # not mine
    assert _replace(api, "m1", "m1").status_code == 404                           # a memory is not a suggestion
    assert [s["id"] for s in memory_service.get_suggestions(api.me["ws"])] == ["moved"]


def test_keep_both_and_no_are_the_ordinary_accept_and_dismiss(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    assert api.client.post(_url(api.me, "/moved/accept"), headers=api.me["headers"], json={}).status_code == 200
    assert {m["content"] for m in memory_service.get_memories(api.me["ws"])} == {OLD, NEW}
    _suggest(store, api, "no", "I like jazz", [0, 0, 1])
    assert api.client.delete(_url(api.me, "/no"), headers=api.me["headers"]).status_code == 200


def test_valid_from_is_the_time_it_was_saved(api, store):
    r = api.client.post(_url(api.me), headers=api.me["headers"], json={"content": "I like tea"})
    assert r.json()["valid_from"] and r.json()["valid_from"] >= r.json()["created_at"]


# ------------------------------------------------------------------------------------------------ step 3: never this kind
def test_never_suggest_this_kind_stops_things_like_it_and_can_be_undone(api, store, monkeypatch):
    _suggest(store, api, "s1", "The user plays chess", [0, 1, 0])
    r = api.client.post(_url(api.me, "/s1/never"), headers=api.me["headers"])
    assert r.status_code == 200
    assert memory_service.get_suggestions(api.me["ws"]) == [] and memory_service.get_memories(api.me["ws"]) == []
    assert api.client.get(_url(api.me, "/blocked"), headers=api.me["headers"]).json() == {"count": 1}
    assert memory_service.retrieve("chess", api.me["ws"]) == []                   # a blocked entry is never used
    monkeypatch.setattr(memory_service, "_extract_facts", lambda *a, **k: ["Chess is a hobby of the user", "The user has a cat"])
    from app.services.llm_service import llm_service
    monkeypatch.setattr(llm_service, "generate_embeddings_batch", lambda model, texts, *a, **k: [([0, 0.95, 0.1] if "hess" in t else [0, 0, 1]) + [0.0] * 29 for t in texts])
    assert memory_service.suggest_from_conversation([("user", "chess")], api.me["ws"], api.me["chat"]) == 1
    assert [s["content"] for s in memory_service.get_suggestions(api.me["ws"])] == ["The user has a cat"]
    assert api.client.delete(_url(api.me, "/blocked"), headers=api.me["headers"]).json() == {"cleared": 1}
    assert api.client.get(_url(api.me, "/blocked"), headers=api.me["headers"]).json() == {"count": 0}


def test_only_a_suggestion_of_this_account_can_be_blocked(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    assert api.client.post(_url(api.me, "/m1/never"), headers=api.me["headers"]).status_code == 404       # a memory
    _suggest(store, api, "s1", "x fact", [0, 1, 0])
    assert api.client.post(_url(api.me, "/s1/never"), headers=api.other["headers"]).status_code == 404


# ------------------------------------------------------------------------------------------------ step 4: global
def _scope(api, id_, scope, who="me"):
    u = getattr(api, who)
    return api.client.put(_url(u, f"/{id_}/scope"), headers=u["headers"], json={"scope": scope})


def test_a_fact_moves_to_all_workspaces_and_back(api, store):
    _put(store, "m1", "My name is Anna.", [1, 0, 0], api.me["ws"])
    r = _scope(api, "m1", "global")
    assert r.status_code == 200 and r.json()["scope"] == "global"
    ws2 = _second_workspace(api)
    gs = memory_extras.global_scope(_user_id(api))
    assert [m["content"] for m in memory_service.retrieve("Who am I?", ws2, gs)] == ["My name is Anna."]     # used in B
    assert memory_service.retrieve("Who am I?", ws2) == []                                                 # not without the scope
    listed = api.client.get(_url(api.me), headers=api.me["headers"]).json()
    assert [(m["id"], m["scope"]) for m in listed] == [("m1", "global")]
    back = _scope(api, "m1", "workspace")
    assert back.status_code == 200 and back.json()["scope"] == "workspace"
    assert memory_service.retrieve("Who am I?", ws2, gs) == []


def test_at_most_eight_facts_for_all_workspaces(api, store):
    for i in range(9):
        _put(store, f"m{i}", f"Fact number {i}", [1, 0.01 * i, 0], api.me["ws"])
    for i in range(8):
        assert _scope(api, f"m{i}", "global").status_code == 200
    r = _scope(api, "m8", "global")
    assert r.status_code == 422 and r.json()["detail"]["code"] == "global_full"
    assert _scope(api, "m0", "global").status_code == 200          # one that is already global is no new one
    _scope(api, "m0", "workspace")
    assert _scope(api, "m8", "global").status_code == 200


def test_global_facts_share_the_limits_of_pinned_and_relevant(api, store):
    gs = memory_extras.global_scope(_user_id(api))
    for i in range(8):
        _put(store, f"g{i}", f"Global fact {i}", [1, 0.01 * i, 0], gs, scope="global", pinned=True)
    for i in range(6):
        _put(store, f"p{i}", f"Pinned fact {i}", [1, 0.02 * i, 0], api.me["ws"], pinned=True)
    for i in range(20):
        _put(store, f"r{i}", f"Other fact {i}", [1, 0.03 * i, 0.1], api.me["ws"])
    used = memory_service.retrieve("fact", api.me["ws"], gs)
    assert len(used) == ms.MAX_PINNED + ms.MAX_RELEVANT == 15


def test_global_facts_follow_the_switch_of_the_workspace(api, store, chat_env):
    ask, calls = chat_env
    _put(store, "m1", "My name is Anna and I like trains.", [1, 0, 0], api.me["ws"])
    _scope(api, "m1", "global")
    chips = lambda r: json.loads(urllib.parse.unquote(r.headers["X-Memory-Sources"]))
    assert [c["text"] for c in chips(ask("Which trains do I like?"))] == ["My name is Anna and I like trains."]
    _switch(api, memory=False)
    assert chips(ask("Which trains do I like?")) == []


def test_global_facts_work_in_another_workspace_of_the_same_account_only(api, store, chat_env):
    ask, calls = chat_env
    _put(store, "m1", "My name is Anna and I like trains.", [1, 0, 0], api.me["ws"])
    _scope(api, "m1", "global")
    ws2 = _second_workspace(api)
    body = {"workspace_id": ws2, "message": "Which trains do I like?", "stream": False, "model": "m"}
    r = api.client.post("/api/v1/chat/", headers=api.me["headers"], json=body)
    assert r.status_code == 200, r.text
    assert json.loads(urllib.parse.unquote(r.headers["X-Memory-Sources"])) == [], "a new workspace starts with memory off"
    on = api.client.put(f"/api/v1/chat/memory/{ws2}/settings", headers=api.me["headers"], json={"memory": True})
    assert on.status_code == 200 and on.json()["memory"] is True
    r = api.client.post("/api/v1/chat/", headers=api.me["headers"], json=body)
    assert [c["text"] for c in json.loads(urllib.parse.unquote(r.headers["X-Memory-Sources"]))] == ["My name is Anna and I like trains."]
    # another account (a household member) never gets it, in any workspace; and cannot change or delete it
    r = api.client.post("/api/v1/chat/", headers=api.other["headers"], json={**body, "workspace_id": api.other["ws"]})
    assert json.loads(urllib.parse.unquote(r.headers["X-Memory-Sources"])) == []
    assert api.client.get(_url(api.other), headers=api.other["headers"]).json() == []
    assert api.client.delete(_url(api.other, "/m1"), headers=api.other["headers"]).status_code == 404
    assert _scope(api, "m1", "workspace", who="other").status_code == 404
    assert memory_extras.global_scope(_user_id(api)) != memory_extras.global_scope(_user_id(api, "other"))


def test_deleting_a_workspaces_memory_leaves_the_global_facts(api, store):
    _put(store, "m1", "My name is Anna.", [1, 0, 0], api.me["ws"])
    _scope(api, "m1", "global")
    api.client.delete(_url(api.me), headers=api.me["headers"])
    assert [m["id"] for m in api.client.get(_url(api.me), headers=api.me["headers"]).json()] == ["m1"]


def test_replacing_a_global_fact_keeps_the_new_one_global(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    _scope(api, "m1", "global")
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    assert _replace(api, "moved", "m1").json()["scope"] == "global"
    gs = memory_extras.global_scope(_user_id(api))
    assert [m["id"] for m in memory_service.get_memories(gs)] == ["moved"]


def test_the_card_asks_about_a_close_global_fact_too(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"])
    _scope(api, "m1", "global")
    _suggest(store, api, "moved", NEW, [0.8, 0.6, 0])
    sim = _card(api)["items"][0]["similar"]
    assert sim["id"] == "m1" and sim["scope"] == "global"


# ------------------------------------------------------------------------------------------------ step 4: still true?
NOW = datetime(2026, 12, 20, tzinfo=timezone.utc)


def _ago(days):
    return (NOW - timedelta(days=days)).isoformat(timespec="seconds")


@pytest.mark.parametrize("meta,due", [
    ({"created_at": _ago(200)}, True),                                              # old and never used
    ({"created_at": _ago(181), "last_used": _ago(181)}, True),
    ({"created_at": _ago(179)}, False),                                             # not old enough
    ({"created_at": _ago(400), "last_used": _ago(10)}, False),                      # used lately
    ({"created_at": _ago(400), "last_used": _ago(300), "still_true_at": _ago(20)}, False),   # confirmed lately
    ({"created_at": _ago(400), "updated_at": _ago(30)}, False),                    # changed lately
    ({"created_at": _ago(400), "valid_from": _ago(100)}, False),                    # saved lately (valid_from)
    ({"created_at": _ago(400), "status": "earlier"}, False),                        # not in use
    ({}, False),
])
def test_still_true_timing(meta, due):
    assert ms.still_true_due(meta, meta.get("created_at"), NOW) is due


def test_still_true_yes_resets_the_clock_and_edit_does_too(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"], created_at=_ago(300))
    listed = api.client.get(_url(api.me), headers=api.me["headers"]).json()
    assert listed[0]["still_true"] is True
    r = api.client.post(_url(api.me, "/m1/still-true"), headers=api.me["headers"])
    assert r.status_code == 200 and r.json()["still_true"] is False
    assert api.client.get(_url(api.me), headers=api.me["headers"]).json()[0]["still_true"] is False
    _put(store, "m2", "Old fact two", [0, 1, 0], api.me["ws"], created_at=_ago(300))
    assert {m["id"]: m["still_true"] for m in api.client.get(_url(api.me), headers=api.me["headers"]).json()}["m2"] is True
    api.client.patch(_url(api.me, "/m2"), headers=api.me["headers"], json={"content": "New fact two"})
    assert {m["id"]: m["still_true"] for m in api.client.get(_url(api.me), headers=api.me["headers"]).json()}["m2"] is False


def test_nothing_is_ever_deleted_for_being_old(api, store):
    _put(store, "m1", OLD, [1, 0, 0], api.me["ws"], created_at=_ago(900))
    assert [m["id"] for m in memory_service.get_memories(api.me["ws"])] == ["m1"]
    assert [m["content"] for m in memory_service.retrieve("Where do I live?", api.me["ws"])] == [OLD]   # still used until the user says


def test_still_true_is_never_in_the_chat():
    chat = (APP / "api" / "chat.py").read_text(encoding="utf-8")
    assert "still_true" not in chat and "still-true" not in chat
    assert "still_true" not in (APP / "services" / "chat_recall.py").read_text(encoding="utf-8")
