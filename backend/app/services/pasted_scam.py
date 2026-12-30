"""A scam message pasted into the chat, and the question "Is this a scam?" (2.8.1).

Scam-SMS matrix of 2.8.1-beta.2 (Topol, qwen3:14b):

* A scam text pasted into the question (not a document of the workspace) got no red box in any language: the box came
  only from document_checks.findings over the retrieved documents. The phone numbers and links of the pasted text were
  taken out of the answer when the text itself had enough signs of a scam (scam_contacts.for_answer), so the box and the
  removed link did not go together. warnings() runs the same checks over the question, as over a document: a pasted
  text with several signs of a scam gets the red box, named "the message in your question" in the language of the
  answer, and its contacts are those scam_contacts removes. A question without such a text gets nothing, so a question
  about something else never gets the box.
* A genuine DHL notice (a real tracking number, a delivery window, "nothing to do", the official app, no link) was
  judged genuine under a neutral question, but "Ist diese SMS ein Betrug?" got "wahrscheinlich Betrug": the question's
  wording decided. JUDGE_NOTE tells the model, for every question whether something is genuine or a scam, to decide
  from the message's own signs and never from the wording of the question.

Arabic and Persian script as escapes (scripts/check-languages.py).
"""
from typing import Dict, List, Optional

from app.services import document_checks as dc
from app.services.locale_rules import compiled

SCAM_QUESTION = compiled("scam_question")

# the name of the pasted text in the red box ("{file} shows several typical signs of a scam")
LABELS: Dict[str, str] = {
    "en": "The message in your question",
    "de": "Die Nachricht in Ihrer Frage",
    "fr": "Le message de votre question",
    "es": "El mensaje de su pregunta",
    "it": "Il messaggio della sua domanda",
    "pt": "A mensagem da sua pergunta",
    "ru": "Сообщение из вашего вопроса",
    "uk": "Повідомлення з вашого запитання",
    "hi": "आपके सवाल में दिया गया संदेश",
    "id": "Pesan dalam pertanyaan Anda",
    "tr": "Sorunuzdaki mesaj",
    "ar": "\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0648\u0627\u0631\u062f\u0629 \u0641\u064a \u0633\u0624\u0627\u0644\u0643",
    "fa": "\u067e\u06cc\u0627\u0645 \u062f\u0627\u062e\u0644 \u067e\u0631\u0633\u0634 \u0634\u0645\u0627",
    "zh": "您问题中的消息",
    "ja": "ご質問内のメッセージ",
}

JUDGE_NOTE = (
    "\nJUDGING A MESSAGE: the user asks whether a message or letter is genuine or a scam. Decide from the message's own "
    "signs and the facts in the documents only: who sends it, whether a link leads to the sender's own website, what it "
    "asks for (a payment, a fee, a code, a login, details to enter), deadlines of hours, threats. Never decide from the "
    "wording of the question: \"Is this a scam?\" is a question, not a hint, and does not make a message more "
    "suspicious. A message without such signs (a known sender, a real tracking or reference number, nothing to pay, "
    "enter or click, the sender's own app) is most likely genuine: say so plainly and name what makes it look genuine.\n")


def warnings(message: str, code: Optional[str] = None) -> List[Dict]:
    """The red box for a scam text pasted into the question: the scam_signs finding of document_checks over the
    question, named in the language of the answer (code), with "pasted": True. [] for every other question."""
    if not (message or "").strip():
        return []
    label = LABELS.get((code or "en").lower().split("-")[0], LABELS["en"])
    return [{**f, "pasted": True} for f in dc.findings([{"file": label, "text": message}]) if f.get("kind") == "scam_signs"]


def pasted(message: str) -> bool:
    """The question carries a message of its own: a question line and below it a text of some length ("Ist diese SMS
    ein Betrug?" and the SMS). "Which SMS is a scam?" then means that message, not the letters the inbox marks as scams
    (the box named the workspace's scam SMS above the answer about a pasted genuine DHL notice)."""
    lines = [line for line in (message or "").splitlines() if line.strip()]
    return len(lines) >= 2 and sum(len(line.strip()) for line in lines[1:]) >= 60


def judge_note(message: str) -> str:
    """JUDGE_NOTE for a question whether something is genuine or a scam, else ""."""
    return JUDGE_NOTE if SCAM_QUESTION.search(message or "") else ""
