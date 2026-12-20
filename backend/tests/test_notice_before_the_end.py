"""A notice "one month before the end" is counted back from the end of the contract, never from today, and a request for a
letter gets no day to name (services/notice_end.py).

MSI, 20 Dec 2026, letters next to documents: "End of the membership: 31 March 2027 ... at least one month before the end".
The DATE FACTS gave "14 December 2026 + 1 months = 14 January 2027" as the notice period, the reminder behind the question
ordered the model to name that day, and 6 of 16 letters to the gym did. Everything here is invented.
"""
from datetime import date

import pytest

from app.services import answer_facts, contract_end, date_check, date_facts, notice_answer, notice_end, weekday_calendar
from test_contract_end_619 import DOCS as MINIMUM_TERMS, Q17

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
WRONG = ("14 January 2027", "13 January 2027")


def _doc(text, name="gym.txt"):
    return f"[Document: {name} (Page 1)]\n{text}\n\n"


def _prompt(question, passages, today=TODAY):
    return weekday_calendar.prompt_part(today, question, passages)


def _order(question, passages, today=TODAY):
    return [r for r in answer_facts.reminder(_prompt(question, passages, today), question, passages, today)
            if r.startswith("The last day the question asks for")]


def _behind(question, passages, today=TODAY):
    return " ".join(answer_facts.reminder(_prompt(question, passages, today), question, passages, today))


@pytest.mark.parametrize("code", CODES)
def test_until_when_is_counted_back_from_the_end(code):
    question, passages = UNTIL[code], _doc(GYM[code])
    prompt, order = _prompt(question, passages), _order(question, passages)
    right = date_facts.say(LAST[code], date_facts.calendar_of(question, passages))
    assert f"- last day to give notice ([gym.txt]): {right}, that is" in prompt
    assert len(order) == 1 and f"worked out by StarkLLM: {right}." in order[0]
    assert not any(w in order[0] or f"= {w}" in prompt for w in WRONG)
    assert "+ 1 months" not in prompt


@pytest.mark.parametrize("code", CODES)
def test_a_letter_gets_no_day_to_name(code):
    question, passages = LETTER[code], _doc(GYM[code])
    prompt = _prompt(question, passages)
    assert notice_end.writes(question)
    assert _order(question, passages) == []
    assert date_check.expected(prompt, question) is None
    assert "+ 1 months" not in prompt


@pytest.mark.parametrize("code", CODES)
def test_a_letter_gets_no_day_when_the_notice_runs_from_today(code):
    lease = _doc("Notice period: 2 months.", "lease.txt")
    prompt = _prompt(LETTER[code], lease)
    assert _order(LETTER[code], lease) == [] and date_check.expected(prompt, LETTER[code]) is None


def test_a_letter_to_object_gets_no_day_either():
    from test_objection_deadline_589 import _passages
    question = "Schreibe einen Brief, mit dem ich Einspruch gegen den Bescheid einlege."
    assert _order(question, _passages("de")) == []
    assert _order("Bis zu welchem Datum kann ich Einspruch einlegen?", _passages("de"))


def test_a_question_beside_the_letter_keeps_its_day():
    question = "Write a letter to the gym and cancel my membership. Until when can I cancel?"
    assert "28 February 2027" in _order(question, _doc(GYM["en"]))[0]


def test_when_the_contract_ends_is_not_the_last_day_to_give_notice():
    question = "If I cancel my gym membership today, when does it end?"
    assert _order(question, _doc(GYM["en"])) == []
    assert "Today is in time: notice given by then ends the contract on Wednesday, 31 March 2027." in _prompt(question, _doc(GYM["en"]))


def test_too_late_and_the_day_itself():
    facts = lambda day: _prompt(UNTIL["en"], _doc(GYM["en"]), day)
    assert "That day is today: notice given today ends the contract" in facts(date(2027, 2, 28))
    assert "That day has passed: notice given now is too late" in facts(date(2027, 3, 1))
    over = facts(date(2027, 4, 2))
    assert "has passed: what holds after that" in over and "+ 1 months" not in over
    assert _order(UNTIL["en"], _doc(GYM["en"]), date(2027, 4, 2)) == []


