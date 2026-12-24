"""One list of the checks of the model's answer, in their order, each with an off switch (harness idea E, 23 Dec 2026).

The chat grew one check per failure seen (a wrong weekday, a scam contact, a claim the program cannot back, an answer
in another language, notes after the answer ...). They were nested calls in api/chat.py, so nobody could see at a
glance which ones run, in which order, and an eval could not turn one off to measure what it is worth. Here every
check is registered once: its name, its place (order) and the stages it works in. The list itself is in
services/guard_list.py; a new check is one register() line there.

Stages
  stream  around the streamed answer: (ct, inner, again) -> an object with feed()/finish() around inner, or inner
          itself when the check has nothing to do in this turn. Lower order = closer to the model's words.
  text    the whole answer at once (not streamed): (ct, text) -> text. Same order as stream.
  after   the notes written after the answer: (ct, language, notes) -> a function answer -> notes, or notes itself
          when the check has nothing to do. Lower order = inner (its notes come first unless the check puts its own
          in front).
  gate    a check that lives in its own place (a second try, a stage of its own) and asks gate(ct, name) whether it
          may run; fired(ct, name) when it also changes the answer whenever it runs.

Switches (owner, 23 Dec 2026: only in a separate test build for measuring, never in the public app): a check is off when
its name stands in STARKLLM_GUARDS_OFF (comma or space separated, "all" for every one; the same variable also turns off
the harness stages of services/harness_switches.py, so a name that is not a check here is not an error), or inside switched_off() in an
eval that runs the services in its own process, and ONLY in an eval build: STARKLLM_EVAL_BUILD=1 (set by the tests'
conftest.py and the eval harness) AND the backend runs from the source tree (backend/tests/conftest.py beside app/).
The packages for users (Docker image, Windows and macOS engine) carry backend/app only, so there the switches are
ignored, with one warning line when one is set: every check runs, in the same order as before. Checks that protect the user from harm are registered locked: no switch reaches
them, so an eval measures them only as they are.

Per answer, one log line (and, when the local chat trace is on, a "guards" field of the trace) says which checks ran,
which changed the answer or its notes, and which were off: names and counts only, never text."""
import contextlib
import hashlib
import logging
import os
import re
import threading
from pathlib import Path
from dataclasses import dataclass
from typing import Callable, Dict, FrozenSet, Iterator, List, Optional

logger = logging.getLogger(__name__)

ENV = "STARKLLM_GUARDS_OFF"
EVAL_ENV = "STARKLLM_EVAL_BUILD"
SOURCE_MARK = Path(__file__).resolve().parents[2] / "tests" / "conftest.py"   # only in the source tree, never packaged
ALL = "all"
STAGES = ("stream", "text", "after", "gate")
_NAME = re.compile(r"[a-z][a-z0-9_]*")


@dataclass(frozen=True)
class Guard:
    name: str
    order: int
    about: str
    stream: Optional[Callable] = None
    text: Optional[Callable] = None
    after: Optional[Callable] = None
    gate: bool = False
    at: tuple = ()   # (stage, order) where a stage has its own place
    locked: bool = False   # protects the user (scam letters, made-up tool results): never switched off

    def place(self, stage: Optional[str]) -> int:
        return dict(self.at).get(stage, self.order)


_guards: Dict[str, Guard] = {}
_lock = threading.Lock()
_forced: set = set()
_warned: set = set()


def register(name: str, order: int, about: str, *, stream: Optional[Callable] = None, text: Optional[Callable] = None,
             after: Optional[Callable] = None, gate: bool = False, at: Optional[Dict[str, int]] = None,
             locked: bool = False) -> Guard:
    """Adds a check to the list. A name is used once; a check works in at least one stage. at: its own order in a
    stage ({"after": 110}), where it must stand elsewhere than in the others. locked: a check that protects the user
    from harm (a scam letter's contacts, a made-up tool result); no switch turns it off, also not "all"."""
    if not _NAME.fullmatch(name or "") or name == ALL:
        raise ValueError(f"not a guard name: {name!r}")
    if name in _guards:
        raise ValueError(f"guard registered twice: {name}")
    if not (stream or text or after or gate):
        raise ValueError(f"guard without a stage: {name}")
    if set(at or {}) - set(STAGES):
        raise ValueError(f"no such stage: {', '.join(sorted(set(at) - set(STAGES)))}")
    guard = Guard(name, int(order), about, stream, text, after, gate, tuple(sorted((at or {}).items())), bool(locked))
    _guards[name] = guard
    return guard


