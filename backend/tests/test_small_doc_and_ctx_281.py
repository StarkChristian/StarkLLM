"""Two defects of the beta.4 eval (13 Dec 2026, #281):

A) a 1.2 kB payslip (.txt, two pieces of RAG_CHUNK_SIZE 700) lost its second half: in "best" mode only piece 1 was
   found, at a low rank, and the neighbours added nothing (a small document was only completed when two pieces were
   found, and the neighbour budget was spent in rank order).
B) a Persian answer was cut off: num_ctx 16384 was chosen for a prompt of 16148 real tokens (the estimate counted
   Persian at 2.5 characters per token, ZWNJ at 3.5), and Ollama's done_reason "length" was not read.
"""
import json
import uuid

from app.api import chat as chat_api
from app.services import context_budget as cb
from app.services import llm_service as llm_module
from app.services.neighbours import with_neighbours
from app.services.rag_service import rag_service

# ---------------------------------------------------------------------------------------------------- A: small documents


def _collection(ws_id):
    user_id = 900000 + uuid.uuid4().int % 99999
    return user_id, rag_service.get_or_create_collection(ws_id, user_id)


def test_a_two_piece_document_found_with_one_piece_at_a_low_rank_is_read_whole():
    user_id, col = _collection(11)
    slip, big = "a1_b2_payslip.txt_c", "a1_b3_vertrag.txt_c"
    slip_pieces = ["Gehaltsabrechnung November 2026, Brutto 3.850,00 EUR " + "g" * 600,
                   "Netto 2.412,37 EUR, Auszahlung am 28.11.2026 " + "n" * 500]
    big_pieces = [f"Vertrag Absatz {i} " + "x" * 600 for i in range(30)]
    try:
        col.add(ids=[f"{slip}{i}" for i in range(2)] + [f"{big}{i}" for i in range(30)],
                documents=slip_pieces + big_pieces,
                metadatas=[{"source": "/payslip.txt"}] * 2 + [{"source": "/vertrag.txt"}] * 30,
                embeddings=[[1.0, float(i)] for i in range(32)])
        # 23 pieces of the long contract first (more than NEIGHBOUR_BUDGET), the payslip's first piece last
        found = [{"id": f"{big}{i}", "content": big_pieces[i], "metadata": {"source": "/vertrag.txt"}}
                 for i in range(0, 30, 2)][:12]
        found += [{"id": f"{big}{i}", "content": big_pieces[i], "metadata": {"source": "/vertrag.txt"}}
                  for i in range(1, 30, 2)][:11]
        found.append({"id": f"{slip}0", "content": slip_pieces[0], "metadata": {"source": "/payslip.txt"}})
        before = sum(len(r["content"]) for r in found)
        assert before > 7000
        out = with_neighbours(found, 11, user_id)
        assert out[-1]["content"] == slip_pieces[0] + "\n" + slip_pieces[1], "both pieces, in their order"
        assert sum(len(r["content"]) for r in out) <= before + 3000, "within NEIGHBOUR_EXTRA"
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_11")


def test_a_small_document_found_with_its_last_piece_gets_the_first_in_front():
    user_id, col = _collection(12)
    pre = "a1_b2_sms.md_c"
    pieces = ["SMS 1", "SMS 2", "SMS 3"]
    try:
        col.add(ids=[f"{pre}{i}" for i in range(3)], documents=pieces, metadatas=[{"source": "/sms.md"}] * 3,
                embeddings=[[1.0, float(i)] for i in range(3)])
        out = with_neighbours([{"id": f"{pre}2", "content": pieces[2], "metadata": {"source": "/sms.md"}}], 12, user_id)
        assert out[0]["content"] == "SMS 1\nSMS 2\nSMS 3"
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_12")


