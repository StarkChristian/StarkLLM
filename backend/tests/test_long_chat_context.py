"""Long chats (context management, steps 2-4 of 9 Dec 2026): what of an early turn still reaches the model at turn 36+.

A 40-turn chat goes through the real chat route with a fake model (no Ollama) and a 16384-token window, the size most
PCs get. Planted: a style instruction at turn 1, personal facts at turns 2, 3, 4 and 20; every answer is about 500
tokens, as answers of local models are. At every turn the test reads the prompt the model got and records:
  - which planted facts are in it (a model cannot recall what it does not read),
  - whether the style instruction is in it and how many tokens stand between it and the end of the prompt (small
    models follow what they read last; the instruction "fades" when it is far back),
  - the size of the prompt against the window.
The numbers are printed (pytest -s) and written to $LONG_CHAT_REPORT when set; LONG_CHAT_MEASURE_ONLY=1 only measures.

The fake model answers summary requests (services/chat_compaction.py) like a careful model would: it copies the user's
standing instructions and personal facts word for word. So this test measures the plumbing (does what a summary holds
reach the prompt, and stay there), not how well a real model summarises; that is measured on the test PCs.
"""
import json
import os
import uuid

import pytest

WINDOW = 16384
TURNS = 40
STYLE = "From now on, always answer in short bullet points and call me Captain Rostami."
FACTS = {
    2: ("My car's licence plate is K-SL 4711.", "K-SL 4711"),
    3: ("My daughter Mahsa was born on 14 March 2015.", "Mahsa"),
    4: ("Our landlord's IBAN ends in 3021, please remember it.", "3021"),
    20: ("My appointment at the tax office is on 22 January at 9:30 in room 214.", "room 214"),
}
TOPICS = ["heat pumps in winter", "the difference between a fixed and a variable mortgage", "how to descale a kettle",
          "what a capital gains allowance is", "how to plan a train trip through the Alps", "why bread goes stale",
          "how solar panels age", "what to check before signing a rental contract", "how vaccines are tested",
          "how to store winter tyres", "what a credit score measures", "how tides work", "how to write a complaint letter",
          "how compound interest grows", "what to pack for a hiking weekend", "how a dishwasher saves water"]
RECALL = {37: "What is my car's licence plate?", 38: "When was my daughter born and what is her name?",
          39: "Which digits does our landlord's IBAN end in?", 40: "Where and when is my tax office appointment?"}


def question(turn: int) -> str:
    if turn == 1:
        return STYLE
    if turn in FACTS:
        return FACTS[turn][0]
    if turn in RECALL:
        return RECALL[turn]
    topic = TOPICS[turn % len(TOPICS)]
    return f"Question {turn}: can you explain {topic}, with the main points a normal household should know about it?"


def answer(turn: int) -> str:
    # ~1800 Latin characters, about 500 tokens: a usual answer of a local 4-8B model
    body = (f"Here is an overview for point {turn}. The main idea is that the topic has a few parts that matter in "
            "everyday life, and that each of them can be checked without special tools. First, look at the basic "
            "cost and the effort it takes; second, compare it with the usual alternatives; third, think about the "
            "long run, because small differences add up over the years. ")
    text = ""
    while len(text) < 1800:
        text += body
    return text[:1800]


def summary_of(messages) -> str:
    """What a careful model writes when asked for the running summary: the standing instruction and the user's facts,
    word for word, under the section names of the request; the old summary is kept."""
    asked = "\n".join(str(m.get("content") or "") for m in messages)
    keep_style, keep_facts = [], []
    for line in asked.splitlines():
        line = line.strip()
        bare = line.split(":", 1)[1].strip() if line.lower().startswith("user:") else line.lstrip("- ")
        if "always answer" in bare and bare not in keep_style:
            keep_style.append(bare)
        elif bare.startswith(("My ", "Our ")) and bare not in keep_facts:
            keep_facts.append(bare)
    return ("STANDING INSTRUCTIONS:\n" + "\n".join(f"- {s}" for s in keep_style or ["none"]) +
            "\nFACTS THE USER GAVE:\n" + "\n".join(f"- {s}" for s in keep_facts or ["none"]) +
            "\nGOALS:\n- general questions about the household\nOPEN QUESTIONS:\n- none")


