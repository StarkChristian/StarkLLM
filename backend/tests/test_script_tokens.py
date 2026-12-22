"""The token estimate per script, and a long Persian chat on a small PC (22 Dec 2026).

Test PC with 8 GB and no graphics card, Ollama, qwen3:4b-instruct: a long Persian chat lost its early facts and broke
down near message 28, close to out of memory; the same chat in German and English held. Two causes, both measured here:

1. context_budget.estimate_tokens counted Arabic script at 1.8 characters per token and Devanagari at 2.5. Counted
   with a real multilingual byte-pair tokenizer (the one of Whisper large-v3, the only tokenizer on the build PC
   without a download; the tokenizer of Qwen or Gemma was not at hand, so the figures are a stand-in for it), on the
   long-chat scenarios (eval/long-chat/scenarios) and on the texts of the app:

       language   characters per token (chat / app texts)   estimate : real, before   after
       en         3.51                                        1.13                      1.13
       de         3.20 / 3.27                                 1.04 / 0.94               the same
       fa         1.45 / 1.49                                 0.75 / 0.72               1.02 / 1.02
       ar         1.80 / 1.76                                 0.91 / 0.85               1.22 / 1.20
       hi         0.97 (app texts)                            0.36                      1.00
       ru         2.77 (app texts)                            1.03                      1.03
       zh         1.09 / 0.94                                 0.84 / 0.74               the same (see below)
       ja         1.26                                        1.03 / 1.06               the same

   A Persian prompt was a quarter larger than counted, a Hindi one nearly three times: the window asked for (num_ctx)
   was too small and Ollama cut the beginning of the prompt, where the summary and the first turns are.
   Chinese is left as it is: the models the app installs have many Chinese words in their vocabulary (Qwen's own
   figure is 1.5 to 1.8 characters per token), and after an answer the engine's own count corrects the estimate (#561).
   REFERENCE below holds the measured figures; with a tokenizer file at hand (STARK_TOKENIZER_JSON, package
   `tokenizers`) the same test counts with it instead.

2. The chat was fitted to a window of 16384 on every PC, also where the model with that window does not fit in the
   memory (8 GB: about 5.9 GB for qwen3:4b). A Persian chat needs more tokens for the same words, so only it grew
   into that window.
"""
import os
import pathlib
import re
import uuid

import pytest

from app.services import context_budget as cb

SCENARIOS = pathlib.Path(__file__).resolve().parents[2] / "eval" / "long-chat" / "scenarios"
GIB = 1024 ** 3
# characters per token of a whole text in that language, measured as described above (the larger of the two figures)
REFERENCE = {"en": 3.51, "de": 3.27, "fa": 1.49, "ar": 1.80, "hi": 0.97, "ru": 2.77}
HINDI = ("\u0915\u0930 \u0915\u093e\u0930\u094d\u092f\u093e\u0932\u092f \u092e\u0947\u0902 \u092e\u0947\u0930\u0940 "
         "\u092e\u0941\u0932\u093e\u0915\u093e\u0924 \u091c\u0928\u0935\u0930\u0940 \u0915\u094b \u0915\u092e\u0930\u093e "
         "\u092e\u0947\u0902 \u0939\u0948\u0964 \u0915\u094d\u092f\u093e \u0906\u092a \u0938\u092e\u091d\u093e "
         "\u0938\u0915\u0924\u0947 \u0939\u0948\u0902 \u0915\u093f \u0938\u0930\u094d\u0926\u093f\u092f\u094b\u0902 "
         "\u092e\u0947\u0902 \u0939\u0940\u091f \u092a\u0902\u092a \u0915\u0948\u0938\u0947 \u0915\u093e\u092e "
         "\u0915\u0930\u0924\u0947 \u0939\u0948\u0902?")
