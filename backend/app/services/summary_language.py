"""The language a chat's summary is written in: that of the user. The headings, the rules and often the summary so far are
English, and small models went on in English in a Persian chat (qwen3:14b: 9 of 12 summaries). What is read last counts
most, so the request ends with a sentence in the user's own language. Arabic and Persian escaped."""

LAST_LINE = {
    "English": "Write every new line below the headings in English.",
    "German": "Schreib jede neue Zeile unter den Überschriften auf Deutsch.",
    "French": "Écris chaque nouvelle ligne sous les titres en français.",
    "Spanish": "Escribe cada línea nueva debajo de los títulos en español.",
    "Italian": "Scrivi ogni nuova riga sotto i titoli in italiano.",
    "Portuguese": "Escreva cada nova linha abaixo dos títulos em português.",
    "Russian": "Каждую новую строку под заголовками пишите по-русски.",
    "Hindi": "शीर्षकों के नीचे हर नई पंक्ति हिन्दी में लिखें।",
    "Indonesian": "Tulis setiap baris baru di bawah judul dalam bahasa Indonesia.",
    "Turkish": "Başlıkların altındaki her yeni satırı Türkçe yaz.",
    "Chinese": "标题下面的每一个新行都用中文写。",
    "Japanese": "見出しの下の新しい行はすべて日本語で書いてください。",
    "Arabic": ("\u0627\u0643\u062a\u0628 \u0643\u0644 \u0633\u0637\u0631 \u062c\u062f\u064a\u062f \u062a\u062d\u062a "
                "\u0627\u0644\u0639\u0646\u0627\u0648\u064a\u0646 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629."),
    "Persian": ("\u0647\u0645\u0647\u200c\u06cc \u062e\u0637\u200c\u0647\u0627\u06cc \u062c\u062f\u06cc\u062f \u0632\u06cc\u0631 "
                "\u0639\u0646\u0648\u0627\u0646\u200c\u0647\u0627 \u0631\u0627 \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u0628\u0646\u0648\u06cc\u0633."),
}


def wish(spoken) -> str:
    """The end of the request for a summary: the language of its lines (spoken: as language_detect names it, or None)."""
    if not spoken:
        return ""
    # not "translate the old lines too": qwen3:14b made "view" of binoculars in a Persian summary, three times of three
    last = LAST_LINE.get(spoken, "")
    return (f"\n\nWrite every new line below the headings in {spoken}. Copy a line of the summary so far as it is, do not translate it. "
            "Names of people and things stay as the user wrote them.") + (f"\n{last}" if last and spoken != "English" else "")
