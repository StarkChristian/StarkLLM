"""Step 6: the report, put together by the program from the kept sentences.

The sources are numbered again in the order the report first names them, so the reader sees [1], [2], [3] and not the
numbers of the search. "In short" is the first kept sentence of every section (no extra model call). The saved sources
follow the form of a chat answer (chat_pipeline/citations.py: "ws", "web", "evidence"), so the source chips work.
"""
from typing import Dict, List

from app.services import untrusted
from app.services.research import texts
from app.services.research.outline import Outline, Sentence

EVIDENCE_CHARS = 700


def _numbers(outline: Outline) -> Dict[int, int]:
    return {n: i for i, n in enumerate(outline.cited(), 1)}


def _line(s: Sentence, shown: Dict[int, int]) -> str:
    marks = ", ".join(str(shown[n]) for n in s.sources)
    return f"{s.text} [{marks}]"


def _label(outline: Outline, n: int) -> str:
    src = outline.sources[n]
    label = untrusted.safe_label(src.label or src.file or src.url or "?", 200).replace("[", "(").replace("]", ")")
    return f"[{label}]({src.url})" if src.kind == "web" and src.url.startswith(("https://", "http://")) else label


def markdown(outline: Outline, language: str) -> str:
    w = texts.words(language)
    shown = _numbers(outline)
    written = [p for p in outline.parts if p.sentences]
    out: List[str] = []
    if written:
        out.append(f"**{w['in_short']}**\n")
        out += [f"- {_line(p.sentences[0], shown)}" for p in written]
        out.append("")
    for part in written:
        out.append(f"### {untrusted.safe_label(part.question, 300)}\n")
        out.append(" ".join(_line(s, shown) for s in part.sentences))
        out.append("")
    still_open = [p for p in outline.parts if not p.sentences]
    if still_open:
        out.append(f"### {w['still_open']}\n")
        out += [f"- {untrusted.safe_label(p.question, 300)}" for p in still_open]
        if not written:
            out.append(f"\n{w['nothing']}")
        out.append("")
    if shown:
        out.append(f"### {w['sources']}\n")
        out += [f"{i}. {_label(outline, n)}" for n, i in shown.items()]
        out.append("")
    if outline.dropped_sentences:
        out.append(f"*{w['left_out'].format(n=outline.dropped_sentences)}*")
    return "\n".join(out).strip() + "\n"


def sources_json(outline: Outline) -> dict:
    """The sources saved with the report: the documents and pages it names, and the passages as evidence."""
    shown = _numbers(outline)
    cited = [outline.sources[n] for n in shown]
    docs = [s for s in cited if s.kind == "document"]
    return {
        "mode": "research",
        "ws": list(dict.fromkeys(s.label for s in docs)),
        "kb": [],
        "web": [{"title": s.label, "url": s.url} for s in cited if s.kind == "web"],
        "evidence": [{"label": s.label, "ui": s.label, "file": s.file, "text": s.text[:EVIDENCE_CHARS]} for s in docs],
        "research": dict(outline.to_json(), numbers={str(i): s.label for i, s in enumerate(cited, 1)}),
        "used": True,
    }
