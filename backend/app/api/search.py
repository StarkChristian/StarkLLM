import logging
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.db.session import get_db
from app.db import models
from app.api.auth import get_current_user
from app.services.rag_service import rag_service
from app.core.protection import protection
from app.services import label_search
from app.services import household

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_RESULTS_PER_GROUP = 8


def _in_turn(lists, limit: int):
    """The best of every list, then the second of every list, and so on: no list takes all the places."""
    out = []
    for k in range(max((len(x) for x in lists), default=0)):
        out += [x[k] for x in lists if k < len(x)]
    return out[:limit]


def _by_meaning(q: str, user_id: int, workspace_ids):
    """The passages nearest in meaning: (knowledge base, workspaces in turn)."""
    try:
        kb = rag_service.query_kb(user_id=user_id, query_text=q, n_results=MAX_RESULTS_PER_GROUP)
    except Exception as e:
        logger.error(f"Global search KB RAG error: {e}")
        kb = []
    found = []
    for ws_id in workspace_ids:
        try:
            found.append(rag_service.query(workspace_id=ws_id, user_id=user_id, query_text=q, n_results=MAX_RESULTS_PER_GROUP))
        except Exception as e:
            logger.error(f"Global search WS RAG error: {e}")
    return kb, _in_turn(found, MAX_RESULTS_PER_GROUP)


def _snippet(text: str, q: str) -> str:
    """About 200 characters around the searched text."""
    text = " ".join((text or "").split())
    at = text.lower().find(q.lower())
    if len(text) <= 200:
        return text
    start = max(0, at - 80) if at > 120 else 0
    return ("..." if start else "") + text[start:start + 200] + ("..." if start + 200 < len(text) else "")


