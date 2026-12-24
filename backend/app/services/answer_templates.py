"""Short answer shapes per kind of question (harness idea J, 23 Dec 2026).

Small local models ramble, leave out the amount, or bury the deadline. For a question about the user's letters of one
of these kinds the prompt gets a short guide to the points of the answer and their order, with the point names in the
language of the answer (simple words):

    deadline    date with weekday, days left, what happens after it, what to do now
    amount      amount as written, what for, by when, how to pay
    summary     who sent it, what it is about, important amounts and dates, what you must do
    what_to_do  who wrote, what they want, how much, by when, what you can do
    scam        warning signs, how to check with the real sender, what not to do

It is a guide, not a form: a point the passages do not answer is left out, never made up. The kinds are found with
the tests the app already has (whole_question, scam_premise, the scam_question rule, notice_question, pasted_details,
pay_amount)
and one more for "what does this letter want / what do I have to do". The guide is put at the end of the last words
before the answer after the prompt was fitted to the window, and only when it fits: it never takes the place of a
passage. On only with STARKLLM_ANSWER_TEMPLATES=on (off until measured).
"""
import os
import re
from typing import List, Optional

KINDS = ("scam", "summary", "what_to_do", "deadline", "amount")

# short on purpose: the guide is part of the reminder, which stands twice in the prompt and takes room from the passages
FRAME = "ANSWER SHAPE (a guide; skip a point the letters do not answer, invent nothing):"
SCAM_FRAME = " Never call the message safe or genuine."

