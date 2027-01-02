"""The sequence of a research run: plan, search and read, a second search for gaps, write, report.

Handed in:
  ask(messages, schema, timeout) -> str        the model (the engine: llm_service.generate_json with cancelled=run.cancelled)
  search_documents(phrase, k) -> [dict]        the passages for a phrase, best first: {"text", "label", "file", "key"?}

The budget: planning, searching and reading stop when the profile's search time is used up, when only the calls for
writing are left, or when the user presses "Write the report now"; writing always gets one call per section that has
notes. Stop ends the run at the next line of the model's answer (generate_json checks cancelled()) or between steps; a
stopped run has no report.
"""
import logging
import math
import threading
import time
from datetime import date
from typing import Callable, Iterable, List, Optional

from app.services import untrusted
from app.services.research import notes as notes_step
from app.services.research import plan as plan_step
from app.services.research import report as report_step
from app.services.research import write as write_step
from app.services.research.outline import (
    DONE, FOUND, NOTHING, OPEN, PLANNING, READING, RUN_READING, RUN_SEARCHING, SEARCHING, STOPPED, WRITING, WRITTEN,
    Note, Outline, Part)
from app.services.research.profile import Profile
from app.services.second_reader import Cancelled

logger = logging.getLogger(__name__)


class Stopped(Exception):
    """The user stopped the run."""


