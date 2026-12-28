"""Fewer, better-ordered passages for models of 4 billion parameters and below (small_model.py, harness idea I)."""
from app.services import retrieval_plan, small_model

from test_retrieval_plan import _Collection, _Rag, _hit


def _plan(rag, model, monkeypatch, window_tokens=16384, **search):
    monkeypatch.setattr(retrieval_plan.context_budget, "window_for", lambda m, p, b: window_tokens)
    return retrieval_plan.retrieve(rag, model=model, provider="ollama", base_url=None, workspace_id=1, user_id=2,
                                   query_text="q", use_kb=False, use_context_compression=False, **search)


def _scored(n, file="a.md"):
    return [{**_hit(i, file), "content": f"passage {i} of {file} with its own words {i * 7}", "_rerank_score": 0.9 - i * 0.01}
            for i in range(n)]


def test_the_size_comes_from_the_name_when_ollama_does_not_list_it(monkeypatch):
    monkeypatch.setattr(small_model, "_listed_size", lambda m: None)
    assert small_model.billions("qwen3:4b") == 4.0
    assert small_model.billions("gemma3n:e4b") == 4.0
    assert small_model.billions("llama3.2:3b-instruct-q4_K_M") == 3.0
    assert small_model.billions("hf.co/user/Model-GGUF:Q4_K_M") is None
    assert small_model.billions("qwen3:14b") == 14.0


def test_ollamas_own_number_counts_first(monkeypatch):
    class _Llm:
        @staticmethod
        def get_detailed_models():
            return [{"name": "mymodel:latest", "details": {"parameter_size": "3.8B"}}]
    import app.services.llm_service as llm
    monkeypatch.setattr(llm, "llm_service", _Llm)
    small_model._cache.clear()
    assert small_model.billions("mymodel") == 3.8
    small_model._cache.clear()


def test_the_switch_is_off_by_default(monkeypatch):
    monkeypatch.delenv("STARKLLM_SMALL_MODEL_CONTEXT", raising=False)
    monkeypatch.setattr(small_model, "_listed_size", lambda m: None)
    assert not small_model.applies("qwen3:4b")
    monkeypatch.setenv("STARKLLM_SMALL_MODEL_CONTEXT", "1")
    assert small_model.applies("qwen3:4b") and small_model.applies("gemma3:4b")
    assert not small_model.applies("qwen3:8b") and not small_model.applies("qwen3:14b")
    assert not small_model.applies("unknown-model")   # unknown size: not small


def test_a_small_model_gets_ten_pieces_best_first_without_repeats(monkeypatch):
    monkeypatch.setenv("STARKLLM_SMALL_MODEL_CONTEXT", "1")
    monkeypatch.setattr(small_model, "_listed_size", lambda m: None)
    hits = _scored(60)
    hits[1] = {**hits[1], "content": hits[0]["content"]}            # the same text twice
    hits[2] = {**hits[2], "content": "of a.md with its own"}        # held inside the first piece
    rag = _Rag(_Collection(400), ws=hits)
    ws_res, _ = _plan(rag, "qwen3:4b", monkeypatch)
    assert len(ws_res) <= small_model.MAX_PASSAGES
    texts = [r["content"] for r in ws_res]
    assert len(texts) == len(set(texts)) and "of a.md with its own" not in texts
    scores = [r["_rerank_score"] for r in ws_res]
    assert scores == sorted(scores, reverse=True) and ws_res[0]["id"] == hits[0]["id"]
    # the same search for a larger model keeps the 24 pieces of 2.8.1
    ws_res, _ = _plan(rag, "qwen3:14b", monkeypatch)
    assert len(ws_res) == 24


def test_a_small_model_reads_the_whole_workspace_only_under_a_lower_ceiling(monkeypatch):
    monkeypatch.setenv("STARKLLM_SMALL_MODEL_CONTEXT", "1")
    monkeypatch.setattr(small_model, "_listed_size", lambda m: None)
    rag = _Rag(_Collection(40, text="word " * 140), ws=_scored(40))   # about 7,500 tokens: fits 32768 whole
    ws_res, _ = _plan(rag, "qwen3:14b", monkeypatch, window_tokens=32768)
    assert all(r.get("_whole_workspace") for r in ws_res)
    ws_res, _ = _plan(rag, "qwen3:4b", monkeypatch, window_tokens=32768)
    assert not any(r.get("_whole_workspace") for r in ws_res) and len(ws_res) <= small_model.MAX_PASSAGES


def test_a_piece_with_the_exact_code_always_stays():
    pieces = _scored(15)
    pieces[14] = {**pieces[14], "_exact_code": True}
    chosen = small_model.choose(pieces, 10)
    assert len(chosen) == 10 and pieces[14] in chosen and pieces[0] is chosen[0]


def test_nearly_the_same_words_is_a_repeat():
    a = {"content": "Die Miete beträgt ab 1. Januar 2027 monatlich 850,00 EUR warm."}
    b = {"content": "Die Miete beträgt ab 1. Januar 2027 monatlich 850,00 EUR warm. Seite 2"}
    c = {"content": "Kündigungsfrist drei Monate zum Monatsende."}
    assert small_model.without_repeats([b, a, c]) == [b, c]
