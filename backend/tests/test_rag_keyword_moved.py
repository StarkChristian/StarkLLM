"""The keyword search moved from services/rag_service.py into KeywordMixin of services/rag_keyword.py (split plan for
2.11, step 10): RAGService still has its methods, and a test can still replace one on the instance."""
from app.services import rag_keyword
from app.services.rag_service import RAGService, rag_service


def test_rag_service_has_the_keyword_methods_of_the_mixin():
    assert issubclass(RAGService, rag_keyword.KeywordMixin)
    for name in ("_build_where_filter", "_keyword_query", "text_matches"):
        assert getattr(RAGService, name) is getattr(rag_keyword.KeywordMixin, name), name


def test_the_where_filter_is_made_as_before():
    assert rag_service._build_where_filter({}) is None
    assert rag_service._build_where_filter({"file_name": "Brief.pdf"}) == {"file_name": {"$eq": "Brief.pdf"}}
    assert rag_service._build_where_filter({"a": [1, 2], "b": None, "c": 3}) == {
        "$and": [{"a": {"$in": [1, 2]}}, {"c": {"$eq": 3}}]}


def test_the_keyword_search_can_still_be_replaced_on_the_instance(monkeypatch):
    monkeypatch.setattr(rag_service, "_keyword_query", lambda *a, **k: ["replaced"])
    assert rag_service._keyword_query("q") == ["replaced"]