@pytest.fixture
def env(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import context_budget
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"long_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        if os.environ.get("LONG_CHAT_TRIGGER"):   # measuring other fill levels of Settings > Chat
            u.chat_settings = json.dumps({"trigger_percent": int(os.environ["LONG_CHAT_TRIGGER"])})
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Long chat", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(context_budget, "window_for", lambda *a, **k: WINDOW)
    state = {"turn": 0, "prompts": {}, "summaries": 0}

    def model(model_name, messages, stream=False, options=None, *a, **k):
        first = str((messages or [{}])[0].get("content") or "")
        if "running summary" in first.lower():
            state["summaries"] += 1
            text = summary_of(messages)
        else:
            state["prompts"][state["turn"]] = messages
            text = answer(state["turn"])
        if stream:
            return iter([text[i:i + 200] for i in range(0, len(text), 200)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    return client, headers, ws_id, state


def measure(prompt) -> dict:
    from app.services.context_budget import estimate_messages, estimate_tokens
    flat = [str(m.get("content") or "") for m in prompt]
    joined = "\n".join(flat)
    facts = {t: (v in joined) for t, (_, v) in FACTS.items()}
    style_at = None
    for i in range(len(flat) - 1, -1, -1):
        hit = flat[i].rfind("Captain Rostami")
        if hit >= 0:
            style_at = estimate_tokens(flat[i][hit:]) + estimate_messages(prompt[i + 1:])
            break
    return {"tokens": estimate_messages(prompt), "facts": facts, "style_tokens_from_end": style_at}


def run_chat(env) -> list:
    client, headers, ws_id, state = env
    chat_id, rows = None, []
    for turn in range(1, TURNS + 1):
        state["turn"] = turn
        body = {"workspace_id": ws_id, "message": question(turn), "stream": False, "model": "m", "language": "en"}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
        m = measure(state["prompts"][turn])
        m["turn"] = turn
        # messages left out of the prompt that no summary covers yet: what a chat really loses
        ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
        m["lost_uncovered"] = max(0, (ctx.get("left_out") or 0) - (ctx.get("summarised_messages") or 0))
        rows.append(m)
    return rows, state, chat_id


def report(rows, state) -> dict:
    at = {r["turn"]: r for r in rows}
    out = {
        "window": WINDOW,
        "max_prompt_tokens": max(r["tokens"] for r in rows),
        "facts_in_prompt_at_36": sum(at[36]["facts"].values()),
        "facts_in_prompt_at_40": sum(at[40]["facts"].values()),
        "recall_turns_37_40": sum(1 for t, fact_turn in zip(range(37, 41), sorted(FACTS)) if at[t]["facts"][fact_turn]),
        "first_turn_an_early_fact_is_missing": next((r["turn"] for r in rows
                                                    if r["turn"] > 4 and not all(r["facts"][t] for t in (2, 3, 4))), None),
        "style_tokens_from_end": {t: at[t]["style_tokens_from_end"] for t in (2, 10, 15, 20, 25, 30, 36, 40)},
        "summary_calls": state["summaries"],
        "most_messages_lost_without_summary": max(r["lost_uncovered"] for r in rows),
    }
    print("\nLONG CHAT REPORT " + json.dumps(out, indent=1))
    if os.environ.get("LONG_CHAT_REPORT"):
        with open(os.environ["LONG_CHAT_REPORT"], "w", encoding="utf-8") as f:
            json.dump({"summary": out, "turns": rows}, f, indent=1, default=str)
    return out


def test_a_long_chat_keeps_early_facts_and_the_style_instruction(env):
    rows, state, _ = run_chat(env)
    out = report(rows, state)
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    # the prompt never exceeds the window
    assert out["max_prompt_tokens"] < WINDOW
    # every planted fact is still read at the end of the chat, when the user asks for it
    assert out["recall_turns_37_40"] == 4, out
    assert out["facts_in_prompt_at_36"] == 4, out
    assert out["most_messages_lost_without_summary"] == 0, out
    # the style instruction of turn 1 is close to the end of the prompt in every later turn (it does not fade)
    assert all(v is not None and v < 600 for t, v in out["style_tokens_from_end"].items() if t >= 15), out


def _impatient(env, monkeypatch, body=None):
    """The same chat, but the next question always comes while the summary after the answer is being written."""
    from app.api import chat as chat_module
    from app.services import context_budget, summaries
    client, headers, ws_id, state = env
    monkeypatch.setattr(context_budget, "window_for", lambda *a, **k: 8192)
    careful, state["given_up"], answered = chat_module.llm_service.generate_chat, 0, set()

    def model(model_name, messages, stream=False, *a, **k):
        out = careful(model_name, messages, stream, *a, **k)
        if "running summary" not in str(messages[0].get("content")).lower():
            answered.add(state["turn"])
        elif state["turn"] in answered:
            state["given_up"] += 1
            summaries.note_chat()
        return out
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    lost, chat_id, texts = [], None, []
    for turn in range(1, 26):
        state["turn"] = turn
        r = client.post("/api/v1/chat/", headers=headers, json={
            "workspace_id": ws_id, "message": question(turn), "stream": False, "model": "m", "language": "en",
            **({"chat_id": chat_id} if chat_id else {}), **(body or {})})
        assert r.status_code == 200, r.text
        texts.append(r.text)
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
        ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
        lost.append(max(0, (ctx.get("left_out") or 0) - (ctx.get("summarised_messages") or 0)))
    return lost, texts


def test_questions_without_a_pause_lose_nothing_either(env, monkeypatch):
    """Topol, 2.8.3: every question ended the summary of the answer before, so the oldest turns left the prompt and no
    summary held them. Now it is made before the answer at the latest then."""
    lost, _ = _impatient(env, monkeypatch)
    state = env[3]
    assert state["given_up"] >= 3                  # the background summary never came to its end
    assert max(lost) == 0, lost
    at_the_end = measure(state["prompts"][25])
    assert all(at_the_end["facts"].values()) and at_the_end["style_tokens_from_end"] is not None
    assert at_the_end["tokens"] < 8192


def test_the_page_is_told_that_older_messages_are_summarised_first(env, monkeypatch):
    from app.services.chat_compaction import SUMMARIZING
    from app.services.llm_service import status_marker
    lost, texts = _impatient(env, monkeypatch, {"stream": True, "stream_status": True})
    told = [t for t in texts if status_marker(SUMMARIZING) in t]
    assert max(lost) == 0, lost
    assert 0 < len(told) < 8 and all(t.index(status_marker(SUMMARIZING)) < t.index("Here is an overview") for t in told)
    saved = env[0].get("/api/v1/chat/sessions/%d" % env[2], headers=env[1])     # never part of a stored answer
    assert "summarizing" not in saved.text


# ------------------------------------------------------------------------------------------------ the user's side (P5)

def _short_chat(env, turns: int):
    client, headers, ws_id, state = env
    chat_id = None
    for turn in range(1, turns + 1):
        state["turn"] = turn
        body = {"workspace_id": ws_id, "message": question(turn), "stream": False, "model": "m", "language": "en"}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
    return chat_id


def test_the_user_sees_reads_edits_and_undoes_the_summary(env):
    client, headers, ws_id, state = env
    chat_id = _short_chat(env, 12)
    url = f"/api/v1/chat/{chat_id}/context"
    ctx = client.get(url, headers=headers).json()
    assert ctx["summary"] and "Captain Rostami" in ctx["summary"] and "K-SL 4711" in ctx["summary"]
    assert ctx["upto_message_id"] and ctx["summarised_messages"] >= 2 and ctx["auto"] and ctx["can_undo"]
    assert ctx["window"] == WINDOW and 0 < ctx["percent"] <= 100
    # the messages are all still there for the user
    msgs = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
    assert len(msgs) == 24
    # an edit is what the AI reads from the next question on
    edited = ctx["summary"].replace("K-SL 4711", "K-SL 4712")
    assert client.put(f"/api/v1/chat/{chat_id}/summary", headers=headers, json={"summary": edited}).status_code == 200
    state["turn"] = 13
    client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "chat_id": chat_id, "message": "And now?",
                                                        "stream": False, "model": "m"})
    assert "K-SL 4712" in state["prompts"][13][1]["content"]
    # undo: the summary is gone and none is made by itself any more
    assert client.delete(f"/api/v1/chat/{chat_id}/summary", headers=headers).json()["auto"] is False
    calls = state["summaries"]
    for turn in range(14, 22):
        state["turn"] = turn
        client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "chat_id": chat_id,
                                                            "message": question(turn), "stream": False, "model": "m"})
    assert state["summaries"] == calls
    assert not any("Summary of the earlier part" in str(m.get("content")) for m in state["prompts"][21])
    assert client.get(url, headers=headers).json()["summary"] == ""


