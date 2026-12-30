"""Which tools of the user's own connections a question is offered (2.8.1-beta.3, Topol, qwen3:14b, Arabic, Q17).

"If I cancel the internet and mobile contract today, what is the earliest date it can end?" was asked in a workspace
with that contract. The passages of the contract were in the prompt, and so were the tools of the user's n8n (they were
always offered, api/chat.py). The model called ext__n8n__list_workflows with the query "internet mobile contract"; the
app ran it by itself (n8n read tools need no yes, owner's decision of 8 Dec), and the answer said "no contracts in n8n"
instead of reading the contract.

The tools of an automation server (n8n) are therefore offered for a question answered from the user's documents only
when it is about automations, workflows or n8n (in any of the ten languages), when it is the result of such a tool, or
when one of the chat's last answers called such a tool (a follow-up like "switch it on"). Without passages of the
documents nothing changes, and the tools of every other connection (a "Files" folder: "Which files are in the
folder?") are offered as before.
"""
import re
from typing import Iterable, List, Tuple

from app.services import locale_rules

# the servers whose tools act on automations, not on the user's documents (desktop/n8n.js: ext__n8n__...)
AUTOMATION_SERVERS = ("n8n",)

# words of a question about automations; Arabic and Persian in locale_data/<code>.json ("automation")
_WORDS = {
    "en": r"n8n|automat(?:e|es|ed|ing|ion|ions)|work ?flows?",
    "de": r"automatisier\w*|automation\w*|workflows?|arbeitsabl[äa]uf\w*",
    "fr": r"automatisation\w*|automatiser|automatisez|flux de travail",  # not "automatisch" (de)
    "es": r"automatiza\w*|flujos? de trabajo",
    "it": r"automazion\w*|automatizz\w*|fluss[oi] di lavoro",
    "pt": r"automa[çc][ãa]o|automa[çc][õo]es|automatiz\w*|fluxos? de trabalho",
    "ru": r"автоматизаци\w+|автоматизир\w+|рабоч\w+ процесс\w*|воркфлоу",
    "uk": r"автоматизаці\w+|автоматизув\w+|робоч\w+ процес\w*|воркфлоу",
    "hi": r"(?<![\u0900-\u0963\u0971-\u097f])(?:ऑटोमेशन|ऑटोमेट|वर्कफ़्लो|वर्कफ्लो|स्वचालन|स्वचालित)(?![\u0900-\u0963\u0971-\u097f])",
    "id": r"otomatisasi|otomasi|(?:meng|di)?otomatiskan|(?:meng|di)otomatisasi(?:kan)?|alur kerja",
    "tr": r"otomasyon\w*|otomatikle[şs]tir\w*|i[şs] ak[ıi][şs]\w*",
    "zh": r"自动化|工作流",
    "ja": r"自動化|ワークフロー",
}
for _code, _data in locale_rules.DATA.items():
    if isinstance(_data.get("automation"), str):
        _WORDS[_code] = locale_rules.loose(_data["automation"])


def _joined(code: str) -> bool:
    """Words of this language join to the next word or have no spaces around them (Arabic script, CJK)."""
    return code in ("zh", "ja", "hi") or locale_rules.DATA.get(code, {}).get("script") in ("arabic", "cjk")


# Latin words as whole words; Chinese, Japanese, Arabic and Persian words anywhere
AUTOMATION = re.compile(r"\b(?:" + "|".join(v for k, v in _WORDS.items() if not _joined(k)) + r")\b|"
                        + "|".join(f"(?:{v})" for k, v in _WORDS.items() if _joined(k)), re.I)


def is_automation_question(text: str) -> bool:
    return bool(AUTOMATION.search(text or ""))


def _server(name: str) -> str:
    parts = str(name or "").split("__")
    return parts[1] if len(parts) >= 3 and parts[0] == "ext" else ""


def _automation_tool(tool: dict) -> bool:
    return _server(tool.get("name")) in AUTOMATION_SERVERS


def _chat_used_automation(db, chat_id) -> bool:
    """An answer of the last exchange of the chat (question, call, result, answer) called a tool of such a server."""
    if db is None or not chat_id:
        return False
    from app.db import models
    try:
        rows = (db.query(models.Message).filter(models.Message.chat_id == chat_id, models.Message.role == "assistant")
                .order_by(models.Message.created_at.desc(), models.Message.id.desc()).limit(3).all())
    except Exception:
        return False
    return any(f"ext__{s}__" in (m.content or "") for m in rows for s in AUTOMATION_SERVERS)


