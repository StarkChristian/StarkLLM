"""The interface language the user chose, kept by the engine (core/ui_language.py) for the page to find again."""
from fastapi import APIRouter, Depends, HTTPException
from app.core.user_error import UserError
from pydantic import BaseModel, Field

from app.api.auth import get_current_user
from app.core import ui_language
from app.db import models

router = APIRouter()


class Choice(BaseModel):
    language: str = Field(..., max_length=12)


@router.get("")
def get_ui_language(current_user: models.User = Depends(get_current_user)):
    return {"language": ui_language.saved()}


@router.put("")
def put_ui_language(body: Choice, current_user: models.User = Depends(get_current_user)):
    if not ui_language.clean(body.language):
        raise HTTPException(status_code=422, detail="Not a language code.")
    if not ui_language.save(body.language):
        raise UserError("language_not_saved", status_code=500, detail="The language could not be saved.")
    return {"language": body.language}