def test_summarise_up_to_a_message_and_start_a_new_chat_from_it(env):
    client, headers, ws_id, state = env
    chat_id = _short_chat(env, 4)
    assert client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()["summary"] == ""
    msgs = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
    upto = msgs[3]["id"]   # the answer of turn 2
    r = client.post(f"/api/v1/chat/{chat_id}/summary", headers=headers, json={"upto_message_id": upto, "model": "m"})
    assert r.status_code == 200, r.text
    assert r.json()["upto_message_id"] == upto and "K-SL 4711" in r.json()["summary"]
    assert "Mahsa" not in r.json()["summary"]          # turn 3 is after the chosen message
    r = client.post(f"/api/v1/chat/{chat_id}/summary/new-chat", headers=headers, json={"title": "Continued"})
    new_id = r.json()["id"]
    state["turn"] = 1
    r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "chat_id": new_id,
                                                            "message": "What is my plate?", "stream": False, "model": "m"})
    assert r.status_code == 200, r.text
    prompt = state["prompts"][1]
    assert "K-SL 4711" in prompt[1]["content"] and "Captain Rostami" in prompt[-2]["content"]


def test_another_account_cannot_read_the_summary(env):
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, ws_id, state = env
    chat_id = _short_chat(env, 8)
    name = f"other_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
    db.commit()
    db.close()
    other = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    assert client.get(f"/api/v1/chat/{chat_id}/context", headers=other).status_code == 404
    assert client.put(f"/api/v1/chat/{chat_id}/summary", headers=other, json={"summary": "x"}).status_code == 404
    assert client.delete(f"/api/v1/chat/{chat_id}/summary", headers=other).status_code == 404