# the point names, per language and kind
SHAPES = {
    "en": {
        "deadline": ["Date (with weekday)", "Days left", "What happens after this date", "What to do now"],
        "amount": ["Amount (as written in the letter, with currency)", "What it is for", "By when", "How to pay (account, reference)"],
        "summary": ["Who sent it", "What it is about", "Important amounts and dates", "What you must do"],
        "what_to_do": ["Who wrote", "What they want", "How much (if it is money)", "By when", "What you can do"],
        "scam": ["Warning signs found in the message",
                 "How to check: contact the real sender with a number or address you find yourself, not the one in the message",
                 "What not to do now"],
    },
    "de": {
        "deadline": ["Datum (mit Wochentag)", "Wie viele Tage noch", "Was danach passiert", "Was jetzt zu tun ist"],
        "amount": ["Betrag (wie im Brief, mit Währung)", "Wofür", "Bis wann", "Wie zahlen (Konto, Verwendungszweck)"],
        "summary": ["Wer schreibt", "Worum es geht", "Wichtige Beträge und Daten", "Was Sie tun müssen"],
        "what_to_do": ["Wer schreibt", "Was verlangt wird", "Wie viel (wenn es um Geld geht)", "Bis wann", "Was Sie tun können"],
        "scam": ["Warnzeichen in der Nachricht",
                 "So prüfen Sie es: den echten Absender über eine Nummer oder Adresse kontaktieren, die Sie selbst finden, nicht die aus der Nachricht",
                 "Was Sie jetzt nicht tun sollten"],
    },
    "es": {
        "deadline": ["Fecha (con día de la semana)", "Días que quedan", "Qué pasa después de esa fecha", "Qué hacer ahora"],
        "amount": ["Importe (como en la carta, con moneda)", "Para qué es", "Hasta cuándo", "Cómo pagar (cuenta, referencia)"],
        "summary": ["Quién la envía", "De qué trata", "Importes y fechas importantes", "Qué tiene que hacer"],
        "what_to_do": ["Quién escribe", "Qué piden", "Cuánto (si es dinero)", "Hasta cuándo", "Qué puede hacer"],
        "scam": ["Señales de alarma en el mensaje",
                 "Cómo comprobarlo: contacte al remitente real con un número o dirección que busque usted, no el del mensaje",
                 "Qué no hacer ahora"],
    },
    "fr": {
        "deadline": ["Date (avec le jour de la semaine)", "Jours restants", "Ce qui se passe après cette date", "Que faire maintenant"],
        "amount": ["Montant (comme dans la lettre, avec la devise)", "Pour quoi", "Jusqu'à quand", "Comment payer (compte, référence)"],
        "summary": ["Qui écrit", "De quoi il s'agit", "Montants et dates importants", "Ce que vous devez faire"],
        "what_to_do": ["Qui écrit", "Ce qui est demandé", "Combien (s'il s'agit d'argent)", "Jusqu'à quand", "Ce que vous pouvez faire"],
        "scam": ["Signes d'alerte dans le message",
                 "Comment vérifier : contactez le vrai expéditeur avec un numéro ou une adresse que vous trouvez vous-même, pas ceux du message",
                 "Ce qu'il ne faut pas faire maintenant"],
    },
    "it": {
        "deadline": ["Data (con giorno della settimana)", "Giorni rimasti", "Cosa succede dopo questa data", "Cosa fare ora"],
        "amount": ["Importo (come nella lettera, con valuta)", "Per cosa", "Entro quando", "Come pagare (conto, causale)"],
        "summary": ["Chi scrive", "Di cosa si tratta", "Importi e date importanti", "Cosa deve fare"],
        "what_to_do": ["Chi scrive", "Cosa chiedono", "Quanto (se si tratta di soldi)", "Entro quando", "Cosa può fare"],
        "scam": ["Segnali di allarme nel messaggio",
                 "Come controllare: contatti il vero mittente con un numero o un indirizzo che trova da solo, non quello del messaggio",
                 "Cosa non fare ora"],
    },
    "tr": {
        "deadline": ["Tarih (haftanın günüyle)", "Kalan gün", "Bu tarihten sonra ne olur", "Şimdi ne yapmalı"],
        "amount": ["Tutar (mektuptaki gibi, para birimiyle)", "Ne için", "Ne zamana kadar", "Nasıl ödenir (hesap, referans)"],
        "summary": ["Kim gönderdi", "Ne hakkında", "Önemli tutarlar ve tarihler", "Ne yapmanız gerekiyor"],
        "what_to_do": ["Kim yazdı", "Ne istiyorlar", "Ne kadar (para ise)", "Ne zamana kadar", "Neler yapabilirsiniz"],
        "scam": ["Mesajdaki uyarı işaretleri",
                 "Nasıl kontrol edilir: gerçek gönderene mesajdaki değil, kendi bulduğunuz bir numara veya adresle ulaşın",
                 "Şimdi ne yapmamalı"],
    },
    "zh": {
        "deadline": ["日期（含星期几）", "还剩几天", "过了这个日期会怎样", "现在该做什么"],
        "amount": ["金额（按信中写法，带币种）", "用途", "截止日期", "怎么付（账户、参考号）"],
        "summary": ["谁寄来的", "关于什么", "重要的金额和日期", "您需要做什么"],
        "what_to_do": ["谁写的", "要求什么", "多少钱（如涉及金钱）", "截止日期", "您可以怎么做"],
        "scam": ["消息中的警示迹象", "如何核实：用您自己查到的电话或地址联系真正的发件方，不要用消息里的", "现在不要做什么"],
    },
    "ja": {
        "deadline": ["日付（曜日つき）", "残りの日数", "この日を過ぎるとどうなるか", "今すること"],
        "amount": ["金額（手紙のとおり、通貨つき）", "何の支払いか", "いつまでに", "支払い方法（口座、参照番号）"],
        "summary": ["差出人", "何についてか", "大事な金額と日付", "あなたがすること"],
        "what_to_do": ["差出人", "求められていること", "金額（お金の場合）", "いつまでに", "できること"],
        "scam": ["メッセージの中の危険なサイン", "確かめ方：メッセージにある連絡先ではなく、自分で調べた番号や住所で本当の送り主に連絡する", "今してはいけないこと"],
    },
    "ar": {
        "deadline": ["\u0627\u0644\u062a\u0627\u0631\u064a\u062e (\u0645\u0639 \u0627\u0644\u064a\u0648\u0645)", "\u0627\u0644\u0623\u064a\u0627\u0645 \u0627\u0644\u0645\u062a\u0628\u0642\u064a\u0629", "\u0645\u0627\u0630\u0627 \u064a\u062d\u062f\u062b \u0628\u0639\u062f \u0647\u0630\u0627 \u0627\u0644\u062a\u0627\u0631\u064a\u062e", "\u0645\u0627 \u064a\u062c\u0628 \u0641\u0639\u0644\u0647 \u0627\u0644\u0622\u0646"],
        "amount": ["\u0627\u0644\u0645\u0628\u0644\u063a (\u0643\u0645\u0627 \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0644\u0629\u060c \u0645\u0639 \u0627\u0644\u0639\u0645\u0644\u0629)", "\u0645\u0642\u0627\u0628\u0644 \u0645\u0627\u0630\u0627", "\u062d\u062a\u0649 \u0645\u062a\u0649", "\u0637\u0631\u064a\u0642\u0629 \u0627\u0644\u062f\u0641\u0639 (\u0627\u0644\u062d\u0633\u0627\u0628\u060c \u0627\u0644\u0645\u0631\u062c\u0639)"],
        "summary": ["\u0645\u0646 \u0627\u0644\u0645\u0631\u0633\u0644", "\u0639\u0646 \u0645\u0627\u0630\u0627", "\u0627\u0644\u0645\u0628\u0627\u0644\u063a \u0648\u0627\u0644\u062a\u0648\u0627\u0631\u064a\u062e \u0627\u0644\u0645\u0647\u0645\u0629", "\u0645\u0627 \u0639\u0644\u064a\u0643 \u0641\u0639\u0644\u0647"],
        "what_to_do": ["\u0645\u0646 \u0643\u062a\u0628", "\u0645\u0627\u0630\u0627 \u064a\u0637\u0644\u0628\u0648\u0646", "\u0643\u0645 (\u0625\u0646 \u0643\u0627\u0646 \u0645\u0627\u0644\u064b\u0627)", "\u062d\u062a\u0649 \u0645\u062a\u0649", "\u0645\u0627 \u064a\u0645\u0643\u0646\u0643 \u0641\u0639\u0644\u0647"],
        "scam": ["\u0639\u0644\u0627\u0645\u0627\u062a \u0627\u0644\u062a\u062d\u0630\u064a\u0631 \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0644\u0629",
                 "\u0643\u064a\u0641 \u062a\u062a\u062d\u0642\u0642: \u062a\u0648\u0627\u0635\u0644 \u0645\u0639 \u0627\u0644\u0645\u0631\u0633\u0644 \u0627\u0644\u062d\u0642\u064a\u0642\u064a \u0628\u0631\u0642\u0645 \u0623\u0648 \u0639\u0646\u0648\u0627\u0646 \u062a\u062c\u062f\u0647 \u0628\u0646\u0641\u0633\u0643\u060c \u0644\u0627 \u0627\u0644\u0645\u0648\u062c\u0648\u062f \u0641\u064a \u0627\u0644\u0631\u0633\u0627\u0644\u0629",
                 "\u0645\u0627 \u064a\u062c\u0628 \u0623\u0644\u0627 \u062a\u0641\u0639\u0644\u0647 \u0627\u0644\u0622\u0646"],
    },
    "fa": {
        "deadline": ["\u062a\u0627\u0631\u06cc\u062e (\u0628\u0627 \u0631\u0648\u0632 \u0647\u0641\u062a\u0647)", "\u0686\u0646\u062f \u0631\u0648\u0632 \u0645\u0627\u0646\u062f\u0647", "\u0628\u0639\u062f \u0627\u0632 \u0627\u06cc\u0646 \u062a\u0627\u0631\u06cc\u062e \u0686\u0647 \u0645\u06cc\u200c\u0634\u0648\u062f", "\u0627\u0644\u0627\u0646 \u0686\u0647 \u0628\u0627\u06cc\u062f \u06a9\u0631\u062f"],
        "amount": ["\u0645\u0628\u0644\u063a (\u0647\u0645\u0627\u0646\u200c\u0637\u0648\u0631 \u06a9\u0647 \u062f\u0631 \u0646\u0627\u0645\u0647 \u0622\u0645\u062f\u0647\u060c \u0628\u0627 \u0648\u0627\u062d\u062f \u067e\u0648\u0644)", "\u0628\u0631\u0627\u06cc \u0686\u0647", "\u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc", "\u0686\u0637\u0648\u0631 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f (\u062d\u0633\u0627\u0628\u060c \u0634\u0645\u0627\u0631\u0647 \u0645\u0631\u062c\u0639)"],
        "summary": ["\u0641\u0631\u0633\u062a\u0646\u062f\u0647 \u06a9\u06cc\u0633\u062a", "\u062f\u0631\u0628\u0627\u0631\u0647 \u0686\u06cc\u0633\u062a", "\u0645\u0628\u0644\u063a\u200c\u0647\u0627 \u0648 \u062a\u0627\u0631\u06cc\u062e\u200c\u0647\u0627\u06cc \u0645\u0647\u0645", "\u0686\u0647 \u06a9\u0627\u0631\u06cc \u0628\u0627\u06cc\u062f \u0628\u06a9\u0646\u06cc\u062f"],
        "what_to_do": ["\u0686\u0647 \u06a9\u0633\u06cc \u0646\u0648\u0634\u062a\u0647", "\u0686\u0647 \u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0646\u062f", "\u0686\u0642\u062f\u0631 (\u0627\u06af\u0631 \u067e\u0648\u0644 \u0627\u0633\u062a)", "\u062a\u0627 \u06a9\u06cc", "\u0686\u0647 \u06a9\u0627\u0631\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0628\u06a9\u0646\u06cc\u062f"],
        "scam": ["\u0646\u0634\u0627\u0646\u0647\u200c\u0647\u0627\u06cc \u0647\u0634\u062f\u0627\u0631 \u062f\u0631 \u067e\u06cc\u0627\u0645",
                 "\u0686\u0637\u0648\u0631 \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f: \u0628\u0627 \u0634\u0645\u0627\u0631\u0647 \u06cc\u0627 \u0622\u062f\u0631\u0633\u06cc \u06a9\u0647 \u062e\u0648\u062f\u062a\u0627\u0646 \u067e\u06cc\u062f\u0627 \u0645\u06cc\u200c\u06a9\u0646\u06cc\u062f \u0628\u0627 \u0641\u0631\u0633\u062a\u0646\u062f\u0647 \u0648\u0627\u0642\u0639\u06cc \u062a\u0645\u0627\u0633 \u0628\u06af\u06cc\u0631\u06cc\u062f\u060c \u0646\u0647 \u0628\u0627 \u0622\u0646\u0686\u0647 \u062f\u0631 \u067e\u06cc\u0627\u0645 \u0627\u0633\u062a",
                 "\u0627\u0644\u0627\u0646 \u0686\u0647 \u06a9\u0627\u0631\u06cc \u0646\u06a9\u0646\u06cc\u062f"],
    },
    "pt": {
        "deadline": ["Data (com o dia da semana)", "Dias que faltam", "O que acontece depois desta data", "O que fazer agora"],
        "amount": ["Valor (como na carta, com a moeda)", "Para que é", "Até quando", "Como pagar (conta, referência)"],
        "summary": ["Quem enviou", "Do que se trata", "Valores e datas importantes", "O que você precisa fazer"],
        "what_to_do": ["Quem escreveu", "O que pedem", "Quanto (se for dinheiro)", "Até quando", "O que você pode fazer"],
        "scam": ["Sinais de alerta na mensagem",
                 "Como verificar: fale com o remetente verdadeiro por um número ou endereço que você mesmo encontrar, não o da mensagem",
                 "O que não fazer agora"],
    },
}

