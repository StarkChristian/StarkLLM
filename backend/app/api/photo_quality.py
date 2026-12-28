"""POST /photo-quality/check: a quick look at a photo of a letter before it is uploaded (services/photo_quality.py).

The PC sends the picture the user chose, the phone a smaller copy of its photo with the size of the photo itself. Nothing
is kept. The answer names problems as words ("dark", "blurry" ...); the apps say them in the user's language.
"""
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.api.auth import get_current_user
from app.services import photo_quality

router = APIRouter()
MAX_BYTES = 30 * 1024 * 1024      # a larger picture is not looked at (body_limit.NORMAL is 32 MB)


@router.post("/check")
async def check(file: UploadFile = File(...), width: Optional[int] = Form(None), height: Optional[int] = Form(None),
                _user=Depends(get_current_user)):
    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        return {"problems": [], "measures": None}
    size = (width, height) if width and height and width > 0 and height > 0 else None
    return await run_in_threadpool(photo_quality.check, data, size)
