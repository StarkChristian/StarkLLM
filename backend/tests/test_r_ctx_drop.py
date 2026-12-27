"""R-CTX-DROP, the part without a model (Line R's regression item for the chosen chat window, Topol 2.9.0): a
single-turn question on a workspace that fits whole in the engine's window (24576) but not in a chosen 8192. Before,
the plan read it whole and the chat step then left passages out; now the plan uses the chosen window and nothing is
left out. The prompt is built as chat.py builds it (passage labels, the search's order)."""
import pytest

from app.services import chat_settings, context_budget as cb, retrieval_plan, search_rank, small_cpu
from app.services.chat_pipeline.citations import _build_citation_label, _citation_filename
from app.services.untrusted import BEGIN_DATA, END_DATA

LETTERS = ["a_lease", "b_gas_bill", "c_tax_notice", "d_insurance", "e_bank", "f_doctor", "g_school", "h_phone"]
RULES = "Answer from the documents. " * 400   # the system prompt without the documents, about 3,000 tokens
QUESTION = "When is the gas bill due, and how much is it?"


def _pieces():
    return [(f"{name}_c{c}", f"{name}.txt",
             f"{name} part {c}: " + " ".join(f"line {i} of {name} with an amount of EUR {c}{i}.50 due" for i in range(16)))
            for name in LETTERS for c in range(3)]


class _Collection:
    def __init__(self, pieces):
        self.pieces = pieces

    def count(self):
        return len(self.pieces)

    def get(self, include=None):
        return {"ids": [p[0] for p in self.pieces], "documents": [p[2] for p in self.pieces],
                "metadatas": [{"file_name": p[1], "source": p[1], "chunk": int(p[0].rsplit("_c", 1)[1]) + 1} for p in self.pieces]}


class _Rag:
    """The search finds the gas bill first, then the other letters in the order of the workspace."""
    def __init__(self, pieces):
        self.collection = _Collection(pieces)

    def get_or_create_collection(self, workspace_id, user_id):
        return self.collection

    def query_merged(self, n_results, max_ws_chars, **search):
        ranked = sorted(self.collection.pieces, key=lambda p: (not p[1].startswith("b_gas"), p[0]))[:n_results]
        return [{"id": p[0], "content": p[2], "metadata": {"file_name": p[1], "chunk": int(p[0].rsplit("_c", 1)[1]) + 1},
                 "_vector_sim": 0.9 - 0.01 * i} for i, p in enumerate(ranked)], []


CHOSEN = {"context_sizes": {"qwen3:8b": 4096}}   # the kit's "ctx 4096": the chat runs in SMALLEST_CHAT (8192)


def _turn(plan_prefs, chat_window):
    """One single-turn answer: the plan made with plan_prefs, the prompt fitted to chat_window (chat_compaction.fit: the
    chosen size, else the engine's window)."""
    ws, _kb = retrieval_plan.retrieve(_Rag(_pieces()), model="qwen3:8b", provider="ollama", base_url=None,
                                      workspace_id=1, user_id=1, query_text=QUESTION, use_kb=False,
                                      use_context_compression=False, prefs=plan_prefs)
    body = "\n\n".join(f"[Document: {_build_citation_label(r)[0]}]\n{r['content']}" for r in ws)
    order = {_build_citation_label(r)[0]: (i, _citation_filename(r.get("metadata") or {}))
             for i, r in enumerate(search_rank.best_first(ws))}
    messages = [{"role": "system", "content": f"{RULES}\n<<<{BEGIN_DATA}>>>\n{body}\n<<<{END_DATA}>>>"},
                {"role": "user", "content": QUESTION}]
    numbers = {}
    out = cb.fit_chat_messages(messages, chat_window, numbers=numbers, order=order)
    return ws, out, numbers


@pytest.fixture(autouse=True)
def _engine(monkeypatch):
    monkeypatch.setattr(cb, "window_for", lambda *a, **k: 24576)
    monkeypatch.setattr(small_cpu, "active", lambda *a, **k: False)