# "What does this letter want from me?", "What do I have to do?": the one kind the app had no test for yet
WHAT_TO_DO = re.compile(
    r"\bwhat (?:does|do) (?:it|this|that|the|they)\b[^?.]{0,30}\bwants?\b|\bwhat do they want\b|"
    r"\bwhat (?:do|must|should|shall) i (?:have to |need to )?do\b|"
    r"\bwas (?:will|wollen|möchte|möchten|verlangt|verlangen)\b|\bwas (?:muss|soll|sollte) ich\b[^?.]{0,20}\btun\b|\bwas ist (?:jetzt )?zu tun\b|"
    r"\bqu[ée] (?:me )?(?:quiere|quieren|pide|piden)\b|\bqu[ée] (?:tengo|debo) (?:que )?hacer\b|"
    r"\bque (?:me )?veu(?:t|lent)\b|\bqu['’]est-ce qu['’](?:il|elle|ils|elles|on) (?:me )?veu(?:t|lent)\b|\bque (?:dois-je|faut-il|dois je) faire\b|\bqu['’]est-ce que je dois faire\b|"
    r"\bcosa (?:mi )?(?:vuole|vogliono|chiede|chiedono)\b|\b(?:cosa|che cosa|che) (?:devo|dovrei) fare\b|"
    r"\bne (?:istiyor|istiyorlar)\w*|\bbenden ne\b|\bne yapma(?:m|lıyım|m gerek|m lazım)\w*|"
    r"\bo que (?:ela |ele |eles |elas )?(?:quer|querem|pede|pedem)\b|\bo que (?:devo|tenho que|tenho de|preciso) fazer\b|"
    r"要我做什么|想要什么|要求什么|我该怎么办|我需要做什么|我该做什么|"
    r"何を求め|何をすれば|どうすれば|何をしなければ|"
    r"\u0645\u0627\u0630\u0627 (?:\u064a\u0631\u064a\u062f|\u062a\u0631\u064a\u062f|\u064a\u0631\u064a\u062f\u0648\u0646|\u064a\u0637\u0644\u0628|\u062a\u0637\u0644\u0628|\u064a\u0637\u0644\u0628\u0648\u0646)|\u0645\u0627\u0630\u0627 (?:\u064a\u062c\u0628|\u0639\u0644\u064a) (?:\u0623\u0646 )?\u0623\u0641\u0639\u0644|\u0645\u0627 \u0627\u0644\u0645\u0637\u0644\u0648\u0628|"
    r"\u0686\u0647 ?\u200c?\u0645\u06cc[\u200c ]?\u062e\u0648\u0627\u0647|\u0686\u06cc \u0645\u06cc[\u200c ]?\u062e\u0648\u0627|\u0686\u0647 ?\u06a9\u0627\u0631(?:\u06cc)? \u0628\u0627\u06cc\u062f|\u0686\u06a9\u0627\u0631 (?:\u06a9\u0646\u0645|\u0628\u0627\u06cc\u062f)|\u0686\u0647 \u0628\u0627\u06cc\u062f \u0628\u06a9\u0646\u0645",
    re.IGNORECASE)