RUSSIAN = ("\u041c\u043e\u044f \u0432\u0441\u0442\u0440\u0435\u0447\u0430 \u0432 "
           "\u043d\u0430\u043b\u043e\u0433\u043e\u0432\u043e\u0439 \u0438\u043d\u0441\u043f\u0435\u043a\u0446\u0438\u0438 "
           "\u043d\u0430\u0437\u043d\u0430\u0447\u0435\u043d\u0430 \u043d\u0430 \u044f\u043d\u0432\u0430\u0440\u044c. "
           "\u041c\u043e\u0436\u0435\u0448\u044c \u043e\u0431\u044a\u044f\u0441\u043d\u0438\u0442\u044c, \u043a\u0430\u043a "
           "\u0442\u0435\u043f\u043b\u043e\u0432\u044b\u0435 \u043d\u0430\u0441\u043e\u0441\u044b "
           "\u0440\u0430\u0431\u043e\u0442\u0430\u044e\u0442 \u0437\u0438\u043c\u043e\u0439?")
_ARABIC_SCRIPT = re.compile("[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff]")


def _text(lang: str) -> str:
    if lang == "hi":
        return HINDI
    if lang == "ru":
        return RUSSIAN
    return (SCENARIOS / f"{lang}.txt").read_text(encoding="utf-8")


def _tokenizer():
    path = os.environ.get("STARK_TOKENIZER_JSON")
    if not path:
        return None
    from tokenizers import Tokenizer
    tk = Tokenizer.from_file(path)
    return lambda s: len(tk.encode(s, add_special_tokens=False).ids)


def real_tokens(text: str, lang: str = None) -> float:
    """The realistic size of a text: counted by the tokenizer when one is at hand, else from the measured figures."""
    count = _tokenizer()
    if count:
        return count(text)
    if lang is None:   # one message of a prompt: Persian when a third of it is in Arabic script (the rest is spaces)
        lang = "fa" if len(_ARABIC_SCRIPT.findall(text)) > len(text) / 3 else "en"
    return len(text) / REFERENCE[lang]


def _old_estimate(s: str) -> int:
    """estimate_tokens as it was before this change, for texts in Latin script."""
    import math
    digits = len(re.findall(r"\d", s))
    return int(math.ceil(digits + (len(s) - digits) / 3.5))


@pytest.mark.parametrize("lang", ["fa", "ar", "hi", "ru"])
def test_the_estimate_is_not_below_the_real_size_in_token_heavy_scripts(lang):
    text = _text(lang)
    assert cb.estimate_tokens(text) >= 0.95 * real_tokens(text, lang), lang


@pytest.mark.parametrize("lang", ["en", "de", "es", "fr", "it", "tr"])
def test_latin_script_is_counted_as_before(lang):
    text = _text(lang)
    assert not _ARABIC_SCRIPT.search(text)
    assert cb.estimate_tokens(text) == _old_estimate(text)


