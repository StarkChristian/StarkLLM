"""The retrieval plan (services/retrieval_plan.py): the whole workspace when it fits the model's window, else the best
passages with one of every document.

Found in the MSI model comparison of 9 Dec 2026 (qwen3.8:27b, four documents of 2.6k-19k characters, knowledge base
off): every answer got the best five passages (about 3k characters); in 21 of 30 answers a needed one was missing and
the model said "not in the documents". The workspace here is built like that one (tests/small_workspace.py), in English
and Persian, in a real collection with the engine's own chunking; the embedding is a stand-in, no network, no model.

SMALL_WS_REPORT=1 prints the before/after numbers (time of the retrieval call, tokens of the document text, how many
answers reach the prompt) for the pull request."""
import os
import statistics
import time
import uuid

import pytest

import small_workspace as fixture
from app.services import context_budget, retrieval_plan
from app.services import rag_service as rs
from app.services.rag_service import RAGService, rag_service

WINDOWS = {"msi": 32768, "cpu": 16384}
BUNDLED_RANKER = rag_service.ranker


def _index(tmp_path, user_id, ws_id, lang):
    for name, text in fixture.documents(lang).items():
        path = tmp_path / f"{lang}_{name}"
        path.write_text(text, encoding="utf-8")
        rag_service.add_document(ws_id, user_id, str(path), display_name=name)


@pytest.fixture(scope="module")
def workspaces(tmp_path_factory):
    mp = pytest.MonkeyPatch()
    mp.setattr(rs.llm_service, "generate_embeddings", lambda model, text, timeout=None: fixture.embed(text))
    mp.setattr(rs.llm_service, "generate_embeddings_batch", lambda model, texts: [fixture.embed(t) for t in texts])
    mp.setattr(rs.llm_service, "_check_embedding_model", lambda model: None, raising=False)
    mp.setattr(rs.ml_reranker, "ready", lambda: False)
    mp.setattr(rs.ml_reranker, "score", lambda q, p: None)
    mp.setattr(rag_service, "ranker", None)
    mp.setattr(RAGService, "_profiles", {}, raising=False)
    mp.setattr(RAGService, "_own_language", {}, raising=False)
    user_id = 920000 + uuid.uuid4().int % 79999
    tmp = tmp_path_factory.mktemp("small_ws")
    out = {}
    for ws_id, lang in ((21, "en"), (22, "fa")):
        _index(tmp, user_id, ws_id, lang)
        out[lang] = (ws_id, user_id)
    yield out
    for ws_id, user_id in out.values():
        rag_service.chroma_client.delete_collection(rag_service.get_or_create_collection(ws_id, user_id).name)
    mp.undo()


@pytest.fixture
def window(monkeypatch):
    size = {"tokens": WINDOWS["msi"]}
    monkeypatch.setattr(retrieval_plan.context_budget, "window_for", lambda model, provider, base_url: size["tokens"])
    return size


def _search(ws_id, user_id, question, **more):
    return dict(workspace_id=ws_id, user_id=user_id, query_text=question, use_kb=False, use_query_rewriting=False,
                translate_model="", **more)


def _ask(ws, question, provider="ollama", base_url=None, **more):
    return retrieval_plan.retrieve(rag_service, model="qwen3.8:27b", provider=provider, base_url=base_url,
                                   **_search(*ws, question, **more))


def _text(results):
    return "\n".join(r.get("content") or "" for r in results)


def _file(r):
    return (r.get("metadata") or {}).get("file_name")


def test_window_sizes_give_the_budgets():
    assert retrieval_plan.passages_for(4096) == 5
    assert retrieval_plan.passages_for(16384) == 8
    assert retrieval_plan.passages_for(32768) == retrieval_plan.passages_for(131072) == 10
    assert retrieval_plan.whole_budget(32768) == 16384                         # half the window
    assert retrieval_plan.whole_budget(16384) == 8192
    assert retrieval_plan.whole_budget(8192) == 8192 - 1024 - 512 - 6144        # what is left after the reserve
    assert retrieval_plan.whole_budget(4096) == 0
    assert retrieval_plan.whole_budget(32768, num_predict=20000) < retrieval_plan.whole_budget(32768)