# a deadline word a "when" test may miss: Portuguese "prazo", German "Frist", Turkish "son tarih"
_DEADLINE_WORD = re.compile(r"\bprazo\b|\bfrist\b|\bson tarih\w*|\bdeadline\b|\bfecha l[ií]mite\b|\bscadenza\b|\bd[ée]lai\b", re.IGNORECASE)
# "Quanto custa", "valor": Portuguese money words beside those of pasted_details
_PT_MONEY = re.compile(r"\bquanto\b|\bvalor\b|\bcusta\b|\bpagar\b", re.IGNORECASE)


# the answer language as chat_pipeline.answer_text.answer_language_code finds it: the question's, else the interface's
_CODES = {"English": "en", "German": "de", "Spanish": "es", "French": "fr", "Italian": "it", "Turkish": "tr",
          "Chinese": "zh", "Japanese": "ja", "Arabic": "ar", "Persian": "fa", "Portuguese": "pt"}


def enabled() -> bool:
    return os.environ.get("STARKLLM_ANSWER_TEMPLATES", "off").strip().lower() in ("on", "1", "true", "yes")  # off until measured


def _is_scam(q: str) -> bool:
    from app.services import scam_premise
    from app.services.locale_rules import compiled
    return bool(compiled("scam_question").search(q)) or scam_premise.asks_genuine(q)


