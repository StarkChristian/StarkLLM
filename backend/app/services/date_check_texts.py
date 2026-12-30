"""The correction lines of date_check.py in every language of the app: moved out of date_check.py to keep it within
its size budget (scripts/check-architecture.py). Arabic script in escapes (docs/RULES.md, R2)."""

# Ukrainian: the weekday and the missing-date correction (date_check.WEEKDAY_TEXTS, MISSING_TEXTS)
UK_WEEKDAY = "**Виправлення:** {date} — це {weekday}."
UK_MISSING = "**Виправлення:** дати «{date}» не існує; кількість днів у місяці {month}: {days}."
# (the notice period of the documents, a period of the question)
TEXTS = {
    "en": ("**Correction:** by the dates in your documents, the notice period ends on {date}.",
           "**Correction:** counted on the calendar, this period ends on {date}."),
    "de": ("**Korrektur:** Nach den Daten in Ihren Dokumenten endet die Kündigungsfrist am {date}.",
           "**Korrektur:** Nach dem Kalender gezählt endet diese Frist am {date}."),
    "fr": ("**Correction :** d'après les dates de vos documents, le préavis prend fin le {date}.",
           "**Correction :** compté sur le calendrier, ce délai prend fin le {date}."),
    "es": ("**Corrección:** según las fechas de sus documentos, el plazo de preaviso termina el {date}.",
           "**Corrección:** contado en el calendario, este plazo termina el {date}."),
    "it": ("**Correzione:** in base alle date dei suoi documenti, il periodo di preavviso termina {date}.",
           "**Correzione:** contato sul calendario, questo periodo termina {date}."),
    "pt": ("**Correção:** de acordo com as datas dos seus documentos, o último dia do prazo de aviso prévio é {date}.",
           "**Correção:** contado no calendário, o último dia deste prazo é {date}."),
    # the Russian date ends in "г.": the line has no full stop of its own
    "ru": ("**Исправление:** по датам в ваших документах последний день срока уведомления о расторжении — {date}",
           "**Исправление:** если считать по календарю, последний день этого срока — {date}"),
    "uk": ("**Виправлення:** за датами у ваших документах останній день строку повідомлення про розірвання — {date}.",
           "**Виправлення:** якщо рахувати за календарем, останній день цього строку — {date}."),
    "hi": ("**सुधार:** आपके दस्तावेज़ों की तारीख़ों के अनुसार नोटिस अवधि का आख़िरी दिन {date} है।",
           "**सुधार:** कैलेंडर के हिसाब से गिनने पर इस अवधि का आख़िरी दिन {date} है।"),
    "id": ("**Koreksi:** menurut tanggal dalam dokumen Anda, hari terakhir masa pemberitahuan pengakhiran adalah {date}.",
           "**Koreksi:** dihitung menurut kalender, hari terakhir jangka waktu ini adalah {date}."),
    "tr": ("**Düzeltme:** Belgelerinizdeki tarihlere göre bildirim süresi {date} tarihinde sona erer.",
           "**Düzeltme:** Takvime göre sayıldığında bu süre {date} tarihinde sona erer."),
    "ar": ("**\u062a\u0635\u062d\u064a\u062d:** \u0648\u0641\u0642\u064b\u0627 \u0644\u0644\u062a\u0648\u0627\u0631\u064a\u062e "
           "\u0627\u0644\u0648\u0627\u0631\u062f\u0629 \u0641\u064a \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643\u060c "
           "\u062a\u0646\u062a\u0647\u064a \u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0641\u064a {date}.",
           "**\u062a\u0635\u062d\u064a\u062d:** \u0628\u0627\u0644\u0639\u062f\u0651 \u0639\u0644\u0649 "
           "\u0627\u0644\u062a\u0642\u0648\u064a\u0645\u060c \u062a\u0646\u062a\u0647\u064a \u0647\u0630\u0647 "
           "\u0627\u0644\u0645\u062f\u0629 \u0641\u064a {date}."),
    "fa": ("**\u0627\u0635\u0644\u0627\u062d:** \u0628\u0631 \u0627\u0633\u0627\u0633 \u062a\u0627\u0631\u06cc\u062e‌"
           "\u0647\u0627\u06cc \u0627\u0633\u0646\u0627\u062f \u0634\u0645\u0627\u060c \u0645\u0647\u0644\u062a "
           "\u067e\u06cc\u0634‌\u0622\u06af\u0647\u06cc \u062f\u0631 {date} \u0628\u0647 \u067e\u0627\u06cc\u0627\u0646 "
           "\u0645\u06cc‌\u0631\u0633\u062f.",
           "**\u0627\u0635\u0644\u0627\u062d:** \u0628\u0627 \u0634\u0645\u0627\u0631\u0634 \u062f\u0631 \u062a\u0642\u0648\u06cc\u0645\u060c "
           "\u0627\u06cc\u0646 \u0645\u0647\u0644\u062a \u062f\u0631 {date} \u0628\u0647 \u067e\u0627\u06cc\u0627\u0646 "
           "\u0645\u06cc‌\u0631\u0633\u062f."),
    "zh": ("**更正：**根据您文件中的日期，通知期于{date}结束。",
           "**更正：**按日历计算，该期限于{date}结束。"),
    "ja": ("**訂正：**文書の日付によると、解約予告期間は{date}に終了します。",
           "**訂正：**暦どおりに数えると、この期間は{date}に終了します。"),
}

