"""PUT and DELETE /api/v1/chat/message/{id}/report: the user marks an answer as reported, or takes it back
(services/answer_reports.py). The phone reaches these through the phone link (desktop/phonelink.js, level "ask")."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_message_or_404
from app.db import models
from app.db.session import get_db
from app.services import answer_reports

router = APIRouter()
MessageId = Annotated[int, Path(ge=1, le=2**63 - 1)]   # a database id: a longer number is refused, not looked up


class ReportRequest(BaseModel):
    reason: str
    note: Optional[str] = None


@router.put("/message/{message_id}/report")
def report_answer(message_id: MessageId, req: ReportRequest, db: Session = Depends(get_db),
                  current_user: models.User = Depends(get_current_user)):
    msg = get_message_or_404(db, message_id, current_user.id)
    try:
        report = answer_reports.put(db, msg, req.reason, req.note)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"message_id": message_id, "report": report}


@router.delete("/message/{message_id}/report")
def take_back_report(message_id: MessageId, db: Session = Depends(get_db),
                     current_user: models.User = Depends(get_current_user)):
    msg = get_message_or_404(db, message_id, current_user.id)
    answer_reports.take_back(db, msg)
    return {"message_id": message_id, "report": None}
