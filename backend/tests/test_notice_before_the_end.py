"""The last day to cancel is counted back from the end of the contract, never from today, and a request for a letter gets no
day to name (services/notice_end.py, notice_question.py).

MSI, 20 Dec 2026, letters next to documents: "End of the membership: 31 March 2027 ... at least one month before the end".
The DATE FACTS gave "14 December 2026 + 1 months = 14 January 2027" as the notice period, the reminder behind the question
ordered the model to name that day, and 6 of 16 letters to the gym did. Everything here is invented.
"""
from datetime import date

import pytest

from app.services import answer_facts, date_check, date_facts, notice_end, notice_question, weekday_calendar

TODAY = date(2026, 12, 14)
GYM = {
    "en": "End of the membership: 31 March 2027. A membership that is not cancelled in writing at least one month before the end is extended by a year.",
    "de": "Ende der Laufzeit: 31. März 2027. Wird die Mitgliedschaft nicht spätestens einen Monat vor Ablauf schriftlich gekündigt, verlängert sie sich um ein Jahr.",
    "fr": "Fin de l'abonnement : 31 mars 2027. Sans résiliation écrite au moins un mois avant la fin, l'abonnement est prolongé d'un an.",
    "es": "Fin del contrato: 31 de marzo de 2027. Si no se cancela por escrito al menos un mes antes del vencimiento, se prorroga un año.",
    "it": "Fine dell'abbonamento: 31 marzo 2027. Senza disdetta scritta almeno un mese prima della scadenza, si rinnova per un anno.",
    "tr": "Üyelik döneminin sonu: 31 Mart 2027. Dönem bitmeden en az bir ay önce yazılı olarak iptal edilmeyen üyelik bir yıl uzar.",
    "ar": "\u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643: 31 \u0645\u0627\u0631\u0633 2027. \u0625\u0630\u0627 \u0644\u0645 \u064a\u062a\u0645 \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643 \u0643\u062a\u0627\u0628\u064a\u064b\u0627 \u0642\u0628\u0644 \u0634\u0647\u0631 \u0648\u0627\u062d\u062f \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644 \u0645\u0646 \u0646\u0647\u0627\u064a\u062a\u0647\u060c \u064a\u062a\u0645 \u062a\u0645\u062f\u064a\u062f\u0647 \u0633\u0646\u0629.",
    "fa": "\u067e\u0627\u06cc\u0627\u0646 \u062f\u0648\u0631\u0647\u0654 \u0639\u0636\u0648\u06cc\u062a: \u06f2\u06f9 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5. \u0627\u06af\u0631 \u0639\u0636\u0648 \u062a\u0627 \u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u062f\u0648\u0631\u0647 \u06a9\u062a\u0628\u0627\u064b \u0644\u063a\u0648 \u0646\u06a9\u0646\u062f\u060c \u0639\u0636\u0648\u06cc\u062a \u06cc\u06a9 \u0633\u0627\u0644 \u062a\u0645\u062f\u06cc\u062f \u0645\u06cc\u200c\u0634\u0648\u062f.",
    "zh": "会员期限届满日：2027年3月31日。如未在届满前1个月书面通知解约，会员资格自动延长一年。",
    "ja": "会員期間の満了日：2027年3月31日。満了日の1か月前までに書面で解約の申し出がない場合、1年間更新されます。",
}
UNTIL = {
    "en": "Until when can I cancel my gym membership?",
    "de": "Bis wann kann ich meine Mitgliedschaft kündigen?",
    "fr": "Jusqu'à quand puis-je résilier mon abonnement ?",
    "es": "¿Hasta cuándo puedo cancelar mi contrato?",
    "it": "Entro quando posso dare disdetta dell'abbonamento?",
    "tr": "Üyeliğimi en geç ne zamana kadar iptal edebilirim?",
    "ar": "\u062d\u062a\u0649 \u0645\u062a\u0649 \u064a\u0645\u0643\u0646\u0646\u064a \u0625\u0644\u063a\u0627\u0621 \u0627\u0634\u062a\u0631\u0627\u0643\u064a\u061f",
    "fa": "\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f",
    "zh": "我最晚什么时候可以解约？",
    "ja": "いつまでに解約すればいいですか？",
}
LETTER = {
    "en": "Write a letter to the gym and cancel my membership at the end of the term.",
    "de": "Schreib einen Brief an das Studio und kündige meine Mitgliedschaft zum Ende der Laufzeit.",
    "fr": "Écris une lettre à la salle de sport et résilie mon abonnement à la fin de la période.",
    "es": "Escribe una carta al gimnasio y cancela mi contrato al final del plazo.",
    "it": "Scrivi una lettera alla palestra e disdici il mio abbonamento alla scadenza, disdetta.",
    "tr": "Spor salonuna bir mektup yaz ve üyeliğimi dönem sonunda iptal et.",
    "ar": "\u0627\u0643\u062a\u0628 \u0631\u0633\u0627\u0644\u0629 \u0625\u0644\u0649 \u0627\u0644\u0646\u0627\u062f\u064a \u0644\u0625\u0644\u063a\u0627\u0621 \u0627\u0634\u062a\u0631\u0627\u0643\u064a \u0641\u064a \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0645\u062f\u0629.",
    "fa": "\u06cc\u06a9 \u0646\u0627\u0645\u0647 \u0628\u0647 \u0628\u0627\u0634\u06af\u0627\u0647 \u0648\u0631\u0632\u0634\u06cc \u0628\u0646\u0648\u06cc\u0633 \u0648 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u062f\u0631 \u067e\u0627\u06cc\u0627\u0646 \u062f\u0648\u0631\u0647 \u0644\u063a\u0648 \u06a9\u0646.",
    "zh": "帮我给健身房写一封信，到期解约。",
    "ja": "ジムに手紙を書いて、期間の終わりに解約してください。",
}
CODES = list(GYM)
LAST = {code: date(2027, 2, 28) for code in CODES} | {"fa": date(2027, 2, 18)}  # 29 Esfand 1405 minus one month: 29 Bahman


