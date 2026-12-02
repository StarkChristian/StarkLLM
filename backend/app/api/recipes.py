"""Recipes of a workspace (services/recipes.py, docs/workspace-recipes.md): the map, the guide, the step files and the
progress notes; the builder that writes them from three answers; the hand-over as a zip.

Everyone who sees the workspace can read its recipes and what a message would read. Only the owner changes them,
exports them or takes in a hand-over; imported files wait until the owner has read and accepted them."""
import logging
from datetime import date
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_workspace_or_404
from app.db import models
from app.db.session import get_db
from app.services import recipe_numbers, recipes

router = APIRouter()
logger = logging.getLogger(__name__)

MESSAGES = {
    "unknown_kind": "This is not a recipe file.",
    "too_long": "The text is too long for this file.",
    "too_many_lines": "The map can have at most {detail} lines.",
    "too_many_steps": "A workspace can have at most {detail} step files.",
    "empty": "The text is empty.",
    "not_a_handover": "This file is not a hand-over of StarkLLM recipes.",
    "zip_too_large": "The hand-over file is too large.",
    "documents_too_large": "The documents are too large for one hand-over.",
    "owner_only": "Only the owner of the workspace can change its recipes.",
}


def _refuse(e: recipes.RecipeError, status: int = 422):
    # a code the app translates, and the English sentence for other programs
    raise HTTPException(status_code=status, detail={
        "code": e.code, "detail": e.detail, "message": MESSAGES.get(e.code, e.code).replace("{detail}", e.detail)})


def _owned(db: Session, workspace_id: int, user: models.User) -> models.Workspace:
    ws = get_workspace_or_404(db, workspace_id, user.id)
    if ws.user_id != user.id:
        _refuse(recipes.RecipeError("owner_only"), 403)
    return ws


def _state(db: Session, ws: models.Workspace, user: models.User) -> dict:
    files = recipes.texts(db, ws.id)
    return {
        "workspace_id": ws.id,
        "can_edit": ws.user_id == user.id,
        "map": files[recipes.MAP], "guide": files[recipes.GUIDE], "progress": files[recipes.PROGRESS],
        "steps": [{"name": n, "file": recipes.shown_name(recipes.STEP, n), "content": t}
                  for n, t in sorted(files["steps"].items())],
        "rows": [{"task": r["task"], "read": r["read"], "skip": r["skip"], "step": r["step"]}
                 for r in recipes.parse_guide(files[recipes.GUIDE])],
        "limits": {**recipes.LIMITS, "map_lines": recipes.MAP_MAX_LINES, "steps": recipes.MAX_STEPS},
        "watched_notes": [{"name": n["name"], "folder": n["folder"], "chars": len(n["text"])}
                          for n in recipes.watched_notes(db, ws)],
        "pending": recipes.pending(db, ws.id) if ws.user_id == user.id else [],
    }


