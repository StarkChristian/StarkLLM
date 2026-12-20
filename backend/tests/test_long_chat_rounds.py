"""Compacting a long chat, with a stand-in for the model that copies badly (services/chat_compaction.py): several rounds
in a row, one very long message, a document in the middle, right-to-left text, a question or an edit while the summary
is being written, a model that fails; and one context window per model for everything the app asks it."""
import json
import re
import uuid
from datetime import datetime, timedelta

import pytest

from app.services import chat_compaction as cc
from app.services import context_budget, model_window, summaries
from app.services import llm_service as llm
from app.services import summary_sections as sec

FILLER = "Here is an overview. The topic has a few parts that matter in everyday life, and each can be checked at home. " * 4


@pytest.fixture
def chat(monkeypatch):
    """(chat id, say): say(question, answer, sources) appends one turn."""
    from app.db import models
    from app.db.session import Base, SessionLocal, engine
    Base.metadata.create_all(engine)
    db = SessionLocal()
    user = models.User(username=f"rounds_{uuid.uuid4().hex[:8]}", hashed_password="x")
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Rounds", user_id=user.id)
    db.add(ws)
    db.commit()
    c = models.Chat(workspace_id=ws.id, user_id=user.id, title="Rounds")
    db.add(c)
    db.commit()
    chat_id = c.id
    db.close()
    clock = {"at": datetime.utcnow() - timedelta(days=1)}

    def say(question, answer=FILLER, sources=None):
        db = SessionLocal()
        for role, text in (("user", question), ("assistant", answer)):
            clock["at"] += timedelta(seconds=1)
            db.add(models.Message(chat_id=chat_id, role=role, content=text, created_at=clock["at"],
                                  sources=json.dumps(sources) if sources and role == "assistant" else None))
            db.flush()
        db.commit()
        db.close()
    monkeypatch.setattr(context_budget, "window_for", lambda *a, **k: 8192)
    monkeypatch.setattr(summaries, "_last_chat", 0.0)
    return chat_id, say


def use_model(monkeypatch, write):
    """write(request body, call number) -> the summary; the calls are returned."""
    calls = []

    def generate(model, messages, stream=False, **k):
        calls.append(messages[1]["content"])
        return iter([write(messages[1]["content"], len(calls))])
    monkeypatch.setattr(llm.llm_service, "generate_chat", generate)
    return calls


def forgetful(body, call):
    """A small model: it keeps every second line of the summary so far, changes a figure, and adds nothing new."""
    old = sec.read(body.split("Messages to add:")[0])
    facts = [re.sub(r"\d(?=\D*$)", lambda m: str((int(m.group()) + 3) % 10), ln) for ln in old.get(sec.FACTS, [])[::2]]
    return f"{sec.STANDING}:\n- none\n{sec.FACTS}:\n" + "\n".join(f"- {f}" for f in facts or ["none"])


def stored(chat_id):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        c = db.get(models.Chat, chat_id)
        return c.summary or "", c.summary_upto
    finally:
        db.close()


FACTS = ["My licence plate is K-SL 4711.", "The rent is 850 euros.", "My daughter Mahsa was born on 14 March 2015.",
         "The landlord's IBAN is DE89 3704 0044 0532 0130 00.", "The tax office has me on 22 January 2027 at 9:30 in room 214.",
         "The insurance number is VX-883120.", "The loan costs 312.45 euros a month.", "The boiler was serviced on 3 June 2026."]


def test_many_rounds_with_a_forgetful_model_lose_no_figure(chat, monkeypatch):
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    left = []
    for i in range(10):
        if i < len(FACTS):
            say(FACTS[i])
        for n in range(4):
            say(f"Please explain topic {chr(65 + n)} to me.")
        assert cc.compact(chat_id, "m")["ok"]
        text = stored(chat_id)[0]
        known = FACTS[:min(i + 1, len(FACTS))]
        left.append(sum(any(f.rstrip(".") in ln for ln in text.splitlines()) for f in known) / len(known))
    assert left == [1.0] * 10, left                  # the quality does not fall from round to round
    assert context_budget.estimate_tokens(text) <= sec.room(8192)


