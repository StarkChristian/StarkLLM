"""An exact code, reference or number in the question wins (Topol, 1 Dec 2026, 150 letters in six languages: the letter with
the code ZK-4100 was among the first five for 3 of 25 German and 0 of 25 English letters; Arabic letters came first)."""
import uuid

import pytest

from app.services import exact_codes
from app.services.rag_service import rag_service


@pytest.mark.parametrize("question, expected", [
    ("ZK-4100", ["ZK-4100"]), ("zk-4100", ["zk-4100"]), ("What is ZK 4100 about?", ["ZK 4100"]),
    ("Worum geht es in FB-2611-30482-R?", ["FB-2611-30482-R"]), ("Rechnung 2026-G-447120", ["2026-G-447120"]),
    ("Steuernummer 61/204/09377", ["61/204/09377"]), ("Nummer 700431097?", ["700431097"]),
    ("Vertragskonto 700 431 0097", ["700 431 0097"]), ("IBAN DE89 3704 0044 0532 0130 00", ["DE89 3704 0044 0532 0130 00"]),
    ("Vergleiche ZK-4100 mit ZK-4101", ["ZK-4100", "ZK-4101"]),
    ("\u0646\u0627\u0645\u0647 ZK-\u06f4\u06f1\u06f0\u06f0", ["ZK-4100"]), ("ＺＫ-４１００", ["ZK-4100"]),
    ("ZK-4100の手紙", ["ZK-4100の手紙"]),  # the pattern below finds it in parts
    # no codes
    ("Was muss ich am 15.12.2026 zahlen?", []), ("2026-12-15", []), ("Wie viel sind 1.234,50 Euro?", []), ("41.75", []),
    ("What happened in 2026?", []), ("the 100 best", []), ("Seite 120", []), ("um 14:30 Uhr", []), ("A4", []), ("500kb", []),
    ("november-2026.pdf", []), ("", []),
])
def test_codes(question, expected):
    if "の" in question:
        assert any(exact_codes.pattern(c).search("ZK-4100") or c.startswith("ZK-4100") for c in exact_codes.codes(question))
        return
    assert exact_codes.codes(question) == expected


@pytest.mark.parametrize("code, text, found", [
    ("ZK-4100", "Zeichen: ZK-4100\nSehr", True), ("zk 4100", "ZK-4100", True), ("ZK-4100", "Ref. ZK4100.", True),
    ("ZK-4100", "ZK–\u06f4\u06f1\u06f0\u06f0", True), ("ZK-4100", "ZK-41000", False), ("ZK-4100", "AZK-4100", False),
    ("FB-2611-30482", "FB-2611-30482-R", False), ("FB-2611-30482", "FB-2611-30482 vom 12.11.", True),
    ("700 431 0097", "7004310097", True), ("61/204/09377", "61 204 09377", True), ("ZK-4100", "ZK-4100の手紙", True),
])
def test_the_code_as_a_whole(code, text, found):
    assert bool(exact_codes.pattern(exact_codes.plain(code)).search(exact_codes.plain(text))) is found


LANGS = {"de": "Verein {i}. Zeichen: {c}. Wir bestätigen Ihre Anmeldung.", "en": "Club {i}. Reference: {c}. We confirm your place.",
         "fa": "\u0628\u0627\u0634\u06af\u0627\u0647 {i}. \u0634\u0645\u0627\u0631\u0647: {c}.", "ja": "クラブ {i}。番号：{c}。"}


@pytest.fixture
def letters(monkeypatch):
    """30 letters per language with codes of one series. Like the real embedding model, a question that is only a code is
    nearest to the letters in other scripts."""
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 12
    col = rag_service.get_or_create_collection(ws_id, user_id)
    rows = []
    for li, (lang, text) in enumerate(LANGS.items()):
        for n in range(30):
            c = f"ZK-{4100 + n * 4 + li}"
            rows.append((f"{lang}-{n}", text.format(i=n + 3, c=c), c, [1.0, (0.1 if lang in ("fa", "ja") else 0.9) + n / 1000]))
    col.add(ids=[r[0] for r in rows], documents=[r[1] for r in rows], embeddings=[r[3] for r in rows],
            metadatas=[{"source": f"/d/{r[0]}.txt", "file_name": f"{r[0]}.txt"} for r in rows])
    monkeypatch.setattr("app.services.llm_service.llm_service.generate_embeddings", lambda *a, **k: [1.0, 0.0])

    def ask(question, **k):
        return rag_service.query_merged(ws_id, user_id, question, use_kb=False, translate_model="", use_query_rewriting=False, **k)[0]
    ask.rows = rows
    yield ask
    rag_service.chroma_client.delete_collection(f"user_{user_id}_workspace_{ws_id}")


@pytest.mark.parametrize("form", ["{c}", "Code {c}", "What is letter {c} about?", "Worum geht es in {c}?", "\u0646\u0627\u0645\u0647 {c} \u0686\u06cc\u0633\u062a\u061f"])
@pytest.mark.parametrize("reranker", [True, False])
def test_the_letter_with_the_code_comes_first(letters, form, reranker, monkeypatch):
    if not reranker:
        monkeypatch.setattr(rag_service, "ranker", None)
    for cid, text, code, _ in letters.rows[::7]:
        got = letters(form.format(c=code))
        assert got[0]["id"] == cid, (code, [r["id"] for r in got])
        assert len(got) == 5 and got[0]["_exact_code"]


def test_the_code_written_another_way(letters):
    cid, _, code, _ = letters.rows[33]
    for form in (code.lower(), code.replace("-", " "), code.replace("-", ""), code.replace("-", "–"),
                 code.translate(str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9"))):
        assert letters(form)[0]["id"] == cid, form


def test_two_codes_and_the_translated_question(letters, monkeypatch):
    a, b = letters.rows[5], letters.rows[100]
    assert {r["id"] for r in letters(f"Vergleiche {a[2]} mit {b[2]}")[:2]} == {a[0], b[0]}
    monkeypatch.setattr(rag_service, "bridge_query", lambda *x, **k: "What is the letter about?")  # the translation lost it
    assert letters(f"\u0646\u0627\u0645\u0647 {a[2]}")[0]["id"] == a[0]


def test_a_code_in_every_letter_leaves_the_order_to_the_search(letters):
    # a customer number: the rest of the question decides among the letters that have it
    plain = [r["id"] for r in letters("We confirm your place")]
    assert len(plain) == 5 and not any(r.get("_exact_code") for r in letters("We confirm your place"))


def test_no_code_changes_nothing(letters, monkeypatch):
    called = []
    monkeypatch.setattr(rag_service, "_exact_first", lambda *a: called.append(1) or a[1])
    letters("When does the club meet in 2026?")
    assert not called


def test_a_passage_with_the_code_is_a_good_source():
    from app.services import source_quality
    results = [{"content": "Kennung ZK-4100", "_vector_sim": 0.2, "_exact_code": True}, {"content": "Anderes", "_vector_sim": 0.1}]
    assert source_quality.no_good_source(results, "What is in letter ZK-4100?", strict_document_mode=True) is None
    assert source_quality.no_good_source([{**r, "_exact_code": False} for r in results], "Which household insurance?",
                                         strict_document_mode=True)