def test_before_the_fix_a_chosen_8192_cut_the_workspace_read_whole():
    """What Topol logged on 2.9.0 ("too little room in window 8192: N passage(s) left out"): the chat ran in the chosen
    8192, but the plan ignored the choice and read the workspace whole for the engine's 24576."""
    ws, _out, numbers = _turn(None, cb.SMALLEST_CHAT)
    assert len(ws) == len(_pieces()) and all(r.get("_whole_workspace") for r in ws)
    assert numbers["documents_left_out"]


def test_no_size_chosen_the_workspace_is_read_whole_and_nothing_is_left_out():
    """The default: plan and chat both use the engine's window."""
    ws, out, numbers = _turn(chat_settings.clean({}), 24576)
    assert len(ws) == len(_pieces()) and all(r.get("_whole_workspace") for r in ws)
    assert numbers["documents_left_out"] == [] and "could not be given to you in full" not in out[0]["content"]


def test_after_the_fix_a_chosen_8192_leaves_nothing_out_of_a_single_turn():
    ws, out, numbers = _turn(CHOSEN, cb.SMALLEST_CHAT)
    assert not any(r.get("_whole_workspace") for r in ws) and 0 < len(ws) < len(_pieces())
    assert numbers["documents_left_out"] == [] and numbers["dropped"] == 0
    assert "b_gas_bill.txt" in out[0]["content"]          # the letter asked about is among the passages
    assert "could not be given to you in full" not in out[0]["content"]


def test_the_plan_logs_the_chosen_window(caplog):
    caplog.set_level("INFO", logger="app.services.retrieval_plan")
    _turn(CHOSEN, cb.SMALLEST_CHAT)
    assert any(f"window={cb.SMALLEST_CHAT} " in r.getMessage() for r in caplog.records)


# ---- the engine's own token counts (#561): the plan counts the window as fit() does --------------------------------

def _sized(tokens: int):
    """Pieces of the workspace adding up to just under `tokens` as the plan counts them (estimate + header each)."""
    text = "Rent and deposit of the flat, paid on the first of the month to the account of the landlord. " * 7
    each = cb.estimate_tokens(text) + retrieval_plan.PIECE_HEADER_TOKENS
    return [(f"{LETTERS[i % 8]}_c{i}", f"{LETTERS[i % 8]}.txt", text) for i in range(max(1, (tokens - 1) // each))]


def _default_turn(pieces, monkeypatch, factor):
    monkeypatch.setitem(cb._calibration, ("qwen3:8b", "latin"), factor)
    monkeypatch.setattr(_Rag, "__init__", lambda self, _p: setattr(self, "collection", _Collection(pieces)))
    corrected = int(24576 / cb.correction("qwen3:8b", [{"content": RULES}]))  # what chat_compaction.fit passes on
    return _turn(chat_settings.clean({}), corrected)


def test_with_a_correction_above_one_a_workspace_just_under_the_whole_limit_loses_nothing(monkeypatch):
    factor = 1.6
    limit = retrieval_plan.whole_budget(int(24576 / factor))
    ws, out, numbers = _default_turn(_sized(limit), monkeypatch, factor)
    assert all(r.get("_whole_workspace") for r in ws)                     # still read whole
    assert numbers["documents_left_out"] == [] and "could not be given to you in full" not in out[0]["content"]


def test_with_a_correction_above_one_a_workspace_over_the_corrected_limit_gets_the_best_passages(monkeypatch):
    """Under the uncounted limit (24576) but over the counted one: before, read whole and then cut by fit()."""
    factor = 1.6
    pieces = _sized(retrieval_plan.whole_budget(24576))
    assert sum(cb.estimate_tokens(p[2]) + retrieval_plan.PIECE_HEADER_TOKENS for p in pieces) > retrieval_plan.whole_budget(int(24576 / factor))
    ws, out, numbers = _default_turn(pieces, monkeypatch, factor)
    assert not any(r.get("_whole_workspace") for r in ws)
    assert numbers["documents_left_out"] == []


def test_largest_correction():
    assert cb.largest_correction("never-seen:1b") == 1.0
