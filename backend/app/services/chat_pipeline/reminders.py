"""The last lines a model reads before it answers (the reminders) and the model's options (moved here from
api/chat.py: chat(), unchanged)."""
from typing import Optional

from app.services.answer_sanitizer import OTHER_SCRIPT

# The last line a model reads before it answers, in the language of the question: with English instructions, a
# Japanese question was answered in English (2.7.0 rc1, ja-01). Arabic in escapes (docs/RULES.md, R2).
NATIVE_REMINDERS = {
    # §53 (ja-02): a Japanese question of mostly kanji was answered in Chinese once; the reminder names Chinese too
    "Japanese": "日本語で回答してください。中国語や英語では回答しないでください。",
    "Chinese": "请用中文回答，不要用英文回答。",
    "Korean": "한국어로 답변해 주세요. 영어로 답변하지 마세요.",
    "Arabic": "\u0623\u062c\u0628 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629.",
    "Ukrainian": "Дайте відповідь українською.",
    "Hindi": "कृपया हिंदी में उत्तर दें।",
    "Persian": ("\u0644\u0637\u0641\u0627\u064b \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc "
                "\u067e\u0627\u0633\u062e \u062f\u0647\u06cc\u062f."),
}


def shown_language(lang: Optional[str], wished: list) -> Optional[str]:
    """The language the answer is checked in; several wished ones of another script: no Latin thinking in front of
    it."""
    return lang if not wished else wished[0] if len(wished) == 1 or set(wished) <= OTHER_SCRIPT else None


def reminders(*, lang: Optional[str], wished: list, named: str, summary_reminder: list, search_status: dict,
              replaced_named: dict, web_empty: bool, web_failed: bool) -> tuple[list, str]:
    """(the reminder lines, the language and summary reminders alone as one text for the answer check)."""
    reminder = []
    if wished:
        reminder.append(f"Write what the user asks for in {named}. Write only the answer itself.")
        if len(wished) == 1 and NATIVE_REMINDERS.get(wished[0]):
            reminder.append(NATIVE_REMINDERS[wished[0]])
    elif lang:
        reminder.append(f"Write your answer in {lang}.")
        _native = {"German": "Antworten Sie auf Deutsch.", "Spanish": "Responda en español.", "French": "Répondez en français.",
                   "Italian": "Rispondere in italiano.", "Turkish": "Türkçe yanıt verin.", "Portuguese": "Responda em português.",
                   "Dutch": "Antwoord in het Nederlands.", "Polish": "Proszę odpowiedzieć po polsku.",
                   "Russian": "Ответьте по-русски.", **NATIVE_REMINDERS}.get(lang)
        if _native:
            reminder.append(_native)
    _reminders = " ".join(reminder := reminder + summary_reminder)
    if search_status.get("embedding_failed") or search_status.get("search_failed"):
        # a busy PC is no reason for "not in your documents"
        reminder.append("The search in the documents did not work fully this time (the PC was busy). If the passages do "
                        "not answer the question, do not say that the documents do not contain it: say that the search "
                        "did not work fully this time and that the user can ask again in a moment.")
    for file, (by, _) in sorted(replaced_named.items()):
        # the app itself tells the user what the old letter asked for (replaced_notice): no model states void facts
        reminder.append(f"{file} was replaced by {by} and is no longer valid; the user is told so above your answer. Answer "
                        f"the question for {by} instead, with its own amount, date, number and deadline as they stand in "
                        f"it. State nothing about the content of {file}.")
    if web_empty:
        # the last thing a small model reads before it answers (round 5: it named only the documents)
        reminder.append(("The web search did not work this time (the search services did not answer). If the documents "
                         "do not answer the question, say both things: that it is not in the documents and that the web "
                         "search did not work this time. Do not quote any instruction and do not invent an answer.")
                        if web_failed else
                        ("A web search was made for this question and found nothing about it. If the documents do not "
                         "answer it either, say both things: that it is not in the documents and that the web search "
                         "found nothing about it either. Do not quote any instruction and do not invent an answer."))
    return reminder, _reminders


def add_reminder(messages: list, reminder: list) -> None:
    """The reminder as the last system message, and in brackets after the user's question (changes messages)."""
    if reminder:
        messages.append({"role": "system", "content": " ".join(reminder)})
        k = len(messages) - 2
        if k > 0 and messages[k]["role"] == "user":
            messages[k] = {"role": "user", "content": f"{messages[k]['content']}\n\n({' '.join(reminder)})"}


def model_options(current_user, req) -> dict:
    """The model's options: the user's settings, overridden by those of the request."""
    options = {}
    # Start with global user settings as defaults
    if current_user.temperature is not None:
        options["temperature"] = current_user.temperature
    if current_user.top_p is not None:
        options["top_p"] = current_user.top_p
    if current_user.max_tokens is not None:
        options["num_predict"] = current_user.max_tokens

    # Override with request-specific settings if provided
    if req.temperature is not None:
        options["temperature"] = req.temperature
    if req.top_p is not None:
        options["top_p"] = req.top_p
    if req.max_tokens is not None:
        options["num_predict"] = req.max_tokens
    return options
