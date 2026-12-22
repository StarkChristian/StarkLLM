"""Names in a dictation: what the speech model is told beforehand, and StarkLLM's own name put right afterwards.

The speech model writes what it has read often; "StarkLLM.com" came back as "starken Kom". Two small helps, both only
on this PC:

* a short list of names (StarkLLM, the open workspace, its newest documents) goes to the speech model with the sound
  (`hint`). It is not stored, and it is not told when no workspace is open.
* what can only be StarkLLM's name is written as the name (`own_name`), in the letters of every language of the app.
"""
import os
import re
from typing import List, Optional

MAX_NAMES = 10
MAX_CHARS = 160      # a long list would push the speech model to write names nobody said
OWN = ("StarkLLM", "StarkLLM.com")


def spoken_name(name: str) -> Optional[str]:
    """"2025-11-03_Vertrag_Lindenallee.pdf" -> "Vertrag Lindenallee"; None when nothing speakable is left."""
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", os.path.basename(str(name or "")))
    stem = re.sub(r"[_\-.,;:()\[\]{}+#]+", " ", stem)
    words = [w for w in stem.split() if not re.fullmatch(r"\d+|[0-9a-fA-F]{8,}|(?i:scan|img|doc|document|copy|kopie|final|v\d+)", w)]
    out = " ".join(words)[:40].strip()
    return out if len(re.findall(r"[^\W\d_]", out)) >= 3 else None


def hint(names: List[str]) -> str:
    """The list the speech model gets: StarkLLM's name first, then the names of the workspace, each once."""
    out = list(OWN)
    for name in names:
        said = spoken_name(name)
        if said and said.casefold() not in {o.casefold() for o in out}:
            if len(out) >= MAX_NAMES + len(OWN) or len(", ".join(out + [said])) > MAX_CHARS:
                break
            out.append(said)
    return ", ".join(out)


def workspace_names(db, user_id: int, workspace_id: Optional[int]) -> List[str]:
    """The name of the open workspace and its newest documents, when the account may see it."""
    if not workspace_id:
        return []
    from app.db import models
    from app.services import household
    ws = household.workspace_for(db, workspace_id, user_id)
    if ws is None:
        return []
    rows = (db.query(models.Document.filename).filter(models.Document.workspace_id == ws.id)
            .order_by(models.Document.id.desc()).limit(MAX_NAMES).all())
    return [n for n in [ws.name] + [r[0] for r in rows] if n]


def _plain(text: str) -> List[str]:
    return re.findall(r"\w+", (text or "").casefold())


def echo(text: str, given: str) -> bool:
    """Whether a segment is the list read back (the model does that on silence): three or more of its names in their
    order and nothing else."""
    said = " ".join(_plain(text))
    if not said or "," not in text:
        return False
    listed = [" ".join(_plain(n)) for n in given.split(",")]
    found = 0
    while listed and said:
        name = listed.pop(0)
        if name and (said == name or said.startswith(name + " ")):
            said = said[len(name):].strip()
            found += 1
    return not said and found >= 3


# "stark" + what a model hears for "LLM"; the name in Arabic letters (Persian, Arabic), Katakana and Chinese
_LLM = r"(?:l[\s.\-]{0,2}l[\s.\-]{0,2}m|el{1,2}[\s\-]?el{1,2}[\s\-]?em{1,2}|elle[\s\-]elle[\s\-]em+e?)"
_AR_NAME = ("\u0627?\u0633\u062a\u0627\u0631[\u06a9\u0643]\\s*"
            "(?:\u0627?\u0644\\s*\u0627?\u0644\\s*\u0627[\u0645\u06cc]?\u0645?|\u0625\u0644\\s*\u0625\u0644\\s*\u0625\u0645|LLM)(?!\\w)")
_JA_NAME = "\u30b9\u30bf\u30fc\u30af[\\s\u30fb]*(?:\u30a8\u30eb[\\s\u30fb]*\u30a8\u30eb[\\s\u30fb]*\u30a8\u30e0|LLM)"
_ZH_NAME = "(?:\u65af\u5854\u514b|\u53f2\u5854\u514b|\u65af\u5766\u514b)\\s*LLM"
_NAME = re.compile(rf"\bstar[ck]{{1,2}}(?:en?)?[\s.\-]{{0,2}}{_LLM}\b|{_AR_NAME}|{_JA_NAME}|{_ZH_NAME}", re.I)
# the point of an address as it is said, and "com"
_DOT = ("(?:\\s*\\.\\s*|\\s+(?:punkt|dot|point|punto|nokta|\u0646\u0642\u0637\u0629|\u0646\u0642\u0637\u0647|\u062f\u0627\u062a)\\s+"
        "|\\s*(?:\u30c9\u30c3\u30c8|\u70b9|\u9ede)\\s*)")
_COM = "(?:\u30b3\u30e0|(?:com|kom|\u06a9\u0627\u0645|\u0643\u0648\u0645|\u0643\u0627\u0645)(?![a-z\u0600-\u06ff]))"
_ADDRESS = re.compile(rf"\bStarkLLM(?:{_DOT}|\s+){_COM}", re.I)
# "starken Kom", "starken.com", "Stark L.com" can only be StarkLLM.com; "stark.com" stays, it is another address
_HEARD_ADDRESS = re.compile(rf"\bstark(?:en|l{{1,3}}m?|el{{1,2}}(?:em)?|\s+l{{1,3}}m?)(?:{_DOT}|\s+)(?:com|kom)\b", re.I)


def own_name(text: str) -> str:
    """"Stark L.L.M." -> "StarkLLM", "starken Kom" -> "StarkLLM.com". Nothing else is changed."""
    text = _NAME.sub("StarkLLM", text or "")
    text = _ADDRESS.sub("StarkLLM.com", text)
    return _HEARD_ADDRESS.sub("StarkLLM.com", text)