def test_the_corrected_fact_wins_over_several_rounds(chat, monkeypatch):
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    say("The rent is 850 euros.")
    [say("Tell me about tides.") for _ in range(4)]
    cc.compact(chat_id, "m")
    say("Correction: the rent is not 850 but 870 euros.")
    for _ in range(3):
        [say("Tell me about tides.") for _ in range(4)]
        cc.compact(chat_id, "m")
        facts = "\n".join(sec.read(stored(chat_id)[0])[sec.FACTS])
        assert "870" in facts and not re.search(r"rent is 850", facts), facts


def test_a_very_long_message_is_read_whole(chat, monkeypatch):
    chat_id, say = chat
    calls = use_model(monkeypatch, forgetful)
    letter = ("This paragraph of the letter says nothing of importance to anybody. " * 160 + "\nThe file number is KV-20931.\n"
              + "This paragraph of the letter says nothing of importance to anybody. " * 160)
    say("Here is the letter:\n" + letter)
    [say("Go on.") for _ in range(3)]
    assert cc.compact(chat_id, "m")["ok"]
    assert len(calls) >= 2 and any("KV-20931" in c for c in calls)          # it was cut out of the middle before
    assert all(context_budget.estimate_tokens(c) < 8192 * 0.6 for c in calls)
    assert "KV-20931" in stored(chat_id)[0]


def test_a_document_in_the_middle_stays_named_and_its_warning_stays(chat, monkeypatch):
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    say("The rent is 850 euros.")
    say("What does the reminder say?", "It asks for money.", {"ws": ["reminder.pdf (Page 1)"], "warnings": [
        {"kind": "scam_signs", "file": "reminder.pdf", "signs": ["foreign_account"]}]})
    [say("Go on.") for _ in range(3)]
    for _ in range(3):
        assert cc.compact(chat_id, "m")["ok"]
        s = sec.read(stored(chat_id)[0])
        assert s["DOCUMENTS AND FILES"] == ["reminder.pdf"] and "reminder.pdf" in s[sec.WARNINGS][0]
        [say("Go on.") for _ in range(4)]


def test_right_to_left_text(chat, monkeypatch):
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    rent = "\u0627\u062c\u0627\u0631\u0647 \u06f1\u06f2\u066c\u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a."
    visit = "\u0642\u0631\u0627\u0631 \u0645\u0646 \u06f1\u06f4 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5 \u0633\u0627\u0639\u062a \u06f9:\u06f3\u06f0 \u0627\u0633\u062a."
    arabic = "\u0645\u0648\u0639\u062f\u064a \u064a\u0648\u0645 14 \u0645\u0627\u0631\u0633 2027\u060c \u0648\u0627\u0644\u0645\u0628\u0644\u063a 4500 \u062c\u0646\u064a\u0647."
    for text in (rent, visit, arabic):
        say(text)
        [say("\u0627\u062f\u0627\u0645\u0647 \u0628\u062f\u0647.") for _ in range(4)]
        assert cc.compact(chat_id, "m")["ok"]
    s = stored(chat_id)[0]
    assert all(t.rstrip(".") in s for t in (rent, visit, arabic)), s


def test_a_question_in_between_keeps_what_is_done(chat, monkeypatch):
    chat_id, say = chat

    def model(body, call):
        if call == 2:
            summaries.note_chat()            # the user asks while the second part is being read
        return forgetful(body, call)
    calls = use_model(monkeypatch, model)
    for f in FACTS:
        say(f, FILLER * 6)
    first = cc.compact(chat_id, "m")
    assert first["reason"] == "interrupted" and not first["ok"]
    text, upto = stored(chat_id)
    assert "K-SL 4711" in text and upto         # the first part is kept ...
    monkeypatch.setattr(summaries, "_last_chat", 0.0)
    seen = len(calls)
    say("Go on.")                    # one turn alone would wait for the next
    assert cc.compact(chat_id, "m")["ok"]
    assert "K-SL 4711" not in calls[seen].split("Messages to add:")[1]   # ... and not read again
    assert stored(chat_id)[1] > upto