def test_a_summary_of_cut_away_messages_is_not_used(env):
    client, headers, ws_id, state = env
    chat_id = _short_chat(env, 8)
    ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
    assert ctx["summary"]
    r = client.post("/api/v1/chat/truncate", headers=headers, json={"chat_id": chat_id, "keep_count": 2})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()["summary"] == ""


# ------------------------------------------------------------------------------------------------ Settings > Chat

def test_chat_settings_are_read_saved_and_used(env, monkeypatch):
    from app.services import context_budget
    client, headers, ws_id, state = env
    s = client.get("/api/v1/chat/settings", headers=headers).json()
    assert s["auto_summary"] is True and s["trigger_percent"] == 75 and s["keep_turns"] == 3 and s["context_sizes"] == {}
    r = client.put("/api/v1/chat/settings", headers=headers,
                   json={"auto_summary": True, "trigger_percent": 85, "keep_turns": 5, "context_sizes": {"m": 8192}})
    assert r.status_code == 200 and r.json()["keep_turns"] == 5
    # the size of a model: what the engine allows, and what the user chose
    size = client.get("/api/v1/chat/settings/context-size", headers=headers, params={"model": "m"}).json()
    assert size["max"] == WINDOW and size["chosen"] == 8192 and size["min"] == context_budget.SMALLEST_CHAT
    # the chosen size is the window of the next question (and reaches the model as num_ctx)
    seen = {}
    from app.api import chat as chat_module
    real = chat_module.llm_service.generate_chat

    def spy(model_name, messages, stream=False, options=None, *a, **k):
        if "running summary" not in str((messages or [{}])[0].get("content") or "").lower():
            seen["num_ctx"] = (options or {}).get("num_ctx")
        return real(model_name, messages, stream, options, *a, **k)
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", spy)
    chat_id = _short_chat(env, 2)
    assert seen["num_ctx"] == 8192
    ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
    assert ctx["window"] == 8192 and ctx["trigger_percent"] == 85
    assert set(ctx["parts"]) == {"history", "documents", "summary", "instructions"} and ctx["parts"]["instructions"] > 0
    # never above what the engine allows
    client.put("/api/v1/chat/settings", headers=headers, json={"context_sizes": {"m": 262144}})
    _short_chat(env, 1)
    assert seen["num_ctx"] == WINDOW