def listed(stage: Optional[str] = None) -> List[Guard]:
    """The checks of one stage (all with None), in their order; on an equal order, in the order they were registered."""
    if stage is not None and stage not in STAGES:
        raise ValueError(f"no such stage: {stage}")
    found = [(g.place(stage), i, g) for i, g in enumerate(_guards.values()) if stage is None or getattr(g, stage)]
    return [g for _, _, g in sorted(found, key=lambda x: (x[0], x[1]))]


def switchable() -> FrozenSet[str]:
    """The checks a switch may turn off (all but the locked ones)."""
    return frozenset(n for n, g in _guards.items() if not g.locked)


def _from_env() -> FrozenSet[str]:
    names = {n for n in re.split(r"[\s,;]+", os.environ.get(ENV, "").strip().lower()) if n}
    if ALL in names:
        return switchable()
    locked = (names & set(_guards)) - switchable()
    if locked - _warned:
        _warned.update(locked)
        logger.warning(f"{ENV}: these answer checks always run: {', '.join(sorted(locked))}")
    other = names - set(_guards)
    if other - _warned:   # the same variable also names the harness stages (services/harness_switches.py)
        _warned.update(other)
        logger.debug(f"{ENV}: not an answer check here: {', '.join(sorted(other))}")
    return frozenset(names & switchable())


def eval_build() -> bool:
    """An eval or test build: the switches work. Never in a package for users (it has no backend/tests)."""
    try:
        return os.environ.get(EVAL_ENV, "").strip() == "1" and SOURCE_MARK.is_file()
    except Exception:   # pragma: no cover
        return False


def _ignored(what: str) -> None:
    if what not in _warned:
        _warned.add(what)
        logger.warning(f"{what}: answer checks can be switched off only in an eval build; every check runs")


def off() -> FrozenSet[str]:
    """The checks that are off now (none outside an eval build)."""
    with _lock:
        forced = set(_forced)
    if not eval_build():
        if os.environ.get(ENV, "").strip() or forced:
            _ignored(ENV if os.environ.get(ENV, "").strip() else "switched_off()")
        return frozenset()
    return _from_env() | (frozenset(forced) & switchable())


def on(name: str) -> bool:
    """Whether the check runs. Never raises: a switch may never cost an answer."""
    try:
        return name not in off()
    except Exception:   # pragma: no cover
        return True


@contextlib.contextmanager
def switched_off(*names: str) -> Iterator[None]:
    """The checks off within the block, in every thread of the process (an eval that calls the services itself)."""
    unknown = set(names) - switchable() - {ALL}
    if unknown:
        raise ValueError(f"no such answer check, or one that always runs: {', '.join(sorted(unknown))}")
    wanted = set(switchable()) if ALL in names else set(names)
    with _lock:
        added = wanted - _forced
        _forced.update(added)
    try:
        yield
    finally:
        with _lock:
            _forced.difference_update(added)


# ---- what the checks did in one answer -------------------------------------------------------------------------------

class _Record:
    def __init__(self):
        self.ran: Dict[str, int] = {}
        self.changed: Dict[str, int] = {}
        self.layers: list = []   # (name, the stream below, the check's own stream)
        self.summary: Optional[dict] = None

    def count(self, name: str, changed: bool = False) -> None:
        self.ran[name] = self.ran.get(name, 0) + 1
        if changed:
            self.change(name)

    def change(self, name: str) -> None:
        self.changed[name] = self.changed.get(name, 0) + 1


def _record(ct) -> _Record:
    rec = getattr(ct, "_guards_seen", None)
    if rec is None:
        rec = _Record()
        setattr(ct, "_guards_seen", rec)
    return rec