def kinds(question: str) -> List[str]:
    """The kinds of the question, at most two (a deadline and an amount go together: "how much by when?")."""
    from app.services import notice_question, pasted_details, pay_amount, whole_question
    q = question or ""
    if not q.strip():
        return []
    if _is_scam(q):
        return ["scam"]
    if whole_question.is_summary_question(q):
        return ["summary"]
    if WHAT_TO_DO.search(q):
        return ["what_to_do"]
    out = []
    if notice_question.asks_for_a_day(q) or _DEADLINE_WORD.search(q):
        out.append("deadline")
    if pasted_details._MONEY.search(q) or pay_amount._PAY.search(q) or _PT_MONEY.search(q):
        out.append("amount")
    return out


def points(kind_list: List[str], code: Optional[str]) -> List[str]:
    """The points of the answer for these kinds in the language code. A deadline and an amount together: the amount,
    the date, the days left and how to pay (four points, not eight)."""
    lang = SHAPES.get((code or "en").lower().split("-")[0], SHAPES["en"])
    if "deadline" in kind_list and "amount" in kind_list:
        return [lang["amount"][0], lang["deadline"][0], lang["deadline"][1], lang["amount"][3]]
    return [p for k in kind_list for p in lang.get(k, [])]


def shape(kind_list: List[str], code: Optional[str]) -> str:
    """The guide for these kinds in the language code, one line ("" for none)."""
    found = points(kind_list, code)
    if not found:
        return ""
    return FRAME + (SCAM_FRAME if "scam" in kind_list else "") + " " + " ".join(f"{i}) {p}." for i, p in enumerate(found, 1))