def test_chinese_and_japanese_are_counted_as_before():
    for lang in ("zh", "ja"):
        text = _text(lang)
        cjk = len(cb._CJK.findall(text))
        digits = len(re.findall(r"\d", text))
        assert cjk > len(text) / 3
        assert cb.estimate_tokens(text) == -(-(cjk * 3.5 + digits * 3.5 + (len(text) - cjk - digits)) // 3.5)


def test_every_character_is_counted_once():
    mixed = "abc \u0633\u0644\u0627\u0645\u200c\u0647\u0627 \u0915\u093e\u092e \u043c\u0438\u0440 \u4e2d\u6587 12"
    n = cb._script_counts(mixed)
    assert n == {"cjk": 2, "arabic": 6, "indic": 3, "other": 3, "joiners": 1}
    assert cb.main_script([{"content": HINDI}]) == "indic"
    assert cb.main_script([{"content": _text("fa")[:2000]}]) == "arabic"
    assert cb.main_script([{"content": _text("de")[:2000]}]) == "latin"


# ------------------------------------------------------------------------------------------------ the window and the memory

def _show(ctx=40960, layers=36, heads=32, kv=8, key=128, arch="qwen3"):
    return {"model_info": {"general.architecture": arch, f"{arch}.context_length": ctx, f"{arch}.block_count": layers,
                           f"{arch}.attention.head_count": heads, f"{arch}.attention.head_count_kv": kv,
                           f"{arch}.attention.key_length": key, f"{arch}.attention.value_length": key}}


QWEN_4B = 2.6e9   # bytes of qwen3:4b


def _pc(monkeypatch, ram_gib, gpus=()):
    cb._cache.clear()
    monkeypatch.setattr(cb, "_show", lambda model: _show())
    monkeypatch.setattr(cb, "_model_bytes", lambda model: QWEN_4B)
    monkeypatch.setattr(cb, "_hardware", lambda: {"ram_total": ram_gib * GIB, "gpus": list(gpus)})
    monkeypatch.setattr(cb.settings, "CONTEXT_MAX_TOKENS", 32768, raising=False)


def test_a_pc_with_little_memory_gets_the_window_it_can_hold(monkeypatch):
    _pc(monkeypatch, 8)
    assert cb.max_context("qwen3:4b") == 8192          # 16384 would be about 5.9 GB of the 4 GB a model may use
    assert cb.known_context("qwen3:4b") == 8192 and cb.known_context("never asked") is None
    _pc(monkeypatch, 16)
    assert cb.max_context("qwen3:4b") == 16384         # as before
    _pc(monkeypatch, 8, [{"kind": "discrete", "vram_total": 8 * GIB}])
    assert cb.max_context("qwen3:4b") >= 16384         # a graphics card holds it
    cb._cache.clear()
    monkeypatch.setattr(cb, "_hardware", lambda: {})
    assert cb.max_context("qwen3:4b") == 16384         # figures unknown: as before
    cb._cache.clear()


def test_num_ctx_is_never_larger_than_the_window_the_chat_was_fitted_to(monkeypatch):
    from app.services import model_window
    _pc(monkeypatch, 8)
    monkeypatch.setattr(model_window, "loaded_window", lambda *a, **k: 0)
    monkeypatch.setattr(model_window, "_context_used", {})
    monkeypatch.setattr(model_window, "_chosen", {})
    prompt = [{"role": "user", "content": "a" * 3 * 10000}]           # about 8,600 tokens: more than 8192, less than 16384
    assert model_window.request_window("unknown-model", prompt) == 16384   # a model the chat never asked about: as before
    assert cb.max_context("qwen3:4b") == 8192
    assert model_window.request_window("qwen3:4b", prompt) == 8192
    cb._cache.clear()


# ------------------------------------------------------------------------------------------------ 30 turns in Persian

TURNS = 30
FACT_CHARS = 90   # of a planted fact: enough for the name and the address
FACT_TURNS = (0, 2)   # the user's name and wish (turn 1) and the old flat (turn 3); the rent of turn 2 is corrected later
WINDOW_8GB = 8192


def _turns(lang: str) -> list:
    """The first 30 messages of the user in the long-chat scenarios of that language, pasted letters with them."""
    out = []
    for line in _text(lang).splitlines():
        if line.startswith("> "):
            out.append(line[2:])
        elif line.startswith("  ") and out:
            out[-1] += "\n" + line.strip()
        if len(out) > TURNS:
            break
    return out[:TURNS]


@pytest.fixture
def small_pc(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services import model_window
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"script_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Scripts", user_id=u.id)
        db.add(ws)
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    _pc(monkeypatch, 8)
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    monkeypatch.setattr(model_window, "loaded_window", lambda *a, **k: 0)
    monkeypatch.setattr(model_window, "_context_used", {})
    monkeypatch.setattr(model_window, "_chosen", {})
    monkeypatch.setattr(model_window, "_smallest", {})
    monkeypatch.setattr(cb, "_calibration", {})
    state = {"turn": 0, "sent": {}, "summaries": 0, "answer": "", "facts": []}

    def model(model_name, messages, stream=False, options=None, *a, **k):
        options = dict(options or {})
        # as llm_service does for the Ollama on this PC
        num_ctx = options.get("num_ctx") or model_window.request_window(model_name, messages, options.get("num_predict"))
        first = str((messages or [{}])[0].get("content") or "")
        if "running summary" in first.lower():
            state["summaries"] += 1
            # what a careful model writes: the facts of the first turns word for word, from the messages or from the
            # summary so far (the plumbing is tested here, not how well a model summarises)
            asked = "\n".join(str(m.get("content") or "") for m in messages)
            kept = []
            for ln in asked.splitlines():
                bare = ln.split(":", 1)[1].strip() if ln.lower().startswith("user:") else ln.lstrip("- ")
                if any(bare.startswith(f) for f in state["facts"]) and bare[:FACT_CHARS] not in kept:
                    kept.append(bare[:FACT_CHARS])
            text = "FACTS THE USER GAVE:\n" + "\n".join(f"- {k}" for k in kept or ["none"])
            state["summary_calls"] = state.get("summary_calls", []) + [(num_ctx, messages)]
        else:
            state["sent"][state["turn"]] = (num_ctx, messages, options.get("num_predict"))
            text = state["answer"]
        if stream:
            return iter([text[i:i + 200] for i in range(0, len(text), 200)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    yield TestClient(app), {"Authorization": f"Bearer {create_access_token({'sub': name})}"}, ws_id, state
    cb._cache.clear()


def _play(small_pc, lang: str) -> dict:
    client, headers, ws_id, state = small_pc
    turns, chat_id = _turns(lang), None
    assert len(turns) == TURNS
    state["facts"] = [turns[i].splitlines()[0][:FACT_CHARS] for i in FACT_TURNS]
    state["answer"] = (" ".join(turns[4:9]))[:900]   # an answer of a small model, in the language of the chat
    for n, text in enumerate(turns, 1):
        state["turn"] = n
        body = {"workspace_id": ws_id, "message": text, "stream": False, "model": "qwen3:4b", "language": lang}
        if chat_id:
            body["chat_id"] = chat_id
        r = client.post("/api/v1/chat/", headers=headers, json=body)
        assert r.status_code == 200, r.text
        chat_id = chat_id or int(r.headers["X-Chat-ID"])
    rows = {}
    for n, (num_ctx, messages, num_predict) in state["sent"].items():
        real = sum(real_tokens(str(m.get("content") or "")) + cb.MESSAGE_OVERHEAD for m in messages)
        rows[n] = {"num_ctx": num_ctx, "estimate": cb.estimate_messages(messages), "real": int(real),
                   "answer": cb.answer_tokens(num_predict), "text": "\n".join(str(m.get("content") or "") for m in messages)}
    return {"rows": rows, "turns": turns, "summaries": state["summaries"], "summary_calls": state.get("summary_calls", [])}


def _facts_are_read(out: dict) -> None:
    """What the user said in turns 1 and 3 is still read at turn 30, word for word or in the summary, and those turns
    have left the prompt by then: the summary is what keeps them. (A line of the summary has no space at its end.)"""
    assert out["summaries"] >= 1
    last = out["rows"][TURNS]["text"]
    for i in FACT_TURNS:
        assert out["turns"][i].splitlines()[0][:FACT_CHARS].strip() in last, i + 1


def test_a_long_persian_chat_fits_its_window_and_keeps_the_early_facts(small_pc):
    out = _play(small_pc, "fa")
    rows = out["rows"]
    print("\nPERSIAN CHAT " + " ".join(f"{n}:{r['estimate']}/{r['real']}/{r['num_ctx']}" for n, r in sorted(rows.items())))
    for n, r in sorted(rows.items()):
        assert r["num_ctx"] <= WINDOW_8GB, (n, r["num_ctx"])                       # what the memory of this PC holds
        assert r["real"] + r["answer"] <= r["num_ctx"], (n, r["real"], r["num_ctx"])  # nothing for Ollama to cut
    for num_ctx, messages in out["summary_calls"]:
        real = sum(real_tokens(str(m.get("content") or "")) + cb.MESSAGE_OVERHEAD for m in messages)
        assert num_ctx <= WINDOW_8GB and real <= num_ctx, (num_ctx, real)
    _facts_are_read(out)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_the_same_chat_in_german_and_english_holds_as_before(small_pc, lang):
    out = _play(small_pc, lang)
    for n, r in sorted(out["rows"].items()):
        assert r["num_ctx"] <= WINDOW_8GB and r["real"] + r["answer"] <= r["num_ctx"], (n, r)
    _facts_are_read(out)
