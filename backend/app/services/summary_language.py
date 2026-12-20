"""The language a chat's summary is written in: that of the user. The headings, the rules and often the summary so far are
English, and small models went on in English in a Persian chat (qwen3:14b: 9 of 12 summaries). What is read last counts
most, so the request ends with a sentence in the user's own language. Arabic and Persian escaped."""

LAST_LINE = {
    "English": "Write every line below the headings in English.",
    "German": "Schreib jede Zeile unter den Überschriften auf Deutsch.",
    "French": "Écris chaque ligne sous les titres en français.",
    "Spanish": "Escribe cada línea debajo de los títulos en español.",
    "Italian": "Scrivi ogni riga sotto i titoli in italiano.",
    "Turkish": "Başlıkların altındaki her satırı Türkçe yaz.",
    "Chinese": "标题下面的每一行都用中文写。",
    "Japanese": "見出しの下の行はすべて日本語で書いてください。",
    "Arabic": ("\u0627\u0643\u062a\u0628 \u0643\u0644 \u0633\u0637\u0631 \u062a\u062d\u062a "
                "\u0627\u0644\u0639\u0646\u0627\u0648\u064a\u0646 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629."),
    "Persian": ("\u0647\u0645\u0647\u200c\u06cc \u062e\u0637\u200c\u0647\u0627\u06cc \u0632\u06cc\u0631 "
                "\u0639\u0646\u0648\u0627\u0646\u200c\u0647\u0627 \u0631\u0627 \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u0628\u0646\u0648\u06cc\u0633."),
}


def wish(spoken) -> str:
    """The end of the request for a summary: the language of its lines (spoken: as language_detect names it, or None)."""
    if not spoken:
        return ""
    old = "" if spoken == "English" else f" Lines of the summary so far in another language: write them in {spoken} too."
    last = LAST_LINE.get(spoken, "")
    return f"\n\nWrite every line below the headings in {spoken}.{old}" + (f"\n{last}" if last and spoken != "English" else "")