def _room(ct, messages: list, extra: int) -> bool:
    """Is there room for extra tokens in the fitted prompt, with the room for the answer and the margin that
    context_budget.fit_chat_messages keeps? The guide never takes the place of a passage."""
    from app.services import context_budget as cb
    req, options = ct.req, getattr(ct, "options", None) or {}
    window = options.get("num_ctx") or cb.window_for(ct.model_name, getattr(req, "provider", None) or "ollama",
                                                      getattr(req, "base_url", None))
    window = int(int(window) / cb.correction(ct.model_name, messages))
    limit = window - cb.answer_tokens(options.get("num_predict")) - cb.safety_margin(window)
    return cb.estimate_messages(messages) + extra <= limit


def added(ct, messages: list) -> list:
    """The fitted prompt with the guide at the end of the last words before the answer (the trailing system message),
    when the question has a kind and the prompt has room for it; else the prompt unchanged. Never raises."""
    try:
        guide = for_chat(ct)
        if not guide or not messages:
            return messages
        from app.services.context_budget import estimate_tokens
        text = guide[0]
        if not _room(ct, messages, estimate_tokens(text) + 8):
            return messages
        last = messages[-1]
        if last.get("role") == "system" and isinstance(last.get("content"), str):
            return messages[:-1] + [dict(last, content=f"{last['content']} {text}")]
        return list(messages) + [{"role": "system", "content": text}]
    except Exception:
        return messages


def for_chat(ct) -> List[str]:
    """The guide of this turn as a list of one line, or [] (no letters read, tools first, a letter to write, off).
    Never raises."""
    try:
        if not enabled() or getattr(ct, "tools_first", False):
            return []
        if not ((getattr(ct, "ws_context", "") or "").strip() or (getattr(ct, "kb_context", "") or "").strip()):
            return []
        from app.services import letter_lines, notice_question
        from app.services.language_detect import language_of
        question = getattr(ct, "_tool_question", None) or ct.req.message or ""
        if letter_lines.asks_for_letter(question) or notice_question.writes(question):
            return []
        code = _CODES.get(language_of(question) or "") or (getattr(ct.req, "language", None) or "en")
        text = shape(kinds(question), code)
        return [text] if text else []
    except Exception:
        return []
