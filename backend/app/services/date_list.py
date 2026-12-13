"""The dates list of the prompt ("DATES IN THE USER'S LETTERS"): background for a date question, never the answer (2.8.1).

Topol, 13 Dec 2026 (qwen3:14b, beta.3, everyday kit in Japanese): a third of the answers ignored the question and
wrote out the dates list instead, translated, one line per letter: date, how far from today, file name, the quoted
sentence (Q07 asked for the energy settlement amount, Q22 was a leading question about a fake reminder). Three
things made the list look like the answer:
* the Japanese question words of date_question.py ("itsu", "harau", "shiharai") put it into the prompt for nearly
  every question about one letter, with the dates of all letters;
* it stood last, after the passages, right before the question, and ended with "use this list ... name the file for
  each item";
* nothing caught the copy, since it carries no label ("DATE FACTS") that answer_sanitizer knows.

So: the list is marked as background and stands before the passages (api/chat.py); for a question about one thing
only the lines of the letters the search found are kept (for_question); and an answer that is mostly a copy of the
list, for a question that does not ask for a list, is asked once more without it (guarded for the stream, checked
without it). Only the list of this module is meant; the DATE FACTS (date_facts.py, date_check.py) are not touched.
"""
import calendar
import logging
import re
import unicodedata
from datetime import date
from typing import Callable, Iterable, Optional

from app.services import untrusted
from app.services.payments_overview import asked_period, relative_time

logger = logging.getLogger(__name__)

RULE = "═══════════════════════════════════════"
HEAD = "DATES IN THE USER'S LETTERS"
NOTE = ("This list is background for questions about dates, not the answer and not its pattern. Answer the user's "
        "question itself, from the passages; take a date from this list only for the letter the question is about. "
        "Write the list out only when the user asks for it: what is due, their deadlines, appointments or payments.")
TAIL = "For questions about what is due, when, or what to pay over all letters: use this list, it covers all letters."
NUDGE = ("Answer the user's question itself, from the passages, in a few sentences. Do not list the dates of the "
         "user's letters; name only what the question is about.")


def dates_block(today: date, dates: list) -> str:
    """The dates found in the user's letters as lines for the prompt, each with its relative time (moved from
    api/chat.py, where it is still _dates_block)."""
    lines = []
    for d in dates:
        where = f"| {untrusted.safe_name(d['filename'])}: \"{untrusted.safe_label(d['text'][:170], 170)}\""
        if d.get("impossible") and d.get("ambiguous"):  # "31.6.2026": no such day
            lines.append(f"- IMPOSSIBLE date {d.get('literal')}: the letter names a day that does not exist ({d['readings']['dmy']} or "
                         f"{d['readings']['mdy']} may be meant); do not pick one, tell the user to check the letter {where}")
            continue
        if d.get("ambiguous"):  # never one reading as fact: the model says that the letter does not settle it
            lines.append(f"- AMBIGUOUS date {d.get('literal')}: either {d['readings']['dmy']} (day first) or {d['readings']['mdy']} "
                         f"(month first), the user has not chosen; do not pick one, tell the user to check the letter {where}")
            continue
        when = date.fromisoformat(d["date"])
        what = d["kind"] + (f" {d['time']}" if d.get("time") else "") + (f", {d['amount']}" if d.get("amount") else "")
        if d.get("notice"):  # "30 days before 31 March 2027": the date is the last day to give notice, not the end of the contract
            what = (f"LAST DAY TO GIVE NOTICE ({d['notice']['count']} {d['notice']['unit']} before the contract end "
                    f"{d['notice']['base']})")
        lines.append(f"- {when.isoformat()} ({when:%a}, {relative_time(when, today)}) {what} {where}")
    return (
        f"\n{RULE}\n{HEAD} (background; found by StarkLLM's rules, word for word; letters replaced by a correction are "
        f"left out)\n{NOTE}\n{RULE}\n"
        + "\n".join(lines)
        + f"\n{TAIL} Name the file for each item. Only list items that fit the question's time span, counted from today. "
          "The time in brackets (\"in 27 days\", \"overdue by 3 days\") was counted by StarkLLM: copy it, never count days "
          "yourself. Only an item marked \"overdue\" is overdue; an item \"in N days\" or \"tomorrow\" is still ahead.\n"
    )


