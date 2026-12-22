"""The "small CPU" profile (services/small_cpu.py): shorter document text on a PC without a graphics card.

Test PC with 8 GB and no graphics card, 22 Dec 2026: two of three answers about the documents took 160 to 200 seconds,
because the processor reads the prompt slowly and the prompt was mostly document text. Here: which PCs get the profile,
that the passages stay within the budget in English, German and Persian, and that the sentence with the amount or the
date the question is about is still there. The workspace is tests/small_workspace.py in a real collection (English,
Persian); the eleven German letters are built here. No network, no model.

SMALL_CPU_REPORT=1 prints the tokens of the document text before and after for the pull request."""
import os
import uuid

import pytest

import small_workspace as fixture
from app.services import context_budget, retrieval_plan, small_cpu
from app.services import rag_service as rs
from app.services.rag_service import RAGService, rag_service

GIB = 1024 ** 3
CARD = {"name": "RTX 3060", "kind": "discrete", "vram_total": 12 * GIB}


# ------------------------------------------------------------------------------------------------ which PCs

@pytest.mark.parametrize("hw, small", [
    ({"ram_total": 8 * GIB, "gpus": []}, True),
    ({"ram_total": 8 * GIB, "gpus": [{"name": "UHD", "kind": "integrated", "vram_total": 2 * GIB}]}, True),
    ({"ram_total": 8 * GIB, "gpus": [CARD]}, False),
    ({"ram_total": 8 * GIB, "gpus": [{"name": "M2", "kind": "unified", "vram_total": 5 * GIB}]}, False),
    ({"ram_total": 32 * GIB, "gpus": []}, False),
    ({"ram_total": 0, "gpus": []}, False),
    ({}, False),
])
def test_only_a_pc_without_a_card_and_with_little_memory_is_small(hw, small):
    assert small_cpu.is_small(hw) is small


def test_profile_is_for_the_local_engine_only(monkeypatch):
    monkeypatch.delenv(small_cpu.ENV, raising=False)
    monkeypatch.setattr(context_budget, "_hardware", lambda: {"ram_total": 8 * GIB, "gpus": []})
    assert small_cpu.active("ollama", None) and small_cpu.active(None, None)
    assert not small_cpu.active("openai", None) and not small_cpu.active("ollama", "http://other:11434")
    monkeypatch.setattr(context_budget, "_hardware", lambda: {"ram_total": 8 * GIB, "gpus": [CARD]})
    assert not small_cpu.active("ollama", None)
    monkeypatch.setattr(context_budget, "_hardware", lambda: 1 / 0)
    assert not small_cpu.active("ollama", None)


# ------------------------------------------------------------------------------------------------ sentences that stay

FILL = {
    "en": "The parties agree to treat each other fairly and to keep the common rooms of the house clean at all times.",
    "de": "Die Parteien verpflichten sich, einander fair zu behandeln und die gemeinsamen R\u00e4ume des Hauses sauber zu halten.",
    "fa": "\u0637\u0631\u0641\u06cc\u0646 \u0645\u062a\u0639\u0647\u062f \u0645\u06cc\u200c\u0634\u0648\u0646\u062f \u06a9\u0647 \u0628\u0627 \u06cc\u06a9\u062f\u06cc\u06af\u0631 \u0645\u0646\u0635\u0641\u0627\u0646\u0647 \u0631\u0641\u062a\u0627\u0631 \u06a9\u0646\u0646\u062f \u0648 \u0641\u0636\u0627\u0647\u0627\u06cc \u0645\u0634\u062a\u0631\u06a9 \u0633\u0627\u062e\u062a\u0645\u0627\u0646 \u0631\u0627 \u067e\u0627\u06a9\u06cc\u0632\u0647 \u0646\u06af\u0647 \u062f\u0627\u0631\u0646\u062f.",
}
FACT = {
    "en": ("The monthly rent is EUR 1,240.50 and is due on 03.01.2027.", "How much is the monthly rent?", ("1,240.50", "03.01.2027")),
    "de": ("Die monatliche Miete betr\u00e4gt 1.240,50 EUR und ist am 03.01.2027 f\u00e4llig.", "Wie hoch ist die monatliche Miete?", ("1.240,50", "03.01.2027")),
    "fa": ("\u0627\u062c\u0627\u0631\u0647\u0654 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f1\u06f2\u066c\u06f4\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a \u0648 \u062f\u0631 \u062a\u0627\u0631\u06cc\u062e \u06f1\u06f4\u06f0\u06f5/\u06f1\u06f0/\u06f1\u06f3 \u067e\u0631\u062f\u0627\u062e\u062a \u0645\u06cc\u200c\u0634\u0648\u062f.",
           "\u0627\u062c\u0627\u0631\u0647\u0654 \u0645\u0627\u0647\u0627\u0646\u0647 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f", ("\u06f1\u06f2\u066c\u06f4\u06f0\u06f0\u066c\u06f0\u06f0\u06f0", "\u06f1\u06f4\u06f0\u06f5/\u06f1\u06f0/\u06f1\u06f3")),
}


