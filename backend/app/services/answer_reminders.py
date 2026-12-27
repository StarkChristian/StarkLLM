"""The last line a model reads before it answers, for languages that need no more than "answer in <language>"
(api/chat.py, when the user wished no other language; the longer ones are chat_pipeline/answer_text.NATIVE_REMINDERS)."""

SHORT_REMINDERS = {
    "German": "Antworten Sie auf Deutsch.", "Spanish": "Responda en español.", "French": "Répondez en français.",
    "Italian": "Rispondere in italiano.", "Turkish": "Türkçe yanıt verin.", "Portuguese": "Responda em português.", "Indonesian": "Jawab dalam bahasa Indonesia.",
    "Dutch": "Antwoord in het Nederlands.", "Polish": "Proszę odpowiedzieć po polsku.", "Russian": "Ответьте по-русски.",
}