# ── which question asks for the list ────────────────────────────────────────────────────────────────────────────────
# Words of a question about several dates at once: what is due, deadlines, appointments, a week or a month. A question
# about one letter ("By when do I have to pay the tax?") has none of them. Arabic and Persian questions keep the whole
# list (_OTHER_SCRIPT): no words for them yet, so they stay as before.
_LIST_LATIN = re.compile(
    r"\b(deadlines|due|upcoming|coming up|overdue|appointments|dates|schedule|calendar|bills|payments|"
    r"this (week|month|year)|next (week|month|year)|end of the year|what (do|must|should) i (have to )?pay|"
    r"fristen|fällig\w*|anstehend\w*|überfällig\w*|termine|rechnungen|zahlungen|was muss ich\b.*\bzahlen|"
    r"(diese|nächste)[nrm]? (woche|monat)|jahresende|"
    r"échéances|à payer|rendez-vous|en retard|cette semaine|ce mois|factures|paiements|"
    r"vencimientos|plazos|citas|pendientes|esta semana|este mes|facturas|pagos|"
    r"scadenze|appuntamenti|questa settimana|questo mese|bollette|pagamenti|"
    r"son tarihler|randevular|yaklaşan|bu hafta|bu ay|faturalar|ödemeler\w*)\b", re.IGNORECASE)
# Chinese and Japanese: which ones / all, this or next week or month, year end, unpaid, due soon, appointments, deadlines
# (as a list), schedule, overdue
_LIST_CJK = re.compile(
    "哪些|所有|全部|本周|这周|這週|下周|下週|"
    "本月|这个月|下个月|年底|待付|未付|即将|"
    "逾期|预约|預約|截止日期有|"
    "すべて|全部|一覧|リスト|今週|来週|今月|来月|"
    "年末|未払|予定|予約|締切|期限一覧|期限が近|"
    "期限が迫|期限切れ|何があります|どの請求|"
    "どの支払")
_OTHER_SCRIPT = re.compile("[؀-ۿ]")


def asks_for_list(question: str, today: Optional[date] = None) -> bool:
    """True when the question asks about several dates at once (the list is then the answer)."""
    q = question or ""
    if _OTHER_SCRIPT.search(q) or _LIST_LATIN.search(q) or _LIST_CJK.search(q):
        return True
    try:
        return bool(asked_period(q, today or date.today()))
    except Exception:
        return False


# ── the lines of the list ───────────────────────────────────────────────────────────────────────────────────────────
_LINE = re.compile(r'^- (?:(\d{4}-\d{2}-\d{2}) )?.*?\| (.+?): "(.*)"\s*$')


def entries(block: str) -> list:
    """[(file, date or None, quote)] of the lines of the dates list in a prompt block."""
    out = []
    if HEAD not in (block or ""):
        return out
    for line in block.splitlines():
        m = _LINE.match(line)
        if m:
            out.append((m.group(2), date.fromisoformat(m.group(1)) if m.group(1) else None, m.group(3).rstrip("…")))
    return out


def for_question(block: str, question: str, sources: Iterable[str], today: Optional[date] = None) -> str:
    """The dates list for this question: whole for a question about what is due; otherwise only the lines of the letters
    the search found (sources: "file (Page n)"), nothing when none of them has a date. Without sources it stays whole
    (no way to tell which letter is meant; the answer is checked then)."""
    labels = [s for s in (sources or []) if s]
    if HEAD not in (block or "") or not labels or asks_for_list(question, today):
        return block
    lines = block.split("\n")
    keep = [line for line in lines if not _LINE.match(line) or any(_LINE.match(line).group(2) in s for s in labels)]
    left = len([x for x in keep if _LINE.match(x)])
    dropped = len([x for x in lines if _LINE.match(x)]) - left
    if not dropped:
        return block
    logger.info(f"dates list: {left} line(s) of the letters found kept, {dropped} left out (question about one thing)")
    if left:
        return "\n".join(keep)
    # no letter of the question has a date: the list goes, any note after it (NOT IN THIS LIST) stays
    rest, after = [], False
    for line in keep:
        if after:
            rest.append(line)
        elif line.startswith(TAIL):
            after = True
    return ("\n" + "\n".join(rest)) if any(x.strip() for x in rest) else ""


# ── an answer that is a copy of the list ────────────────────────────────────────────────────────────────────────────
_THINK = re.compile(r"<think>.*?(</think>|$)", re.DOTALL)
_ITEM = re.compile(r"^\S")  # an item starts at a line that is not indented
_DROP = re.compile(r"[\s*`_#>|\"'「」『』“”‘’]+")


def _norm(text: str) -> str:
    return _DROP.sub("", unicodedata.normalize("NFKC", text or "").lower())


def _date_forms(when: date) -> list:
    y, m, d = when.year, when.month, when.day
    month = calendar.month_name[m].lower()
    return [f"{y}年{m}月{d}日", f"{y}-{m:02d}-{d:02d}", f"{y}/{m}/{d}", f"{y}/{m:02d}/{d:02d}", f"{d}.{m}.{y}",
            f"{d:02d}.{m:02d}.{y}", f"{m}/{d}/{y}", f"{d}/{m}/{y}", f"{month}{d},{y}", f"{d}{month}{y}"]


