"""POST /documents/{workspace_id}/upload-pages: the photos of one letter with several pages, in order, become one PDF
document of the workspace, read like an upload (docs/design/eyes.md 3, the phone's "letter with several pages").

Multipart fields: `page` (1 to 50 pictures, JPEG, PNG or WebP, in the order of the letter), `name` (optional, the
document's name), `source` (optional, e.g. "phone"; for the record only). Answer: document_id, filename, duplicate and
pages[] (width, height, blank) so the phone can offer to take a page again. Errors: 404 workspace, 400 page_count,
413 too_large, 415 not_a_picture, each with the page it concerns. A PC without this route answers 404: the phone then
sends the pages one by one to /upload, as before.
"""
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from app.api.auth import get_current_user
from app.api.scanner import file_name, save_pdf, _visible_workspace
from app.db import models
from app.db.session import get_db
from app.services import page_pdf

router = APIRouter()


def _refuse(status: int, code: str, page: Optional[int] = None):
    raise HTTPException(status_code=status, detail={"code": code, **({"page": page} if page is not None else {})})


@router.post("/{workspace_id}/upload-pages")
def upload_pages(workspace_id: int, page: List[UploadFile] = File(...), name: Optional[str] = Form(None),
                 source: Optional[str] = Form(None), current_user: models.User = Depends(get_current_user),
                 db=Depends(get_db)):
    _visible_workspace(db, current_user, workspace_id)
    if not 1 <= len(page) <= page_pdf.MAX_PAGES:
        _refuse(400, "page_count")
    pages, total = [], 0
    for i, upload in enumerate(page):
        data = upload.file.read(page_pdf.MAX_PAGE_BYTES + 1)
        total += len(data)
        if len(data) > page_pdf.MAX_PAGE_BYTES or total > page_pdf.MAX_TOTAL_BYTES:
            _refuse(413, "too_large", i)
        try:
            pages.append(page_pdf.prepare(data, i))
        except page_pdf.PageError as e:
            _refuse(413 if e.code == "too_large" else 415, e.code, e.page)
    doc, duplicate = save_pdf(db, workspace_id, current_user.id, file_name(name), page_pdf.to_pdf(pages))
    return {"document_id": doc.id, "filename": doc.filename, "duplicate": duplicate,
            "pages": [p.public() for p in pages]}
