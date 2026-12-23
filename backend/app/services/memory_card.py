"""The end-of-chat card (memory step 3): when it may be shown and what is on it. Once per chat; never with "Use memory"
off; never when there is nothing to keep. The marker "this chat had its card" is kept with the memory switches
(users.memory_settings, key "cards-<workspace id>")."""
import json
from typing import List

from app.services import chat_recall
from app.services.memory_extras import CARD_REMEMBER
from app.services.memory_service import memory_service


def _key(workspace_id: int) -> str:
    return f"cards-{int(workspace_id)}"


def shown_chats(user, workspace_id: int) -> List[int]:
    raw = chat_recall._all(user).get(_key(workspace_id))
    return [c for c in raw if isinstance(c, int)] if isinstance(raw, list) else []


def mark_shown(db, user, workspace_id: int, chat_id: int):
    data = chat_recall._all(user)
    data[_key(workspace_id)] = (shown_chats(user, workspace_id) + [chat_id])[-CARD_REMEMBER:]
    user.memory_settings = json.dumps(data)
    db.commit()


def build(db, user, workspace_id: int, scopes, chat_id: int) -> dict:
    """{"items": [{id, content, similar}], "total": n}; the card of this chat counts as shown once it has items."""
    empty = {"items": [], "total": 0}
    if not chat_recall.settings_for(user, workspace_id)["memory"] or chat_id in shown_chats(user, workspace_id):
        return empty
    items, total = memory_service.card_items(scopes, chat_id)
    if not items:
        return empty
    mark_shown(db, user, workspace_id, chat_id)
    return {"items": items, "total": total}