def _piece(lang, n, fact_at=None):
    """A passage of n sentences; the sentence with the amount and the date is number fact_at."""
    return " ".join(FACT[lang][0] if i == fact_at else FILL[lang].replace(".", f" ({'abcdefghijklmnop'[i]}).") for i in range(n))


@pytest.mark.parametrize("lang", ["en", "de", "fa"])
def test_a_shortened_passage_keeps_the_sentence_with_the_amount_and_the_date(lang):
    text = _piece(lang, 12, fact_at=10)   # near the end: a cut after n characters loses it
    budget = small_cpu.tokens(text) // 3
    short = small_cpu.shorten(text, budget, FACT[lang][1])
    assert small_cpu.tokens(short) <= budget
    assert FACT[lang][0] in short                      # whole, not cut in the middle
    assert all(value in short for value in FACT[lang][2])
    assert small_cpu.shorten(text, small_cpu.tokens(text), FACT[lang][1]) == text


def test_numbers_are_read_in_every_digit_script():
    assert small_cpu.numbers("Rechnung 4711 vom 03.01.2027, Seite 3") == {"4711", "3", "1", "2027"}
    assert "1405" in small_cpu.numbers("\u06f1\u06f4\u06f0\u06f5") and "1405" in small_cpu.numbers("\u0661\u0664\u0660\u0665")


# ------------------------------------------------------------------------------------------------ eleven letters

def _letters(lang, with_fact=7):
    """What the search gives for eleven letters: one passage of each with its neighbouring pieces, best first; the
    passage with the answer is number with_fact of the list."""
    return [{"id": f"f{d}_c0", "content": _piece(lang, 9, fact_at=6 if d == with_fact else None).replace("(a)", f"({d})"),
             "metadata": {"file_name": f"letter-{d:02d}.pdf"}} for d in range(11)]


def _tokens(results):
    return sum(small_cpu.tokens(r["content"]) + small_cpu.HEADER_TOKENS for r in results)


@pytest.mark.parametrize("lang", ["en", "de", "fa"])
def test_eleven_letters_fit_the_budget_and_the_answer_stays(lang, capsys):
    ws, kb = _letters(lang), [dict(r, id=f"kb{i}") for i, r in enumerate(_letters(lang)[:5])]
    kb[0] = {"id": "kb-own", "content": _piece(lang, 6).replace("(a)", "(kb)"), "metadata": {"file_name": "manual.pdf"}}
    before = _tokens(ws) + _tokens(kb)
    asked = FACT[lang][1] + " " + FACT[lang][2][1]     # the question names the date
    new_ws, new_kb = small_cpu.fit_both(ws, kb, asked)
    after = _tokens(new_ws) + _tokens(new_kb)
    assert after <= small_cpu.PASSAGE_TOKENS < before
    assert len(new_ws) <= small_cpu.MAX_PASSAGES and len(new_kb) <= small_cpu.MAX_PASSAGES
    text = "\n".join(r["content"] for r in new_ws)
    assert FACT[lang][0] in text                        # rank 8 of 11: kept because it holds the number asked for
    assert [r["id"] for r in new_kb][:1] == ["kb-own"]  # the knowledge base copies of workspace passages are left out
    assert not {r["id"] for r in new_kb} & {"kb1", "kb2", "kb3", "kb4"}
    if os.environ.get("SMALL_CPU_REPORT") == "1":
        with capsys.disabled():
            print(f"\n[{lang}] eleven letters, document text: {before} -> {after} tokens")


def test_an_exact_code_passage_comes_before_better_ranked_ones():
    ws = _letters("en", with_fact=None)
    ws[10] = {**ws[10], "_exact_code": True}
    kept = small_cpu.fit(ws, "What about RE-2027-0042?", 500)
    assert "f10_c0" in [r["id"] for r in kept] and _tokens(kept) <= 500
    assert [r["id"] for r in kept] == sorted((r["id"] for r in kept), key=lambda i: int(i[1:].split("_")[0]))  # order kept


