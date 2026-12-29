"""The content of the morning brief (docs/design/proactive.md, section 6), for Line I's routine card: read only, per
account and workspace, no model call, no network. The rules are in services/brief_service.py."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.db import models
from app.db.session import get_db
from app.services import brief_service, deadline_ids, hints_service

router = APIRouter()


@router.get("")
def get_brief(
    workspace_id: Optional[int] = Query(default=None),
    since: Optional[str] = Query(default=None, max_length=40),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """What the morning brief shows: overdue deadlines, deadlines due within a week, the hints (if the user has them
    on) and the new letters (since the last brief, when since is given). workspace_id: only that workspace's letters,
    as in the Deadlines tab. Sections are fixed words (overdue, due_soon, hint, new_documents, open_tasks); the app
    translates them."""
    from app.api.dashboard import _deadlines, document_inbox
    from app.api.meetings import task_list
    from app.services.deadlines_service import in_workspace
    today, deadlines = _deadlines(db, current_user.id, workspace_id)
    states = hints_service.states_of(db.query(models.HintState).filter(models.HintState.user_id == current_user.id).all())
    documents = in_workspace(document_inbox(db, current_user.id), workspace_id)["documents"]
    tasks = [t for t in task_list(db, current_user.id) if workspace_id is None or t["workspace_id"] == workspace_id]
    return brief_service.brief(deadlines, brief_service.hints_for(current_user, deadlines, states), documents, today, since,
                               tasks=tasks)


@router.get("/ahead")
def get_ahead(
    days: int = Query(default=brief_service.AHEAD_DAYS, ge=1, le=60),
    workspace_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The next 30 days for the phone (design 7.3): the open deadlines with the days to remind, and the days a hint
    starts, so the phone can remind while the computer is off. Read only, the same data the phone reads today."""
    from app.api.dashboard import _deadlines
    today, deadlines = _deadlines(db, current_user.id, workspace_id)
    states = hints_service.states_of(db.query(models.HintState).filter(models.HintState.user_id == current_user.id).all())
    return brief_service.ahead(deadlines, hints_service.is_on(current_user), states, today, days,
                               ids=lambda key: deadline_ids.opaque(current_user.id, key))