def test_without_an_end_date_nothing_is_counted():
    text = "The membership is extended by a year unless it is cancelled one month before the end of the term."
    prompt = _prompt(UNTIL["en"], _doc(text))
    assert "no single end date was found" in prompt and "+ 1 months" not in prompt
    assert _order(UNTIL["en"], _doc(text)) == []
    # Persian: 1405 is no leap year, its last month has no day 30
    assert notice_end.in_passages(_doc(GYM["fa"].replace("\u06f2\u06f9", "\u06f3\u06f0")), TODAY)[0].end is None


def test_two_end_dates_are_not_guessed():
    text = "End of the contract: 31 March 2027. End of the trial: 31 January 2027. Cancel one month before the end."
    assert notice_end.in_passages(_doc(text), TODAY)[0].end is None


@pytest.mark.parametrize("text", [
    "Notice period: 2 months.", "Either party may terminate at any time with 2 months' notice.",
    "K\u00fcndigungsfrist: 2 Monate.", "Pr\u00e9avis : 2 mois.", "Preaviso: 2 meses.", "Preavviso: 2 mesi.",
    "Fesih ihbar s\u00fcresi: 2 ay.", "\u89e3\u7ea6\u901a\u77e5\u671f\uff1a2\u4e2a\u6708\u3002", "\u89e3\u7d04\u306e2\u304b\u6708\u524d\u307e\u3067\u306b\u901a\u77e5\u3059\u308b\u3053\u3068\u3002",
])
def test_a_period_that_runs_from_the_notice_is_still_counted_from_today(text):
    question = "If I give notice today, when does the contract end?"
    passages = _doc(text, "lease.txt")
    assert [p.kind for p in notice_end.in_passages(passages, TODAY)] == ["today"]
    assert "notice period of the documents: Monday, 14 December 2026 + 2 months = Sunday, 14 February 2027" in _prompt(question, passages)
    assert "14 February 2027" in _order(question, passages)[0]


def test_until_when_has_no_day_when_the_notice_can_be_given_any_day():
    assert _order("Until when can I cancel my lease?", _doc("Notice period: 2 months.", "lease.txt")) == []


def test_the_bill_next_to_the_contract_is_not_the_end():
    bill = _doc("Electricity bill for November 2026: 845. Payment by the end of the period: 21 December 2026.", "bill.txt")
    assert "28 February 2027" in _order(UNTIL["en"], bill + _doc(GYM["en"]))[0]


def test_two_contracts_give_both_days_and_the_order_for_the_one_asked_about():
    other = _doc("The contract ends on 30 June 2027. Cancel at least 2 months before the end.", "phone.txt")
    prompt = _prompt(UNTIL["en"], _doc(GYM["en"]) + other)
    assert "([gym.txt]): Sunday, 28 February 2027" in prompt and "([phone.txt]): Friday, 30 April 2027" in prompt
    order = _behind(UNTIL["en"], _doc(GYM["en"]) + other)
    assert order.startswith("The question is about [gym.txt]. ") and "Sunday, 28 February 2027" in order and "30 April" not in order
    both = _behind("Until when can I cancel my contract?", _doc(GYM["en"]) + other)
    assert "[gym.txt]: Sunday, 28 February 2027 (still in time" in both and "[phone.txt]: Friday, 30 April 2027 (still in time" in both
    late = _behind("Until when can I cancel my contract?", _doc(GYM["en"]) + other, date(2027, 3, 10))
    assert "28 February 2027 (this day has passed, it is too late" in late and "30 April 2027 (still in time" in late


@pytest.mark.parametrize("code", ["en", "de", "ar", "fa", "zh", "ja"])
def test_the_minimum_term_of_a_contract_gives_the_same_day_twice(code):
    """Q17: the German one was told "in one month" beside the right CONTRACT END FACTS."""
    passages = _doc(MINIMUM_TERMS[code], "phone.txt")
    prompt = _prompt(Q17[code], passages)
    last = date_facts.say(notice_end.in_passages(passages, TODAY)[0].last, date_facts.calendar_of(Q17[code], passages))
    assert f"last day to give notice ([phone.txt]): {last}" in prompt and f"the notice must reach them by {last}" in prompt
    assert _order(Q17[code], passages) == [] and "notice period of the documents: " not in prompt.split("DATE FACTS (")[1]


