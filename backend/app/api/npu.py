"""The hardware panel's NPU part (option 17, services/npu.py, docs/npu.md).

Everyone may look and run the benchmark; the switch, the model download and the Windows component are for the
instance administrator, because they apply to every account of this installation (like the reranker). Downloads start
only with these requests, which the page sends after the user clicked a button that shows what is downloaded."""
import logging
import threading
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.auth import get_current_user
from app.api.system import require_admin
from app.core import netguard
from app.core.config import settings
from app.db import models
from app.services import npu

router = APIRouter()
logger = logging.getLogger(__name__)


def _status():
    return {**npu.status(), "offline": netguard.is_offline()}


class Choice(BaseModel):
    enabled: Optional[bool] = None   # None: StarkLLM decides (on only when sure and the self-test passed)


@router.get("")
def get_status(current_user: models.User = Depends(get_current_user)):
    return _status()


@router.put("")
def set_choice(body: Choice, current_user: models.User = Depends(require_admin)):
    npu.set_choice(body.enabled)
    if body.enabled is not False:
        threading.Thread(target=npu.run_self_test, name="npu-self-test", daemon=True).start()
    return _status()


@router.post("/self-test")
def self_test(current_user: models.User = Depends(require_admin)):
    npu.run_self_test(force=True)
    return _status()


@router.post("/benchmark")
def benchmark(current_user: models.User = Depends(get_current_user)):
    from app.services.llm_service import llm_service

    def ollama(texts):  # the local Ollama, as for every document (not an outside connection)
        out = []
        for i in range(0, len(texts), 64):
            out.extend(llm_service._embed_group(settings.DEFAULT_EMBEDDING_MODEL, texts[i:i + 64]))
        return out

    npu.benchmark(ollama_embed=ollama)
    return _status()


@router.post("/install")
def install(current_user: models.User = Depends(require_admin)):
    if npu.embed_installed():
        return _status()
    if netguard.is_offline():
        raise HTTPException(status_code=409, detail="Fully offline mode is on: turn it off in Settings > Privacy & network to download the model.")
    npu.start_download()
    return _status()


@router.delete("/model")
def remove(current_user: models.User = Depends(require_admin)):
    try:
        npu.remove()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _status()


@router.post("/windows-component")
def windows_component(current_user: models.User = Depends(require_admin)):
    if netguard.is_offline():
        raise HTTPException(status_code=409, detail="Fully offline mode is on: turn it off in Settings > Privacy & network so Windows can add the NPU support.")
    if not npu.detect()["component_available"]:
        raise HTTPException(status_code=400, detail="Windows has nothing to add for this PC.")
    npu.start_windows_component()
    return _status()