@pytest.mark.parametrize("lang", ["en", "fa"])
def test_a_small_workspace_goes_whole_in_document_order(workspaces, window, lang):
    if lang == "fa":
        # since 2.8.1 Persian is counted at 1.8 characters per token (context_budget, beta.4 eval): the Persian
        # workspace (~35,000 characters) takes ~20,000 tokens, more than half of 32768, so it goes whole at 65536
        window["tokens"] = 65536
    ws = workspaces[lang]
    collection = rag_service.get_or_create_collection(*ws)
    for question, _, needle in fixture.QUESTIONS[lang]:
        found, kb = _ask(ws, question)
        assert kb == []
        assert len(found) == collection.count()          # every piece, not the best five
        assert needle in _text(found), question
        order = [(_file(r), (r.get("metadata") or {}).get("chunk")) for r in found]
        assert order == sorted(order)                    # file by file, piece by piece
        assert [r for r in found if "_vector_sim" in r]  # the search's scores stay (source_quality.py)


def test_without_room_the_best_passages_come_from_every_document(workspaces, window):
    window["tokens"] = WINDOWS["cpu"]                    # 37k characters do not fit in half of 16384 tokens
    ws = workspaces["en"]
    k = retrieval_plan.passages_in(window["tokens"])
    for question, _, _ in fixture.QUESTIONS["en"]:
        found, _ = _ask(ws, question)
        assert 0 < len(found) <= k
        pool, _ = rag_service.query_merged(n_results=2 * k, max_ws_chars=2 * k * retrieval_plan.piece_chars(),
                                           n_candidates=3 * k, **_search(*ws, question))
        assert {_file(r) for r in found} == {_file(r) for r in pool}
        assert found[0]["id"] == pool[0]["id"]          # the best passage stays first


def test_a_cloud_provider_gets_passages_not_the_whole_workspace(workspaces, window):
    ws = workspaces["en"]
    found, _ = _ask(ws, "How much rent do I pay each month?", provider="openai", base_url="https://api.example.com/v1")
    assert len(found) <= retrieval_plan.passages_for(window["tokens"])


class _Collection:
    def __init__(self, count, text="word " * 140):
        self._count, self._text = count, text

    def count(self):
        return self._count

    def get(self, include=None, **_):
        ids = [f"x_letter_c{i}" for i in range(self._count)]
        return {"ids": ids, "documents": [self._text] * self._count,
                "metadatas": [{"source": "/d/letter.md", "file_name": "letter.md", "chunk": i + 1} for i in range(self._count)]}


class _Rag:
    def __init__(self, collection, ws=(), kb=()):
        self.collection, self.ws, self.kb, self.calls = collection, list(ws), list(kb), []

    def get_or_create_collection(self, workspace_id, user_id):
        if isinstance(self.collection, Exception):
            raise self.collection
        return self.collection

    def query_merged(self, **kw):
        self.calls.append(kw)
        return [dict(r) for r in self.ws], [dict(r) for r in self.kb]

    def _compress_context(self, items):
        from app.services.rag_service import rag_service
        return rag_service._compress_context(items)


def _hit(i, file, **more):
    return {"id": f"{file}_c{i}", "content": f"passage {i} of {file}", "metadata": {"source": f"/d/{file}", "file_name": file}, **more}


def _plan(rag, window_tokens, monkeypatch, provider="ollama", **search):
    monkeypatch.setattr(retrieval_plan.context_budget, "window_for", lambda m, p, b: window_tokens)
    return retrieval_plan.retrieve(rag, model="m", provider=provider, base_url=None, workspace_id=1, user_id=2,
                                   query_text="q", use_kb=True, **search)


def test_the_knowledge_base_passages_come_from_the_search(monkeypatch):
    kb = [_hit(0, "kb.md")]
    rag = _Rag(_Collection(3), ws=[{**_hit(1, "letter.md"), "id": "x_letter_c1", "_vector_sim": 0.7}], kb=kb)
    ws_res, kb_res = _plan(rag, 32768, monkeypatch)
    assert kb_res == kb and len(ws_res) == 3
    assert ws_res[1]["_vector_sim"] == 0.7 and ws_res[1]["content"] == "word " * 140  # the piece's whole text
    assert rag.calls[0]["use_kb"] is True


