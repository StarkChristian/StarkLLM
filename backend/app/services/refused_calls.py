"""Tool calls that are not run, and an answer that is only the question again (2.8.0 rc1, Windows test, dolphin3).

R3: in an empty workspace the model asked for fetch_cited_chunk with "number.txt", a file that does not exist; the
user pressed Cancel and got no answer at all. R2: right after, in the same chat, the model wrote the next question
again word for word as its answer, and only the "could not write a proper answer" note was shown.

- The document tools are offered only when there are documents (without_document_tools).
- A call of a document tool for a file that is not in the workspace or the Knowledge Base is refused by the app, with
  no approval card, and the model is asked again for a normal answer (LeadingCall, unknown_file, REFUSED_NOTE).
- Cancel on the approval card sends a "cancelled" result (ToolCallCard.jsx): the model answers without tools or says
  shortly that it cannot (is_cancelled_result, CANCELLED_SECTION).
- A tool call of an older turn that got no result (cancelled before this fix, or the page was closed) is not left
  dangling in the history: small models then wrote the next question back (history_content).
- When nothing of the answer is left, the model is asked once more, without tools and with a plain nudge, before the
  note is shown (ECHO_NUDGE).
"""
import json
import os
import re
from typing import Iterable, List, Optional

from app.services.memory_service import is_tool_result

# the built-in tools that read the user's documents (services/mcp_service.py)
DOCUMENT_TOOLS = {"list_workspace_files", "search_local_kb", "fetch_cited_chunk"}
# the tools whose "filename" argument names a document
_FILE_TOOLS = {"fetch_cited_chunk"}

TOOL_CALL = re.compile(r"```tool_call|<tool_call>")
_CALL_BODY = re.compile(r"```tool_call\s*\n?([\s\S]*?)\n?```|<tool_call>\s*([\s\S]*?)\s*</tool_call>")
_OPENERS = ("```tool_call", "<tool_call>")

# the body of the result ToolCallCard sends after Cancel (language-neutral; the heading is the usual one)
CANCELLED = "cancelled_by_user"


def without_document_tools(tools: Iterable[dict], has_documents: bool) -> List[dict]:
    """The tools to offer: without the document tools when the workspace (and the Knowledge Base) hold no document."""
    tools = list(tools or [])
    if has_documents:
        return tools
    return [t for t in tools if t.get("name") not in DOCUMENT_TOOLS]


def parse_call(text: str) -> Optional[dict]:
    """The first tool call of an answer as {"name", "arguments"}, or None."""
    m = _CALL_BODY.search(text or "")
    if not m:
        return None
    try:
        call = json.loads(m.group(1) if m.group(1) is not None else m.group(2))
    except (ValueError, TypeError):
        return None
    if not isinstance(call, dict) or not isinstance(call.get("name"), str):
        return None
    if not isinstance(call.get("arguments"), dict):
        call["arguments"] = {}
    return call


def _base(name: str) -> str:
    return os.path.basename(str(name or "").strip().replace("\\", "/")).lower()


def unknown_file(call: Optional[dict], known_files: Iterable[str]) -> Optional[str]:
    """The file a document tool call names that is not among the user's files (the same loose match the tool uses),
    else None."""
    if not call or call.get("name") not in _FILE_TOOLS:
        return None
    wanted = _base(call["arguments"].get("filename"))
    if not wanted:
        return None
    for f in known_files or []:
        have = _base(f)
        if have and (wanted in have or have in wanted):
            return None
    return str(call["arguments"].get("filename"))


class LeadingCall:
    """Holds an answer back while it starts as a tool call, so the app can refuse the call before the user sees it.
    Any other answer passes on at once. feed() per chunk, finish() at the end; held is the tool call text."""

    def __init__(self):
        self.buf = ""
        self.passing = False
        self.held = ""

    def feed(self, chunk: str) -> str:
        if self.passing:
            return chunk or ""
        self.buf += chunk or ""
        start = self.buf.lstrip()
        if not start or any(o.startswith(start) or start.startswith(o) for o in _OPENERS):
            return ""
        self.passing = True
        out, self.buf = self.buf, ""
        return out

    def finish(self) -> str:
        """The rest; a whole held tool call is kept in .held (and returned too)."""
        out, self.buf = self.buf, ""
        if not self.passing and TOOL_CALL.search(out):
            self.held = out
        return out


def refused_note(filename: str) -> str:
    """The app's word to the model after it refused a call for a file that does not exist."""
    return (f"The app did not run that tool: there is no file named \"{filename}\" in this workspace or the Knowledge "
            "Base. Do not call any tool now. Answer the user's question directly from your own knowledge, in the "
            "language of the question; if you cannot answer it, say so in one short sentence in that language.")


def is_cancelled_result(text: str) -> bool:
    """The message ToolCallCard sends after Cancel: a tool result whose body says the user cancelled the call."""
    return bool(text) and is_tool_result(text) and CANCELLED in text


CANCELLED_SECTION = """
═══════════════════════════════════════
TOOL CANCELLED
═══════════════════════════════════════
The user pressed Cancel on the tool you asked for: it did NOT run and there is no result. Do not call any tool now.
Answer the user's question before it directly, from your own knowledge, in the language of that question{lang}.
{question}If you cannot answer it without the tool, say so in one short, honest sentence in that language.
"""

ECHO_NUDGE = ("Your last reply only repeated the user's message. Do not repeat or quote the message and do not call any "
              "tool. Write the answer itself now, in the language of the user's message.")


def history_content(rows) -> List[str]:
    """The text of each history row as the model reads it. An assistant tool call that got no result (the next message
    is the user's own, not a tool result) becomes a short note: a dangling call made small models write the next
    question back (R2). rows: objects or tuples with role and content."""
    def role(r):
        return r.role if hasattr(r, "role") else r[0]

    def content(r):
        return (r.content if hasattr(r, "content") else r[1]) or ""

    out = []
    for i, r in enumerate(rows):
        text = content(r)
        if role(r) == "assistant" and TOOL_CALL.search(text):
            nxt = rows[i + 1] if i + 1 < len(rows) else None
            answered = nxt is not None and role(nxt) == "user" and is_tool_result(content(nxt))
            if nxt is not None and not answered:
                call = parse_call(text)
                name = call["name"] if call else "the tool"
                text = f"(The tool {name} was not run: the user did not confirm it. No answer was given.)"
        out.append(text)
    return out