class _Seen:
    """Around one layer of the answer stream: everything passes through unchanged; it only keeps a fingerprint of what
    the layer gave out, so the layer above can be told apart from it (no text is kept)."""

    def __init__(self, inner):
        object.__setattr__(self, "_inner", inner)
        object.__setattr__(self, "_sum", hashlib.blake2b(digest_size=16))
        object.__setattr__(self, "_done", False)

    def __getattr__(self, name):
        return getattr(object.__getattribute__(self, "_inner"), name)

    def __setattr__(self, name, value):
        setattr(self._inner, name, value)

    def _keep(self, out):
        self._sum.update(str(out or "").encode("utf-8", "surrogatepass"))
        return out

    def feed(self, chunk):
        return self._keep(self._inner.feed(chunk))

    def finish(self, *args, **kwargs):
        out = self._keep(self._inner.finish(*args, **kwargs))
        object.__setattr__(self, "_done", True)
        return out


def stream(ct, base, again: bool = False):
    """The answer stream: base (the sanitizer) with the stream checks around it, in their order."""
    rec, below = _record(ct), _Seen(base)
    for guard in listed("stream"):
        if not on(guard.name):
            continue
        layer = guard.stream(ct, below, again)
        if layer is below:
            continue
        own = _Seen(layer)
        rec.count(guard.name)
        rec.layers.append((guard.name, below, own))
        below = own
    return below


def text(ct, answer: str) -> str:
    """The whole answer through the text checks, in their order."""
    rec = _record(ct)
    for guard in listed("text"):
        if on(guard.name):
            out = guard.text(ct, answer)
            rec.count(guard.name, out != answer)
            answer = out
    return answer


class _Notes:
    """One layer of the notes after the answer; tells whether it gave out other notes than the layer below."""

    def __init__(self, run: Callable, name: Optional[str] = None, below: Optional["_Notes"] = None, rec=None):
        self.run, self.name, self.below, self.rec, self.last = run, name, below, rec, None

    def __call__(self, answer: str) -> str:
        if self.below is not None:
            self.below.last = None
        out = self.run(answer)
        self.last = out
        if self.name and (self.below.last is None or out != self.below.last):
            self.rec.change(self.name)   # notes of its own, or the notes below held back
        return out


def after_notes(ct, language: Optional[str], pay_read: Optional[str] = None) -> Callable[[str], str]:
    """The function chat() calls with the finished answer: the notes after it, by the after checks in their order.
    pay_read: the text the model read, for the payment check (None: an answer not about documents)."""
    rec = _record(ct)
    ct._pay_read = pay_read
    notes = _Notes(lambda answer: "")
    for guard in listed("after"):
        if not on(guard.name):
            continue
        made = guard.after(ct, language, notes)
        if made is notes:
            continue
        rec.count(guard.name)
        notes = _Notes(made, guard.name, notes, rec)
    return notes


def gate(ct, name: str) -> bool:
    """For a check in its own place: whether it may run now (it is counted as run)."""
    if not on(name):
        return False
    _record(ct).count(name)
    return True


def fired(ct, name: str) -> bool:
    """For a check that changes the answer whenever it runs (a second try): whether it may; counted as a change."""
    if not on(name):
        return False
    _record(ct).count(name, changed=True)
    return True


def changed(ct, name: str) -> None:
    """A check in its own place changed the answer."""
    _record(ct).change(name)


def finish(ct) -> Optional[dict]:
    """At the end of the answer: what the checks did, logged once ("guards" of the chat trace). Never raises."""
    rec = getattr(ct, "_guards_seen", None)
    if rec is None:
        return None
    if rec.summary is not None:
        return rec.summary
    try:
        for name, below, own in rec.layers:
            if below._done and own._done and below._sum.digest() != own._sum.digest():
                rec.change(name)
        order = [g.name for g in listed()]
        rank = {n: i for i, n in enumerate(order)}
        ran = {n: rec.ran[n] for n in sorted(rec.ran, key=lambda n: rank.get(n, len(order)))}
        changed_ = {n: rec.changed[n] for n in sorted(rec.changed, key=lambda n: rank.get(n, len(order)))}
        rec.summary = {"ran": ran, "changed": changed_, "off": sorted(off())}
        logger.info("answer checks: ran %s; changed %s; off %s",
                    " ".join(ran) or "-", " ".join(f"{n}={c}" for n, c in changed_.items()) or "-",
                    " ".join(rec.summary["off"]) or "-")
    except Exception as e:  # pragma: no cover
        logger.warning(f"answer checks not summed up: {type(e).__name__}")
        rec.summary = {}
    return rec.summary
