"""Questions about what is due when, in the ten languages of the app: the chat then hands the model the dates found by
rules in all letters, not only the few passages retrieved for the question ("Was muss ich bis Ende des Jahres zahlen?"
needs every letter).

Moved here from api/chat.py in 2.8.1, where it knew the six languages written in Latin letters: "我下周有什么预约？",
"来週の予約は？" or a Persian or Arabic "when do I have to pay?" got no dates unless payments_overview's own question
words caught them. Arabic script in escapes (docs/RULES.md, R2).
"""
import re

_LATIN = (
    r"\b(frist\w*|termin\w*|fällig\w*|bis wann|wann|deadline\w*|zahlen|bezahlen|zahlung\w*|überweis\w*|kost\w*|"
    r"beitr(a|ä)g\w*|woche\w*|monat\w*|jahresende|ende des jahres|heute|morgen|demnächst|bald|anstehend\w*|offen\w*|"
    r"due|upcoming|pay\w*|appointment\w*|when|week\w*|month\w*|today|tomorrow|ne zaman|randevu\w*|ödeme\w*|"
    r"son gün|hafta\w*|"
    r"échéance\w*|date limite|quand|payer|facture\w*|rendez-vous|délai\w*|semaine\w*|mois|aujourd.hui|demain|"
    r"cuándo|vencimiento\w*|plazo\w*|pagar|cita\w*|semana\w*|hoy|mañana|"
    r"quando|scadenz\w*|pagare|appuntamento|settimana|mese|oggi|domani|"
    r"vade\w*|fatura\w*|bugün|yarın)\b"
)
_CJK = (
    "什么时候|什麼時候|何时|何時|截止|期限|到期|缴费|繳費|付款|支付|交钱|还款|還款|预约|預約|本周|这周|這週|下周|下週|"
    "本月|这个月|下个月|今天|明天|年底|年末|待付|未付|账单|帳單|"
    "いつ|締切|支払|払う|払わ|納付|振込|予約|今週|来週|今月|来月|今日|明日|未払|請求"
)
# Arabic: when, appointment(s), due, pay, payment, the week, the month, today, tomorrow, end of the year; Persian: when,
# deadline, due date, payment, pay, instalment, appointment, week, month, today, tomorrow, end of the year
_ARABIC_SCRIPT = (
    "\u0645\u062a\u0649|\u0645\u0648\u0639\u062f|\u0645\u0648\u0627\u0639\u064a\u062f|\u0627\u0633\u062a\u062d\u0642\u0627\u0642|\u0645\u0633\u062a\u062d\u0642|\u0623\u062f\u0641\u0639|\u0627\u062f\u0641\u0639|\u0627\u0644\u062f\u0641\u0639|\u0633\u062f\u0627\u062f|\u0627\u0644\u0633\u062f\u0627\u062f|\u0627\u0644\u0623\u0633\u0628\u0648\u0639|\u0627\u0644\u0634\u0647\u0631|\u0627\u0644\u064a\u0648\u0645|\u063a\u062f\u0627|\u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0633\u0646\u0629|\u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0627\u0645|"
    "(?<![\u0600-\u06ff])\u06a9\u06cc(?![\u0600-\u06ff])|\u0686\u0647 \u0632\u0645\u0627\u0646\u06cc|\u0645\u0647\u0644\u062a|\u0633\u0631\u0631\u0633\u06cc\u062f|\u067e\u0631\u062f\u0627\u062e\u062a|\u0628\u067e\u0631\u062f\u0627\u0632\u0645|\u0642\u0633\u0637|\u0646\u0648\u0628\u062a|\u0647\u0641\u062a\u0647|\u0645\u0627\u0647|\u0627\u0645\u0631\u0648\u0632|\u0641\u0631\u062f\u0627|"
    "\u0622\u062e\u0631 \u0633\u0627\u0644|\u067e\u0627\u06cc\u0627\u0646 \u0633\u0627\u0644"
)
DATE_QUESTION = re.compile(_LATIN + "|" + _CJK + "|" + _ARABIC_SCRIPT, re.IGNORECASE)