def test_months_of_the_calendar_of_iran_in_both_blocks():
    text = MINIMUM_TERMS["fa"].replace("\u06f3\u06f0 \u0631\u0648\u0632 \u067e\u06cc\u0634", "\u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634")
    facts = contract_end.section(TODAY, Q17["fa"], _doc(text), "solar")
    assert f"reach them by {date_facts.say(date(2027, 6, 30), 'solar')}" in facts  # 9 Mordad minus a month: 9 Tir


def test_no_correction_after_the_answer():
    question, passages = UNTIL["en"], _doc(GYM["en"])
    for answer in ("You can cancel until 28 February 2027.", "Cancel by 14 January 2027."):
        assert date_check.check(answer, _prompt(question, passages), question, passages, TODAY, "en") == ""


@pytest.mark.parametrize("code", CODES)
def test_on_10_march_the_last_day_has_passed(code):
    """2.8.3 named 10 April, after the contract has ended."""
    today, question, passages = date(2027, 3, 10), UNTIL[code], _doc(GYM[code])
    prompt, order = _prompt(question, passages, today), _order(question, passages, today)
    right = date_facts.say(LAST[code], date_facts.calendar_of(question, passages))
    assert "That day has passed: notice given now is too late" in prompt and "+ 1 months" not in prompt
    assert len(order) == 1 and f"{right}. It has passed: name this exact date" in order[0]
    assert "10 April 2027" not in prompt.split("DATE FACTS (")[1].split("WEEKDAY")[0] + order[0]


def test_on_the_last_day_itself_notice_is_in_time():
    order = _order(UNTIL["en"], _doc(GYM["en"]), date(2027, 2, 28))
    assert "Sunday, 28 February 2027. Name this exact date" in order[0] and "passed" not in order[0]


def test_an_end_date_in_another_document_is_not_taken():
    terms = _doc("Cancellation in writing at least one month before the end of the term.", "terms.txt")
    for other in ("Lease. End of the lease: 30 June 2027.", "Membership card 4821. End of the membership: 31 March 2027."):
        prompt = _prompt(UNTIL["en"], terms + _doc(other, "other.txt"))
        assert "no single end date was found" in prompt and "+ 1 months" not in prompt and "minus 1 month" not in prompt
        assert _order(UNTIL["en"], terms + _doc(other, "other.txt")) == []


def test_two_passages_of_one_document_belong_together():
    passages = _doc("Cancellation in writing at least one month before the end of the term.") + _doc("End of the membership: 31 March 2027.")
    assert "28 February 2027" in _order(UNTIL["en"], passages)[0]


@pytest.mark.parametrize("end, period, last", [
    ("31 March 2027", "one month", date(2027, 2, 28)), ("31 March 2028", "one month", date(2028, 2, 29)),
    ("29 February 2028", "one month", date(2028, 1, 29)), ("31 December 2027", "3 months", date(2027, 9, 30)),
    ("31 March 2027", "six weeks", date(2027, 2, 17)), ("31 January 2028", "30 days", date(2028, 1, 1)),
])
def test_ends_of_months(end, period, last):
    found = notice_end.in_passages(_doc(f"The contract ends on {end}. Cancel at least {period} before the end."), TODAY)
    assert [p.last for p in found] == [last]