class Research:
    def __init__(self, question: str, profile: Profile, ask: Callable[[list, dict, float], str],
                 search_documents: Callable[[str, int], List[dict]], *, language: Optional[str] = None,
                 today: Optional[date] = None, document_names: Iterable[str] = (),
                 clock: Callable[[], float] = time.monotonic, on_change: Optional[Callable[[Outline], None]] = None):
        self.profile = profile
        self.language = language or "en"
        self.today = today or date.today()
        self.document_names = list(document_names)
        self._ask_model, self._search, self._clock, self._on_change = ask, search_documents, clock, on_change
        self._stop, self._finish = threading.Event(), threading.Event()
        self._start = clock()
        self._read_one = False
        self.outline = Outline(question=" ".join(question.split()), calls_max=profile.max_calls,
                               seconds_max=profile.seconds)

    # ------------------------------------------------------------------------------------------------ controls
    def stop(self) -> None:
        self._stop.set()

    def finish_now(self) -> None:
        self._finish.set()

    def cancelled(self) -> bool:
        return self._stop.is_set()

    # ------------------------------------------------------------------------------------------------ helpers
    def _elapsed(self) -> float:
        return self._clock() - self._start

    def _changed(self, **step) -> None:
        self.outline.seconds_used = self._elapsed()
        if step:
            self.outline.step = step
        if self._on_change:
            try:
                self._on_change(self.outline)
            except Exception as e:   # saving the progress must never end the run
                logger.warning(f"Research progress not passed on: {type(e).__name__}")

    def _check_stop(self) -> None:
        if self._stop.is_set():
            raise Stopped()

    def _may_search(self) -> bool:
        """Searching and reading go on only with time and calls left beyond the writing reserve. The first source of a
        run is always read (unless the user said "write now"): a slow plan must not leave a report with nothing."""
        if self._finish.is_set():
            return False
        if not self._read_one:
            return True
        reserve = len(self.outline.parts) or 1
        return (self._elapsed() < self.profile.search_seconds
                and self.outline.calls_used < self.outline.calls_max - reserve)

    def _ask(self, messages: list, schema: dict) -> Optional[str]:
        self._check_stop()
        if self.outline.calls_used >= self.outline.calls_max:
            return None
        self.outline.calls_used += 1
        try:
            return self._ask_model(messages, schema, self.profile.call_timeout)
        except Cancelled as e:
            raise Stopped() from e
        except Exception as e:  # a timeout or a model error costs this step, not the run; Stop ends it
            self._check_stop()
            logger.warning(f"Research step without an answer: {type(e).__name__}")
            return None

    # ------------------------------------------------------------------------------------------------ steps
    def _plan(self) -> None:
        o, count = self.outline, self.profile.sub_questions
        o.state = PLANNING
        self._changed(key="planning")
        parsed = None
        for _ in range(2):
            answer = self._ask(plan_step.messages(o.question, self.today, self.document_names, self.language, count),
                               plan_step.schema(count))
            parsed = plan_step.parse(answer, count) if answer else None
            if parsed:
                break
        if not parsed:
            parsed, o.planned_by_model = plan_step.fallback(o.question), False
        o.parts = [Part(question=q, search=phrases) for q, phrases in parsed]
        self._changed(key="planned")

    def _found(self, phrases: List[str], i: int) -> List[int]:
        """The numbers of the sources for these phrases, the best of each phrase first, at most profile.sources."""
        part, lists = self.outline.parts[i], []
        for phrase in phrases:
            self._check_stop()
            self._changed(key="searching", part=i, phrase=phrase)
            try:
                lists.append(list(self._search(phrase, self.profile.sources) or []))
            except Exception as e:
                logger.warning(f"Research search failed: {type(e).__name__}")
        new: List[int] = []
        for rank in range(max((len(x) for x in lists), default=0)):
            for results in lists:
                if rank >= len(results) or len(new) >= self.profile.sources:
                    continue
                r = results[rank] if isinstance(results[rank], dict) else {}
                text = str(r.get("text") or "")
                if not text.strip() or untrusted.addressed_to_ai(text):
                    continue
                n = self.outline.add_source(label=str(r.get("label") or r.get("file") or ""), text=text,
                                            kind=r.get("kind") or "document", file=str(r.get("file") or ""),
                                            url=str(r.get("url") or ""), key=r.get("key"))
                if n not in part.sources and n not in new:
                    new.append(n)
        return new

    def _search_part(self, i: int, phrases: List[str]) -> None:
        part, o = self.outline.parts[i], self.outline
        part.state, o.state = SEARCHING, RUN_SEARCHING
        new = self._found(phrases, i)
        part.sources += new
        part.state, o.state = READING, RUN_READING
        for n in new:
            if not self._may_search():
                break
            src = o.sources[n]
            self._read_one = True
            self._changed(key="reading", part=i, label=src.label)
            answer = self._ask(notes_step.messages(part.question, src.text, self.language, self.profile.notes,
                                                   self.profile.passage_chars), notes_step.schema(self.profile.notes))
            kept, dropped = notes_step.parse(answer, src.text, self.profile.notes) if answer else ([], 0)
            part.notes += [Note(source=n, quote=q, point=p) for q, p in kept]
            o.dropped_notes += dropped
        part.state = FOUND if part.notes else NOTHING
        self._changed()

    def _gather(self) -> None:
        for i, part in enumerate(self.outline.parts):
            if not self._may_search():
                break
            self._search_part(i, part.search)

    def _gaps(self) -> None:
        if not self.profile.gaps:
            return
        allowed = math.ceil(self.profile.sub_questions / 2)
        for i, part in enumerate(self.outline.parts):
            if allowed <= 0 or not self._may_search():
                break
            if part.notes or part.searched_again:
                continue
            allowed -= 1
            part.searched_again = True
            self._changed(key="searching_again", part=i)
            answer = self._ask(plan_step.again_messages(part.question, part.search, self.language),
                               plan_step.again_schema())
            phrases = plan_step.parse_again(answer, part.search) if answer else []
            if phrases:
                part.search += phrases
                self._search_part(i, phrases)

    def _write(self) -> None:
        o = self.outline
        o.state = WRITING
        for i, part in enumerate(o.parts):
            if not part.notes:
                part.state = OPEN
                continue
            self._changed(key="writing", part=i)
            answer = self._ask(write_step.messages(part.question, part.notes, self.language), write_step.schema())
            texts = {n.source: o.sources[n.source].text for n in part.notes}
            kept, dropped = write_step.check(answer, texts) if answer else ([], 0)
            part.sentences = kept
            o.dropped_sentences += dropped
            part.state = WRITTEN if kept else OPEN

    # ------------------------------------------------------------------------------------------------ the run
    def run(self) -> Outline:
        try:
            self._plan()
            self._gather()
            self._gaps()
            self._write()
            self.outline.report = report_step.markdown(self.outline, self.language)
            self.outline.state = DONE
            self._changed(key="done")
        except Stopped:
            self.outline.state, self.outline.report = STOPPED, None
            self._changed(key="stopped")
        return self.outline