def test_a_named_file_keeps_the_search_order(monkeypatch):
    hits = [_hit(i, "a.md") for i in range(6)] + [_hit(0, "b.md")]
    rag = _Rag(_Collection(400), ws=hits)
    ws_res, _ = _plan(rag, 16384, monkeypatch, named_sources=["/d/a.md"])
    assert rag.calls[0]["n_results"] == retrieval_plan.passages_in(16384) == 24
    assert [r["id"] for r in ws_res] == [r["id"] for r in hits]


def test_an_overview_of_a_small_workspace_gets_every_piece(monkeypatch):
    rag = _Rag(_Collection(15, text="word " * 2000))    # too long to go whole into the window
    _plan(rag, 16384, monkeypatch, overview=True)
    assert rag.calls[0]["n_results"] == max(15, retrieval_plan.passages_in(16384)) and rag.calls[0]["max_ws_chars"] >= retrieval_plan.SMALL_WORKSPACE_CHARS


def test_an_unknown_workspace_size_keeps_the_normal_search(monkeypatch):
    rag = _Rag(RuntimeError("index busy"), ws=[_hit(0, "a.md"), _hit(1, "a.md")])
    ws_res, _ = _plan(rag, 32768, monkeypatch)
    assert len(ws_res) == 2 and rag.calls[0]["n_results"] == 2 * 24 and rag.calls[0]["n_candidates"] == 3 * 24


def test_one_passage_of_every_document_then_the_best_of_the_rest():
    ranked = [_hit(i, "contract.md") for i in range(12)] + [_hit(0, "insurance.md"), _hit(0, "payslip.md")]
    ranked[9]["_exact_code"] = True
    picked = retrieval_plan.diverse(ranked, 5)
    assert [r["id"] for r in picked] == ["contract.md_c0", "contract.md_c1", "contract.md_c9", "insurance.md_c0",
                                         "payslip.md_c0"]
    assert retrieval_plan.diverse(ranked[:3], 5) == ranked[:3]


def test_the_passages_stay_within_their_characters():
    hits = [{"id": i, "content": "x" * 300} for i in range(5)]
    cut = retrieval_plan.within(hits, 1000)
    assert [len(r["content"]) for r in cut] == [300, 300, 300, 100]


def _prompt_tokens(results):
    return sum(context_budget.estimate_tokens(r.get("content")) + retrieval_plan.PIECE_HEADER_TOKENS for r in results)


@pytest.mark.skipif(not os.environ.get("SMALL_WS_REPORT"), reason="numbers for the pull request: SMALL_WS_REPORT=1")
def test_report_before_and_after(workspaces, window, monkeypatch):
    monkeypatch.setattr(rag_service, "ranker", BUNDLED_RANKER)  # the image's bundled reranker, as in the app
    rows = []
    for lang in ("en", "fa"):
        ws = workspaces[lang]
        variants = {"before (5 passages)": lambda q: rag_service.query_merged(n_results=5, **_search(*ws, q))}
        for name, size in (("after, 32k window", WINDOWS["msi"]), ("after, 16k window", WINDOWS["cpu"])):
            variants[name] = (lambda size: lambda q: (window.update(tokens=size), _ask(ws, q))[1])(size)
        for name, run in variants.items():
            hits, times, tokens, files = 0, [], [], []
            for question, file, needle in fixture.QUESTIONS[lang]:
                run(question)  # warm
                started = time.perf_counter()
                found, _ = run(question)
                times.append((time.perf_counter() - started) * 1000)
                hits += needle in _text(found)
                tokens.append(_prompt_tokens(found))
                files.append(len({_file(r) for r in found}))
            rows.append((lang, name, f"{hits}/{len(fixture.QUESTIONS[lang])}", statistics.median(times), max(times),
                         statistics.median(tokens), statistics.median(files)))
    chars = {lang: sum(map(len, fixture.documents(lang).values())) for lang in ("en", "fa")}
    print(f"\nworkspace: en {chars['en']} chars, fa {chars['fa']} chars, 4 documents each")
    print("| lang | variant | answer in prompt | retrieval median ms | max ms | document tokens (median) | files (median) |")
    print("|---|---|---|---|---|---|---|")
    for lang, name, hit, med, worst, tok, files in rows:
        print(f"| {lang} | {name} | {hit} | {med:.0f} | {worst:.0f} | {tok:.0f} | {files:.0f} |")


