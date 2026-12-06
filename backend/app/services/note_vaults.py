"""Note vaults: a folder of Markdown notes that another notes app keeps (Obsidian today; Logseq can follow).

The vault is a knowledge source of the user: its notes are indexed where they are, read only, by the knowledge base
(kb_service.py; a vault is a knowledge base folder that takes only its Markdown notes). Each note's [[wikilinks]] and
#tags go with its passages as metadata. Two things write, and only when the user clicks: an answer saved as a new note,
and an answer added to today's daily note.

Every path is relative to the vault and is checked before the disk sees it: nothing outside the chosen folder, nothing
in a hidden folder (".obsidian", ".trash", ".git"), only ".md" files, no link that leads out. A new note never replaces
a file that is there.

Another notes app is one more subclass of NoteVault: where its daily notes are and how they are named (Logseq:
journals/YYYY_MM_DD.md, set in logseq/config.edn), how its tags are written (Logseq also has "tags:: a, b" lines), and
the folder that marks a vault (".obsidian" here, "logseq" there). The checks of the paths and the writing are shared."""
from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path, PurePath

NOTE_SUFFIX = ".md"
MAX_NOTE_CHARS = 200_000          # one answer; a bigger text is refused, not cut
MAX_TITLE_CHARS = 120
MAX_CONFIG_BYTES = 64 * 1024

# what Obsidian (and Windows) do not allow in a file name, and what would make the name a link or heading in Obsidian
_BAD_NAME = re.compile(r'[\\/:*?"<>|#^\[\]\x00-\x1f\x7f]')
_WINDOWS_RESERVED = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)), *(f"lpt{i}" for i in range(1, 10))}

_FRONTMATTER = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.S)
_FENCE = re.compile(r"^[ \t]*(```|~~~).*?^[ \t]*\1[^\n]*$", re.S | re.M)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_WIKILINK = re.compile(r"!?\[\[([^\[\]\n]+?)\]\]")
# a tag: "#" after a space or the start of a line, then letters, digits, "_", "-", "/"; not only digits ("#2024" is none)
_TAG = re.compile(r"(?:^|(?<=[\s(,]))#([^\s#!\"$%&'()*+,.:;<=>?@\[\]^`{|}~\\]+)", re.M)


class VaultPathError(ValueError):
    """A path that is not a note inside the vault."""


@dataclass
class ParsedNote:
    title: str
    links: list = field(default_factory=list)      # the note names it links to, in order, each once
    tags: list = field(default_factory=list)       # without "#", in order, each once (lower case kept as written)
    aliases: list = field(default_factory=list)

    def metadata(self) -> dict:
        """For the passages of the note in the search index: plain strings (the index takes no lists)."""
        return {
            "note_title": self.title,
            "note_links": ", ".join(self.links)[:2000],
            "note_tags": " ".join(f"#{t}" for t in self.tags)[:2000],
        }


def _unique(items):
    seen, out = set(), []
    for i in items:
        key = i.casefold()
        if i and key not in seen:
            seen.add(key)
            out.append(i)
    return out


def _frontmatter_list(block: str, key: str) -> list:
    """A list from simple YAML front matter: "key: [a, b]", "key: a b" / "key: a, b", or "key:" with "- a" lines."""
    lines = block.splitlines()
    for i, line in enumerate(lines):
        m = re.match(rf"^{re.escape(key)}\s*:\s*(.*)$", line.strip(), re.I)
        if not m or line[:1] in (" ", "\t"):
            continue
        rest = m.group(1).strip()
        if rest:
            rest = rest.strip("[]")
            parts = re.split(r"[,\s]+", rest) if key == "tags" else rest.split(",")
            return [p.strip().strip("'\"").lstrip("#") for p in parts if p.strip().strip("'\"")]
        out = []
        for nxt in lines[i + 1:]:
            item = re.match(r"^\s*-\s*(.+)$", nxt)
            if not item:
                if nxt.strip():
                    break
                continue
            out.append(item.group(1).strip().strip("'\"").lstrip("#"))
        return out
    return []


def _valid_tag(tag: str) -> bool:
    return bool(tag) and not tag.replace("/", "").isdigit()


