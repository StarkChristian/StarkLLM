"""Small PC: the turn part of the system prompt, unit by unit, for the prompt cache (services/prompt_cache.py; 2.10,
Line K, K11 and K12).

Ollama reads again everything after the first changed character of a prompt. On a PC without a graphics card it reads
about 20 tokens of prompt per second. The turn part of the system prompt (the day, the memory hits, the document
rules, the passages found, the tools) mostly stays the same from turn to turn, but a few of its lines change with the
question: a writing rule, a note that a word is in no document, the passages. Moved whole next to the question, it was
read again every turn (about 400 tokens in a plain chat, 1500 to 2500 with documents: 20 s to two minutes there).

So the turn part is cut into sections (at their banners) and each section into units: its banner, one rule line with
the indented lines that continue it, or one block of document text, which is never cut. A unit stays in the system
prompt while it has been there in every turn of the chat; every other unit goes next to the question, under the name
of its section. The units that stay only ever become fewer, so the system prompt changes once per unit that leaves
it, and nothing switches back and forth (each change reads the history again).
"""
import re
from collections import Counter, OrderedDict

from app.services import untrusted

BANNER = re.compile(r"\n?═{10,}\n[^\n]+\n═{10,}\n")
DATA = re.compile(rf"<<<{untrusted.BEGIN_DATA}>>>.*?<<<{untrusted.END_DATA}>>>\n?", re.S)
DOCS_HERE = "[The passages for this question are in the system message right before the question.]\n"
MIN_UNIT = 20            # shorter units are not taken out on their own (without): they may stand elsewhere too
MAX_CHATS = 512

_STATE: "OrderedDict" = OrderedDict()     # chat -> {"kept": {section: [unit, ...]}, "passages": {section, ...}}


def split(text: str) -> list:
    """text cut before each section banner (with the line break before it); joined again they give text."""
    starts = sorted({0} | {m.start() for m in BANNER.finditer(text)})
    return [text[a:b] for a, b in zip(starts, starts[1:] + [len(text)]) if text[a:b]]


def _line_units(text: str) -> list:
    out = []
    for line in text.splitlines(keepends=True):
        if out and (line[:1] in (" ", "\t") or not line.strip()):
            out[-1] += line                 # an indented line goes on with the rule above it
        else:
            out.append(line)
    return out


def units(section: str) -> list:
    """The units of one section: its banner, each line with the indented lines after it, each document block whole.
    Joined again they give the section."""
    out, pos = [], 0
    m = BANNER.match(section)
    if m:
        out.append(section[:m.end()])
        pos = m.end()
    for block in DATA.finditer(section, pos):
        out += _line_units(section[pos:block.start()])
        out.append(block.group(0))
        pos = block.end()
    return out + _line_units(section[pos:])


def sections(turn: str) -> list:
    """(name, units) for each section of the turn part; a repeated name gets a number."""
    out, seen = [], {}
    for piece in split(turn):
        m = BANNER.match(piece)
        name = m.group(0).strip().split("\n")[1].strip() if m else "(start)"
        seen[name] = seen.get(name, 0) + 1
        out.append((name if seen[name] == 1 else f"{name} {seen[name]}", units(piece)))
    return out


def _take(left: Counter, unit: str) -> bool:
    """True, and one less of unit in left, when left still holds unit."""
    if left[unit] <= 0:
        return False
    left[unit] -= 1
    return True


def _kept(chat_key, now: list) -> dict:
    """The units of each section that stayed in every turn of this chat so far (the first turn: all). Remembers them."""
    state = _STATE.get(chat_key)
    if state is None:
        state = {"kept": {name: list(us) for name, us in now}, "passages": set()}
    else:
        kept = {}
        for name, us in now:
            left = Counter(us)
            kept[name] = [u for u in state["kept"].get(name, []) if _take(left, u)]
        state["kept"] = kept                # a section missing in this turn keeps nothing
    _STATE[chat_key] = state
    _STATE.move_to_end(chat_key)
    while len(_STATE) > MAX_CHATS:
        _STATE.popitem(last=False)
    return state


def arrange(out: list, lasting: str, turn: str, ask: int, chat_key, head: str) -> list:
    """out with the units of the turn part that stayed in the system prompt (after lasting) and the others in a system
    message of their own right before the question (index ask), headed by head."""
    now = sections(turn)
    state = _kept(chat_key, now)
    system, near = [], []
    for name, us in now:
        stay = state["kept"][name]
        left = Counter(stay)
        move = [u for u in us if not _take(left, u)]
        if any(DATA.fullmatch(u) for u in move):
            state["passages"].add(name)
        system += stay + ([DOCS_HERE] if stay and name in state["passages"] else [])
        if move:
            near.append(("" if not stay or not BANNER.match(stay[0]) else f"[{name}]\n") + "".join(move))
    out[0] = dict(out[0], content=lasting + "".join(system))
    if near:
        out.insert(ask, {"role": "system", "content": head + "\n".join(n.strip("\n") for n in near) + "\n"})
    return out


def without(messages: list, part: str) -> list:
    """messages with the units of part (the tools) taken out of every system message: on a small PC some of them may
    stand in the system prompt and others next to the question."""
    out = list(messages)
    for piece in split(part):
        for unit in units(piece):
            if len(unit.strip()) < MIN_UNIT:
                continue
            for text in dict.fromkeys((unit, unit.strip("\n"))):    # next to the question a section starts on its line
                hit = next((i for i, m in enumerate(out) if m.get("role") == "system" and text in str(m.get("content") or "")), None)
                if hit is not None:
                    out[hit] = dict(out[hit], content=out[hit]["content"].replace(text, "", 1))
                    break
    return out