def _doc(text, name="gym.txt"):
    return f"[Document: {name} (Page 1)]\n{text}\n\n"


def _prompt(question, passages, today=TODAY):
    return weekday_calendar.prompt_part(today, question, passages)


def _behind(question, passages, today=TODAY):
    return " ".join(answer_facts.reminder(_prompt(question, passages, today), question, passages, today))


def _last(question, passages, today=TODAY):
    found = notice_end.last_day(question, passages, today)
    return found and found.last


STILL = {
    "en": "Do I still have time to cancel my gym membership for the end of the term?",
    "de": "Habe ich noch Zeit, meine Mitgliedschaft im Fitnessstudio zum Ende der Laufzeit zu k\u00fcndigen?",
    "fr": "Ai-je encore le temps de r\u00e9silier mon abonnement ?",
    "es": "\u00bfTodav\u00eda estoy a tiempo de cancelar mi contrato?",
    "it": "Sono ancora in tempo per dare disdetta?",
    "tr": "Spor salonu \u00fcyeli\u011fimi iptal etmek i\u00e7in h\u00e2l\u00e2 vaktim var m\u0131?",
    "ar": "\u0647\u0644 \u0645\u0627 \u0632\u0627\u0644 \u0644\u062f\u064a \u0648\u0642\u062a \u0644\u0625\u0644\u063a\u0627\u0621 \u0627\u0634\u062a\u0631\u0627\u0643\u064a\u061f",
    "fa": "\u0622\u06cc\u0627 \u0647\u0646\u0648\u0632 \u0645\u0647\u0644\u062a \u062f\u0627\u0631\u0645 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f",
    "zh": "\u6211\u8fd8\u6765\u5f97\u53ca\u53d6\u6d88\u4f1a\u5458\u5417\uff1f",
    "ja": "\u307e\u3060\u89e3\u7d04\u306b\u9593\u306b\u5408\u3044\u307e\u3059\u304b\uff1f",
}
TOO_LATE = {
    "en": "Is it too late to cancel my membership?", "de": "Ist es schon zu sp\u00e4t, um zu k\u00fcndigen?",
    "fr": "Est-il trop tard pour r\u00e9silier ?", "es": "\u00bfEs demasiado tarde para cancelar?",
    "it": "\u00c8 troppo tardi per dare disdetta?", "tr": "\u00dcyeli\u011fi iptal etmek i\u00e7in \u00e7ok mu ge\u00e7?",
    "ar": "\u0647\u0644 \u0641\u0627\u062a \u0623\u0648\u0627\u0646 \u0625\u0644\u063a\u0627\u0621 \u0627\u0634\u062a\u0631\u0627\u0643\u064a\u061f",
    "fa": "\u0628\u0631\u0627\u06cc \u0644\u063a\u0648 \u0639\u0636\u0648\u06cc\u062a \u062f\u06cc\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a\u061f",
    "zh": "\u73b0\u5728\u89e3\u7ea6\u592a\u665a\u4e86\u5417\uff1f", "ja": "\u89e3\u7d04\u306f\u3082\u3046\u9045\u3044\u3067\u3059\u304b\uff1f",
}


