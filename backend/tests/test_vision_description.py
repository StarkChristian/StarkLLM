"""A vision model's description of a page is never indexed as if it were the page's text.

Found on Windows with the final 2.8.0 (data invented): a Persian water bill (ctl-fa-01, 751,000 rial) on a PC without a
Persian reading file went to the vision model, which answered with an English description ("The image provided is of a
document ... the text is in Arabic ... not clearly legible") and runs of "[unreadable]". That blurb became the document's
only text: no figure reached the index, so the bill was not even found for a Persian question, and the app said the
amount was not mentioned. Now such an answer counts as unread: nothing is indexed, and the document names the reading
language that would read it (the same reason and download button as when the model answers nothing).
"""
import pytest
from PIL import Image

from app.services import garbled_ocr as G
from app.services import ocr_service as O
from app.services import query_bridge
from app.services import rag_service as rs
from app.services.picture_text import described_not_copied
from app.services.rag_service import RAGService, rag_service

from test_own_language_search import LETTERS, embed
from test_picture_text import _asked, _service

BLURB = ("The image provided is of a document, possibly a bill or an official notice. The text is in Arabic script and "
         "is not clearly legible in this picture.\n[unreadable] [unreadable] [unreadable]\nIt seems to contain a table "
         "with some numbers and a logo at the top.")
# what a vision model that copies the page gives (the amount with the Arabic thousands separator, as on the bill)
COPY = ("\u0634\u0631\u06a9\u062a \u0622\u0628 \u0648 \u0641\u0627\u0636\u0644\u0627\u0628 \u0627\u0633\u062a\u0627\u0646 \u062a\u0647\u0631\u0627\u0646\n\u0642\u0628\u0636 \u0622\u0628\n\u0634\u0645\u0627\u0631\u0647 \u0627\u0634\u062a\u0631\u0627\u06a9: \u06f4\u06f5\u06f2\u06f1\u06f8\u06f7\n\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: \u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644\n"
        "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f0")
GARBLED = ("ers los W 58V\n\nsulk Gob Glad whoeew\n\nox ol\n\nobs Vey! wu 69 Vee\n\nJE all yas 10000 dla) 5,501 Uda! aS "
           "pis so VL W 58 Va bh el Gob jlad:shoew ox ol obs Vel ues 68 Vee JE als ure")
REASON = "The writing on this picture is in a language StarkLLM does not read here yet [ara,fas,urd]"


# ---------------------------------------------------------------- what counts as a description

@pytest.mark.parametrize("answer", [
    BLURB,
    "This image shows a printed form in Persian. I cannot read the individual words.",
    "Water bill from the Tehran water company. The customer is asked to pay the amount by the due date shown.",
    "[unreadable] [unreadable]\n[unreadable] \u0631\u06cc\u0627\u0644 [unreadable]",
    "Das Bild zeigt einen Brief in arabischer Schrift, der Text ist nicht lesbar.",
])
def test_a_description_of_a_persian_page_is_not_its_text(answer):
    assert described_not_copied(answer, "Arabic")


@pytest.mark.parametrize("answer, script", [
    (COPY, "Arabic"),
    ("\u0645\u0628\u0644\u063a \u0642\u0627\u0628\u0644 \u067e\u0631\u062f\u0627\u062e\u062a: [unreadable] \u0631\u06cc\u0627\u0644\n\u0634\u0645\u0627\u0631\u0647 \u0627\u0634\u062a\u0631\u0627\u06a9: \u06f4\u06f5\u06f2\u06f1\u06f8\u06f7\n\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a: \u06f1\u06f4\u06f0\u06f5/\u06f0\u06f9/\u06f2\u06f0", "Arabic"),
    ("請求書\nご請求金額：86,400円\nお支払期限：2026年12月15日", "Japanese"),
    # a Latin letter Tesseract made nonsense of, copied by the model: no script to compare with
    ("Stadtwerke Rheinstadt\nRechnung Nr. 4711\nBitte zahlen Sie 84,20 EUR bis zum 15.12.2026.", None),
    ("Name: Anna", "Arabic"),  # too short to tell
])
def test_a_copy_of_the_page_is_its_text(answer, script):
    assert not described_not_copied(answer, script)


def test_a_picture_without_writing_may_still_be_described():
    """For a photo with no writing (PICTURE_PROMPT) a description is what was asked; only one that says the writing
    cannot be read is no reading."""
    assert not described_not_copied("The image shows a dog on a beach at sunset.", None, transcribe=False)
    assert not described_not_copied("The photo shows a street sign with the text 'Main Street'.", None, transcribe=False)
    assert described_not_copied("The image shows a letter, but the text is not legible.", None, transcribe=False)


def test_the_prompt_asks_for_a_copy_and_names_what_not_to_write():
    prompt = O.TRANSCRIBE_PROMPT
    assert "word for word" in prompt and "language and the script" in prompt and "Persian in Persian letters" in prompt
    assert "The image shows" in prompt and "same digits" in prompt and "[unreadable] in its place" in prompt
    assert "what it shows" not in prompt and O.PICTURE_PROMPT.startswith(prompt)