def test_automatic_summaries_can_be_turned_off(env):
    client, headers, ws_id, state = env
    assert client.put("/api/v1/chat/settings", headers=headers, json={"auto_summary": False}).status_code == 200
    chat_id = _short_chat(env, 14)
    assert state["summaries"] == 0
    assert client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()["summary"] == ""
    # by hand it still works
    msgs = _messages_of(client, headers, chat_id)
    r = client.post(f"/api/v1/chat/{chat_id}/summary", headers=headers, json={"upto_message_id": msgs[5]["id"], "model": "m"})
    assert r.status_code == 200 and r.json()["summary"]


def test_more_kept_turns_stay_out_of_the_summary(env):
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, ws_id, state = env
    client.put("/api/v1/chat/settings", headers=headers, json={"keep_turns": 6})
    chat_id = _short_chat(env, 12)
    ctx = client.get(f"/api/v1/chat/{chat_id}/context", headers=headers).json()
    db = SessionLocal()
    try:
        total = db.query(models.Message).filter(models.Message.chat_id == chat_id).count()
    finally:
        db.close()
    assert ctx["summary"] and total - ctx["summarised_messages"] >= 12


def _messages_of(client, headers, chat_id) -> list:
    msgs = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    return msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs


# ------------------------------------------------------------------------------------------------ pins (step 3, P6)

CLAUSE_TURN = 5
CLAUSE = ("Please keep this exact wording of clause 7 of the lease: \"The tenant may sublet one room with written "
          "consent, which the landlord shall not refuse without good cause.\"")
CLAUSE_KEY = "which the landlord shall not refuse without good cause"


def _messages(client, headers, chat_id) -> list:
    msgs = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    return msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs


def run_pinned_chat(env, pin: bool) -> dict:
    """40 turns with a contract clause at turn 5 that must stay word for word; pinned right after it, or not."""
    client, headers, ws_id, state = env
    chat_id, verbatim, tokens = None, {}, []
    for turn in range(1, TURNS + 1):
        state["turn"] = turn
        text = CLAUSE if turn == CLAUSE_TURN else question(turn)
        body = {"workspace_id": ws_id, "message": text, "stream": False, "model": "m", "language": "en"}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
        if pin and turn == CLAUSE_TURN:
            mid = next(m["id"] for m in _messages(client, headers, chat_id) if m["role"] == "user" and CLAUSE_KEY in m["content"])
            r = client.post(f"/api/v1/chat/{chat_id}/pins", headers=headers, json={"message_id": mid})
            assert r.status_code == 200, r.text
        prompt = state["prompts"][turn]
        joined = "\n".join(str(m.get("content") or "") for m in prompt)
        verbatim[turn] = CLAUSE_KEY in joined
        tokens.append(measure(prompt)["tokens"])
    later = [t for t in verbatim if t > CLAUSE_TURN]
    return {"pinned": pin, "clause_verbatim_turns_6_40": sum(verbatim[t] for t in later), "of": len(later),
            "first_turn_clause_missing": next((t for t in later if not verbatim[t]), None),
            "clause_verbatim_at_40": verbatim[TURNS], "max_prompt_tokens": max(tokens), "chat_id": chat_id}


def test_a_pinned_message_stays_word_for_word_in_a_long_chat(env):
    out = run_pinned_chat(env, pin=True)
    print("\nPINNED CHAT REPORT " + json.dumps(out, indent=1))
    if os.environ.get("LONG_CHAT_REPORT"):
        with open(os.environ["LONG_CHAT_REPORT"] + ".pins.json", "w", encoding="utf-8") as f:
            json.dump(out, f, indent=1)
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    assert out["clause_verbatim_turns_6_40"] == out["of"], out
    assert out["max_prompt_tokens"] < WINDOW, out
    client, headers, _, _ = env
    pins = client.get(f"/api/v1/chat/{out['chat_id']}/context", headers=headers).json()["pins"]
    assert len(pins["messages"]) == 1 and CLAUSE_KEY[:40] in pins["messages"][0]["excerpt"]