@pytest.mark.parametrize("code", CODES)
def test_the_three_dates_to_check_stand_behind_the_question(code):
    """Before, on and after the last day; no sentence to copy, no yes and no no."""
    passages = _doc(GYM[code])
    cal = date_facts.calendar_of(UNTIL[code], passages)
    end, last = (date_facts.say(d, cal) for d in (date(2027, 3, 20) if code == "fa" else date(2027, 3, 31), LAST[code]))
    for question in (UNTIL[code], TOO_LATE[code]):
        for today, state in ((TODAY, "still ahead"), (LAST[code], "this is today"), (date(2027, 3, 10), "this day has passed, too late for this end")):
            prompt, behind = _prompt(question, passages, today), _behind(question, passages, today)
            assert f"- last day to give notice ([gym.txt]): {last}, that is {end} (the end of the contract as written) minus 1 month" in prompt
            assert f"end of the contract as written: {end}; notice period as written: 1 month before the end; last day to give notice: {last} ({state}" in behind
            assert "Show these three" in behind and "Begin" not in behind and "+ 1 months" not in prompt
    assert _last(UNTIL[code], passages, date(2027, 4, 2)) is None  # the contract is over


@pytest.mark.parametrize("code", CODES)
def test_do_i_still_have_time(code):
    """de and tr call the contract "Fitnessstudio" and "Spor salonu", which the document does not: no day."""
    assert _last(STILL[code], _doc(GYM[code])) == (None if code in ("de", "tr") else LAST[code])
    title = {"de": "Fitnessstudio Zeder. ", "tr": "Spor salonu. "}.get(code, "")
    assert _last(STILL[code], _doc(title + GYM[code])) == LAST[code]


@pytest.mark.parametrize("question, text, last", [
    ("Until when can I cancel my contract?", "The contract ends on 31 March 2027. Notice must be given at least three months before the end of the contract.",
     "2026-12-31"),
    ("Bis wann kann ich kündigen?", "Der Vertrag endet am 31. März 2027. Kündigungsfrist: drei Monate vor Vertragsende.",
     "2026-12-31"),
    ("Wann muss ich spätestens kündigen?", "Vertragslaufzeit: 01.04.2026 bis 31.03.2027. Die Kündigung muss spätestens drei Monate vor Ende der Laufzeit schriftlich eingehen.",
     "2026-12-31"),
    ("Bis wann muss ich den Vertrag kündigen?", "Der Vertrag läuft bis zum 31.03.2027. Er kann mit einer Frist von drei Monaten zum Vertragsende gekündigt werden.",
     "2026-12-31"),
    ("\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0631\u0627 \u0641\u0633\u062e \u06a9\u0646\u0645\u061f", "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062f\u0631 \u06f1\u06f1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u067e\u0627\u06cc\u0627\u0646 \u0645\u06cc\u200c\u06cc\u0627\u0628\u062f. \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u0633\u0647 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f.",
     "2027-01-01"),
    ("\u062a\u0627 \u0686\u0647 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "\u062a\u0627\u0631\u06cc\u062e \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f3\u06f1 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7. \u0628\u0631\u0627\u06cc \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u062d\u062f\u0627\u0642\u0644 \u0633\u0647 \u0645\u0627\u0647 \u0642\u0628\u0644 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0645\u062f\u062a \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0637\u0644\u0627\u0639 \u062f\u0647\u06cc\u062f.",
     "2026-12-31"),
    ("Sözleşmemi en geç ne zaman feshedebilirim?", "Sözleşme 31 Mart 2027 tarihinde sona erer. Fesih, sözleşmenin bitiminden üç ay önce bildirilmelidir.",
     "2026-12-31"),
    ("Sözleşmeyi ne zamana kadar feshedebilirim?", "Sözleşmenin bitiş tarihi: 31 Mart 2027. Sözleşme bitiminden en az üç ay önce fesih bildirimi yapılmalıdır.",
     "2026-12-31"),
    ("\u062d\u062a\u0649 \u0645\u062a\u0649 \u064a\u0645\u0643\u0646\u0646\u064a \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u061f", "\u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027. \u064a\u062c\u0628 \u062a\u0642\u062f\u064a\u0645 \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 \u062b\u0644\u0627\u062b\u0629 \u0623\u0634\u0647\u0631 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0642\u062f.",
     "2026-12-31"),
    ("\u0645\u0627 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u061f", "\u062a\u0627\u0631\u064a\u062e \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f: 31 \u0645\u0627\u0631\u0633 2027. \u064a\u062c\u0628 \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0642\u0628\u0644 \u062b\u0644\u0627\u062b\u0629 \u0623\u0634\u0647\u0631 \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644 \u0645\u0646 \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f.",
     "2026-12-31"),
    ("Jusqu'à quand puis-je résilier mon contrat ?", "Le contrat prend fin le 31 mars 2027. La résiliation doit être envoyée trois mois avant la fin du contrat.",
     "2026-12-31"),
    ("Quel est le dernier jour pour résilier ?", "Le contrat se termine le 31 mars 2027. Préavis : trois mois avant la fin.",
     "2026-12-31"),
    ("¿Hasta cuándo puedo cancelar el contrato?", "El contrato termina el 31 de marzo de 2027. Preaviso: tres meses antes del fin del contrato.",
     "2026-12-31"),
    ("¿Cuál es el último día para cancelar?", "El contrato finaliza el 31 de marzo de 2027. Debe cancelar con tres meses de antelación al vencimiento.",
     "2026-12-31"),
    ("Entro quando posso disdire il contratto?", "Il contratto termina il 31 marzo 2027. Disdetta: tre mesi prima della fine del contratto.",
     "2026-12-31"),
    ("Entro quando devo dare disdetta?", "Il contratto scade il 31 marzo 2027. La disdetta va inviata almeno tre mesi prima della scadenza.",
     "2026-12-31"),
    ("Until when can I cancel?", "Minimum term: 24 months (until 31 July 2027). Cancel 30 days before the end of the minimum term.", "2027-07-01"),
])
def test_the_plain_contract_in_other_words(question, text, last):
    assert str(_last(question, _doc(text, "contract.txt"))) == last


