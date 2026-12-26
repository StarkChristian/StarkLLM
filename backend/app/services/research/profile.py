"""How much a research run may do: sub-questions, sources, notes, model calls and time, by the size of the model.

A small model answers short questions well and long ones badly, and a PC without a graphics card is slow: the profile
keeps every step small and the whole run inside a budget the user can see. The numbers are the design's starting
values; the research-v1 measurement (line B's harness) is what changes them.
"""
import math
import re
from dataclasses import dataclass
from typing import Optional

SMALL, MEDIUM, LARGE = "small", "medium", "large"
QUICK, THOROUGH = "quick", "thorough"

# share of the time budget for planning, searching and reading; the rest is for writing, which always gets its calls
SEARCH_SHARE = 0.7

# size -> sub-questions (quick, thorough), sources per sub-question, notes per source, second search for gaps
# (quick, thorough), minutes (quick, thorough), seconds for one model call, characters of one source in a prompt
_TABLE = {
    SMALL: ((2, 3), 3, 2, (False, False), (5, 8), 60.0, 2500),
    MEDIUM: ((3, 4), 4, 3, (False, True), (6, 10), 90.0, 4000),
    LARGE: ((3, 5), 5, 3, (True, True), (6, 12), 90.0, 4000),
}


@dataclass(frozen=True)
class Profile:
    size: str
    depth: str
    sub_questions: int
    sources: int
    notes: int
    gaps: bool
    seconds: float
    call_timeout: float
    passage_chars: int

    @property
    def max_calls(self) -> int:
        """Plan, one note call per source, one write call per sub-question; with gaps, one more search for at most half
        of the sub-questions."""
        calls = 1 + self.sub_questions * (self.sources + 1)
        if self.gaps:
            calls += math.ceil(self.sub_questions / 2) * (1 + self.sources)
        return calls

    @property
    def search_seconds(self) -> float:
        return self.seconds * SEARCH_SHARE


def billions(parameter_size) -> Optional[float]:
    """"7.6B" -> 7.6, "500M" -> 0.5, "4b" -> 4.0; None when Ollama gave nothing readable."""
    m = re.match(r"\s*([0-9]+(?:\.[0-9]+)?)\s*([KMBT])?", str(parameter_size or ""), re.I)
    if not m:
        return None
    value, unit = float(m.group(1)), (m.group(2) or "B").upper()
    return value * {"K": 1e-6, "M": 1e-3, "B": 1.0, "T": 1e3}[unit]


def size_of(params_billions: Optional[float]) -> str:
    """An unknown size counts as small: a budget that is too small costs depth, one that is too large costs minutes."""
    if params_billions is None or params_billions <= 5.5:
        return SMALL
    return MEDIUM if params_billions <= 9.5 else LARGE


def choose(params_billions: Optional[float], depth: str = QUICK, cpu_only: bool = False) -> Profile:
    """The profile for a model of this size. On a PC without a graphics card: the small profile with the longer time."""
    depth = THOROUGH if depth == THOROUGH else QUICK
    size = SMALL if cpu_only else size_of(params_billions)
    subs, sources, notes, gaps, minutes, timeout, chars = _TABLE[size]
    i = 1 if depth == THOROUGH or cpu_only else 0
    return Profile(size=size, depth=depth, sub_questions=subs[1 if depth == THOROUGH else 0], sources=sources,
                   notes=notes, gaps=gaps[1 if depth == THOROUGH else 0], seconds=minutes[i] * 60.0,
                   call_timeout=timeout, passage_chars=chars)