class NoteVault:
    """A notes app's folder of Markdown notes. Subclasses say where daily notes go and how notes are read."""
    kind = ""
    marker = ""                      # the folder that a vault of this app has

    def __init__(self, root: str):
        self.root = os.path.realpath(root)

    # ----- paths -----
    def looks_like_vault(self) -> bool:
        return bool(self.marker) and os.path.isdir(os.path.join(self.root, self.marker))

    def resolve(self, relative: str, must_exist: bool = False) -> str:
        """The absolute path of a note in the vault, or VaultPathError. The path is relative to the vault, has no ".."
        and no hidden part, ends in ".md", and leads into the vault also after every link on the way is followed."""
        rel = str(relative or "").strip()
        if not rel or "\x00" in rel:
            raise VaultPathError("empty path")
        rel = rel.replace("\\", "/")
        pure = PurePath(rel)
        if rel.startswith("/") or re.match(r"^[A-Za-z]:", rel) or pure.is_absolute():
            raise VaultPathError("absolute path")
        parts = [p for p in rel.split("/") if p not in ("", ".")]
        if not parts or any(p == ".." or p.startswith(".") for p in parts):
            raise VaultPathError("path leaves the vault or names a hidden folder")
        if not parts[-1].lower().endswith(NOTE_SUFFIX):
            raise VaultPathError("not a Markdown note")
        full = os.path.realpath(os.path.join(self.root, *parts))
        if os.path.commonpath([full, self.root]) != self.root or full == self.root:
            raise VaultPathError("path leaves the vault")
        if must_exist and not os.path.isfile(full):
            raise VaultPathError("no such note")
        return full

    def relative(self, full: str) -> str:
        return Path(os.path.relpath(full, self.root)).as_posix()

    # ----- reading -----
    @classmethod
    def parse(cls, text: str, file_name: str = "") -> ParsedNote:
        text = text or ""
        title = Path(file_name).stem if file_name else ""
        fm = _FRONTMATTER.match(text)
        block = fm.group(1) if fm else ""
        body = text[fm.end():] if fm else text
        body = _INLINE_CODE.sub(" ", _FENCE.sub(" ", body))
        links = []
        for m in _WIKILINK.finditer(body):
            target = re.split(r"[|#^]", m.group(1), maxsplit=1)[0].strip()
            if target:
                links.append(target[:-3] if target.lower().endswith(NOTE_SUFFIX) else target)
        tags = [t for t in _frontmatter_list(block, "tags") + _frontmatter_list(block, "tag") if _valid_tag(t)]
        tags += [m.group(1).rstrip("/-") for m in _TAG.finditer(body) if _valid_tag(m.group(1).rstrip("/-"))]
        aliases = _frontmatter_list(block, "aliases") + _frontmatter_list(block, "alias")
        return ParsedNote(title=title, links=_unique(links), tags=_unique(tags), aliases=_unique(aliases))

    # ----- writing (only when the user clicks) -----
    def daily_note_relative(self, day: date) -> str:
        raise NotImplementedError

    def save_note(self, title: str, text: str, now: datetime | None = None) -> str:
        """A new note with the text; never over a file that is there ("Title 2.md" then). Returns its vault path."""
        text = _checked_text(text)
        now = now or datetime.now()
        name = safe_title(title) or f"StarkLLM {now.strftime('%Y-%m-%d %H%M')}"
        content = f"---\nsource: StarkLLM\ncreated: {now.strftime('%Y-%m-%dT%H:%M')}\n---\n\n{text.rstrip()}\n"
        for n in range(1, 100):
            rel = f"{name}{'' if n == 1 else f' {n}'}{NOTE_SUFFIX}"
            full = self.resolve(rel)
            try:
                _write_new(full, content)
                return self.relative(full)
            except FileExistsError:
                continue
        raise VaultPathError("too many notes with this name")

    def append_daily(self, text: str, now: datetime | None = None) -> str:
        """The text at the end of today's daily note (made when it is not there). Returns its vault path."""
        text = _checked_text(text)
        now = now or datetime.now()
        full = self.resolve(self.daily_note_relative(now.date()))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        # the folders made just now are inside the vault too (a link could have been put there in between)
        self.resolve(self.relative(full))
        block = f"\n\n*StarkLLM, {now.strftime('%H:%M')}*\n\n{text.rstrip()}\n"
        try:
            _write_new(full, block.lstrip("\n"))
        except FileExistsError:
            with open(full, "rb") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                last = b""
                if size:
                    f.seek(-1, os.SEEK_END)
                    last = f.read(1)
            if size and last != b"\n":
                block = "\n" + block
            _append(full, block if size else block.lstrip("\n"))
        return self.relative(full)