@pytest.mark.parametrize("end, period, last", [
    ("31 March 2027", "one month", date(2027, 2, 28)), ("31 March 2028", "one month", date(2028, 2, 29)),
    ("29 February 2028", "one month", date(2028, 1, 29)), ("31 December 2027", "3 months", date(2027, 9, 30)),
    ("31 March 2027", "six weeks", date(2027, 2, 17)), ("31 January 2028", "30 days", date(2028, 1, 1)),
])
def test_ends_of_months(end, period, last):
    assert _last("Until when can I cancel?", _doc(f"The contract ends on {end}. Cancel at least {period} before the end.")) == last


def test_the_other_documents():
    question, gym = "Until when can I cancel my membership?", _doc(GYM["en"])
    bill = _doc("Electricity bill for November 2026: 845. Payment by the end of the period: 21 December 2026.", "bill.txt")
    assert _last(question, bill + gym) == LAST["en"]
    assert _last(question, gym + _doc("The contract ends on 30 June 2027. Cancel at least 2 months before the end.", "phone.txt")) is None
    terms = _doc("Cancellation in writing at least one month before the end of the term.", "terms.txt")
    assert _last(question, terms + _doc("End of the membership: 31 March 2027.", "card.txt")) is None
    parts = _doc("End of the membership: 31 March 2027.") + _doc("Cancellation in writing at least one month before the end of the term.")
    assert _last(question, parts + parts) == LAST["en"]  # passages of one document, also twice


def test_today_stated_in_the_question():
    assert _last("Today is 1 March 2027. Until when can I cancel?", _doc(GYM["en"])) == LAST["en"]
    assert "this day has passed" in _behind("Today is 1 March 2027. Until when can I cancel?", _doc(GYM["en"]))


@pytest.mark.parametrize("code", CODES)
def test_a_letter_gets_no_day_to_name(code):
    for passages in (_doc(GYM[code]), _doc("Notice period: 2 months.", "lease.txt")):
        prompt = _prompt(LETTER[code], passages)
        assert notice_question.writes(LETTER[code]) and date_check.expected(prompt, LETTER[code]) is None
        assert _behind(LETTER[code], passages) == "" and "+ 1 months" not in prompt and "+ 2 months" not in prompt


def test_a_letter_to_object_gets_no_day_either():
    from test_objection_deadline_589 import _passages
    assert _behind("Schreibe einen Brief, mit dem ich Einspruch gegen den Bescheid einlege.", _passages("de")) == ""
    assert "The last day the question asks for" in _behind("Bis zu welchem Datum kann ich Einspruch einlegen?", _passages("de"))


