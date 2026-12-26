"""The scratch outline of a research run: the plan, the sources, the notes and what is still open.

The program keeps it, not the model: every step gets only the small piece it needs. to_json() is what the research card
shows while the run works (no passage text in it, only labels and counts).
"""
import hashlib
from dataclasses import dataclass, field
from typing import Dict, List, Optional

# states of a sub-question
WAITING, SEARCHING, READING, FOUND, NOTHING, WRITTEN, OPEN = (
    "waiting", "searching", "reading", "found", "nothing", "written", "open")
# states of the run
PLANNING, RUN_SEARCHING, RUN_READING, WRITING, DONE, STOPPED, FAILED = (
    "planning", "searching", "reading", "writing", "done", "stopped", "failed")


@dataclass
class Source:
    n: int
    label: str
    text: str
    kind: str = "document"      # "document" or "web"
    file: str = ""
    url: str = ""


@dataclass
class Note:
    source: int
    quote: str
    point: str


@dataclass
class Sentence:
    text: str
    sources: List[int]


@dataclass
class Part:
    """One sub-question and what was found for it."""
    question: str
    search: List[str]
    state: str = WAITING
    sources: List[int] = field(default_factory=list)
    notes: List[Note] = field(default_factory=list)
    sentences: List[Sentence] = field(default_factory=list)
    searched_again: bool = False


@dataclass
class Outline:
    question: str
    parts: List[Part] = field(default_factory=list)
    sources: Dict[int, Source] = field(default_factory=dict)
    state: str = PLANNING
    step: dict = field(default_factory=dict)       # what is being done now, for the card: {"key": ..., ...}
    calls_used: int = 0
    calls_max: int = 0
    seconds_used: float = 0.0
    seconds_max: float = 0.0
    dropped_notes: int = 0                         # notes whose quote was not in their source
    dropped_sentences: int = 0                     # sentences without a source, or with a figure no source has
    planned_by_model: bool = True                  # False: the plan fell back to the question itself
    report: Optional[str] = None
    _keys: Dict[str, int] = field(default_factory=dict, repr=False)

    def add_source(self, label: str, text: str, kind: str = "document", file: str = "", url: str = "",
                   key: Optional[str] = None) -> int:
        """The number of this source; the same passage found twice (by two phrases or two sub-questions) keeps one."""
        key = key or hashlib.sha1(f"{kind}\0{file}\0{url}\0{text}".encode("utf-8", "replace")).hexdigest()
        if key in self._keys:
            return self._keys[key]
        n = len(self.sources) + 1
        self.sources[n] = Source(n=n, label=label, text=text, kind=kind, file=file, url=url)
        self._keys[key] = n
        return n

    def cited(self) -> List[int]:
        """The sources the kept sentences name, in the order they are first named."""
        out: List[int] = []
        for part in self.parts:
            for s in part.sentences:
                for n in s.sources:
                    if n not in out:
                        out.append(n)
        return out

    def to_json(self) -> dict:
        return {
            "question": self.question,
            "state": self.state,
            "step": dict(self.step),
            "parts": [{"question": p.question, "state": p.state, "sources": len(p.sources), "notes": len(p.notes)}
                      for p in self.parts],
            "sources_found": len(self.sources),
            "calls_used": self.calls_used, "calls_max": self.calls_max,
            "seconds_used": round(self.seconds_used, 1), "seconds_max": round(self.seconds_max, 1),
            "dropped_notes": self.dropped_notes, "dropped_sentences": self.dropped_sentences,
        }
