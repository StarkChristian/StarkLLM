"""Switches to turn single stages of the chat's harness off, for evals only (harness idea N, 23 Dec 2026).

The chat grew one module per failure seen; whether each still earns its place with a new model is only known by
measuring the same questions with the stage on and off (leave one out). A stage is off when its name stands in the
environment variable STARKLLM_HARNESS_OFF of the backend (comma or space separated, "all" for every stage here), or
inside switched_off() in an eval that runs the services in its own process. Nobody sets it in the app: every stage is
on. The names and what each one does are in STAGES; eval/README.md says how to use them.

Each stage asks on(name) where it starts; a stage that is off does nothing and hands the answer on unchanged."""
import contextlib
import logging
import os
import re
import threading
from typing import Dict, FrozenSet, Iterator

logger = logging.getLogger(__name__)

ENV = "STARKLLM_HARNESS_OFF"
ALL = "all"

STAGES: Dict[str, str] = {
    "answer_values": "after the answer: dates, codes, reference numbers and amounts without a currency that are not in "
                     "the text read get a note (services/answer_values.py)",
    "payment_check": "after the answer: an IBAN or an amount with a currency not in the text read gets a note "
                     "(services/payment_check.py)",
    "date_check": "after the answer: a wrong result date of the DATE FACTS, wrong weekdays, dates that do not exist "
                  "(services/date_check.py)",
    "sum_facts": "after the answer: the total worked out by the program under a wrong or missing one "
                 "(services/sum_facts.py)",
    "change_claims": "after the answer: a change the answer claims but no tool made (services/change_claims.py)",
    "answer_facts": "before the answer: the facts worked out by the program, repeated behind the question "
                    "(services/answer_facts.py)",
    "weekday_fix": "while the answer is written: a wrong weekday beside its date put right (services/weekday_fix.py)",
    "source_quality": "before the answer: no passage answers the question well, the 'no good source' notice "
                      "(services/source_quality.py)",
    "quote_check": "the sources: quotations of the answer whose words are not in the passages "
                   "(services/quote_check.py)",
}

_lock = threading.Lock()
_forced: set = set()
_warned: set = set()


def _from_env() -> FrozenSet[str]:
    raw = os.environ.get(ENV, "")
    names = {n for n in re.split(r"[\s,;]+", raw.strip().lower()) if n}
    if ALL in names:
        return frozenset(STAGES)
    unknown = names - set(STAGES)
    if unknown - _warned:
        _warned.update(unknown)
        logger.warning(f"{ENV}: no such harness stage: {', '.join(sorted(unknown))}")
    return frozenset(names & set(STAGES))


def off() -> FrozenSet[str]:
    """The stages that are off now."""
    with _lock:
        forced = set(_forced)
    return _from_env() | forced


def on(name: str) -> bool:
    """Whether the stage runs. Never raises: a switch may never cost an answer."""
    try:
        if name not in STAGES:   # pragma: no cover - a name used in code that STAGES does not list
            logger.warning(f"harness stage not listed: {name}")
        return name not in off()
    except Exception:   # pragma: no cover
        return True


@contextlib.contextmanager
def switched_off(*names: str) -> Iterator[None]:
    """The stages off within the block, in every thread of the process (an eval that calls the services itself)."""
    unknown = set(names) - set(STAGES) - {ALL}
    if unknown:
        raise ValueError(f"no such harness stage: {', '.join(sorted(unknown))}")
    wanted = set(STAGES) if ALL in names else set(names)
    with _lock:
        added = wanted - _forced
        _forced.update(added)
    try:
        yield
    finally:
        with _lock:
            _forced.difference_update(added)


def describe() -> Dict[str, object]:
    """For the head of an eval's result: which stages were off."""
    return {"harness_off": sorted(off())}