# a period counted from the letter's date (letter_periods.py, #589) when the answer names no end day for it
LETTER_TEXTS = {
    "en": "**Note:** counted on the calendar from the date of the letter, this period ends on {date}.",
    "de": "**Hinweis:** Ab dem Datum des Schreibens nach dem Kalender gezählt, endet diese Frist am {date}.",
    "fr": "**Remarque :** compté sur le calendrier à partir de la date de la lettre, ce délai prend fin le {date}.",
    "es": "**Nota:** contado en el calendario desde la fecha de la carta, este plazo termina el {date}.",
    "it": "**Nota:** contato sul calendario dalla data della lettera, questo termine scade {date}.",
    "pt": "**Observação:** contado no calendário a partir da data da carta, o último dia deste prazo é {date}.",
    "ru": "**Примечание:** если считать по календарю от даты письма, последний день этого срока — {date}",
    "uk": "**Примітка:** якщо рахувати за календарем від дати листа, останній день цього строку — {date}.",
    "hi": "**ध्यान दें:** पत्र की तारीख़ से कैलेंडर के हिसाब से गिनने पर इस अवधि का आख़िरी दिन {date} है।",
    "id": "**Catatan:** dihitung menurut kalender sejak tanggal surat, hari terakhir jangka waktu ini adalah {date}.",
    "tr": "**Not:** Mektubun tarihinden itibaren takvime göre sayıldığında bu süre {date} tarihinde sona erer.",
    "ar": "**\u0645\u0644\u0627\u062d\u0638\u0629:** \u0628\u0627\u0644\u0639\u062f\u0651 \u0639\u0644\u0649 \u0627\u0644\u062a\u0642\u0648\u064a\u0645 \u0645\u0646 \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u062e\u0637\u0627\u0628\u060c \u062a\u0646\u062a\u0647\u064a \u0647\u0630\u0647 \u0627\u0644\u0645\u062f\u0629 \u0641\u064a {date}.",
    "fa": "**\u062a\u0648\u062c\u0647:** \u0628\u0627 \u0634\u0645\u0627\u0631\u0634 \u062f\u0631 \u062a\u0642\u0648\u06cc\u0645 \u0627\u0632 \u062a\u0627\u0631\u06cc\u062e \u0646\u0627\u0645\u0647\u060c \u0627\u06cc\u0646 \u0645\u0647\u0644\u062a \u062f\u0631 {date} \u0628\u0647 \u067e\u0627\u06cc\u0627\u0646 \u0645\u06cc\u200c\u0631\u0633\u062f.",
    "zh": "**提示：**按日历从信函日期起计算，该期限于{date}结束。",
    "ja": "**注記：**書面の日付から暦どおりに数えると、この期間は{date}に終了します。",
}