@router.get("/global")
def global_search(
    q: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Global search across chats, messages, workspaces, and documents.
    Returns grouped results: { chats, workspaces, documents }
    Results are scoped to the current user only.
    """
    q = q.strip()
    if not q:
        return {"chats": [], "workspaces": [], "documents": []}

    # escape LIKE wildcards so "%" and "_" are matched literally
    pattern = "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"

    # ── 1. Workspaces ──────────────────────────────────────────────────────────
    if protection.enabled:
        # names are stored protected: SQL cannot search them (see services/label_search.py)
        ids = label_search.matching_ids(
            db.query(models.Workspace.id, models.Workspace.name).filter(household.ws_visible(current_user.id))
            .order_by(models.Workspace.created_at.desc()), q, MAX_RESULTS_PER_GROUP)
        workspaces = label_search.load_in_order(db.query(models.Workspace), models.Workspace, ids)
    else:
        workspaces = (
            db.query(models.Workspace)
            .filter(
                household.ws_visible(current_user.id),
                models.Workspace.name.ilike(pattern, escape="\\"),
            )
            .order_by(models.Workspace.created_at.desc())
            .limit(MAX_RESULTS_PER_GROUP)
            .all()
        )

    ws_results = [
        {"id": ws.id, "name": ws.name, "type": "workspace"}
        for ws in workspaces
    ]

    # ── 2. Chats (by title) ────────────────────────────────────────────────────
    # We need workspace ids that belong to the user
    user_ws_ids = [ws.id for ws in db.query(models.Workspace.id).filter(
        household.ws_visible(current_user.id)
    ).all()]

    # Subquery: chats where title matches
    if protection.enabled:
        ids = label_search.matching_ids(
            db.query(models.Chat.id, models.Chat.title).filter(models.Chat.id.in_(household.visible_chat_ids(current_user.id)))
            .order_by(models.Chat.created_at.desc()), q, MAX_RESULTS_PER_GROUP)
        title_matching_chats = label_search.load_in_order(db.query(models.Chat), models.Chat, ids)
    else:
        title_matching_chats = (
            db.query(models.Chat)
            .filter(
                models.Chat.id.in_(household.visible_chat_ids(current_user.id)),
                models.Chat.title.ilike(pattern, escape="\\"),
            )
            .order_by(models.Chat.created_at.desc())
            .limit(MAX_RESULTS_PER_GROUP)
            .all()
        )

    # Build workspace id → name lookup
    ws_name_map = {ws.id: ws.name for ws in db.query(models.Workspace).filter(
        models.Workspace.id.in_(user_ws_ids)
    ).all()}

    chat_results = [
        {
            "id": c.id,
            "title": c.title or "Untitled Chat",
            "workspace_id": c.workspace_id,
            "workspace_name": ws_name_map.get(c.workspace_id, ""),
            "match_type": "title",
            "type": "chat",
        }
        for c in title_matching_chats
    ]

    # ── 3. Messages (content match → surfaced as chat results) ────────────────
    # Find chats where at least one message matches the query
    # We need chats NOT already in title_matching_chats
    already_found_chat_ids = {c.id for c in title_matching_chats}

    if protection.enabled:
        # Message text is stored protected: SQL cannot search it, so it is read (decrypted) and searched here.
        needle = q.lower()
        seen, matching_messages = set(), []
        rows = (
            db.query(models.Message.chat_id, models.Message.content)
            .join(models.Chat, models.Message.chat_id == models.Chat.id)
            .filter(models.Chat.id.in_(household.visible_chat_ids(current_user.id)), ~models.Message.chat_id.in_(already_found_chat_ids))
        )
        for chat_id, content in rows:
            if chat_id not in seen and needle in (content or "").lower():
                seen.add(chat_id)
                matching_messages.append(type("Row", (), {"chat_id": chat_id}))
                if len(matching_messages) >= MAX_RESULTS_PER_GROUP:
                    break
    else:
        matching_messages = (
            db.query(models.Message.chat_id)
            .join(models.Chat, models.Message.chat_id == models.Chat.id)
            .filter(
                models.Chat.id.in_(household.visible_chat_ids(current_user.id)),
                models.Message.content.ilike(pattern, escape="\\"),
                ~models.Message.chat_id.in_(already_found_chat_ids),
            )
            .distinct()
            .limit(MAX_RESULTS_PER_GROUP)
            .all()
        )

    message_chat_ids = [row.chat_id for row in matching_messages]
    if message_chat_ids:
        content_matching_chats = (
            db.query(models.Chat)
            .filter(models.Chat.id.in_(message_chat_ids))
            .order_by(models.Chat.created_at.desc())
            .all()
        )
        for c in content_matching_chats:
            chat_results.append({
                "id": c.id,
                "title": c.title or "Untitled Chat",
                "workspace_id": c.workspace_id,
                "workspace_name": ws_name_map.get(c.workspace_id, ""),
                "match_type": "content",
                "type": "chat",
            })

    # Trim to MAX
    chat_results = chat_results[:MAX_RESULTS_PER_GROUP * 2]

    # ── 4. Documents (workspace docs by filename) ──────────────────────────────
    if protection.enabled:
        ids = label_search.matching_ids(
            db.query(models.Document.id, models.Document.filename).filter(models.Document.workspace_id.in_(user_ws_ids))
            .order_by(models.Document.created_at.desc()), q, MAX_RESULTS_PER_GROUP)
        ws_docs = label_search.load_in_order(db.query(models.Document), models.Document, ids)
    else:
        ws_docs = (
            db.query(models.Document)
            .filter(
                models.Document.workspace_id.in_(user_ws_ids),
                models.Document.filename.ilike(pattern, escape="\\"),
            )
            .order_by(models.Document.created_at.desc())
            .limit(MAX_RESULTS_PER_GROUP)
            .all()
        )

    doc_results = []
    found_doc_paths = set()
    found_doc_ids = set()

    for d in ws_docs:
        doc_results.append({
            "id": d.id,
            "name": d.filename,
            "workspace_id": d.workspace_id,
            "workspace_name": ws_name_map.get(d.workspace_id, ""),
            "doc_type": "workspace",
            "type": "document",
            "match_type": "filename",
            "content_snippet": None
        })
        if d.filepath:
            found_doc_paths.add(d.filepath)
        found_doc_ids.add(f"ws_{d.id}")

    # ── 5. Knowledge Base documents (by file_name) ─────────────────────────────
    kb_docs = (
        db.query(models.KnowledgeBaseDocument)
        .join(
            models.KnowledgeBaseFolder,
            models.KnowledgeBaseDocument.folder_id == models.KnowledgeBaseFolder.id,
        )
        .filter(
            models.KnowledgeBaseFolder.user_id == current_user.id,
            models.KnowledgeBaseDocument.file_name.ilike(pattern, escape="\\"),
        )
        .order_by(models.KnowledgeBaseDocument.created_at.desc())
        .limit(MAX_RESULTS_PER_GROUP)
        .all()
    )

    for d in kb_docs:
        doc_results.append({
            "id": d.id,
            "name": d.file_name,
            "workspace_id": None,
            "workspace_name": "Knowledge Base",
            "doc_type": "knowledge_base",
            "type": "document",
            "match_type": "filename",
            "content_snippet": None
        })
        if d.file_path:
            found_doc_paths.add(d.file_path)
        found_doc_ids.add(f"kb_{d.id}")

    # ── 6. Documents (Content Match via RAG) ───────────────────────────────────
    # First the text as it stands, in every workspace (S05: a word of a .txt was not found. The results by meaning of
    # each workspace were put one behind the other and cut after eight, so the first workspaces took all the places).
    kb_results, per_workspace = [], []
    try:
        kb_results = rag_service.text_matches(rag_service.get_or_create_kb_collection(current_user.id), q, MAX_RESULTS_PER_GROUP)
    except Exception as e:
        logger.error(f"Global search KB text error: {e}")
    for ws_id in user_ws_ids:
        try:
            per_workspace.append(rag_service.text_matches(
                rag_service.get_or_create_collection(ws_id, current_user.id, db), q, MAX_RESULTS_PER_GROUP))
        except Exception as e:
            logger.error(f"Global search WS text error: {e}")
    if kb_results or any(per_workspace) or doc_results:
        # found as it stands: no search by meaning, which needs the model (about 1 s per workspace)
        ws_rag_results = _in_turn(per_workspace, MAX_RESULTS_PER_GROUP)
    else:
        kb_results, ws_rag_results = _by_meaning(q, current_user.id, user_ws_ids)

    # in the order of the results (a set had thrown it away)
    rag_kb_paths = list(dict.fromkeys(r["metadata"].get("file_path") or r["metadata"].get("source") for r in kb_results if r.get("metadata")))
    rag_ws_paths = list(dict.fromkeys(r["metadata"].get("source") or r["metadata"].get("file_path") for r in ws_rag_results if r.get("metadata")))
    
    rag_kb_paths = [p for p in rag_kb_paths if p and p not in found_doc_paths]
    rag_ws_paths = [p for p in rag_ws_paths if p and p not in found_doc_paths]

    if rag_kb_paths:
        rag_kb_docs = (
            db.query(models.KnowledgeBaseDocument)
            .join(models.KnowledgeBaseFolder)
            .filter(
                models.KnowledgeBaseFolder.user_id == current_user.id,
                models.KnowledgeBaseDocument.file_path.in_(rag_kb_paths)
            )
            .all()
        )
        path_to_snippet = {}
        for r in kb_results:
            p = r["metadata"].get("file_path") or r["metadata"].get("source")
            if p and p not in path_to_snippet:
                path_to_snippet[p] = _snippet(r.get("content", ""), q)

        for d in sorted(rag_kb_docs, key=lambda x: rag_kb_paths.index(x.file_path)):
            if f"kb_{d.id}" not in found_doc_ids:
                doc_results.append({
                    "id": d.id,
                    "name": d.file_name,
                    "workspace_id": None,
                    "workspace_name": "Knowledge Base",
                    "doc_type": "knowledge_base",
                    "type": "document",
                    "match_type": "content",
                    "content_snippet": path_to_snippet.get(d.file_path)
                })
                found_doc_ids.add(f"kb_{d.id}")

    if rag_ws_paths:
        rag_ws_docs = (
            db.query(models.Document)
            .filter(
                models.Document.workspace_id.in_(user_ws_ids),
                models.Document.filepath.in_(rag_ws_paths)
            )
            .all()
        )
        path_to_snippet = {}
        for r in ws_rag_results:
            p = r["metadata"].get("source") or r["metadata"].get("file_path")
            if p and p not in path_to_snippet:
                path_to_snippet[p] = _snippet(r.get("content", ""), q)
                
        for d in sorted(rag_ws_docs, key=lambda x: rag_ws_paths.index(x.filepath)):
            if f"ws_{d.id}" not in found_doc_ids:
                doc_results.append({
                    "id": d.id,
                    "name": d.filename,
                    "workspace_id": d.workspace_id,
                    "workspace_name": ws_name_map.get(d.workspace_id, ""),
                    "doc_type": "workspace",
                    "type": "document",
                    "match_type": "content",
                    "content_snippet": path_to_snippet.get(d.filepath)
                })
                found_doc_ids.add(f"ws_{d.id}")

    logger.info(
        f"Global search ({len(q)} characters): {len(ws_results)} workspaces, "
        f"{len(chat_results)} chats, {len(doc_results)} documents"
    )

    return {
        "workspaces": ws_results,
        "chats": chat_results,
        "documents": doc_results,
    }
