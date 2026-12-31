"""Patterns that are compiled the first time they are used, not when their module is imported.

The scam checks (services/document_checks.py, services/scam_kinds.py) build very large patterns from the word lists of
all languages. Compiling them when the module was imported took about 3.5 s, on every start of the engine and before it
could answer at all (measured on a fast PC, Python 3.15; about 4 s in the engine image). A lazy pattern behaves like the
compiled pattern (search, finditer, sub, ... and .pattern), so the code that uses it does not change; warm() compiles
the ones still waiting, in the background once the engine is up, so the first letter does not wait for them either."""
import re
import threading
from typing import List

_ALL: List["LazyPattern"] = []
_LOCK = threading.Lock()


class LazyPattern:
    """re.compile(pattern, flags), done on first use. .pattern is there without compiling (patterns built from others)."""

    __slots__ = ("pattern", "_flags", "_compiled")

    def __init__(self, pattern: str, flags: int = 0):
        self.pattern = pattern
        self._flags = flags
        self._compiled = None
        with _LOCK:
            _ALL.append(self)

    def compiled(self) -> re.Pattern:
        rx = self._compiled
        if rx is None:
            rx = self._compiled = re.compile(self.pattern, self._flags)   # two threads at once: the same result
        return rx

    @property
    def is_compiled(self) -> bool:
        return self._compiled is not None

    def __getattr__(self, name):
        return getattr(self.compiled(), name)

    def __repr__(self) -> str:
        return f"LazyPattern({self.pattern[:40]!r}{'...' if len(self.pattern) > 40 else ''})"


def compile(pattern: str, flags: int = 0) -> LazyPattern:   # noqa: A001  (the same name as re.compile on purpose)
    return LazyPattern(pattern, flags)


def waiting() -> int:
    with _LOCK:
        return sum(1 for p in _ALL if not p.is_compiled)


def warm() -> int:
    """Compiles every lazy pattern not compiled yet; returns how many it compiled."""
    with _LOCK:
        todo = [p for p in _ALL if not p.is_compiled]
    for p in todo:
        p.compiled()
    return len(todo)


def warm_in_background(delay: float = 8.0) -> threading.Timer:
    """warm() after delay seconds (the first requests of the window come first), in a thread that does not hold up the
    end of the engine. A letter checked before then compiles what it needs itself."""
    t = threading.Timer(delay, warm)
    t.name, t.daemon = "patterns", True
    t.start()
    return t