@router.get("/{workspace_id}")
def get_recipes(workspace_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return _state(db, get_workspace_or_404(db, workspace_id, current_user.id), current_user)


class FileIn(BaseModel):
    kind: str = Field(..., max_length=20)
    name: str = Field("", max_length=120)
    content: str = Field("", max_length=20_000)


@router.put("/{workspace_id}/file")
def save_file(workspace_id: int, body: FileIn, db: Session = Depends(get_db),
              current_user: models.User = Depends(get_current_user)):
    """Write one recipe file; empty text removes it."""
    ws = _owned(db, workspace_id, current_user)
    if body.kind == recipes.STEP and not body.name.strip():
        _refuse(recipes.RecipeError("empty"))
    try:
        recipes.save(db, ws.id, body.kind, body.name, body.content)
    except recipes.RecipeError as e:
        _refuse(e)
    return _state(db, ws, current_user)


class BuilderIn(BaseModel):
    task: str = Field(..., min_length=2, max_length=200)      # what is the task (the words that name it)
    read: str = Field("", max_length=600)                     # which documents
    skip: str = Field("", max_length=600)                     # what should not be read
    do: str = Field("", max_length=2000)                      # what to do
    numbers: str = Field("", max_length=1500)                 # calculations, one per line
    output: str = Field("", max_length=2000)                  # how the result looks


@router.post("/{workspace_id}/builder")
def build(workspace_id: int, body: BuilderIn, db: Session = Depends(get_db),
          current_user: models.User = Depends(get_current_user)):
    """The builder: the answers to its questions become a row of GUIDE.md and a step file. The files stay plain
    markdown the user can change afterwards."""
    ws = _owned(db, workspace_id, current_user)
    files = recipes.texts(db, ws.id)
    phrases = recipes._list(body.task)
    if not phrases:
        _refuse(recipes.RecipeError("empty"))
    name = recipes.slug(phrases[0])
    numbers = "\n".join(f"- {l.strip().lstrip('-*+ ').strip()}" for l in body.numbers.splitlines() if l.strip())
    try:
        recipes.save(db, ws.id, recipes.STEP, name, recipes.step_text(phrases[0], body.do, numbers, body.output), commit=False)
        recipes.save(db, ws.id, recipes.GUIDE, "",
                     recipes.add_guide_row(files[recipes.GUIDE], body.task, body.read, body.skip, name), commit=False)
        db.commit()
    except recipes.RecipeError as e:
        db.rollback()
        _refuse(e)
    return {**_state(db, ws, current_user), "built": name,
            "numbers": [{"text": s["text"], "understood": s["kind"] != "error"}
                        for s in recipe_numbers.parse(numbers.splitlines())]}


class PreviewIn(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    today: Optional[str] = None


@router.post("/{workspace_id}/preview")
def preview(workspace_id: int, body: PreviewIn, db: Session = Depends(get_db),
            current_user: models.User = Depends(get_current_user)):
    """What a message would read: the task it names, the files, the numbers. Nothing is sent to a model."""
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    try:
        today = date.fromisoformat(body.today) if body.today else date.today()
    except ValueError:
        today = date.today()
    plan = recipes.plan(db, ws, body.message, today)
    if not plan:
        return {"matched": False}
    by_path = {d.filepath: d.filename for d in db.query(models.Document).filter(models.Document.workspace_id == ws.id).all()}
    read = sorted({by_path.get(p) for p in plan.allowed} - {None}) + plan.number_files
    read = list(dict.fromkeys(read))
    return {"matched": True, "task": plan.row["task"],
            "step": recipes.shown_name(recipes.STEP, plan.step_name) if plan.step_name else None,
            "may_read": read, "not_touched": max(0, plan.total_docs - len(read)), "documents": plan.total_docs,
            "numbers": [{"label": n["label"], "value": n["value"], "error": n["error"], "text": n["text"]} for n in plan.numbers],
            "recipe_tokens": recipes.estimate_tokens(plan.block)}


class ProgressIn(BaseModel):
    line: str = Field(..., min_length=1, max_length=600)


@router.post("/{workspace_id}/progress")
def add_progress(workspace_id: int, body: ProgressIn, db: Session = Depends(get_db),
                 current_user: models.User = Depends(get_current_user)):
    """One more line in PROGRESS.md: the app shows the line after an answer with a recipe and sends it only after
    the user's yes."""
    ws = _owned(db, workspace_id, current_user)
    try:
        return {"progress": recipes.append_progress(db, ws.id, body.line)}
    except recipes.RecipeError as e:
        _refuse(e)


@router.get("/{workspace_id}/export")
def export(workspace_id: int, documents: str = "", db: Session = Depends(get_db),
           current_user: models.User = Depends(get_current_user)):
    """The hand-over: map, guide, steps and progress (and the documents named by id, "3,8") as one zip."""
    ws = _owned(db, workspace_id, current_user)
    ids: List[int] = [int(p) for p in documents.split(",") if p.strip().isdigit()][:500]
    try:
        data = recipes.export_zip(db, ws, ids)
    except recipes.RecipeError as e:
        _refuse(e)
    return Response(content=data, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="starkllm-recipes-{ws.id}.zip"'})


@router.post("/{workspace_id}/import")
def import_handover(workspace_id: int, file: UploadFile = File(...), with_documents: bool = Form(False),
                    db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    """Take in a hand-over. Its recipe files are not used yet: they wait until the user has read them and said yes
    (POST .../pending). Its documents are added only when the user asked for that, through the same path as an
    upload, with the same checks."""
    ws = _owned(db, workspace_id, current_user)
    data = file.file.read(recipes.ZIP_MAX_BYTES + 1)
    try:
        content = recipes.read_zip(data)
    except recipes.RecipeError as e:
        _refuse(e)
    recipes.stage_import(db, ws.id, content["files"])
    added, kept = [], []
    if with_documents:
        from app.api.documents import store_document_bytes
        for name, body in content["documents"]:
            try:
                doc, duplicate = store_document_bytes(db, ws.id, current_user.id, name, body)
                (kept if duplicate else added).append(doc.filename)
            except Exception as e:
                logger.warning(f"A document of a hand-over could not be added: {type(e).__name__}")
    return {**_state(db, ws, current_user), "documents_in_file": len(content["documents"]),
            "documents_added": added, "documents_already_there": kept}


class PendingIn(BaseModel):
    accept: bool


@router.post("/{workspace_id}/pending")
def decide_pending(workspace_id: int, body: PendingIn, db: Session = Depends(get_db),
                   current_user: models.User = Depends(get_current_user)):
    """The user read the imported files: yes puts them in use (in place of files of the same name), no deletes them."""
    ws = _owned(db, workspace_id, current_user)
    try:
        n = recipes.accept_pending(db, ws.id) if body.accept else recipes.discard_pending(db, ws.id)
    except recipes.RecipeError as e:
        _refuse(e)
    return {**_state(db, ws, current_user), "files": n}
