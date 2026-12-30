"""Memory steps 3 and 4: the end-of-chat card, "replace the old one?", a few facts for all workspaces, "Earlier" facts and
"still true?". These are methods of MemoryService (a mixin, to keep memory_service.py small). The same rules as there:

* only a click of the user changes memory. The card shows suggestions that already exist (made from the user's own
  messages); nothing here reads an answer, a document or a web page, and nothing is deleted or overwritten on its own;
* a fact replaced by a newer one is not deleted: it gets valid_to and the status "earlier", is not used in answers and
  can be restored or deleted by the user;
* facts for "all my workspaces" live in the same collection under the scope "global-user-<account id>", so every filter
  that works per workspace also keeps them per account: household members never see each other's.
"""
import logging
import math
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)

SAME = 0.92              # cosine similarity: the suggestion says what a memory already says: it is dropped
SIMILAR = 0.60           # close to a memory (an address, a job, a city): the card asks "Replace the old one?"
BLOCK_SIMILAR = 0.75     # close to something the user chose "Never suggest this kind" for: not suggested
CARD_MAX = 5             # things on one card; the rest stays in the panel
CARD_REMEMBER = 300      # chats whose card was shown, remembered per workspace


def global_scope(user_id: int) -> str:
    """The scope of an account's facts for all workspaces."""
    return f"global-user-{int(user_id)}"