class ObsidianVault(NoteVault):
    kind = "obsidian"
    marker = ".obsidian"

    DEFAULT_FORMAT = "YYYY-MM-DD"

    def daily_settings(self) -> dict:
        """Folder and name format of the daily notes, from .obsidian/daily-notes.json when it is there (the core plugin
        "Daily notes"), else Obsidian's defaults: the vault itself, "YYYY-MM-DD"."""
        folder, fmt = "", self.DEFAULT_FORMAT
        path = os.path.join(self.root, ".obsidian", "daily-notes.json")
        try:
            if os.path.isfile(path) and os.path.getsize(path) <= MAX_CONFIG_BYTES:
                with open(path, "r", encoding="utf-8-sig") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    if isinstance(data.get("folder"), str):
                        folder = data["folder"].strip().strip("/\\")
                    if isinstance(data.get("format"), str) and data["format"].strip():
                        fmt = data["format"].strip()
        except (OSError, ValueError):
            pass
        return {"folder": folder, "format": fmt}

    def daily_note_relative(self, day: date) -> str:
        s = self.daily_settings()
        name = moment_format(day, s["format"]).strip().strip("/")
        if not name:
            name = moment_format(day, self.DEFAULT_FORMAT)
        rel = f"{s['folder']}/{name}" if s["folder"] else name
        return rel + NOTE_SUFFIX


VAULT_KINDS = {ObsidianVault.kind: ObsidianVault}


def open_vault(kind: str, root: str) -> NoteVault:
    cls = VAULT_KINDS.get(kind)
    if cls is None:
        raise ValueError(f"unknown kind of vault: {kind}")
    return cls(root)


def safe_title(title: str) -> str:
    """A file name from a title: no characters that Windows or Obsidian do not allow, no dots or spaces at the ends,
    not a reserved Windows name, not too long."""
    name = _BAD_NAME.sub(" ", str(title or ""))
    name = re.sub(r"\s+", " ", name).strip(" .")      # a leading dot would hide the note
    name = name[:MAX_TITLE_CHARS].rstrip(" .")
    if name.lower().split(".")[0] in _WINDOWS_RESERVED:
        name = f"_{name}"
    return name


def _checked_text(text: str) -> str:
    text = str(text or "")
    if not text.strip():
        raise ValueError("empty text")
    if len(text) > MAX_NOTE_CHARS:
        raise ValueError("text too long")
    return text.replace("\r\n", "\n")


def _flags(base: int) -> int:
    return base | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)


def _write_new(full: str, content: str) -> None:
    fd = os.open(full, _flags(os.O_WRONLY | os.O_CREAT | os.O_EXCL), 0o644)
    with os.fdopen(fd, "wb") as f:
        f.write(content.encode("utf-8"))


def _append(full: str, content: str) -> None:
    fd = os.open(full, _flags(os.O_WRONLY | os.O_APPEND))
    with os.fdopen(fd, "ab") as f:
        f.write(content.encode("utf-8"))


# ---------------------------------------------------------------------------
# moment.js date formats (Obsidian names daily notes with them). The common tokens; other text stays as it is, and
# "[text]" is literal. Month and weekday names are English, as in Obsidian without a locale plugin.
# ---------------------------------------------------------------------------
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"]
_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def _ordinal(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return f"{n}th"
    return str(n) + {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def _tokens(day: date) -> dict:
    iso_year, iso_week, iso_wd = day.isocalendar()
    doy = day.timetuple().tm_yday
    return {
        "YYYY": f"{day.year:04d}", "YY": f"{day.year % 100:02d}",
        "GGGG": f"{iso_year:04d}", "gggg": f"{iso_year:04d}",
        "MMMM": _MONTHS[day.month - 1], "MMM": _MONTHS[day.month - 1][:3],
        "MM": f"{day.month:02d}", "Mo": _ordinal(day.month), "M": str(day.month),
        "DDDD": f"{doy:03d}", "DDD": str(doy),
        "DD": f"{day.day:02d}", "Do": _ordinal(day.day), "D": str(day.day),
        "dddd": _DAYS[day.weekday()], "ddd": _DAYS[day.weekday()][:3], "dd": _DAYS[day.weekday()][:2],
        "d": str((day.weekday() + 1) % 7), "E": str(iso_wd), "e": str((day.weekday() + 1) % 7),
        "WW": f"{iso_week:02d}", "W": str(iso_week), "ww": f"{iso_week:02d}", "w": str(iso_week),
        "Q": str((day.month - 1) // 3 + 1),
    }


_TOKEN = re.compile(r"\[[^\]]*\]|YYYY|YY|GGGG|gggg|MMMM|MMM|MM|Mo|M|DDDD|DDD|DD|Do|D|dddd|ddd|dd|d|E|e|WW|W|ww|w|Q")


def moment_format(day: date, fmt: str) -> str:
    values = _tokens(day)
    return _TOKEN.sub(lambda m: m.group(0)[1:-1] if m.group(0).startswith("[") else values[m.group(0)], fmt)