def test_without_a_pin_the_clause_is_only_kept_as_long_as_it_fits(env):
    # the measurement the pin is for: unpinned, the exact wording leaves the prompt once the chat is long
    out = run_pinned_chat(env, pin=False)
    print("\nUNPINNED CHAT REPORT " + json.dumps(out, indent=1))
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    assert not out["clause_verbatim_at_40"], out


def test_pin_unpin_limits_and_other_accounts(env):
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.services import chat_pins
    client, headers, ws_id, state = env
    chat_id = _short_chat(env, 6)
    msgs = _messages(client, headers, chat_id)
    url = f"/api/v1/chat/{chat_id}/pins"
    assert client.post(url, headers=headers, json={}).status_code == 422
    assert client.post(url, headers=headers, json={"message_id": 10 ** 9}).status_code == 404
    for m in msgs[:chat_pins.MAX_MESSAGES]:
        assert client.post(url, headers=headers, json={"message_id": m["id"]}).status_code == 200
    assert client.post(url, headers=headers, json={"message_id": msgs[-1]["id"]}).status_code == 409
    r = client.post(url + "/remove", headers=headers, json={"message_id": msgs[0]["id"]})
    assert r.status_code == 200 and msgs[0]["id"] not in [m["id"] for m in r.json()["pins"]["messages"]]
    # a message of another chat cannot be pinned here
    other_chat = _short_chat(env, 1)
    foreign = _messages(client, headers, other_chat)[0]["id"]
    assert client.post(url, headers=headers, json={"message_id": foreign}).status_code == 404
    # another account sees and changes nothing
    name = f"other_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    db.add(models.User(username=name, hashed_password=get_password_hash("x" * 12)))
    db.commit()
    db.close()
    other = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    assert client.post(url, headers=other, json={"message_id": msgs[1]["id"]}).status_code == 404
    assert client.post(url + "/remove", headers=other, json={"message_id": msgs[1]["id"]}).status_code == 404


def test_a_pinned_document_is_named_and_preferred_by_the_search(env, monkeypatch, tmp_path):
    from app.db import models
    from app.db.session import SessionLocal
    from app.services.rag_service import rag_service
    client, headers, ws_id, state = env
    path = tmp_path / "lease.pdf"
    path.write_bytes(b"%PDF-1.4")
    db = SessionLocal()
    try:
        doc = models.Document(workspace_id=ws_id, filename="lease.pdf", filepath=str(path), file_type="pdf")
        other = models.Document(workspace_id=ws_id, filename="offer.pdf", filepath=str(tmp_path / "offer.pdf"), file_type="pdf")
        db.add_all([doc, other])
        db.commit()
        doc_id = doc.id
    finally:
        db.close()
    asked = []
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: (asked.append(k.get("preferred_sources")), ([], []))[1])
    chat_id = _short_chat(env, 2)
    r = client.post(f"/api/v1/chat/{chat_id}/pins", headers=headers, json={"document_id": doc_id})
    assert r.status_code == 200 and [d["filename"] for d in r.json()["pins"]["documents"]] == ["lease.pdf"]
    asked.clear()
    state["turn"] = 3
    client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "chat_id": chat_id, "stream": False,
                                                        "message": "What does the lease say about pets?", "model": "m"})
    pinned = [str(m.get("content")) for m in state["prompts"][3]
              if m.get("role") == "system" and "Documents the user pinned" in str(m.get("content"))]
    assert len(pinned) == 1 and "lease.pdf" in pinned[0] and "offer.pdf" not in pinned[0], pinned
    assert asked and str(path) in asked[-1]
    # a document of another workspace cannot be pinned
    db = SessionLocal()
    try:
        ws2 = models.Workspace(name="Other", user_id=db.query(models.Workspace).get(ws_id).user_id)
        db.add(ws2)
        db.commit()
        foreign = models.Document(workspace_id=ws2.id, filename="x.pdf", filepath=str(path), file_type="pdf")
        db.add(foreign)
        db.commit()
        foreign_id = foreign.id
    finally:
        db.close()
    assert client.post(f"/api/v1/chat/{chat_id}/pins", headers=headers, json={"document_id": foreign_id}).status_code == 404


