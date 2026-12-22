"""The ruled tables of a document (services/document_tables.py): the preview in the document viewer and the export as
CSV or Excel. Read from the file each time, on this PC; nothing is sent anywhere."""
import logging
import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.core.protection import ProtectionLocked
from app.db import models
from app.db.session import get_db
from app.services import household, vault

router = APIRouter()
logger = logging.getLogger(__name__)


def _document_tables(workspace_id: int, document_id: int, db: Session, user) -> tuple:
    """The document and its tables (services/document_tables.py); read from the file each time, on this PC."""
    from app.services import document_tables
    ws = db.query(models.Workspace).filter(
        models.Workspace.id == workspace_id, household.ws_visible(user.id)).first()
    if not ws:
        raise HTTPException(status_code=404, detail="Workspace not found")
    doc = db.query(models.Document).filter(
        models.Document.id == document_id, models.Document.workspace_id == workspace_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    ext = "." + (doc.file_type or "").lower().strip(".")
    if not document_tables.reader_for(ext):
        return doc, []
    if not doc.filepath or not os.path.exists(doc.filepath):
        raise HTTPException(status_code=404, detail="File missing from disk")
    try:
        with vault.plain_path(doc.filepath) as readable:
            return doc, document_tables.tables_of(readable, ext)
    except ProtectionLocked:
        raise
    except Exception as e:
        logger.warning(f"Tables of document {document_id} could not be read: {e}")
        return doc, []


@router.get("/{workspace_id}/documents/{document_id}/tables")
def get_document_tables(
    workspace_id: int,
    document_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """The ruled tables of a document (PDF so far), for the preview in the document viewer: rows of cell texts, cells
    named like in a spreadsheet (B3) by the viewer and by the answers."""
    from app.services import document_tables
    doc, tables = _document_tables(workspace_id, document_id, db, current_user)
    return {"id": doc.id, "filename": doc.filename, "supported": document_tables.supported(),
            "tables": [{**t, "columns": max((len(r) for r in t["rows"]), default=0)} for t in tables]}


@router.get("/{workspace_id}/documents/{document_id}/tables/export")
def export_document_tables(
    workspace_id: int,
    document_id: int,
    format: str = "xlsx",
    table: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """One table as CSV, or one or all tables as an Excel file (one sheet per table). Made on this PC."""
    from fastapi.responses import Response
    from urllib.parse import quote
    from app.services import document_tables
    if format not in ("csv", "xlsx"):
        raise HTTPException(status_code=400, detail="format must be csv or xlsx")
    doc, tables = _document_tables(workspace_id, document_id, db, current_user)
    if table is not None:
        tables = [t for t in tables if t["number"] == table]
    if not tables:
        raise HTTPException(status_code=404, detail="No table found")
    stem = os.path.splitext(os.path.basename(doc.filename or "document"))[0] or "document"
    if format == "csv":
        if len(tables) != 1:
            raise HTTPException(status_code=400, detail="CSV holds one table: choose it with ?table=")
        data, media, name = document_tables.to_csv(tables[0]["rows"]), "text/csv; charset=utf-8", f"{stem}-table-{tables[0]['number']}.csv"
    else:
        suffix = f"-table-{tables[0]['number']}" if table is not None else "-tables"
        data = document_tables.to_xlsx(tables)
        media, name = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", f"{stem}{suffix}.xlsx"
    return Response(content=data, media_type=media,
                    headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"})
