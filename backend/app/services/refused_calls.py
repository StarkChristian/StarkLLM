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
# A tool call written another way (MSI, 12 Dec 2026, qwen3.8:27b: the whole answer was
# "`tool_call {name: search_local_kb, arguments: {query: brief summary}}`", shown to the user as text): "tool_call"
# without the fence, in single backticks, a ```json block or a bare object with "name" and "arguments". Only an answer
# that is nothing else is read as a call (as_call).
# (a ```json block is not held back: a code answer starting with ```js must stream as it comes)
_LOOSE_OPENERS = ("tool_call", "`tool_call", '{"name"', "{name", '{ "name"')
_LOOSE = re.compile(r"^[`\s]*(?:json\s*)?(?:tool_call\b[\s:]*)?(\{[\s\S]*\})[`\s]*$", re.I)
_LOOSE_NAME = re.compile(r"""^\{\s*["']?name["']?\s*:\s*["']?([\w.\-]+)["']?\s*,\s*["']?arguments["']?\s*:\s*(\{[\s\S]*\})\s*\}$""")
_LOOSE_PAIR = re.compile(r"""["']?(\w+)["']?\s*:\s*("[^"]*"|'[^']*'|[^,{}]+)""")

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


def as_call(text: str, tool_names: Iterable[str]) -> Optional[str]:
    """For an answer that is only a tool call written another way than the prompt asks: the call in the prompt's form
    when the tool is offered in this turn, "" when it is not (nothing of it is shown; the app asks again without tools).
    An answer with a call in the prompt's form: without the calls of connections not offered (without_unoffered).
    None for any other answer, also for one whose calls in the prompt's form are all of offered tools."""
    raw = (text or "").strip()
    if raw and TOOL_CALL.search(raw):
        return without_unoffered(raw, tool_names)
    if not raw or not raw.lstrip("`").lower().startswith(("tool_call", "json", "{")):
        return None
    m = _LOOSE.match(raw)
    if not m:
        return None
    body = m.group(1).strip()
    try:
        call = json.loads(body)
    except ValueError:
        call = None
        loose = _LOOSE_NAME.match(body)
        if loose:
            try:
                args = json.loads(loose.group(2))
            except ValueError:
                args = {k: v.strip().strip("\"'") for k, v in _LOOSE_PAIR.findall(loose.group(2)[1:-1])}
            call = {"name": loose.group(1), "arguments": args}
    if not isinstance(call, dict) or not isinstance(call.get("name"), str) or set(call) - {"name", "arguments"}:
        return None
    if call["name"] not in set(tool_names or []):
        return ""
    args = call.get("arguments") if isinstance(call.get("arguments"), dict) else {}
    return "```tool_call\n" + json.dumps({"name": call["name"], "arguments": args}, ensure_ascii=False) + "\n```"


def without_unoffered(text: str, tool_names: Iterable[str]) -> Optional[str]:
    """The answer without the tool call blocks (prompt's form) of the user's connections (ext__...) that are not offered
    in this turn, or None when it has none. 2.8.1-beta.3 (Topol, Arabic, Q17): such a block went to the app as it was,
    and the app showed the call and ran it by itself (n8n read tools need no yes); it shows nothing of it now and, when
    nothing else is left, the model is asked again without tools. Calls of the built-in tools stay as they were (their
    approval card always asks), and so does a block the app cannot read (the card lets the user correct it)."""
    offered = set(tool_names or [])
    left_out = []

    def keep(m):
        call = parse_call(m.group(0))
        if not call or not call["name"].startswith("ext__") or call["name"] in offered:
            return m.group(0)
        left_out.append(call["name"])
        return ""

    out = _CALL_BODY.sub(keep, text or "")
    return out.strip() if left_out else None


def as_response(response: dict, tool_names: Iterable[str]) -> dict:
    """A whole (not streamed) answer of the model with a call written another way turned into the prompt's form, or
    emptied when its tool is not offered (as_call); any other answer as it is."""
    call = as_call(((response or {}).get("message") or {}).get("content") or "", tool_names)
    return response if call is None else {**response, "message": {**response.get("message", {}), "content": call}}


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
    Any other answer passes on at once. feed() per chunk, finish() at the end; held is the tool call text.
    tool_names: the tools of this turn; a call written another way (as_call) becomes the prompt's form, or nothing when
    its tool is not offered. refuse(call_text): when it gives a reason, a held call is dropped (finish() returns "";
    #569: a second call with arguments the tool's schema does not allow)."""

    def __init__(self, tool_names: Iterable[str] = (), refuse=None):
        self.buf = ""
        self.passing = False
        self.held = ""
        self.tool_names = list(tool_names or [])
        self.refuse = refuse

    def feed(self, chunk: str) -> str:
        if self.passing:
            return chunk or ""
        self.buf += chunk or ""
        start = self.buf.lstrip()
        if not start or any(o.startswith(start[:len(o)]) for o in _OPENERS + _LOOSE_OPENERS):
            return ""
        self.passing = True
        out, self.buf = self.buf, ""
        return out

    def finish(self) -> str:
        """The rest; a whole held tool call is kept in .held (and returned too)."""
        out, self.buf = self.buf, ""
        if not self.passing:
            loose = as_call(out, self.tool_names)
            if loose is not None:
                out = loose
            if TOOL_CALL.search(out):
                self.held = out
                if self.refuse and self.refuse(out):
                    return ""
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
