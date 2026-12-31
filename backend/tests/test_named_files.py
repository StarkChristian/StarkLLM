"""A file the question names counts as a source: the search puts it first in any script, and the check for "no good
source" does not take its passages away (an English question about a German letter shares no word with it)."""
import uuid

import pytest

from app.services import named_files
from app.services.rag_service import rag_service
from chat_code import patch_chat

NAMEH = "20-\u0646\u0627\u0645\u0647-\u0634\u0647\u0631\u062f\u0627\u0631\u06cc.txt"      # "20-letter-municipality.txt"
NAMEH_ONLY = "\u0646\u0627\u0645\u0647.txt"                                                # "letter.txt"


@pytest.mark.parametrize("question, files, expected", [
    ("What is the letter 10-jobcenter about?", ["10-jobcenter.pdf", "11-internet.pdf"], {"10-jobcenter.pdf"}),
    ("Was steht in 06_Zahnarzt.PDF?", ["06-zahnarzt.pdf"], {"06-zahnarzt.pdf"}),
    ("Was steht in 06 Zahnarzt?", ["06-zahnarzt.pdf"], {"06-zahnarzt.pdf"}),
    # the longer name is meant, not the one inside it
    ("Was steht in 06-zahnarzt-storno?", ["06-zahnarzt.pdf", "06-zahnarzt-storno.pdf", "zahnarzt.pdf"], {"06-zahnarzt-storno.pdf"}),
    ("Compare 06-zahnarzt and 06-zahnarzt-storno", ["06-zahnarzt.pdf", "06-zahnarzt-storno.pdf"],
     {"06-zahnarzt.pdf", "06-zahnarzt-storno.pdf"}),
    # not inside a word or a number
    ("Was steht in 106-zahnarzt?", ["06-zahnarzt.pdf"], set()),
    ("How is the scandal in the report?", ["scan.pdf", "06-scan.pdf"], set()),
    # one everyday word or only a number: with the ending only
    ("What does the letter from the bank say?", ["letter.pdf"], set()),
    ("What does letter.pdf say?", ["letter.pdf"], {"letter.pdf"}),
    ("Wie hoch ist die Rechnung?", ["Rechnung.pdf"], set()),
    ("Wie hoch ist die Rechnung 2?", ["Rechnung 2.pdf", "Rechnung.pdf"], {"Rechnung 2.pdf"}),
    ("Was muss ich 2026 zahlen?", ["2026.pdf"], set()),
    ("Wann endet die Kündigung?", ["Kuendigung.pdf"], set()),
    ("Was steht in Kündigung-Fitness?", ["Kuendigung_Fitness.pdf"], {"Kuendigung_Fitness.pdf"}),
    # other scripts
    (f"What is in {NAMEH[:-4]}?", [NAMEH, NAMEH_ONLY], {NAMEH}),
    ("\u062f\u0631 \u0646\u0627\u0645\u0647 \u0628\u0627\u0646\u06a9 \u0686\u0647 \u0622\u0645\u062f\u0647\u061f", [NAMEH_ONLY], set()),
    (f"\u062f\u0631 {NAMEH_ONLY} \u0686\u0647 \u0622\u0645\u062f\u0647\u061f", [NAMEH_ONLY], {NAMEH_ONLY}),
    # Arabic-Indic digits and the Arabic forms of kaf and yeh
    ("\u06f2\u06f0 \u0646\u0627\u0645\u0647 \u0634\u0647\u0631\u062f\u0627\u0631\u064a", [NAMEH], {NAMEH}),
    ("请看水费单2026的金额", ["水费单2026.pdf"], {"水费单2026.pdf"}),
    ("", ["06-zahnarzt.pdf"], set()),
])
def test_named(question, files, expected):
    assert named_files.named(question, files) == expected


class _Embedding:
    """the question is nearest to the decoy; the named file is far away"""
    def __call__(self, model, text, timeout=None):
        return [1.0, 0.0]


def _collection(col, rows):
    col.add(ids=[r[0] for r in rows], documents=[r[1] for r in rows],
            metadatas=[{"source": f"/data/aaaaaaaa_{r[2]}", "file_name": r[2]} for r in rows],
            embeddings=[[1.0, 0.01 * i] for i in range(len(rows) - 1)] + [[0.0, 1.0]])


def test_a_named_file_in_another_script_is_found_when_the_question_is_searched_translated(monkeypatch):
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 4
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        _collection(col, [(f"d{i}", f"Invoice number {i} of the water works", f"{i:02d}-water.pdf") for i in range(60)]
                    + [("named", "Amount 1,960,000", NAMEH)])
        monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", _Embedding())
        monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: "What is in 20-Namensregierung?")
        monkeypatch.setattr(rag_service, "ranker", None)
        ws, _ = rag_service.query_merged(ws_id, user_id, f"\u062f\u0631 {NAMEH} \u0686\u0647 \u0622\u0645\u062f\u0647\u061f", use_kb=False,
                                         named_sources=[f"/data/aaaaaaaa_{NAMEH}"], translate_model="m")
        assert ws[0]["id"] == "named"
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


def test_a_common_word_does_not_put_its_file_first(monkeypatch):
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 5
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        _collection(col, [("a", "The bank writes about the fee", "01-bank.pdf"), ("b", "The bank raises the fee", "02-bank.pdf"),
                          ("letter", "Holiday greetings", "letter.pdf")])
        monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", _Embedding())
        out = rag_service._hybrid_query(col, "What does the bank letter say about the fee?", 5)
        assert out[0]["id"] != "letter"
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


@pytest.fixture
def chat(monkeypatch):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    name = f"named_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="t", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    for f in ("10-jobcenter.pdf", "letter.pdf"):
        db.add(models.Document(workspace_id=ws_id, filename=f, filepath=f"/data/aaaaaaaa_{f}", file_type="pdf",
                               status=models.DocStatus.INDEXED))
    db.commit()
    db.close()
    prompts, results = [], []
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    patch_chat(monkeypatch, "_with_neighbours", lambda r, *a, **k: r)
    patch_chat(monkeypatch, "_mark_replaced", lambda r, *a, **k: r)
    monkeypatch.setattr(rag_service, "bridge_query", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([dict(r) for r in results], []))
    monkeypatch.setattr(rag_service, "embedding_model", "nomic-embed-text")

    def model(model_name, messages, *a, **k):
        prompts.append(messages[0]["content"])
        return {"message": {"content": "ok"}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(message, found):
        results[:] = [{"id": f, "content": text, "metadata": {"source": f"/data/aaaaaaaa_{f}", "file_name": f},
                       "_vector_sim": 0.40} for f, text in found]
        r = client.post("/api/v1/chat/", headers=headers, json={"workspace_id": ws_id, "message": message, "stream": False,
                                                                "model": "m", "language": "en"})
        assert r.status_code == 200, r.text
        return prompts[-1]
    return ask


FOUND = [("10-jobcenter.pdf", "Ihnen wird Kindergeld bewilligt."), ("letter.pdf", "Die Gemeinde erhebt Gebühren.")]


def test_the_named_file_stays_when_nothing_matches_well_and_the_others_go(chat):
    prompt = chat("What is the letter 10-jobcenter about?", FOUND)
    assert "Kindergeld bewilligt" in prompt and "NO GOOD SOURCE" not in prompt
    assert "Gemeinde erhebt" not in prompt  # the other weak passage is left out as before


def test_without_a_named_file_the_check_works_as_before(chat):
    prompt = chat("What is the letter about the household insurance?", FOUND)
    assert "NO GOOD SOURCE" in prompt and "Kindergeld bewilligt" not in prompt and "Gemeinde erhebt" not in prompt