def for_question(ext_tools: Iterable[dict], question: str, documents: bool, tool_result_turn: bool = False,
                 db=None, chat_id=None) -> List[dict]:
    """The tools of the user's connections to offer for this question. documents: passages of the user's documents
    (or the dates list) answer it."""
    tools = list(ext_tools or [])
    if not documents or tool_result_turn or not any(_automation_tool(t) for t in tools):
        return tools
    if is_automation_question(question) or _chat_used_automation(db, chat_id):
        return tools
    return [t for t in tools if not _automation_tool(t)]


def own_tools(ext_tools: Iterable[dict]) -> List[dict]:
    """The tools of the connections the user turned on, without the automation servers (they have their own rules)."""
    return [t for t in (ext_tools or []) if not _automation_tool(t)]


# 2.8.2 on a real PC, "Files" turned on, qwen3.8:27b: 5 of 15 (de), 1 of 15 (en) and 1 of 15 (fa) questions about a file
# in the folder were answered right. A word like "file" or ".txt" chose the strict document mode, also in a workspace
# without documents, and the model said that the provided documents do not have it.
TOOLS_FIRST = """
═══════════════════════════════════════
CONNECTED TOOLS
═══════════════════════════════════════
- The user turned on the LOCAL TOOLS above. No passage of the user's documents belongs to this message.
- If the message is about something such a tool reaches (a file or folder on this PC, an app, a note ...), write the tool
  call block at once. Do not say that it is not in the documents, and do not ask for permission in words: the app asks
  the user before the tool runs.
- You do not know what is in a file, folder or app before the tool's result is in this chat. Never write its content, and
  never say that something was read, changed or saved, without that result.
- If the message has nothing to do with these tools, answer it normally.
"""

REMINDER = ("If this message is about something one of the LOCAL TOOLS reaches, answer with the tool_call block only: no "
            "question for permission, no invented content.")

TOOL_RULE = (
    "- LOCAL TOOLS (see above) are turned on. If the question is about something such a tool reaches and the\n"
    "  passages do not answer it (for example which files are in a folder on this PC), write the tool call\n"
    "  block instead of saying that it is not in the documents.\n")

STRICT_REFUSAL = (
    "- If the passages do not contain the answer and one of the LOCAL TOOLS reaches it, write the tool call block.\n"
    "  Do not ask in words whether you may: the app asks the user before the tool runs.\n"
    "- If neither the passages nor a LOCAL TOOL can answer, say briefly, in the language of the user's message, that the\n"
    "  answer is not in the provided documents. Do NOT answer from your outside knowledge. Do NOT guess.")


# 2.8.3, the same PC: after a search or a read the model asked "shall I read it?" instead of calling the next tool, and once
# it said that a line was deleted when it had only read the file. The rules above are for the first message, not for this one.
NEXT_STEP = (
    "If the result is not enough for what the user asked, write the next tool call block at once. Do not ask in words\n"
    "whether you may: the app asks the user before the tool runs. Reading or finding something changes nothing: say that\n"
    "something was changed, saved or deleted only after the result of the tool that does it.\n")


def own_tools_first(ct) -> Tuple[List[dict], bool]:
    """(the user's own tools for this message, do they come first). First when nothing of the documents or the web is in
    the prompt: then "answer only from the passages" would be wrong."""
    tools = [] if (ct.tool_result_turn or ct.tool_cancelled) else own_tools(ct.ext_tools)
    return tools, bool(tools) and not (ct.ws_context or ct.kb_context or ct.dates_section or ct.overview_section
                                       or ct.web_context or ct.matched_filepaths)


def tools_first_rules(ct) -> str:
    from app.services import prompt_labels
    files = f"\n{prompt_labels.FILES}\n{ct.ws_file_list}{ct.kb_file_list_section}\n" if ct.ws_doc_total or ct.kb_docs else ""
    return TOOLS_FIRST + files


def reminder(ct) -> List[str]:
    return [REMINDER] if ct.own_tools else []
