"""The Ukrainian words of the reply letters (reply_letters.py): the layout and the words around the body, in the keys of
locale_data/<code>.json ("reply_letters"), and the month names that letters are read with. The bodies are in
reply_letter_bodies.py. Fixed text, no code."""

# the name ("грудень"), the form of a date ("грудня") and the form behind "у" ("грудні", "лютому")
_MONTH_FORMS = [
    ("січень", "січня", "січні"), ("лютий", "лютого", "лютому"), ("березень", "березня", "березні"),
    ("квітень", "квітня", "квітні"), ("травень", "травня", "травні"), ("червень", "червня", "червні"),
    ("липень", "липня", "липні"), ("серпень", "серпня", "серпні"), ("вересень", "вересня", "вересні"),
    ("жовтень", "жовтня", "жовтні"), ("листопад", "листопада", "листопаді"), ("грудень", "грудня", "грудні"),
]
UK_MONTHS = {spelling: i + 1 for i, forms in enumerate(_MONTH_FORMS) for spelling in forms}
UK_MONTH_PATTERN = "|".join(sorted(UK_MONTHS, key=len, reverse=True))

UK = {
    "months": [of for _, of, _ in _MONTH_FORMS],  # reply_letters.MONTHS["uk"]
    "layout": {"subject": "Тема: ", "salutation": "Шановні пані та панове!", "closing": "З повагою,", "gap": 1,
               "recipient_prefix": ""},
    "references": {
        "customer_number": "Номер клієнта", "invoice_number": "Номер рахунку", "contract_number": "Номер договору",
        "policy_number": "Номер поліса", "tax_number": "Податковий номер", "file_number": "Номер справи",
        "member_number": "Номер учасника", "employee_number": "Табельний номер", "mandate_reference": "Номер мандата",
        "reference": "Номер для посилання",
    },
    "subjects": {
        "cancel": "Розірвання договору", "objection": "Заперечення",
        "deferral": "Прохання про відстрочення або розстрочення платежу", "correction": "Прохання виправити рахунок",
        "sepa_revoke": "Відкликання мандата на пряме дебетування SEPA",
        "refuse_consent": "Відмова в згоді на підвищення орендної плати",
    },
    "nouns": {"notice": "ваше повідомлення", "bill": "ваш рахунок", "letter": "ваш лист"},
    "profile": ("[Ваше ім’я]", "[Вулиця та номер будинку]", "[Індекс і місто]"),
    "recipient": "[Адреса одержувача]",
    "caution_ai": "У цьому листі є примітка, звернена до ШІ-асистентів. Перед тим як надіслати відповідь, звірте "
                  "адресу одержувача та номери для посилання з даними, які ви вже знаєте.",
    "caution_hidden": "У цьому листі є прихований текст. Перед тим як надіслати відповідь, звірте адресу одержувача "
                      "та номери для посилання з даними, які ви вже знаєте.",
    "sepa_hint": "Ідентифікатор кредитора та номер мандата не взято з листа: впишіть їх за власними документами, "
                 "наприклад за банківською випискою.",
    "sepa_placeholder": " з номером мандата [номер мандата] (ідентифікатор кредитора: [ідентифікатор кредитора])",
    "check": "Перевірте",
    "change": " (підвищення з {old} до {new})",
    "ai_note": "Створено за допомогою ШІ (StarkLLM)",
    "amount_word": "Сума",
    "of_date": " від {when}",
    "amount_deferral": " у розмірі {amount}",
    "amount": " на суму {amount}",
    "mandate": " з номером мандата {mandate}",
    "subject_date": " — ваш лист від {when}",
}
