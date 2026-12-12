"""The headers of a chat answer: chat, question, sources, warnings and language, for the streamed and the whole
answer alike (moved here from api/chat.py: chat(), unchanged)."""
import json
import urllib.parse


def answer_headers(*, chat_id: int, question_id: int, kb_used: bool, kb_sources: list, ws_sources: list,
                   web_sources: list, web_source_urls: list, cloud: str, chat_renamed: bool, warnings: list,
                   sources_mode: str, memory_sources: list, answer_language: str) -> dict:
    """The headers in the order the answer has always sent them."""
    return {
        "X-Chat-ID": str(chat_id),
        "X-Question-ID": str(question_id),
        "X-KB-Used": "true" if kb_used else "false",
        "X-KB-Sources": urllib.parse.quote("|".join(kb_sources)),
        "X-WS-Sources": urllib.parse.quote("|".join(ws_sources)),
        "X-Web-Sources": urllib.parse.quote(",".join(web_sources)),
        "X-Web-Sources-Urls": urllib.parse.quote(",".join(web_source_urls)),
        "X-Web-Sources-Json": urllib.parse.quote(json.dumps([{"title": t, "url": (web_source_urls[i] if i < len(web_source_urls) else "")} for i, t in enumerate(web_sources)])),
        "X-Cloud-Provider": cloud,
        "X-Chat-Renamed": "true" if chat_renamed else "false",
        "X-Doc-Warnings": urllib.parse.quote(json.dumps(warnings)),
        "X-Sources-Mode": sources_mode,
        "X-Memory-Sources": urllib.parse.quote(json.dumps(memory_sources)),
        "X-Answer-Language": answer_language,
        "Access-Control-Expose-Headers": "X-Chat-ID,X-KB-Used,X-KB-Sources,X-WS-Sources,X-Web-Sources,X-Web-Sources-Urls,X-Web-Sources-Json,X-Cloud-Provider,X-Chat-Renamed,X-Doc-Warnings,X-Sources-Mode,X-Memory-Sources,X-Answer-Language",
    }
