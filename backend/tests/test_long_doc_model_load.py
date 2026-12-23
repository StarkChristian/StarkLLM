"""Reading a long document loads each model once (summaries.py, kb_service.py, embed_job.py).

An Ollama that keeps a model loaded for its keep_alive after each request (5 minutes when nothing is said) and loads
it again when a request asks for another window (num_ctx) counts the loads. A slow PC: every summary takes 6 minutes,
and a laptop on mains power rests as long after it."""
import re

import pytest

from app.services import always_thinks, context_budget, model_fit, model_stay, model_window
from app.services import llm_service as L
from app.services import summaries as S

MINUTE = 60.0


def seconds(keep):
    if keep is None:
        return 5 * MINUTE
    if isinstance(keep, (int, float)):
        return float(keep)
    n, unit = re.fullmatch(r"(\d+)([smh])", keep).groups()
    return int(n) * {"s": 1, "m": 60, "h": 3600}[unit]


class Ollama:
    def __init__(self, call_seconds=6 * MINUTE):
        self.now, self.call_seconds = 1_000_000.0, call_seconds
        self.loaded = {}                   # model -> (num_ctx, unloaded at)
        self.loads, self.calls = [], []

    def time(self):
        return self.now

    def chat(self, url, payload, once=None):
        model, ctx = payload["model"], payload["options"]["num_ctx"]
        self.calls.append({"num_ctx": ctx, "keep_alive": payload.get("keep_alive")})
        held = self.loaded.get(model)
        if not held or held[1] < self.now or held[0] != ctx:
            self.loads.append(ctx)
        self.now += self.call_seconds
        self.loaded[model] = (ctx, self.now + seconds(payload.get("keep_alive")))
        return {"message": {"role": "assistant", "content": f"summary {len(self.calls)}"}}

    def window(self, model, now=None):
        held = self.loaded.get(model)
        return held[0] if held and held[1] >= self.now else 0


@pytest.fixture
def ollama(monkeypatch):
    o = Ollama()
    monkeypatch.setattr(L.ollama_first_token, "whole", o.chat)
    monkeypatch.setattr(L.netguard, "check_model", lambda m: None)
    monkeypatch.setattr(always_thinks, "always_thinks", lambda m: False)
    monkeypatch.setattr(model_window, "loaded_window", o.window)
    for name in ("_context_used", "_chosen", "_smallest", "_loaded"):
        monkeypatch.setattr(model_window, name, {})
    monkeypatch.setattr(S.time, "time", o.time)
    monkeypatch.setattr(S, "_sleep", lambda s, stop=None: setattr(o, "now", o.now + s))
    monkeypatch.setattr(S, "_power", lambda: "mains")
    monkeypatch.setattr(S, "_gpu_temperature", lambda: None)
    monkeypatch.setattr(S, "_last_chat", 0)
    monkeypatch.delenv("STARKLLM_SUMMARY_PACE", raising=False)
    monkeypatch.setattr(context_budget, "_hardware", lambda: {"ram_total": 32 * context_budget.GIB})
    monkeypatch.setattr(model_fit, "_memory", lambda: (32 * context_budget.GIB, 16 * context_budget.GIB))
    return o


WHALE = "\u767d\u9be8\u306f\u6d77\u3092\u6cf3\u3050\u3002"     # Japanese: many more tokens per character


def book():
    """40 pages: short English ones first (a 4096 window holds their section), long Japanese ones after (more)."""
    return [{"text": ("Ahab walks the deck. " * 15).strip() if p <= 10 else WHALE * 150, "page": p, "order": p, "section": ""}
            for p in range(1, 41)]


def test_a_long_document_loads_the_model_once_with_one_window(ollama):
    data = S.build(book(), name="moby-dick.pdf")
    assert data["document"] and len(ollama.calls) >= 5
    assert ollama.loads == [ollama.calls[0]["num_ctx"]], ollama.loads        # one load: no new size, no unload in a rest
    assert len({c["num_ctx"] for c in ollama.calls}) == 1
    assert [c["keep_alive"] for c in ollama.calls] == [S.JOB_HOLD] * (len(ollama.calls) - 1) + [None]


def test_the_window_holds_the_longest_section(ollama):
    S.build(book(), name="moby-dick.pdf")
    first = ollama.calls[0]["num_ctx"]
    section = max(S.plan_sections(book()), key=lambda s: len(s["text"]))["text"]
    assert context_budget.needed_window([{"role": "user", "content": section}], S._max_tokens(120)) <= first


def test_short_of_memory_the_model_is_not_held_but_keeps_its_window(ollama, monkeypatch):
    monkeypatch.setattr(model_stay, "memory_is_short", lambda hw, free, loaded: True)
    S.build(book(), name="moby-dick.pdf")
    assert all(c["keep_alive"] is None for c in ollama.calls)
    assert len({c["num_ctx"] for c in ollama.calls}) == 1


def test_a_request_larger_than_the_window_still_gets_room(ollama, monkeypatch):
    monkeypatch.setattr(S, "_job_window", lambda sections: 4096)
    S._job.window = 4096
    try:
        S._ask("Summarize.", "word " * 6000, 120)
    finally:
        S._job.window = None
    assert ollama.calls[-1]["num_ctx"] > 4096


def test_after_the_build_nothing_is_left_for_other_requests(ollama):
    S.build(book(), name="moby-dick.pdf")
    assert getattr(S._job, "window", None) is None and getattr(S._job, "hold", None) is None


class Wire:
    def __init__(self):
        self.bodies = []

    def post(self, url, feature=None, json=None, timeout=None, **kw):
        self.bodies.append(json)
        n = len(json["input"])

        class R:
            def raise_for_status(self):
                pass

            def json(self):
                return {"embeddings": [[0.1]] * n}
        return R()


def test_reindex_of_one_knowledge_base_document_keeps_the_embedding_model_between_its_pages(monkeypatch):
    from app.services import kb_service as K
    from app.services.llm_service import llm_service
    w = Wire()
    monkeypatch.setattr(L.netguard, "post", w.post)
    monkeypatch.setattr(llm_service, "_check_embedding_model", lambda m: None)

    def query(model):                             # the reading of the pages, in place of the database's answer
        for _ in range(3):                        # each page is cut by meaning: one embedding request per page
            llm_service.generate_embeddings_batch("nomic-embed-text", ["a", "b"])
        return type("Q", (), {"filter": lambda self, *a: self, "first": lambda self: None})()
    db = type("Db", (), {"query": lambda self, model: query(model)})()
    K.kb_service.index_document(db, 7, rebuild=True)    # as "Re-index" of one document calls it (api/knowledge_base.py)
    assert [b.get("keep_alive", "unset") for b in w.bodies] == ["unset"] * 3 + [0]   # released once, at the end