def test_a_model_that_fails_leaves_the_summary_as_it_was(chat, monkeypatch):
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    say(FACTS[0])
    [say("Go on.") for _ in range(4)]
    assert cc.compact(chat_id, "m")["ok"]
    before = stored(chat_id)

    def broken(*a, **k):
        raise llm.LLMBackendError("gone")
    monkeypatch.setattr(llm.llm_service, "generate_chat", broken)
    [say("Go on.") for _ in range(4)]
    assert not cc.compact(chat_id, "m")["ok"]
    assert stored(chat_id) == before and chat_id not in cc._running      # and the next try may start


def test_an_edit_while_the_summary_is_written_drops_it(chat, monkeypatch):
    from app.db import models
    from app.db.session import SessionLocal
    chat_id, say = chat

    def model(body, call):
        db = SessionLocal()      # the user edits an early question: the messages from there on are new ones
        rows = db.query(models.Message).filter(models.Message.chat_id == chat_id).order_by(models.Message.id).all()
        at = datetime.utcnow()
        for r in rows[2:]:
            r.created_at, r.content = at, "something else"
        db.commit()
        db.close()
        return forgetful(body, call)
    use_model(monkeypatch, model)
    [say(f) for f in FACTS]
    assert cc.compact(chat_id, "m") == {"ok": False, "reason": "changed meanwhile"}
    assert stored(chat_id) == ("", None)


# ------------------------------------------------------------------------------------------------ room after a summary

SENTENCES = {   # one sentence of an answer in scripts that need more tokens for the same content
    "fa": "\u0627\u06cc\u0646 \u0645\u0648\u0636\u0648\u0639 \u0686\u0646\u062f \u0628\u062e\u0634 \u062f\u0627\u0631\u062f \u06a9\u0647 \u062f\u0631 \u0632\u0646\u062f\u06af\u06cc \u0631\u0648\u0632\u0645\u0631\u0647 \u0645\u0647\u0645 \u0627\u0633\u062a \u0648 \u0647\u0631 \u06a9\u062f\u0627\u0645 \u0631\u0627 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646 \u062f\u0631 \u062e\u0627\u0646\u0647 \u0628\u0631\u0631\u0633\u06cc \u06a9\u0631\u062f. ",
    "ar": "\u0644\u0647\u0630\u0627 \u0627\u0644\u0645\u0648\u0636\u0648\u0639 \u0623\u062c\u0632\u0627\u0621 \u0639\u062f\u0629 \u0645\u0647\u0645\u0629 \u0641\u064a \u0627\u0644\u062d\u064a\u0627\u0629 \u0627\u0644\u064a\u0648\u0645\u064a\u0629\u060c \u0648\u064a\u0645\u0643\u0646 \u0641\u062d\u0635 \u0643\u0644 \u0645\u0646\u0647\u0627 \u0641\u064a \u0627\u0644\u0628\u064a\u062a. ",
    "ja": "この話題には毎日の暮らしで大切な点がいくつかあり、それぞれ家で確かめることができます。",
    "zh": "这个话题有几个在日常生活中很重要的部分，每一个都可以在家里检查。",
    "de": "Das Thema hat einige Teile, die im Alltag wichtig sind, und jeden davon kann man zu Hause prüfen. "}


