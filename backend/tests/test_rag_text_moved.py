"""The text helpers of the search moved from services/rag_service.py to services/rag_text.py (split plan for 2.11, step 3):
the old imports give the same objects, and the search keeps using them."""
from app.services import rag_service as rag_module, rag_text


def test_the_old_imports_give_the_moved_helpers():
    for name in ("split_sentences", "HTMLTextExtractor", "_fold", "_cosine", "_file_of", "KEYWORD_STOP_WORDS",
                 "ENGLISH_STOP_WORDS", "GERMAN_STOP_WORDS", "OTHER_STOP_WORDS"):
        assert getattr(rag_module, name) is getattr(rag_text, name), name


def test_the_helpers_work_as_before():
    assert rag_text.split_sentences("Zahlbar bis 3. Januar 2027. Danke.") == ["Zahlbar bis 3. Januar 2027.", "Danke."]
    assert rag_text._fold("Zähler Straße") == "zaehler strasse"
    assert rag_text._file_of({"metadata": {"source": "/x/0a1b2c3d_Brief.pdf"}}) == "Brief.pdf"
    page = rag_text.HTMLTextExtractor()
    page.feed("<p>Shown</p><script>left out</script>")
    assert page.get_data() == "Shown"