def test_workspace_gets_what_the_knowledge_base_leaves():
    kb = small_cpu.fit(_letters("fa")[:2], "", 700)
    ws = small_cpu.fit_workspace(_letters("fa"), kb, FACT["fa"][1])
    assert _tokens(ws) + _tokens(kb) <= small_cpu.PASSAGE_TOKENS and FACT["fa"][0] in "\n".join(r["content"] for r in ws)


# ------------------------------------------------------------------------------------------------ the retrieval plan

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
    user_id = 930000 + uuid.uuid4().int % 59999
    tmp = tmp_path_factory.mktemp("small_cpu")
    out = {}
    for ws_id, lang in ((31, "en"), (32, "fa")):
        for name, text in fixture.documents(lang).items():
            path = tmp / f"{lang}_{name}"
            path.write_text(text, encoding="utf-8")
            rag_service.add_document(ws_id, user_id, str(path), display_name=name)
        out[lang] = (ws_id, user_id)
    yield out
    for ws_id, user_id in out.values():
        rag_service.chroma_client.delete_collection(rag_service.get_or_create_collection(ws_id, user_id).name)
    mp.undo()


def _ask(ws, question, small, monkeypatch, window=8192):
    monkeypatch.setenv(small_cpu.ENV, "1" if small else "0")
    monkeypatch.setattr(retrieval_plan.context_budget, "window_for", lambda model, provider, base_url: window)
    found, _ = retrieval_plan.retrieve(rag_service, model="qwen3:4b", provider="ollama", base_url=None,
                                       workspace_id=ws[0], user_id=ws[1], query_text=question, use_kb=False,
                                       use_query_rewriting=False, translate_model="")
    # as chat.py: the neighbouring pieces, within the profile's room on a small PC
    from app.services.neighbours import with_neighbours
    found = with_neighbours(found, ws[0], ws[1])
    return small_cpu.fit_workspace(found, [], question) if small else found


@pytest.mark.parametrize("lang", ["en", "fa"])
@pytest.mark.parametrize("window", [8192, 16384])
def test_small_pc_reads_less_document_text_and_still_the_answers(workspaces, monkeypatch, capsys, lang, window):
    before = after = have_before = have_after = 0
    questions = fixture.QUESTIONS[lang]
    for question, _file, answer in questions:
        old = _ask(workspaces[lang], question, False, monkeypatch, window)
        new = _ask(workspaces[lang], question, True, monkeypatch, window)
        assert _tokens(new) <= small_cpu.PASSAGE_TOKENS
        assert len(new) <= small_cpu.MAX_PASSAGES
        before, after = before + _tokens(old), after + _tokens(new)
        have_before += answer in "\n".join(r["content"] for r in old)
        have_after += answer in "\n".join(r["content"] for r in new)
        if os.environ.get("SMALL_CPU_DEBUG") and answer in "\n".join(r["content"] for r in old) and answer not in "\n".join(r["content"] for r in new):
            rank = [i for i, r in enumerate(old) if answer in r["content"]]
            sent = [x for r in old for x in small_cpu._sentences(r["content"]) if answer in x] or [[x for x in r["content"].split("\n") if answer.split()[0] in x] for r in old if answer in r["content"]]
            print("LOST", lang, window, ascii(question), ascii(answer), rank, len(old), ascii(sent)[:300])
    n = len(questions)
    if os.environ.get("SMALL_CPU_REPORT") == "1":
        with capsys.disabled():
            print(f"\n[{lang}] window {window}: document text {before // n} -> {after // n} tokens per question; "
                  f"answer in the prompt {have_before}/{n} -> {have_after}/{n}")
    # 8192: the pieces of this workspace are short and five of them were within the budget already
    assert after <= before if window == 8192 else after < before
    # 8192 (what an 8 GB PC gets when the model leaves no room for more): no answer is lost. 16384: the old plan
    # read 24 passages; answers whose sentence shares no word and no number with the question are still lost (open)
    assert have_after >= have_before - (0 if window == 8192 else 3)


def test_other_pcs_are_not_touched(workspaces, monkeypatch):
    monkeypatch.setattr(small_cpu, "fit_workspace", lambda *a, **k: 1 / 0)
    monkeypatch.setattr(small_cpu, "fit", lambda *a, **k: 1 / 0)
    question = fixture.QUESTIONS["en"][0][0]
    found = _ask(workspaces["en"], question, False, monkeypatch, 16384)
    assert _tokens(found) > small_cpu.PASSAGE_TOKENS