def test_a_larger_document_still_gets_only_its_neighbours_and_the_budget_holds():
    user_id, col = _collection(13)
    pre = "a1_b2_brief.txt_c"
    pieces = [f"Teil {i}" for i in range(6)]  # more than SMALL_DOC_PIECES
    try:
        col.add(ids=[f"{pre}{i}" for i in range(6)], documents=pieces, metadatas=[{"source": "/brief.txt"}] * 6,
                embeddings=[[1.0, float(i)] for i in range(6)])
        out = with_neighbours([{"id": f"{pre}3", "content": pieces[3], "metadata": {"source": "/brief.txt"}}], 13, user_id)
        assert out[0]["content"] == "Teil 2\nTeil 3\nTeil 4"
        # a small document is completed only within the budget
        small_user, small_col = _collection(14)
        try:
            spre = "a1_b2_slip.txt_c"
            small_col.add(ids=[f"{spre}0", f"{spre}1"], documents=["A" * 50, "B" * 50],
                          metadatas=[{"source": "/slip.txt"}] * 2, embeddings=[[1.0, 0.0], [1.0, 1.0]])
            tight = with_neighbours([{"id": f"{spre}0", "content": "A" * 50, "metadata": {"source": "/slip.txt"}}],
                                    14, small_user, budget=60)
            assert tight[0]["content"] == "A" * 50
        finally:
            rag_service.chroma_client.delete_collection(f"user_{small_user}_workspace_14")
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_13")


# ---------------------------------------------------------------------------------------------------- B: the window

PERSIAN = "\u0644\u0637\u0641\u0627\u064b \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645 "


def test_persian_text_with_half_spaces_is_counted_at_1_8_characters_per_token_or_fewer():
    # since 22 Dec 2026 a half-space is a token of its own and the letters count at 1.2 (tests/test_script_tokens.py)
    assert cb.estimate_tokens("\u200c" * 18) == 18, "ZWNJ is a token of its own, not Latin text"
    text = PERSIAN * 400
    letters = sum(1 for c in text if c != " ")
    assert cb.estimate_tokens(text) >= letters / 1.8
    # the beta.4 case: about 16,000 real tokens of Persian no longer fit in the 16384 window
    prompt = [{"role": "system", "content": "\u0628" * 29000}, {"role": "user", "content": PERSIAN}]
    assert llm_module.context_window(prompt, None, max_size=65536) > 16384


class _Lines:
    def __init__(self, lines):
        self.lines = [json.dumps(x).encode() for x in lines]
        self.status_code = 200

    def iter_lines(self):
        return iter(self.lines)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_an_answer_cut_because_the_window_was_full_is_logged_and_marked(monkeypatch, caplog):
    lines = [{"message": {"content": "\u0628\u0647 "}},
             {"done": True, "done_reason": "length", "eval_count": 5, "eval_duration": 250_000_000,
              "prompt_eval_count": 16148}]
    monkeypatch.setattr(llm_module.netguard, "post", lambda *a, **k: _Lines(lines))
    svc = llm_module.LLMService()
    with caplog.at_level("WARNING"):
        text = "".join(svc._stream_response("http://127.0.0.1:11434/api/chat",
                                            {"model": "m", "options": {"num_ctx": 16384}}))
    assert text == "\u0628\u0647 "
    # the engine's own prompt size is kept too (#561)
    assert llm_module.take_stream_stats() == {"tokens": 5, "seconds": 0.25, "cut": True, "prompt_tokens": 16148}
    assert "context window was full" in caplog.text

    speed = {"tokens": 0, "seconds": 0.0}

    def model():
        llm_module._stream_stats.value = None
        yield "x"
        llm_module._stream_stats.value = {"tokens": 5, "seconds": 0.25, "cut": True}

    assert list(chat_api._measured(model(), speed)) == ["x"]
    saved = json.loads(chat_api._with_speed(json.dumps({"mode": "best"}), speed))
    assert saved["cut"] is True and saved["speed"] == {"tokens": 5, "seconds": 0.25}


def test_length_with_the_users_own_limit_or_a_normal_stop_is_not_marked(monkeypatch):
    for done, options in (({"done": True, "done_reason": "length", "eval_count": 3, "eval_duration": 1},
                           {"num_ctx": 16384, "num_predict": 3}),
                          ({"done": True, "done_reason": "stop", "eval_count": 3, "eval_duration": 1},
                           {"num_ctx": 16384})):
        monkeypatch.setattr(llm_module.netguard, "post",
                            lambda *a, _d=done, **k: _Lines([{"message": {"content": "ok"}}, _d]))
        "".join(llm_module.LLMService()._stream_response("http://127.0.0.1:11434/api/chat",
                                                         {"model": "m", "options": options}))
        assert "cut" not in (llm_module.take_stream_stats() or {})
    assert chat_api._with_speed('{"mode": "none"}', {"tokens": 0, "seconds": 0.0}) == '{"mode": "none"}'
