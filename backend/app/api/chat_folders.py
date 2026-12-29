"""Chat folders: list, create, rename and delete the folders of a workspace, and move a chat into one (moved here
from api/chat.py unchanged; the paths stay under /chat)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.auth import get_current_user
from app.api.deps import get_workspace_or_404
from app.db import models
from app.db.session import get_db
from app.services import household

router = APIRouter()


class ChatFolderCreate(BaseModel):
    name: str

class ChatFolderUpdate(BaseModel):
    name: str

@router.get("/folders/{workspace_id}")
def list_folders(
    workspace_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    ws = get_workspace_or_404(db, workspace_id, current_user.id)
    folders = db.query(models.ChatFolder).filter(
        models.ChatFolder.workspace_id == workspace_id, household.folder_owned(ws, current_user.id)
    ).order_by(models.ChatFolder.created_at.desc()).all()
    return [{"id": f.id, "name": f.name} for f in folders]


@router.post("/folders/{workspace_id}")
def create_folder(
    workspace_id: int,
    req: ChatFolderCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    get_workspace_or_404(db, workspace_id, current_user.id)
    folder = models.ChatFolder(workspace_id=workspace_id, user_id=current_user.id, name=req.name)
    db.add(folder)
    db.commit()
    db.refresh(folder)
    return {"id": folder.id, "name": folder.name}


@router.put("/folders/{folder_id}")
def update_folder(
    folder_id: int,
    req: ChatFolderUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    folder = db.query(models.ChatFolder).join(models.Workspace).filter(
        models.ChatFolder.id == folder_id,
        household.folder_visible(current_user.id)
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
        
    folder.name = req.name
    db.commit()
    db.refresh(folder)
    return {"id": folder.id, "name": folder.name}


@router.delete("/folders/{folder_id}")
def delete_folder(
    folder_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    folder = db.query(models.ChatFolder).join(models.Workspace).filter(
        models.ChatFolder.id == folder_id,
        household.folder_visible(current_user.id)
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Folder not found")
        
    # every chat leaves it, also one in the trash: a new folder may get this number
    db.query(models.Chat).filter(models.Chat.folder_id == folder.id).update({"folder_id": None}, synchronize_session=False)
    db.delete(folder)
    db.commit()
    return {"status": "success"}


class MoveChatRequest(BaseModel):
    folder_id: Optional[int] = None

@router.put("/session/{chat_id}/move")
def move_chat(
    chat_id: int,
    req: MoveChatRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    chat = db.query(models.Chat).join(models.Workspace).filter(
        models.Chat.id == chat_id,
        household.chat_visible(current_user.id)
    ).first()
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
        
    if req.folder_id is not None:
        folder = db.query(models.ChatFolder).join(models.Workspace).filter(
            models.ChatFolder.id == req.folder_id,
            models.ChatFolder.workspace_id == chat.workspace_id,
            household.folder_visible(current_user.id),
        ).first()
        if not folder:
            raise HTTPException(status_code=404, detail="Folder not found or does not belong to this workspace")
            
    chat.folder_id = req.folder_id
    db.commit()
    return {"status": "success"}