@pytest.mark.parametrize("text", [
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
    assert "never count it from today" in prompt and _order(question, _doc(text, "work.txt")) == []
    facts = prompt.split("DATE FACTS (")[1]
    assert " + " not in facts.split("WEEKDAY")[0] and date_check.expected(prompt, question) is None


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


@pytest.mark.parametrize("text", WEEKS_TO_THE_QUARTER)
def test_weeks_to_the_end_of_a_quarter_give_the_next_end_in_reach(text):
    """MSI, 20 Dec 2026: the Turkish answers invented quarters of the past."""
    passages = _doc(text, "work.txt")
    for today, last, end in ((TODAY, "Wednesday, 17 February 2027", "Wednesday, 31 March 2027"),
                             (date(2027, 2, 17), "Wednesday, 17 February 2027", "Wednesday, 31 March 2027"),
                             (date(2027, 2, 18), "Wednesday, 19 May 2027", "Wednesday, 30 June 2027")):
        assert f"{last}, that is 6 weeks before {end}, the next end" in _prompt(UNTIL["en"], passages, today)
        order = _behind(UNTIL["en"], passages, today)
        assert f"The contract can next end on {end}; that is not the last day to give notice." in order
        assert end not in order.split("to give notice.", 1)[1] and order.split("until ")[-1] == last + "."
    assert date_check.expected(_prompt(UNTIL["en"], passages), "If I give notice today, when does the contract end?") is None


@pytest.mark.parametrize("text", [
    "Notice: six weeks before the end of the quarter. The contract ends on 30 June 2028 at the latest.",
    "Notice: six weeks before the end of the quarter, two weeks during the trial period.",
    "Notice: six weeks before the end of the year.", "Notice: three months before the end of the quarter.",
])
def test_a_text_that_is_not_plain_gets_no_day_but_the_order_to_name_none(text):
    assert "[work.txt]" in _prompt(UNTIL["en"], _doc(text, "work.txt"))
    assert " 2027" not in _behind(UNTIL["en"], _doc(text, "work.txt"))


def test_without_a_day_no_example_dates():
    assert "Give no example dates" in _behind(UNTIL["en"], _doc("Notice: three months before the end of the quarter.", "work.txt"))


def test_a_persian_season_ends_in_the_calendar_of_iran():
    text = ("\u0634\u0631\u0648\u0639: \u06f1 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f3. \u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f: "
            "\u0627\u0637\u0644\u0627\u0639 \u06a9\u062a\u0628\u06cc \u0634\u0634 \u0647\u0641\u062a\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0641\u0635\u0644.")
    found = notice_end.in_passages(_doc(text), TODAY)
    assert [(p.last, p.end) for p in found] == [(date(2027, 2, 6), date(2027, 3, 20))]  # 29 Esfand 1405
    assert [p.last for p in notice_end.in_passages(_doc(text.split(". ")[1]), TODAY)] == [None]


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


LANGUAGES = dict(zip(("en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"),
                     ("English", "German", "French", "Spanish", "Italian", "Turkish", "Arabic", "Persian", "Chinese", "Japanese")))


@pytest.mark.parametrize("code", CODES)
def test_do_i_still_have_time_is_answered_with_yes_or_no(code):
    """MSI, 20 Dec 2026: "yes, you still have time" on 10 March, with the last day passed."""
    passages, language = _doc(GYM[code]), LANGUAGES[code]
    right = date_facts.say(LAST[code], date_facts.calendar_of(STILL[code], passages))
    yes, no, over, left = notice_answer._OPEN[language]
    behind = lambda question, day: " ".join(answer_facts.reminder(_prompt(question, passages, day), question, passages, day, language=language))
    for question, in_time, late in ((STILL[code], yes, no), (TOO_LATE[code], no, yes)):
        order = behind(question, TODAY)
        assert f'exactly this sentence: "{in_time}{left}"' in order and f"there is still time until {right}" in order, question
        order = behind(question, LAST[code])
        assert f'"{in_time}{left}"' in order and f"today, {right}, is the last day" in order
        order = behind(question, date(2027, 3, 10))
        assert f'"{late}{over}"' in order and "it is too late" in order and right in order
        assert "10 April" not in order and "still time until" not in order
        assert "Begin the answer" not in behind(question, date(2027, 5, 1))  # the end has passed: the document says what holds


def test_the_first_sentence_is_in_the_language_of_the_answer():
    """The language asked for goes before the one of the question; one without a sentence here gets it to translate."""
    from types import SimpleNamespace
    question, passages, day = STILL["en"], _doc(GYM["en"]), date(2027, 3, 10)
    said = lambda wished, lang: " ".join(answer_facts.for_chat(SimpleNamespace(
        req=SimpleNamespace(message=question), ws_context=passages, kb_context="", _today=day, calendar_rule=_prompt(question, passages, day),
        _wished=wished, _lang=lang)))
    assert 'exactly this sentence: "Nein, ' in said(["German"], "English")
    assert 'exactly this sentence: "No, it is too late."' in said([], "English")
    assert 'in the language of the answer: "No, it is too late."' in said([], "Portuguese")


def test_until_when_do_i_still_have_time_asks_for_the_day():
    for question in ("Bis wann habe ich noch Zeit zu k\u00fcndigen?", "How long do I still have time to cancel?", "Wie lange kann ich noch k\u00fcndigen?"):
        order = _behind(question, _doc(GYM["de"]))
        assert "28 February 2027" in order and "Begin the answer" not in order


def test_turkish_i_can_terminate():
    question = "S\u00f6zle\u015fmemi en ge\u00e7 ne zaman feshedebilirim?"
    assert "28 February 2027" in _behind(question, _doc(GYM["tr"]))


@pytest.mark.parametrize("code, question", [
    ("en", "Until when can I cancel my gym?"), ("de", "Bis wann kann ich im Fitnessstudio k\u00fcndigen?"),
    ("tr", "Spor salonu \u00fcyeli\u011fimi en ge\u00e7 ne zaman iptal edebilirim?"), ("ar", UNTIL["ar"]), ("fa", UNTIL["fa"]),
    ("zh", "\u6211\u7684\u4f1a\u5458\u6700\u665a\u4ec0\u4e48\u65f6\u5019\u53ef\u4ee5\u53d6\u6d88\uff1f"), ("ja", "\u4f1a\u54e1\u306f\u3044\u3064\u307e\u3067\u306b\u89e3\u7d04\u3067\u304d\u307e\u3059\u304b\uff1f"),
])
def test_the_contract_the_question_names(code, question):
    lease = {"en": "Lease. End of the lease: 30 September 2027. Notice in writing at least 3 months before the end.",
             "de": "Mietvertrag. Ende des Mietvertrags: 30. September 2027. Die K\u00fcndigung muss sp\u00e4testens 3 Monate vor Ablauf eingehen.",
             "tr": "Kira s\u00f6zle\u015fmesinin sonu: 30 Eyl\u00fcl 2027. Fesih bildirimi s\u00f6zle\u015fme bitmeden en az 3 ay \u00f6nce yap\u0131lmal\u0131d\u0131r.",
             }.get(code, "Lease. End of the lease: 30 September 2027. Notice in writing at least 3 months before the end.")
    order = _behind(question, _doc({"en": "Cedar Gym. ", "de": "Fitnessstudio Zeder. ", "tr": "Spor Salonu. "}.get(code, "") + GYM[code], "a.txt") + _doc(lease, "b.txt"))
    assert order.startswith("The question is about [a.txt]. ") and "30 June" not in order


@pytest.mark.parametrize("question, writes", [
    ("K\u00f6nnen Sie mir bitte einen Brief an das Studio schreiben und die Mitgliedschaft k\u00fcndigen?", True),
    ("Could you please write my cancellation letter?", True), ("I want you to write a letter that cancels my contract.", True),
    ("Peux-tu \u00e9crire une lettre pour r\u00e9silier mon abonnement ?", True), ("\u00bfPuedes escribir una carta para cancelar mi contrato?", True),
    ("Puoi scrivere una lettera di disdetta?", True), ("Write to the gym and ask when my contract ends.", True),
    ("Bis wann muss ich die K\u00fcndigung schreiben?", False), ("Until when do I have to write the cancellation?", False),
    ("Until when can I cancel?", False),
])
def test_what_is_a_request_for_a_text(question, writes):
    assert notice_end.writes(question) is writes
    assert notice_end.asks_last_day(question) is (not writes)


def test_the_stored_requests_for_letters():
    import json
    from pathlib import Path
    stored = Path(__file__).parent / "fixtures" / "letter_lines" / "requests.json"
    letters = [x for lang in json.loads(stored.read_text(encoding="utf-8")).values() for x in _texts(lang) if _letter(x)]
    assert len(letters) > 80 and [x for x in letters if not notice_end.writes(x)] == []


def _letter(text):
    from app.services import letter_lines
    return any(p.search(text) for p in letter_lines._ASKS)


def _texts(value):
    if isinstance(value, str):
        return [value]
    return [t for v in (value.values() if isinstance(value, dict) else value if isinstance(value, list) else []) for t in _texts(v)]
