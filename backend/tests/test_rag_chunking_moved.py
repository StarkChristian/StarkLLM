"""The chunkers of the search moved from services/rag_service.py into ChunkingMixin of services/rag_chunking.py (split
plan for 2.11, step 5): RAGService still has them, the instance uses them, and a test can still replace one on it."""
from app.services import rag_chunking
from app.services.rag_service import RAGService, rag_service


def test_rag_service_has_the_chunkers_of_the_mixin():
    assert issubclass(RAGService, rag_chunking.ChunkingMixin)
    for name in ("_chunk_text_recursive", "_chunk_rows", "_chunk_structured_text", "_semantic_chunk_text"):
        assert getattr(RAGService, name) is getattr(rag_chunking.ChunkingMixin, name), name


def test_the_size_chunker_cuts_as_before():
    text = " ".join(f"word{i}" for i in range(400))
    parts = rag_service._chunk_text_recursive(text, chunk_size=500, overlap=50)
    assert len(parts) > 1
    assert parts[0].startswith("word0") and parts[-1].endswith("word399")


def test_a_chunker_can_still_be_replaced_on_the_instance(monkeypatch):
    monkeypatch.setattr(rag_service, "_semantic_chunk_text", lambda text: ["replaced"])
    assert rag_service._semantic_chunk_text("anything") == ["replaced"]