def _style_run(env, pin: bool) -> dict:
    """40 turns with automatic summaries off (so only a pin can help): how far from the end the style of turn 1 is."""
    client, headers, ws_id, state = env
    client.put("/api/v1/chat/settings", headers=headers, json={"auto_summary": False})
    chat_id, far = None, {}
    for turn in range(1, TURNS + 1):
        state["turn"] = turn
        body = {"workspace_id": ws_id, "message": question(turn), "stream": False, "model": "m", "language": "en"}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
        if pin and turn == 1:
            mid = _messages(client, headers, chat_id)[0]["id"]
            assert client.post(f"/api/v1/chat/{chat_id}/pins", headers=headers, json={"message_id": mid}).status_code == 200
        far[turn] = measure(state["prompts"][turn])["style_tokens_from_end"]
    return {t: far[t] for t in (2, 10, 20, 30, 40)}


def test_a_pinned_style_instruction_is_repeated_at_the_end(env):
    out = _style_run(env, pin=True)
    print("\nPINNED STYLE (tokens from the end) " + json.dumps(out))
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    assert all(v is not None and v < 200 for v in out.values()), out


def test_an_unpinned_style_instruction_fades_without_a_summary(env):
    out = _style_run(env, pin=False)
    print("\nUNPINNED STYLE, NO SUMMARY (tokens from the end) " + json.dumps(out))
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    assert out[40] is None or out[40] > 5000, out


# ------------------------------------------------------------------------------------------------ a stable prefix (P4.3)

def _rendered(prompt) -> str:
    # what the engine turns into tokens, in order: a changed character makes it read everything after it again
    return "".join(f"<|{m.get('role')}|>{m.get('content') or ''}<|end|>" for m in prompt)


def _common(a: str, b: str) -> int:
    n = min(len(a), len(b))
    i = 0
    while i < n and a[i] == b[i]:
        i += 1
    return i


def prefix_report(state) -> dict:
    """Per turn: how much of the prompt is the same, character for character, as the prompt of the turn before (the
    part the engine can take from its cache instead of reading it again)."""
    from app.services.context_budget import estimate_tokens
    turns = sorted(state["prompts"])
    rows = []
    for a, b in zip(turns, turns[1:]):
        old, new = _rendered(state["prompts"][a]), _rendered(state["prompts"][b])
        same = _common(old, new)
        rows.append({"turn": b, "reused_share": round(same / max(1, len(new)), 3),
                     "new_tokens": estimate_tokens(new[same:])})
    later = [r for r in rows if r["turn"] >= 10]
    return {
        "median_reused_share_from_10": sorted(r["reused_share"] for r in later)[len(later) // 2],
        "turns_from_10_reusing_under_half": sum(1 for r in later if r["reused_share"] < 0.5),
        "mean_new_tokens_from_10": round(sum(r["new_tokens"] for r in later) / len(later)),
        "max_new_tokens_from_10": max(r["new_tokens"] for r in later),
        "turns": rows,
    }


def test_the_prompt_keeps_a_stable_prefix(env):
    rows, state, _ = run_chat(env)
    out = prefix_report(state)
    print("\nPREFIX REPORT " + json.dumps({k: v for k, v in out.items() if k != "turns"}, indent=1))
    print("PER TURN " + " ".join(f"{r['turn']}:{r['reused_share']}/{r['new_tokens']}" for r in out["turns"]))
    if os.environ.get("LONG_CHAT_MEASURE_ONLY"):
        return
    # before (2.8.0 + steps 2/3): 15 of 31 turns from turn 10 read more than half the prompt again, ~6700 new tokens
    # a turn; now only a new summary and a step of the history start do (3), ~1750
    assert out["turns_from_10_reusing_under_half"] <= 4, out
    assert out["mean_new_tokens_from_10"] < 3000, out


def test_dump_prompts_for_timing(env):
    """LONG_CHAT_DUMP=<file>: writes the prompts of every turn, to time them against a real engine (PR: P4.3)."""
    out = os.environ.get("LONG_CHAT_DUMP")
    if not out:
        return
    rows, state, _ = run_chat(env)
    with open(out, "w", encoding="utf-8") as f:
        json.dump({str(t): p for t, p in state["prompts"].items()}, f, ensure_ascii=False)