# ---------------------------------------------------------------- the reading of a picture

@pytest.fixture()
def picture(tmp_path):
    path = tmp_path / "ctl-fa-01.png"
    Image.new("RGB", (800, 600), "white").save(path)
    return str(path)


def test_the_description_is_dropped_and_the_language_named(monkeypatch, picture):
    _asked(monkeypatch, BLURB)
    with pytest.raises(G.UnreadPicture) as unread:
        _service(monkeypatch, "Arabic", 5.0, text=GARBLED, confidence=49.0).text_of_picture(picture)
    assert str(unread.value).startswith(REASON)


def test_also_with_too_little_text_for_a_guess_the_script_names_the_language(monkeypatch, picture):
    _asked(monkeypatch, BLURB)
    with pytest.raises(G.UnreadPicture, match=r"\[ara,fas,urd\]"):
        _service(monkeypatch, "Arabic", 5.0, text="", confidence=0.0).text_of_picture(picture)


def test_with_the_reading_file_installed_the_reason_names_no_download(monkeypatch, picture):
    _asked(monkeypatch, BLURB)
    with pytest.raises(G.UnreadPicture, match="could not be read"):
        _service(monkeypatch, "Arabic", 5.0, text="", confidence=0.0,
                 languages=("fas", "deu", "eng")).text_of_picture(picture)


def test_a_copy_is_kept_as_the_models_reading(monkeypatch, picture):
    _asked(monkeypatch, COPY)
    page = _service(monkeypatch, "Arabic", 5.0, text=GARBLED, confidence=49.0).text_of_picture(picture)[0]
    assert page.method == "vision" and page.text == COPY and page.script == "Arabic"


# ---------------------------------------------------------------- the index

def _chunks(monkeypatch, picture, answer):
    _asked(monkeypatch, answer)
    monkeypatch.setattr(rs, "ocr_service", _service(monkeypatch, "Arabic", 5.0, text=GARBLED, confidence=49.0))
    return rag_service._process_file_to_chunks_impl(picture, picture, ".png")


def test_nothing_of_a_description_is_indexed_and_the_reason_is_the_hint(monkeypatch, picture):
    with pytest.raises(G.UnreadPicture) as unread:
        _chunks(monkeypatch, picture, BLURB)
    # the reason the app shows next to the document, with the button that adds the language (indexingError.js)
    assert str(unread.value).startswith(REASON)


@pytest.fixture
def letters(monkeypatch):
    """A workspace with the letters of test_own_language_search; the bill is added by the test."""
    import uuid
    user_id, ws_id = 920000 + uuid.uuid4().int % 79999, 12
    collection = rag_service.get_or_create_collection(ws_id, user_id)
    names = list(LETTERS)
    collection.add(ids=[f"{n}_p0_c0" for n in names], documents=[LETTERS[n] for n in names],
                   metadatas=[{"source": f"/data/{n}", "file_name": n} for n in names],
                   embeddings=[embed(LETTERS[n]) for n in names])
    query_bridge.reset()
    monkeypatch.setattr(RAGService, "_profiles", {})
    monkeypatch.setattr(RAGService, "_own_language", {}, raising=False)
    monkeypatch.setattr(rs.llm_service, "generate_embeddings", lambda model, text, timeout=None: embed(text))
    monkeypatch.setattr(rs.llm_service, "generate_chat", lambda *a, **k: pytest.fail("translated a Persian question"))
    monkeypatch.setattr(rs.ml_reranker, "ready", lambda: False)
    monkeypatch.setattr(rs.ml_reranker, "score", lambda q, p: None)
    monkeypatch.setattr(rag_service, "ranker", None)
    yield ws_id, user_id, collection
    query_bridge.reset()
    rag_service.chroma_client.delete_collection(collection.name)


def test_a_copied_persian_bill_is_indexed_and_found_for_a_persian_question(monkeypatch, picture, letters):
    chunks, metas, ids = _chunks(monkeypatch, picture, COPY)
    assert chunks == [COPY] and metas[0]["type"] == "image_description" and metas[0]["picture_script"] == "Arabic"
    ws_id, user_id, collection = letters
    collection.add(ids=ids, documents=chunks, embeddings=[embed(c) for c in chunks],
                   metadatas=[{**m, "file_name": "ctl-fa-01.png"} for m in metas])
    found, _ = rag_service.query_merged(ws_id, user_id, "\u0645\u0628\u0644\u063a \u0642\u0628\u0636 \u0622\u0628 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f", use_kb=False, n_results=5,
                                       use_query_rewriting=False, use_context_compression=False,
                                       translate_model="qwen2.5:7b")
    assert found and found[0]["metadata"]["file_name"] == "ctl-fa-01.png"
    assert "\u06f7\u06f5\u06f1\u066c\u06f0\u06f0\u06f0" in found[0]["content"]