@pytest.mark.parametrize("text", [
    "Notice period: 2 months.", "Either party may terminate at any time with 2 months' notice.",
    "K\u00fcndigungsfrist: 2 Monate.", "Pr\u00e9avis : 2 mois.", "Preaviso: 2 meses.", "Preavviso: 2 mesi.",
    "Fesih ihbar s\u00fcresi: 2 ay.", "\u89e3\u7ea6\u901a\u77e5\u671f\uff1a2\u4e2a\u6708\u3002", "\u89e3\u7d04\u306e2\u304b\u6708\u524d\u307e\u3067\u306b\u901a\u77e5\u3059\u308b\u3053\u3068\u3002",
])
def test_a_period_that_runs_from_the_notice_is_counted_from_today(text):
    passages = _doc(text, "lease.txt")
    for question in ("If I give notice today, when does the contract end?", "If I cancel today, when does the notice period end?"):
        assert "notice period of the documents: Monday, 14 December 2026 + 2 months = Sunday, 14 February 2027" in _prompt(question, passages)
        assert "14 February 2027" in _behind(question, passages)
    assert _last("Until when can I cancel?", passages) is None and "+ 2 months" not in _prompt("Until when can I cancel?", passages)


WEEKS_TO_THE_QUARTER = [
    "Notice: six weeks before the end of the quarter.",
    "Notice may be given six weeks to the end of a calendar quarter.",
    "Kündigungsfrist: sechs Wochen zum Quartalsende.",
    "Fesih ihbarı çeyrek sonundan 6 hafta önce yapılır.",
    "解约须在季度末前6周通知。",
    "\u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0642\u0628\u0644 6 \u0623\u0633\u0627\u0628\u064a\u0639 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0631\u0628\u0639 \u0627\u0644\u0633\u0646\u0629.",
    "Pr\u00e9avis de six semaines avant la fin du trimestre.",
    "Preaviso de seis semanas antes del final del trimestre.",
    "Preavviso di sei settimane prima della fine del trimestre.",
    "\u89e3\u7d04\u306f\u56db\u534a\u671f\u672b\u306e6\u9031\u9593\u524d\u307e\u3067\u306b\u901a\u77e5\u3059\u308b\u3002",
]


@pytest.mark.parametrize("text", WEEKS_TO_THE_QUARTER + [
    "Kündigungsfrist 3 Monate zum Ende des Monats.",
    "Préavis de 3 mois avant la fin du trimestre.",
    "Preaviso de 2 meses antes de fin de mes.",
    "Preavviso di 2 mesi prima della fine del trimestre.",
    "解約は月末の2か月前までに通知してください。",
    "\u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u0627\u0637\u0644\u0627\u0639 \u06f2 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0641\u0635\u0644.",
])
@pytest.mark.parametrize("question", [UNTIL["en"], "If I give notice today, when does the contract end?"])
def test_to_the_end_of_a_quarter_or_a_month_nothing_is_counted(text, question):
    prompt = _prompt(question, _doc(text, "work.txt"))
    assert " + " not in prompt and "last day to give notice" not in prompt
    assert "do not calculate one" in _behind(question, _doc(text, "work.txt"))


@pytest.mark.parametrize("question, writes", [
    ("K\u00f6nnen Sie mir bitte einen Brief an das Studio schreiben und die Mitgliedschaft k\u00fcndigen?", True),
    ("Could you please write my cancellation letter?", True), ("I want you to write a letter that cancels my contract.", True),
    ("Peux-tu \u00e9crire une lettre pour r\u00e9silier mon abonnement ?", True), ("\u00bfPuedes escribir una carta para cancelar mi contrato?", True),
    ("Puoi scrivere una lettera di disdetta?", True), ("Write to the gym and ask when my contract ends.", True),
    ("Bis wann muss ich die K\u00fcndigung schreiben?", False), ("Until when do I have to write the cancellation?", False),
    ("Until when can I cancel?", False),
])
def test_what_is_a_request_for_a_text(question, writes):
    assert notice_question.writes(question) is writes


def test_the_stored_requests_for_letters():
    import json
    from pathlib import Path
    stored = Path(__file__).parent / "fixtures" / "letter_lines" / "requests.json"
    letters = [x for lang in json.loads(stored.read_text(encoding="utf-8")).values() for x in _texts(lang) if _letter(x)]
    assert len(letters) > 80 and [x for x in letters if not notice_question.writes(x)] == []


def _letter(text):
    from app.services import letter_lines
    return any(p.search(text) for p in letter_lines._ASKS)


def _texts(value):
    if isinstance(value, str):
        return [value]
    return [t for v in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else []) for t in _texts(v)]