def test_the_local_model_fills_the_budget_with_the_best_passages():
    """MSI score 11 Dec 2026: 8 passages at 16384 left 6000 tokens free and cost the answers the rent and the fees."""
    assert retrieval_plan.passages_in(16384) == 24
    assert retrieval_plan.passages_in(8192) == 5                       # no room after the reserve: as before
    assert retrieval_plan.passages_in(16384, local=False) == 8          # a cloud provider: as before
    assert retrieval_plan.passages_in(131072) == retrieval_plan.MAX_LOCAL_PASSAGES
    used = retrieval_plan.passages_in(16384) * (retrieval_plan.PASSAGE_TOKENS + retrieval_plan.PIECE_HEADER_TOKENS)
    assert used <= retrieval_plan.whole_budget(16384)


def test_the_best_mode_asks_for_the_larger_list(monkeypatch):
    hits = [_hit(i, "a.md") for i in range(60)]
    rag = _Rag(_Collection(400), ws=hits)
    ws_res, _ = _plan(rag, 16384, monkeypatch)
    assert rag.calls[0]["n_results"] == 48 and len(ws_res) == 24
    ws_res, _ = _plan(rag, 16384, monkeypatch, provider="openai")
    assert rag.calls[1]["n_results"] == 16 and len(ws_res) == 8


def test_the_prompt_pieces_line_names_ids_and_lengths_but_no_text(caplog):
    """Persian test of 11 Dec 2026: an SMS file of three pieces, SMS 4 and 5 in the last, and both models answered as if
    only SMS 1 to 3 existed. The log had counts only; at DEBUG it now names the pieces that reach the prompt, by
    document id and piece, with their lengths, and never their text, the question or a file name."""
    import logging

    # Persian: "SMS 5: rent instalment by the fifteenth", "and SMS 4"; then "SMS" and "rent"
    secret = "\u067e\u06cc\u0627\u0645\u06a9 \u06f5: \u0642\u0633\u0637 \u0627\u062c\u0627\u0631\u0647 \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645"
    ws = [{"id": "w_sms.txt_p0_c2", "content": secret + " \u0648 \u067e\u06cc\u0627\u0645\u06a9 \u06f4", "_raw_chars": 40, "_kept_chars": 30,
           "metadata": {"source": "/data/u1/sms-maryam.txt", "file_name": "sms-maryam.txt", "chunk": 3}}]
    kb = [{"id": "k1", "content": "Mietvertrag Seite zwei", "metadata": {"source": "/kb/vertrag.pdf", "page": 1, "chunk": 2}}]
    log = logging.getLogger("test.prompt_pieces")
    with caplog.at_level(logging.DEBUG, logger="test.prompt_pieces"):
        retrieval_plan.log_prompt(log, None, 22, 7, ws, kb, secret, "Mietvertrag Seite zwei")
    assert [r.levelname for r in caplog.records] == ["INFO", "DEBUG", "DEBUG"]  # no database here: ids unknown
    caplog.clear()
    with caplog.at_level(logging.DEBUG, logger="test.prompt_pieces"):
        line = retrieval_plan.piece_line(ws, kb, {"/data/u1/sms-maryam.txt": 41, "/kb/vertrag.pdf": 9})
        log.debug(line)
    assert line == f"RAG prompt pieces (2): ws:doc=41 c3 chars=40>30>{len(ws[0]['content'])}; kb:doc=9 p1c2 chars=22>22>22"
    for word in ("\u067e\u06cc\u0627\u0645\u06a9", "\u0627\u062c\u0627\u0631\u0647", "sms", "maryam", "Mietvertrag", "vertrag", "/data", "/kb", ".txt", ".pdf"):
        assert word not in caplog.text
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="test.prompt_pieces"):
        retrieval_plan.log_prompt(log, None, 22, 7, ws, kb, secret, "")
    assert [r.levelname for r in caplog.records] == ["INFO"]  # the default log stays as it was


