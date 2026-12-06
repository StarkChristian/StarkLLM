"""What was read from a text, kept in memory under the text itself.

The home page, the inbox, the deadlines and the chat look at every letter each time. What they read from a text (facts,
dates, warnings, what a letter replaces) depends on the text alone, so it is kept under the hash of everything it depends
on: another text has another key, and a changed or re-indexed document is never read from here. Nothing has to be
invalidated for a result to be right; entries are only dropped to save memory, least recently used first, and all of them
when protection is locked or a workspace is deleted. Never on disk."""
import hashlib
import threading
from collections import OrderedDict

_ALL = []


class TextCache:
    def __init__(self, max_chars: int = 40_000_000, max_entries: int = 40_000):
        self._max_chars, self._max_entries = max_chars, max_entries
        self._items, self._chars, self._lock, self._age = OrderedDict(), 0, threading.Lock(), 0
        _ALL.append(self)

    def get(self, text: str, read, also=""):
        """read(), or what it gave before for this text (and `also`: the other things the result depends on). The result
        is shared: callers must not change it."""
        key = hashlib.blake2b(f"{also}\0{text}".encode("utf-8", "surrogatepass"), digest_size=20).digest()
        with self._lock:
            hit = self._items.get(key)
            if hit is not None:
                self._items.move_to_end(key)
                return hit[0]
            age = self._age
        value = read()                                        # outside the lock: it can take long, and may use a cache
        with self._lock:
            if key not in self._items and age == self._age:   # not when everything was forgotten meanwhile
                self._items[key] = (value, len(text))
                self._chars += len(text)
                while len(self._items) > 1 and (self._chars > self._max_chars or len(self._items) > self._max_entries):
                    _, (_, size) = self._items.popitem(last=False)
                    self._chars -= size
        return value

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._chars, self._age = 0, self._age + 1

    def __len__(self):
        return len(self._items)


def forget_all() -> None:
    for cache in list(_ALL):
        cache.clear()