def cosine(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def _ms():
    from app.services import memory_service
    return memory_service


def _vec(value) -> list:
    return [float(x) for x in value]


class MemoryExtras:
    # ------------------------------------------------------------------------------------------------ reading
    def _by_status(self, scopes, status: str) -> List[dict]:
        out = []
        for sc in scopes:
            out += [r for r in self._rows(sc) if r["status"] == status]
        return out

    def get_earlier(self, scopes) -> List[dict]:
        """Facts a newer one replaced, newest replacement first."""
        return sorted(self._by_status(scopes, _ms().STATUS_EARLIER), key=lambda r: r["valid_to"] or "", reverse=True)

    def count_global(self, gscope) -> int:
        return len(self.get_memories(gscope))

    def _embeddings(self, ids: List[str]) -> dict:
        found = self.memory_collection.get(ids=ids, include=["embeddings"]) or {}
        got = found.get("ids") or []
        vectors = found.get("embeddings")
        return {id_: _vec(vectors[i]) for i, id_ in enumerate(got)} if vectors is not None and len(got) else {}

    # ------------------------------------------------------------------------------------------------ the card
    def card_items(self, scopes, chat_id: int) -> Tuple[List[dict], int]:
        """What the end-of-chat card shows for a chat: the pending suggestions made from it, each with the memory it is
        close to (or None). A suggestion that says what a memory already says is dropped (it is only a suggestion).
        scopes: (workspace scope, global scope). Returns (items, how many there are in all)."""
        mine = [r for r in self.get_suggestions(scopes[0]) if r["chat_id"] == chat_id]
        if not mine:
            return [], 0
        memories = [r for sc in scopes for r in self.get_memories(sc)]
        vectors = self._embeddings([r["id"] for r in mine] + [m["id"] for m in memories])
        items = []
        for sug in mine:
            vec = vectors.get(sug["id"])
            best, best_sim = None, 0.0
            for mem in memories:
                other = vectors.get(mem["id"])
                sim = cosine(vec, other) if vec is not None and other is not None else 0.0
                if sim > best_sim:
                    best, best_sim = mem, sim
            if best is not None and best_sim >= SAME:
                self.memory_collection.delete(ids=[sug["id"]])
                continue
            similar = None
            if best is not None and best_sim >= SIMILAR:
                similar = {"id": best["id"], "content": best["content"], "scope": best["scope"]}
            items.append({"id": sug["id"], "content": sug["content"], "similar": similar})
        return items[:CARD_MAX], len(items)

    # ------------------------------------------------------------------------------------------------ writing
    def replace_memory(self, scopes, suggestion_id: str, old_id: str, content: Optional[str] = None,
                       secret_ok: bool = False) -> Optional[dict]:
        """The user answers "Replace the old one?" with Replace: the suggestion becomes memory in the place of the old
        fact (same scope, same pin); the old fact is kept as "earlier" with valid_to = now. Nothing is deleted."""
        ms = _ms()
        old = self._row(scopes, old_id)
        if old is None or old["entry"]["status"] != ms.STATUS_ACTIVE:
            return None
        row = self._row(scopes[0], suggestion_id)
        if row is None or row["entry"]["status"] != ms.STATUS_SUGGESTED:
            return None
        new = self.accept_suggestion(scopes[0], suggestion_id, content=content, secret_ok=secret_ok)
        if new is None:
            return None
        coll = self.memory_collection
        now = ms._now()
        new_meta = dict(self._row(scopes[0], suggestion_id)["meta"])
        new_meta.update({"workspace_id": old["meta"]["workspace_id"], "pinned": bool(old["entry"]["pinned"]),
                         "replaces": old_id})
        if old["meta"].get("scope") == "global":
            new_meta["scope"] = "global"
        old_meta = {**old["meta"], "status": ms.STATUS_EARLIER, "valid_to": now, "pinned": False, "replaced_by": suggestion_id}
        coll.update(ids=[suggestion_id, old_id], metadatas=[new_meta, old_meta])
        return ms._entry(suggestion_id, new["content"], new_meta)

    def restore_memory(self, scopes, memory_id: str) -> Optional[dict]:
        """An "earlier" fact is in use again (the user's choice): valid_to is removed."""
        ms = _ms()
        row = self._row(scopes, memory_id)
        if row is None or row["entry"]["status"] != ms.STATUS_EARLIER:
            return None
        meta = {k: v for k, v in row["meta"].items() if k not in ("valid_to", "replaced_by")}
        meta.update({"status": ms.STATUS_ACTIVE, "still_true_at": ms._now()})
        self.memory_collection.update(ids=[memory_id], metadatas=[meta])
        return ms._entry(memory_id, row["entry"]["content"], meta)

    def confirm_still_true(self, scopes, memory_id: str) -> Optional[dict]:
        """"Still true? Yes": the clock starts again."""
        ms = _ms()
        row = self._row(scopes, memory_id)
        if row is None or row["entry"]["status"] != ms.STATUS_ACTIVE:
            return None
        meta = {**row["meta"], "still_true_at": ms._now()}
        self.memory_collection.update(ids=[memory_id], metadatas=[meta])
        return ms._entry(memory_id, row["entry"]["content"], meta)

    def move_scope(self, scope, gscope, memory_id: str, to_global: bool) -> Optional[dict]:
        """"All my workspaces" (global) or "this workspace" for one memory. At most MAX_GLOBAL global facts per account."""
        ms = _ms()
        row = self._row((scope, gscope), memory_id)
        if row is None or row["entry"]["status"] != ms.STATUS_ACTIVE:
            return None
        meta = dict(row["meta"])
        if to_global and meta.get("workspace_id") != gscope:
            if self.count_global(gscope) >= ms.MAX_GLOBAL:
                raise ms.MemoryRejected("global_full")
            meta.update({"workspace_id": gscope, "scope": "global", "home_scope": row["meta"].get("workspace_id")})
        elif not to_global and meta.get("workspace_id") == gscope:
            meta.update({"workspace_id": scope, "scope": "workspace"})
            meta.pop("home_scope", None)
        self.memory_collection.update(ids=[memory_id], metadatas=[meta])
        return ms._entry(memory_id, row["entry"]["content"], meta)

    # ------------------------------------------------------------------------------------------------ never suggest
    def never_suggest(self, scope, suggestion_id: str) -> bool:
        """"Never suggest this kind": the suggestion stays as a blocked entry (not shown, not used); suggestions close to it
        are not made any more. The user can allow them again (clear_blocked)."""
        ms = _ms()
        row = self._row(scope, suggestion_id)
        if row is None or row["entry"]["status"] != ms.STATUS_SUGGESTED:
            return False
        self.memory_collection.update(ids=[suggestion_id], metadatas=[{**row["meta"], "status": ms.STATUS_BLOCKED}])
        return True

    def get_blocked(self, scope) -> List[dict]:
        return self._by_status([scope], _ms().STATUS_BLOCKED)

    def clear_blocked(self, scope) -> int:
        ids = [r["id"] for r in self.get_blocked(scope)]
        if ids:
            self.memory_collection.delete(ids=ids)
        return len(ids)

    def blocked_embeddings(self, scope) -> List[list]:
        try:
            ids = [r["id"] for r in self.get_blocked(scope)]
            return list(self._embeddings(ids).values()) if ids else []
        except Exception as e:
            logger.warning(f"The blocked suggestions could not be read: {e}")
            return []

    @staticmethod
    def is_blocked(embedding, blocked: List[list]) -> bool:
        return any(cosine(_vec(embedding), b) >= BLOCK_SIMILAR for b in blocked)
