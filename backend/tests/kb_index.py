"""What the knowledge base puts into its index for a file (used by test_reading_limits.py)."""
import datetime
import time


def kb_chunks(path, kind, monkeypatch):
    from app.db import models
    from app.db.session import SessionLocal
    from app.services import kb_service as kb
    seen = {}

    class Col:
        name = "kb"

        def get(self, **kw):
            return {"embeddings": [], "ids": []}

        def count(self):
            return 0

        def delete(self, **kw):
            pass

        def upsert(self, documents, **kw):
            seen["documents"] = documents
    monkeypatch.setattr(kb.rag_service, "get_or_create_kb_collection", lambda uid: Col())
    monkeypatch.setattr(kb.llm_service, "generate_embeddings_batch", lambda m, c: [[0.0]] * len(c))
    db = SessionLocal()
    try:
        u = models.User(username=f"k{time.time_ns()}", hashed_password="x")
        db.add(u)
        db.commit()
        f = models.KnowledgeBaseFolder(user_id=u.id, folder_path=str(path.parent), folder_name="K")
        db.add(f)
        db.commit()
        d = models.KnowledgeBaseDocument(folder_id=f.id, file_name=path.name, file_path=str(path), file_type=kind, status="pending", file_size=1, last_modified=datetime.datetime(2026, 1, 1))
        db.add(d)
        db.commit()
        ok = kb.kb_service.index_document(db, d.id)
        db.refresh(d)
        return ok, "\n".join(seen.get("documents", [])), d.error_message
    finally:
        db.close()