def _items(text: str) -> list:
    out = []
    for line in text.split("\n"):
        if not line.strip():
            continue
        if _ITEM.match(line) or not out:
            out.append(line)
        else:
            out[-1] += "\n" + line
    return out


def copied(text: str, listed: list) -> dict:
    """How much of an answer is lines of the dates list: the list entries it names (file and its date or quote), their
    files, the share of the answer they make up, the number of items (paragraphs or list lines) read."""
    visible = _THINK.sub("", text or "")
    items = _items(visible)
    forms = [(_norm(f), [_norm(x) for x in _date_forms(d)] if d else [],
              [q[i:i + 12] for i in range(0, max(1, len(q) - 11), 6)] if len(q) >= 12 else ([q] if len(q) >= 6 else []))
             for f, d, q in ((f, d, _norm(q)) for f, d, q in listed)]
    found, files, chars = set(), set(), 0
    for item in items:
        n = _norm(item)
        hit = False
        for k, (f, dates, quotes) in enumerate(forms):
            if f and f in n and (any(x in n for x in dates) or any(x in n for x in quotes)):
                found.add(k)
                files.add(f)
                hit = True
        chars += len(item) if hit else 0
    total = sum(len(x) for x in items) or 1
    return {"entries": len(found), "files": len(files), "share": chars / total, "items": len(items)}


def is_copy(text: str, listed: list) -> bool:
    """An answer that is mostly the dates list: three entries or more, of three letters or more, and at least half of
    the answer."""
    c = copied(text, listed)
    return c["entries"] >= 3 and c["files"] >= 3 and c["share"] >= 0.5


def watched(block: str, question: str, today: Optional[date] = None) -> list:
    """The entries an answer is checked against; [] when nothing is checked (no list, fewer than three entries, or the
    question asks for the list)."""
    listed = entries(block)
    return listed if len(listed) >= 3 and not asks_for_list(question, today) else []


def without_list(messages: list, block: str) -> list:
    """The messages for the one more try: the dates list taken out of the system prompt, a short nudge at the end."""
    out = [dict(m) for m in messages]
    if out and isinstance(out[0].get("content"), str) and block:
        out[0]["content"] = out[0]["content"].replace(block, "\n")
    return out + [{"role": "system", "content": NUDGE}]


class Hold:
    """The start of a streamed answer, held until it is clearly no copy of the dates list. A copy starts with the list
    (after one or two lines at most), so an answer that has gone on without it is let through."""

    def __init__(self, listed: list):
        self.listed, self.buf, self.released, self.echo = listed, "", False, False

    def _decide(self, final: bool) -> str:
        c = copied(self.buf, self.listed)
        if c["entries"] >= 3 and c["files"] >= 3 and c["share"] >= 0.5:
            self.echo = True
            return ""
        done = c["items"] - (0 if final else 1)  # the last item may still be written
        if final or (done >= 3 and c["files"] == 0) or (done >= 4 and c["files"] <= 1) or len(self.buf) > 3000:
            self.released, out, self.buf = True, self.buf, ""
            return out
        return ""

    def feed(self, chunk: str) -> str:
        if self.released:
            return chunk or ""
        if self.echo:
            return ""
        self.buf += chunk or ""
        return self._decide(False)

    def finish(self) -> str:
        return "" if self.released or self.echo else self._decide(True)


def guarded(ask: Callable, messages: list, block: str, question: str, today: Optional[date] = None):
    """The pieces of ask(messages), the streamed answer; when it turns out to be a copy of the dates list, the rest of
    it is read and dropped and the model is asked once more without the list."""
    listed = watched(block, question, today)
    if not listed:
        yield from ask(messages)
        return
    hold = Hold(listed)
    for chunk in ask(messages):
        out = hold.feed(chunk)
        if out:
            yield out
    out = hold.finish()
    if out:
        yield out
    if hold.echo:
        logger.warning("dates list echo: the answer was a copy of the dates list; asked once more without it")
        yield from ask(without_list(messages, block))


def checked(ask: Callable, messages: list, response: dict, block: str, question: str,
            today: Optional[date] = None) -> dict:
    """The model's response (not streamed), or the one of one more try without the dates list when it was a copy of it."""
    listed = watched(block, question, today)
    text = ((response or {}).get("message") or {}).get("content") or ""
    if not listed or not is_copy(text, listed):
        return response
    logger.warning("dates list echo: the answer was a copy of the dates list; asked once more without it")
    return ask(without_list(messages, block))