def _play(chat_id, say, turns, tokens, sentence, fixed=2900, window=8192, keep=None):
    """The chat as the app plays it: after every answer the numbers of the prompt decide about a summary. Returns the
    turns after which one was made."""
    from types import SimpleNamespace
    from app.db import models
    from app.db.session import SessionLocal
    answer = sentence * max(1, round(tokens / context_budget.estimate_tokens(sentence * 50) * 50))
    made = []
    for n in range(1, turns + 1):
        say(f"{sentence} {n}", answer)
        text, upto = stored(chat_id)
        db = SessionLocal()
        rows = db.query(models.Message).filter(models.Message.chat_id == chat_id, models.Message.id > (upto or 0)).all()
        fresh = context_budget.estimate_messages([{"content": r.content} for r in rows])
        db.close()
        summary = context_budget.estimate_tokens(text)
        report = {"window": window, "fixed_tokens": fixed + summary, "summary_tokens": summary, "fresh_tokens": fresh, "auto_summary": True,
                  "trigger_percent": 75, "has_summary": bool(text),
                  "budget": window - fixed - summary - context_budget.ANSWER_TOKENS - context_budget.safety_margin(window)}
        tasks = []
        cc.schedule(SimpleNamespace(add_task=lambda f, *a, **k: tasks.append((f, a, k))), chat_id, report, "m")
        for f, a, k in tasks:
            f(*a, **k)
        if stored(chat_id)[1] != upto:
            made.append(n)
    return made


@pytest.mark.parametrize("lang", sorted(SENTENCES))
def test_after_a_summary_there_is_room_for_several_turns(chat, monkeypatch, lang):
    """MSI, Persian, window 8192: the three turns kept word for word filled the window again by themselves, so from turn
    8 on a summary was made after almost every answer (11 in 24 turns, 40 to 50 s each)."""
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    made = _play(chat_id, say, 24, {"de": 450}.get(lang, 800), SENTENCES[lang])
    assert made and len(made) <= 8 and all(b - a >= 2 for a, b in zip(made, made[1:])), made


def test_short_turns_stay_word_for_word_as_the_user_set_it(chat, monkeypatch):
    from app.db import models
    from app.db.session import SessionLocal
    chat_id, say = chat
    use_model(monkeypatch, forgetful)
    assert _play(chat_id, say, 30, 150, SENTENCES["de"])
    db = SessionLocal()
    assert db.query(models.Message).filter(models.Message.chat_id == chat_id, models.Message.id > stored(chat_id)[1]).count() >= 6
    db.close()


def test_a_round_for_one_short_turn_is_not_made(chat, monkeypatch):
    chat_id, say = chat
    calls = use_model(monkeypatch, forgetful)
    [say("Go on.") for _ in range(6)]
    assert cc.compact(chat_id, "m")["ok"]
    say("Go on.")
    assert cc.compact(chat_id, "m") == {"ok": False, "reason": "too little new"} and len(calls) == 1
    say("Go on.")
    assert cc.compact(chat_id, "m")["ok"]


# ------------------------------------------------------------------------------------------------ one window per model

class _Reply:
    status_code = 200

    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data

    def iter_lines(self):   # the same answer for a request that reads it as a stream
        yield json.dumps(dict(self._data, done=True)).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def raise_for_status(self):
        return None


@pytest.fixture
def ollama(monkeypatch):
    """The num_ctx of every request, and what /api/ps says is loaded."""
    from app.core import netguard
    state = {"sizes": [], "loaded": []}

    def post(url, **k):
        state["sizes"].append(k["json"]["options"]["num_ctx"])
        return _Reply({"message": {"content": "ok"}})
    monkeypatch.setattr(netguard, "post", post)
    monkeypatch.setattr(netguard, "get", lambda url, **k: _Reply({"models": state["loaded"]}))
    monkeypatch.setattr(context_budget, "max_context", lambda model, now=None: 32768)
    for store in (model_window._context_used, model_window._chosen, model_window._loaded, model_window._smallest, context_budget._no_room):
        store.clear()
    yield state
    for store in (model_window._context_used, model_window._chosen, model_window._loaded, model_window._smallest, context_budget._no_room):
        store.clear()


def _chat_turn(monkeypatch, size):
    from types import SimpleNamespace
    from app.services import chat_settings
    prefs = chat_settings.clean({"context_sizes": {"m": size} if size else {}})
    options = {}
    req = SimpleNamespace(provider="ollama", base_url=None)
    msgs = cc.fit([{"role": "system", "content": "s"}, {"role": "user", "content": "hi"}], "m", req, options,
                  chat=SimpleNamespace(id=1, _chat_settings=prefs, pins=None))
    llm.llm_service.generate_chat("m", msgs, options=options)


