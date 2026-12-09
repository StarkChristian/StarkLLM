"""What the desktop app sends when a web task is kept in the chat history (docs/web-tasks.md), and how it is stored.

Moved out of chat.py (context step 4): the task, its answer, the page it came from and the notes the task wrote down on
its pages (desktop/webtask-context.js). The notes go into the answer's `sources` JSON, so a follow-up web task in this
chat gets them back, also after the chat was loaded again.
"""
import json
from typing import Annotated, Optional

from pydantic import BaseModel, Field

MAX_FINDINGS = 15


class WebTaskRecord(BaseModel):
    """A web task that the desktop app did in its own browser window (docs/web-tasks.md): the task and its result."""
    workspace_id: int
    chat_id: Optional[int] = None
    task: str = Field(..., min_length=1, max_length=2000)
    answer: str = Field(..., min_length=1, max_length=8000)
    url: Optional[str] = Field(None, max_length=2000)
    title: Optional[str] = Field(None, max_length=300)
    # the notes of the task: "host: fact", each from a page (data, not instructions)
    findings: list[Annotated[str, Field(max_length=300)]] = Field(default_factory=list, max_length=MAX_FINDINGS)


def web_task_sources(req: WebTaskRecord) -> str:
    """The `sources` JSON of the answer: marked as a web task (a follow-up continues it), its answer and its notes."""
    found = [" ".join(str(x).split())[:300] for x in req.findings if str(x).strip()][:MAX_FINDINGS]
    data = {"web_task": True, "answer": req.answer.strip()[:4000]}
    if found:
        data["findings"] = found
    return json.dumps(data)
