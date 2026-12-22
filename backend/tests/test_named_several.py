"""A question that names several files gets passages of each of them (MSI, 1 Dec 2026: "Which code word is in page.html and
which in program.exe.txt?" was answered "No passage in your documents answers this well", both texts were indexed)."""
import hashlib
import re
import uuid

import pytest

from app.services import named_files
from app.services.rag_service import rag_service

# names with several dots, spaces, brackets, everyday words, and in the ten interface languages
NAMES = ["page.html", "program.exe.txt", "report.v2.final.md", "Meine Notiz (1).txt", "Kündigung.Fitness.txt", "backup.tar.gz.txt",
         "facture.eau.2026.txt", "recibo-luz.txt", "bolletta gas.txt", "fatura.su.txt",
         "\u0642\u0628\u0636.\u0628\u0631\u0642.txt", "\u0641\u0627\u062a\u0648\u0631\u0629.\u0645\u0627\u0621.txt",
         "电费账单.txt", "水道料金.通知.txt"]
FILL = "Der Verein trifft sich im Gemeindehaus und plant den Ausflug an den See. Die Mitglieder bringen Kuchen mit. "


def code(i):
    return f"KW{i:02d}BLAUWAL"


def embed(text):
    out = [0.35] * 8 + [0.0] * 128
    for w in set(re.findall(r"\w+", (text or "").lower())):
        out[8 + int(hashlib.md5(w.encode()).hexdigest(), 16) % 128] += 0.35
    return out


@pytest.fixture(params=[1, 6], ids=["short", "long"])
def files(request, monkeypatch):
    """every file with request.param passages; the code word is in the first one"""
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 9
    col = rag_service.get_or_create_collection(ws_id, user_id)
    for i, name in enumerate(NAMES):
        texts = [(f"Das Codewort lautet {code(i)}. " if k == 0 else "") + FILL + f"Absatz {k} der Niederschrift {i}."
                 for k in range(request.param)]
        col.add(ids=[f"{i}_p0_c{k}" for k in range(len(texts))], documents=texts, embeddings=[embed(t) for t in texts],
                metadatas=[{"source": f"/d/{uuid.uuid4().hex[:8]}_{name}", "file_name": name}] * len(texts))
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", lambda m, p, timeout=None: embed(p))
    sources = {m["file_name"]: m["source"] for m in col.get(include=["metadatas"])["metadatas"]}

    def ask(question):
        named = [sources[n] for n in named_files.named(question, NAMES)]
        ws, _ = rag_service.query_merged(ws_id, user_id, question, use_kb=False, named_sources=named, use_query_rewriting=False,
                                         translate_model="")
        return ws
    ask.passages = request.param
    yield ask
    rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


def _combos(n):
    return [[NAMES[(s + j * 3) % len(NAMES)] for j in range(n)] for s in range(len(NAMES))]


@pytest.mark.parametrize("n", [2, 3, 4])
@pytest.mark.parametrize("quote", ["", '"', "„"], ids=["plain", "quoted", "german-quotes"])
def test_every_named_file_is_in_the_answers_passages(files, n, quote):
    end = {"„": "“"}.get(quote, quote)
    for names in _combos(n):
        question = "Which code word is in " + " and in ".join(f"{quote}{x}{end}" for x in names) + "?"
        got = files(question)
        texts = {name: "\n".join(r["content"] for r in got if r["metadata"]["file_name"] == name) for name in names}
        assert all(texts.values()), (names, [k for k, v in texts.items() if not v])
        for name in names:  # short files: the sentence itself; of a long one the passage the search found best
            if files.passages == 1:
                assert code(NAMES.index(name)) in texts[name]


def test_the_question_of_the_report(files):
    got = files("Which code word is in page.html and which in program.exe.txt?")
    text = "\n".join(r["content"] for r in got)
    assert files.passages > 1 or (code(0) in text and code(1) in text)
    assert {r["metadata"]["file_name"] for r in got[:2]} == {"page.html", "program.exe.txt"}


def test_one_named_file_or_none_changes_nothing(files, monkeypatch):
    called = []
    monkeypatch.setattr(rag_service, "_of_each_named", lambda *a: called.append(1) or a[1])
    assert len(files("Which code word is in program.exe.txt?")) <= 5
    assert len(files("When does the club meet?")) <= 5
    assert not called


def test_a_long_file_does_not_use_up_the_room_of_a_short_one(monkeypatch):
    # the passages of named files that join the candidates were read with one limit for all of them
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 10
    col = rag_service.get_or_create_collection(ws_id, user_id)
    try:
        for name, count in (("a-long.txt", 120), ("z-short.txt", 1)):
            texts = [f"{FILL} {name} {k}" for k in range(count)]
            col.add(ids=[f"{name}{k}" for k in range(count)], documents=texts, embeddings=[[1.0, 0.0] if count > 1 else [0.0, 1.0]] * count,
                    metadatas=[{"source": f"/d/{name}", "file_name": name}] * count)
        monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", lambda *a, **k: [1.0, 0.0])
        ws, _ = rag_service.query_merged(ws_id, user_id, "Compare a-long.txt with z-short.txt", use_kb=False, translate_model="",
                                         named_sources=["/d/a-long.txt", "/d/z-short.txt"], use_query_rewriting=False)
        assert {r["metadata"]["file_name"] for r in ws} == {"a-long.txt", "z-short.txt"}
        assert sum(len(r["content"]) for r in ws) <= 6000
    finally:
        rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")
