"""Help answers from Lucy and the support / suggestion form (2.8.1, docs: frontend/help/<lang>/support.md).

Lucy answers "how do I ...?" from the in-app help ONLY: the app finds the passages of the help that match the question
(frontend/src/utils/help.js, helpPassages) and the local model of this PC may put them into a short answer. The model is
told to use nothing but those passages and to say NO_ANSWER when they do not answer the question; the app then shows
the passages themselves. Nothing of this leaves the PC.

The support form is the one part of the help that sends something: a question to support or a suggestion, exactly as
the form showed it, through the network layer (core/netguard.py, feature "support_request"), so it is recorded in the
list of connections and refused in the Offline and Confidential modes. The receiving endpoint is the website's
(functions/api/support.js in the website repository), which forwards it to the support mailbox.
"""
import os
import re
import threading
import time
from typing import Dict, List

NO_ANSWER = "NO_ANSWER"
MAX_QUESTION = 500
MAX_PASSAGE = 3000
MAX_PASSAGES = 3

SUPPORT_URL = os.getenv("STARKLLM_SUPPORT_URL", "https://www.starkllm.com/api/support")
KINDS = ("question", "suggestion")
MAX_MESSAGE = 4000
MIN_MESSAGE = 10
MAX_EMAIL = 254
EMAIL = re.compile(r"^[^\s@<>\"',;]+@[^\s@<>\"',;]+\.[^\s@<>\"',;]{2,}$")
# what "Include technical details" may hold: the form lists them, nothing else is accepted
DIAGNOSTIC_KEYS = ("app_version", "platform", "desktop_app", "ui_language", "privacy_level", "model")
MAX_DIAGNOSTIC = 200
MIN_SECONDS_BETWEEN = 30      # on this PC: one message every 30 seconds (the website limits per address too)

_last_sent = {"at": 0.0}
_lock = threading.Lock()


def answer_messages(question: str, passages: List[Dict], language: str) -> List[Dict]:
    """The messages for the local model: the help passages are the only source; NO_ANSWER when they do not answer."""
    blocks = []
    for i, p in enumerate(passages[:MAX_PASSAGES], 1):
        blocks.append(f"[{i}] {str(p.get('title', ''))[:200]}\n{str(p.get('text', ''))[:MAX_PASSAGE]}")
    system = (
        "You are Lucy, the helper inside the StarkLLM app. Answer the user's question about using the app with the "
        "help passages below and nothing else. Write two to four short sentences or a short list of steps in "
        f"{language}. Name buttons and pages exactly as the passages write them. Do not add steps, settings, features, "
        "links or facts that are not in the passages. If the passages do not answer the question, reply with exactly "
        f"{NO_ANSWER} and nothing else.\n\nHelp passages:\n\n" + "\n\n".join(blocks)
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": question.strip()[:MAX_QUESTION]}]


def is_no_answer(text: str) -> bool:
    """The model said that the help does not answer the question (also with quotes, a dot or around other words)."""
    return NO_ANSWER in (text or "").upper().replace(" ", "_")


class SupportInvalid(ValueError):
    pass


def support_payload(kind: str, message: str, email: str = "", language: str = "", diagnostics=None) -> Dict:
    """The body that is sent, checked: the same fields, in the same order, as the form shows before sending."""
    if kind not in KINDS:
        raise SupportInvalid("kind")
    message = (message or "").strip()
    if not MIN_MESSAGE <= len(message) <= MAX_MESSAGE:
        raise SupportInvalid("message")
    email = (email or "").strip()
    if email and (len(email) > MAX_EMAIL or not EMAIL.match(email)):
        raise SupportInvalid("email")
    if kind == "question" and not email:
        raise SupportInvalid("email")      # a question needs an address to answer to
    if not re.fullmatch(r"[a-z]{2}(-[A-Za-z]{2,4})?", language or ""):
        raise SupportInvalid("language")
    payload = {"kind": kind, "message": message}
    if email:
        payload["email"] = email
    payload["language"] = language
    if diagnostics:
        if not isinstance(diagnostics, dict) or any(k not in DIAGNOSTIC_KEYS for k in diagnostics):
            raise SupportInvalid("diagnostics")
        clean = {}
        for k in DIAGNOSTIC_KEYS:
            if k in diagnostics:
                v = diagnostics[k]
                if not isinstance(v, (str, int, float, bool)) or len(str(v)) > MAX_DIAGNOSTIC:
                    raise SupportInvalid("diagnostics")
                clean[k] = v
        payload["diagnostics"] = clean
    return payload


def wait_seconds(now: float = None) -> int:
    """Seconds until the next message may be sent from this PC (0: now). Reserves the slot when it is free."""
    now = time.monotonic() if now is None else now
    with _lock:
        left = MIN_SECONDS_BETWEEN - (now - _last_sent["at"]) if _last_sent["at"] else 0
        if left > 0:
            return int(left) + 1
        _last_sent["at"] = now
        return 0


def release_slot() -> None:
    """A message that could not be sent does not count."""
    with _lock:
        _last_sent["at"] = 0.0