def test_the_pieces_line_switch_writes_it_at_info_without_text(caplog, monkeypatch):
    """STARKLLM_RAG_PIECES=1 writes the pieces line at INFO, for a test PC without debug logging; still no text."""
    import logging

    ws = [{"id": "w1", "content": "Mietvertrag Seite eins", "metadata": {"source": "/data/u1/vertrag.txt", "chunk": 0}}]
    log = logging.getLogger("test.prompt_pieces_switch")
    monkeypatch.setenv("STARKLLM_RAG_PIECES", "1")
    with caplog.at_level(logging.INFO, logger="test.prompt_pieces_switch"):
        retrieval_plan.log_prompt(log, None, 22, 7, ws, [], "x", "")
    assert [r.levelname for r in caplog.records] == ["INFO", "INFO", "INFO"]  # counts, ids unknown, the pieces
    assert "RAG prompt pieces (1): ws:doc=? c0" in caplog.text
    for word in ("Mietvertrag", "vertrag", "/data"):
        assert word not in caplog.text


def test_repeated_sentences_are_removed_only_from_the_pieces_the_answer_gets(monkeypatch):
    """MSI, 12 Dec 2026: the German annex piece arrived with 607 of its 697 characters. Compression ran on the longer
    list of 48 candidates: a sentence was taken out of a lower piece because an earlier candidate held it, and that
    candidate was then not among the 24. Now the search returns them whole and the 24 are compressed."""
    rule = "Die Miete ist bis zum fuenften Kalendertag zu zahlen."
    hits = [_hit(i, "vertrag.md") for i in range(40)] + [_hit(0, "anlage.md")]
    hits[0]["content"] = rule + " Erster Absatz."
    hits[5]["content"] = "Zeile. " + rule
    hits[23]["content"] = "Absatz 24. " + rule  # 24th, so it makes room for the only piece of anlage.md
    hits[40]["content"] = "Anlage B. " + rule
    rag = _Rag(_Collection(400), ws=hits)
    ws_res, _ = _plan(rag, 16384, monkeypatch)
    assert rag.calls[0]["use_context_compression"] is False
    texts = {r["id"]: r["content"] for r in ws_res}
    assert len(ws_res) == 24 and "vertrag.md_c23" not in texts
    assert texts["vertrag.md_c0"] == rule + " Erster Absatz." and texts["vertrag.md_c5"] == "Zeile."
    assert texts["anlage.md_c0"] == "Anlage B."  # repeated: the first piece holds it, and it is sent
    rag = _Rag(_Collection(400), ws=hits)
    ws_res, _ = _plan(rag, 16384, monkeypatch, use_context_compression=False)
    assert {r["id"]: r["content"] for r in ws_res}["vertrag.md_c5"] == "Zeile. " + rule  # switched off: as it was


def test_a_sentence_is_kept_when_the_piece_that_repeated_it_is_not_sent(monkeypatch):
    rule = "Die Miete ist bis zum fuenften Kalendertag zu zahlen."
    hits = [_hit(i, "vertrag.md") for i in range(40)] + [_hit(0, "anlage.md")]
    hits[23]["content"] = "Absatz 24. " + rule  # dropped for anlage.md
    hits[40]["content"] = "Anlage B. " + rule
    ws_res, _ = _plan(_Rag(_Collection(400), ws=hits), 16384, monkeypatch)
    assert {r["id"]: r["content"] for r in ws_res}["anlage.md_c0"] == "Anlage B. " + rule


def test_compression_keeps_table_rules():
    from app.services.rag_service import rag_service
    first = {"content": "| Posten | Betrag |\n|---|---|\n| Miete | 840 |"}
    second = {"content": "| Posten | Datum |\n|---|---|\n| Kaution | 9.10. |"}
    out = rag_service._compress_context([first, second])
    assert out[1]["content"] == "| Posten | Datum |\n|---|---|\n| Kaution | 9.10. |"