def test_a_size_the_user_chose_is_used_by_every_feature(ollama, monkeypatch):
    short = [{"role": "user", "content": "a title for this chat"}]
    _chat_turn(monkeypatch, 16384)
    llm.llm_service.generate_chat("m", short, options={"num_predict": 1600})     # the summary, a side question, a title
    _chat_turn(monkeypatch, 16384)
    assert ollama["sizes"] == [16384, 16384, 16384]                # it was 16384, 4096, 16384: three loads of the model
    # nothing of a longer prompt is lost for it
    llm.llm_service.generate_chat("m", [{"role": "user", "content": "x" * 70000}])
    assert ollama["sizes"][-1] == 32768
    # back to automatic
    _chat_turn(monkeypatch, None)
    assert model_window.chosen_window("m") is None


def test_the_window_a_web_task_loaded_is_kept(ollama):
    short = [{"role": "user", "content": "hi"}]
    llm.llm_service.generate_chat("m", short)
    assert ollama["sizes"] == [4096]
    ollama["loaded"] = [{"name": "m:latest", "context_length": 16384}]
    model_window._loaded.clear()                                  # twenty seconds later
    llm.llm_service.generate_chat("m", short)
    assert ollama["sizes"][-1] == 16384
    ollama["loaded"] = []                                           # unloaded: small again
    model_window._loaded.clear()
    llm.llm_service.generate_chat("m", short)
    assert ollama["sizes"][-1] == 4096


def test_a_chat_never_starts_below_8192_when_the_pc_allows_it(ollama, monkeypatch):
    from app.services import chat_settings
    prefs = chat_settings.clean({"context_sizes": {"m": 4096}})
    _chat_turn(monkeypatch, None)
    _chat_turn(monkeypatch, 4096)                       # a size chosen in an older version
    assert ollama["sizes"] == [8192, 8192]
    assert chat_settings.engine_limit("m")["min"] == 8192
    assert chat_settings.window(prefs, "m", 4096) == 4096        # the model cannot read more
    context_budget._no_room["m"] = True                          # this PC has no memory for more
    assert chat_settings.window(prefs, "m", 32768) == 4096 and chat_settings.engine_limit("m")["min"] == 2048


def test_memory_decides_about_8192():
    gib = 1024 ** 3
    kv = 36 * 8 * 256 * 2
    assert context_budget.fits_in_memory({"ram_total": 16 * gib, "gpus": []}, 5 * gib, kv, 8192)
    assert not context_budget.fits_in_memory({"ram_total": 8 * gib, "gpus": []}, 9 * gib, kv, 8192)
    assert context_budget.fits_in_memory({}, 9 * gib, kv, 8192)  # unknown: as before


def test_a_window_of_4096_gets_a_short_summary(chat, monkeypatch):
    """Documents that leave the history no room (a budget below 0) were a reason to make no summary at all."""
    assert cc.needs_summary({"window": 4096, "budget": -300, "fixed_tokens": 3400, "fresh_tokens": 1300, "auto_summary": True})
    assert not cc.needs_summary({"window": 4096, "budget": -300, "fixed_tokens": 3400, "fresh_tokens": 300, "auto_summary": True})
    assert not cc.needs_summary({"window": 4096, "budget": -300, "fresh_tokens": 1300, "auto_summary": False})
    chat_id, say = chat
    sizes = []

    def generate(model, messages, stream=False, options=None, **k):
        sizes.append(context_budget.needed_window(messages, options["num_predict"]))
        return iter([forgetful(messages[1]["content"], 0)])
    monkeypatch.setattr(llm.llm_service, "generate_chat", generate)
    for i in range(3):
        for f in FACTS[i * 3:i * 3 + 3]:
            say(f)
        [say("Go on.") for _ in range(3)]
        assert cc.compact(chat_id, "m", window=4096)["ok"]
    text = stored(chat_id)[0]
    assert max(sizes) <= 4096, sizes                                # the request for it fits as well
    assert context_budget.estimate_tokens(text) <= sec.room(4096) < 650
    assert "K-SL 4711" in text and "DE89 3704 0044 0532 0130 00" in text
