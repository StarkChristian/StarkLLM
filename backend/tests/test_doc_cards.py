"""Document cards for questions about many documents (services/doc_cards.py, harness idea F)."""
import json
from types import SimpleNamespace

from app.services import doc_cards as C

LETTER = ("Stadtwerke Musterstadt GmbH\nPostfach 12 34, 12345 Musterstadt\n\nMusterstadt, 03.11.2026\n\n"
          "Rechnung Nr. 2026-4471\nKundennummer: 4400-118-27\n\nSehr geehrte Frau Weber,\n"
          "für den Zeitraum Oktober 2026 berechnen wir Ihnen 84,20 EUR (statt bisher 79,90 EUR).\n"
          "Gesamtbetrag: 84,20 EUR. Bitte zahlen Sie bis zum 01.12.2026 auf das Konto DE89 3704 0044 0532 0130 00.\n")


def rows(text, source="/u/a.pdf", pages=1):
    return [(text, {"source": source, "page": p, "chunk": 0, "file_name": source.rsplit("/", 1)[-1]}) for p in range(pages)]


def test_pieces_in_reading_order_without_the_index_summaries():
    texts = ["second", "first", "a summary", "other"]
    metas = [{"source": "a", "page": 1, "chunk": 0}, {"source": "a", "page": 0, "chunk": 3},
             {"source": "a", "type": "summary"}, {"source": "b", "page": 0}]
    docs = C.by_source(texts, metas)
    assert [t for t, _ in docs["a"]] == ["first", "second"] and list(docs) == ["a", "b"]
    assert C.text_hash(docs["a"]) != C.text_hash([("first", {}), ("second!", {})])
    assert C.pages_of(docs["a"]) == {1: "first", 2: "second"}


def test_a_gist_with_a_number_that_is_not_in_the_document_is_dropped():
    assert C.grounded_gist("A bill of 84,20 EUR, due 01.12.2026.", LETTER) == "A bill of 84,20 EUR, due 01.12.2026."
    assert C.grounded_gist("A bill of 94,20 EUR.", LETTER) is None
    # the same number in other digits or separators is the same number
    assert C.grounded_gist("Rechnung 2026-4471 \u06f8\u06f4,\u06f2\u06f0 EUR", LETTER)
    assert C.grounded_gist("   ", LETTER) is None


def test_the_card_carries_the_rule_facts_and_not_the_replaced_amount():
    card = C.build_card("bill.pdf", rows(LETTER), "/u/bill.pdf", ask=lambda *a: "Eine Rechnung über 84,20 EUR.")
    text = C.render(card)
    assert "84,20 EUR" in text and "79,90" not in text
    assert "2026-12-01" in text and "Gist: Eine Rechnung" in text
    assert "not a quote" in text and len(text) < 900


def test_without_a_usable_gist_the_facts_alone_make_the_card():
    def broken(*a):
        raise RuntimeError("engine gone")
    assert C.build_card("bill.pdf", rows(LETTER), "/u/bill.pdf", ask=broken)["gist"] is None
    made_up = C.build_card("bill.pdf", rows(LETTER), "/u/bill.pdf", ask=lambda *a: "You owe 999,00 EUR.")
    assert made_up["gist"] is None and made_up["amounts"]


class Collection:
    def __init__(self, docs):
        self.docs = docs

    def get(self, include=None, where=None):
        texts, metas = [], []
        for source, text in self.docs.items():
            for t, m in rows(text, source, pages=3):
                texts.append(t)
                metas.append(m)
        return {"documents": texts, "metadatas": metas}


def _workspace(n=4):
    return {f"/u/letter{i}.pdf": LETTER.replace("Weber", f"Weber{i}") * 4 for i in range(n)}


def test_a_summary_of_many_letters_gets_one_card_per_letter(monkeypatch):
    monkeypatch.setenv("STARKLLM_DOC_CARDS", "on")
    monkeypatch.setattr(C, "MIN_TOKENS", 100)
    docs = _workspace()
    col = Collection(docs)
    got = C.by_source(col.get()["documents"], col.get()["metadatas"])
    stored = {s: C.make_card(s, {"type": {"value": "invoice"}}, "A bill.", C.text_hash(r)) for s, r in got.items()}
    monkeypatch.setattr(C, "load", lambda path: stored.get(path))
    pieces = C.overview_pieces(col, "Summarise all my letters")
    assert len(pieces) == 4 and all(p["_whole_workspace"] and p["_card"] for p in pieces)
    assert {p["metadata"]["source"] for p in pieces} == set(docs)
    assert all(p["metadata"]["locator"] == C.LOCATOR and "Kind: invoice" in p["content"] for p in pieces)
    # in German too
    assert C.overview_pieces(col, "Fasse alle meine Briefe zusammen")
    # one letter, or no summary: the usual passages
    assert C.overview_pieces(col, "What does the letter from Stadtwerke want?") is None


def test_a_missing_or_old_card_means_the_passages_and_the_card_is_queued(monkeypatch):
    monkeypatch.setenv("STARKLLM_DOC_CARDS", "on")
    monkeypatch.setattr(C, "MIN_TOKENS", 100)
    docs = _workspace()
    col = Collection(docs)
    old = C.make_card("x", {}, None, "an older reading")
    monkeypatch.setattr(C, "load", lambda path: old)
    queued = []
    assert C.overview_pieces(col, "Summarise all my letters", queued.extend) is None
    assert sorted(queued) == sorted(docs)


def test_switched_off_or_few_documents_nothing_changes(monkeypatch):
    monkeypatch.setattr(C, "MIN_TOKENS", 100)
    monkeypatch.setattr(C, "load", lambda path: (_ for _ in ()).throw(AssertionError("not read")))
    monkeypatch.delenv("STARKLLM_DOC_CARDS", raising=False)
    assert C.overview_pieces(Collection(_workspace()), "Summarise all my letters") is None
    monkeypatch.setenv("STARKLLM_DOC_CARDS", "on")
    assert C.overview_pieces(Collection(_workspace(2)), "Summarise all my letters") is None


def test_the_payment_overview_and_named_files_keep_their_way(monkeypatch):
    monkeypatch.setenv("STARKLLM_DOC_CARDS", "on")
    ct = SimpleNamespace(overview_rows=[{"filename": "a"}], req=SimpleNamespace(workspace_id=1, message="summarise all letters"))
    assert C.for_chat(ct, []) is None
    ct.overview_rows = []
    assert C.for_chat(ct, ["/u/a.pdf"]) is None


def test_the_card_goes_with_the_document(tmp_path):
    from app.services import summaries
    f = tmp_path / "bill.pdf"
    f.write_text("x")
    card = tmp_path / "bill.pdf.card.json"
    card.write_text(json.dumps({"version": 1}))
    summaries.remove(str(f))
    assert not card.exists()


def test_background_calls_share_one_lock():
    from app.services import summaries
    with summaries.MODEL_LOCK:
        with summaries.MODEL_LOCK:   # the card's call holds it while summaries._ask takes it again
            pass
