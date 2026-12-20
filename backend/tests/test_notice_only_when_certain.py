"""A day or a yes/no is only ordered when the contract and the question leave no doubt (services/contract_terms.py,
notice_question.py). Review of 20 Dec 2026; every contract here is invented."""
from datetime import date

import pytest

from app.services import answer_facts, contract_end, contract_terms, notice_answer, notice_end, weekday_calendar
from test_notice_before_the_end import GYM, LANGUAGES, STILL, UNTIL

TODAY = date(2026, 12, 20)


def _doc(text, name="gym.txt"):
    return f"[Document: {name} (Page 1)]\n{text}\n\n"


def _behind(question, passages, code="en", today=TODAY):
    prompt = weekday_calendar.prompt_part(today, question, passages)
    return " ".join(answer_facts.reminder(prompt, question, passages, today, language=LANGUAGES[code]))


def _facts(question, passages, today=TODAY):
    return weekday_calendar.prompt_part(today, question, passages).split("DATE FACTS (")[1].split("WEEKDAY")[0]


# 1. a minimum term without an end date
OPEN_TERM = [
    ("en", "Start 1 May 2026. The minimum term is 24 months. Notice: six weeks before the end of a quarter."),
    ("en", "The contract runs for at least two years. Notice: six weeks before the end of a quarter."),
    ("en", "The contract has a term of 24 months. Notice: six weeks before the end of a quarter."),
    ("en", "Minimum term: 24 months, starting 1 May 2026. Cancel at least one month before the end of the term."),
    ("en", "Minimum term: 24 months. Notice period: 2 months."),
    ("en", "Minimum term: 24 months. After that you can cancel at any time with one month's notice."),
    ("de", "Beginn 1. Mai 2026. Die Mindestlaufzeit betr\u00e4gt 24 Monate. K\u00fcndigungsfrist: sechs Wochen zum Quartalsende."),
    ("de", "Der Vertrag l\u00e4uft mindestens zwei Jahre. K\u00fcndigungsfrist: sechs Wochen zum Quartalsende."),
    ("de", "Vertrag mit 24-monatiger Bindung. K\u00fcndigungsfrist: sechs Wochen zum Quartalsende."),
    ("de", "K\u00fcndigungsfrist: sechs Wochen zum Quartalsende, erstmals zum Ablauf des 24. Monats."),
    ("de", "Mindestlaufzeit: 24 Monate ab 1. Mai 2026. Die K\u00fcndigung muss einen Monat vor Ablauf eingehen."),
    ("de", "Die Mindestlaufzeit betr\u00e4gt 24 Monate. K\u00fcndigungsfrist: 1 Monat."),
    ("fr", "L'abonnement dure au moins deux ans. Pr\u00e9avis de six semaines avant la fin du trimestre."),
    ("es", "El contrato dura al menos dos a\u00f1os. Preaviso de seis semanas antes del final del trimestre."),
    ("it", "Il contratto dura almeno due anni. Preavviso di sei settimane prima della fine del trimestre."),
    ("tr", "S\u00f6zle\u015fme en az iki y\u0131l s\u00fcrer. Fesih ihbar\u0131 \u00e7eyrek sonundan 6 hafta \u00f6nce yap\u0131l\u0131r."),
    ("tr", "Taahh\u00fct s\u00fcresi 24 ayd\u0131r. Fesih ihbar\u0131 \u00e7eyrek sonundan 6 hafta \u00f6nce yap\u0131l\u0131r."),
    ("fa", "\u0634\u0631\u0648\u0639: \u06f1 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f5. \u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a: \u06f2\u06f4 \u0645\u0627\u0647. "
           "\u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u0627\u0637\u0644\u0627\u0639 \u06a9\u062a\u0628\u06cc \u0634\u0634 \u0647\u0641\u062a\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0641\u0635\u0644."),
    ("ar", "\u0645\u062f\u0629 \u0627\u0644\u0639\u0642\u062f \u0633\u0646\u062a\u0627\u0646 \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644. \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0642\u0628\u0644 6 \u0623\u0633\u0627\u0628\u064a\u0639 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0631\u0628\u0639 \u0627\u0644\u0633\u0646\u0629."),
    ("zh", "合同至少两年。解约须在季度末前6周通知。"),
    ("ja", "契約期間は最低2年間とする。解約は四半期末の6週間前までに通知する。"),
]


@pytest.mark.parametrize("code, text", OPEN_TERM)
def test_a_minimum_term_without_an_end_gives_no_day(code, text):
    still = {"en": "Can I still cancel my contract?", "de": "Kann ich meinen Vertrag noch k\u00fcndigen?"}.get(code, STILL[code])
    today_question = "If I give notice today, when does the contract end?"
    for question in (UNTIL[code], still, today_question):
        order = _behind(question, _doc(text), code)
        assert not any(y in order for y in (" 2026", " 2027", " 2028")) and "Begin the answer" not in order, (question, order)
    facts = _facts(today_question, _doc(text))
    assert " + " not in facts and "never count" in facts
    assert all(p.last is None for p in notice_end.in_passages(_doc(text), TODAY))
    assert contract_end.section(TODAY, today_question, _doc(text)) == ""


def test_a_minimum_term_with_one_clear_start_is_counted():
    text = "Contract start: 1 May {}. The minimum term is 24 months. Notice: six weeks before the end of a quarter."
    assert "17 February 2027" in _behind(UNTIL["en"], _doc(text.format(2022)))  # over since 30 April 2024
    assert "2027" not in _behind(UNTIL["en"], _doc(text.format(2026)))
    running = "Contract start: 1 May {}.\nMinimum term: 24 months.\nNotice period: 2 months."
    assert "20 February 2027" in _behind("If I give notice today, when does it end?", _doc(running.format(2022)))
    assert "2027" not in _behind("If I give notice today, when does it end?", _doc(running.format(2026)))
    # an end written in the contract that comes before the term is over is another end
    text = "Contract start: 1 May 2026. The minimum term is 24 months. The bonus year ends on 30 April 2027. Cancel one month before the end."
    assert notice_end.in_passages(_doc(text), TODAY)[0].last is None


def test_at_least_is_no_term_when_it_is_a_notice_or_an_age():
    sentences = ["Cancel at least 3 months before the end.", "Members must be at least 18 years old."]
    assert contract_terms.minimum(sentences) is None


# 2. a yes or no about something else
@pytest.mark.parametrize("code, question", [
    ("en", "Can I still cancel my flight?"), ("en", "Can I still cancel my dentist appointment?"),
    ("en", "Is it too late to cancel my hotel booking?"), ("en", "Can I still cancel the dinner with Anna?"),
    ("en", "Can I still cancel my phone contract?"), ("en", "Until when can I cancel my flight?"),
    ("de", "Kann ich meinen Flug noch k\u00fcndigen?"), ("de", "Kann ich meinen Zahnarzttermin noch k\u00fcndigen?"),
    ("de", "Ist es zu sp\u00e4t, die Hotelbuchung zu k\u00fcndigen?"), ("de", "Kann ich meinen Handyvertrag noch k\u00fcndigen?"),
    ("fr", "Puis-je encore annuler mon vol sans pr\u00e9avis ?"), ("es", "\u00bfTodav\u00eda puedo cancelar mi vuelo?"),
    ("it", "Posso ancora dare disdetta per la prenotazione dell'albergo?"),
    ("tr", "U\u00e7u\u015fumu iptal etmek i\u00e7in h\u00e2l\u00e2 vaktim var m\u0131?"), ("tr", "Di\u015f\u00e7i randevumu iptal etmek i\u00e7in \u00e7ok mu ge\u00e7?"),
    ("fa", "\u0622\u06cc\u0627 \u0647\u0646\u0648\u0632 \u0648\u0642\u062a \u062f\u0627\u0631\u0645 \u067e\u0631\u0648\u0627\u0632\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f"),
    ("fa", "\u0628\u0631\u0627\u06cc \u0644\u063a\u0648 \u0646\u0648\u0628\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u062f\u06cc\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a\u061f"),
    ("ar", "\u0647\u0644 \u0645\u0627 \u0632\u0627\u0644 \u0644\u062f\u064a \u0648\u0642\u062a \u0644\u0625\u0644\u063a\u0627\u0621 \u0631\u062d\u0644\u062a\u064a\u061f"),
    ("zh", "我还来得及取消机票吗？请通知我"), ("ja", "航空券の解約はまだ間に合いますか？"),
])
def test_a_question_about_something_else_gets_no_order(code, question):
    for today in (TODAY, date(2027, 3, 10)):
        assert _behind(question, _doc(GYM[code]), code, today) == ""
        assert _behind(question, _doc(GYM[code]) + _doc("The contract ends on 30 June 2027. Cancel at least 2 months before the end.", "b.txt"), code, today) == ""


@pytest.mark.parametrize("question", ["Can I still cancel?", "Can I still cancel my contract?", "Can I still cancel my subscription?", "Can I still cancel at the gym?",
                                      "Can I still terminate Cedar Sports?"])
def test_the_contract_itself_keeps_its_order(question):
    assert '"Yes, you still have time."' in _behind(question, _doc("Cedar Sports. " + GYM["en"]))


# 3. a special reason
REASONS = [
    ("en", "Can I still cancel my membership because of the price increase?"), ("en", "I am moving to Rome. Can I still cancel my membership?"),
    ("en", "I am ill. Is it too late to cancel my membership?"), ("en", "The treadmills are broken. Can I still cancel my membership?"),
    ("en", "My father died. Can I still cancel his membership?"), ("en", "Can I still cancel my membership within 14 days?"),
    ("de", "Kann ich wegen der Preiserh\u00f6hung noch k\u00fcndigen?"), ("de", "Ich ziehe um. Kann ich die Mitgliedschaft noch k\u00fcndigen?"),
    ("de", "Ich bin krank. Ist es zu sp\u00e4t, die Mitgliedschaft zu k\u00fcndigen?"), ("de", "Die Ger\u00e4te sind defekt. Kann ich meinen Vertrag noch k\u00fcndigen?"),
    ("de", "Mein Vater ist verstorben. Kann ich seine Mitgliedschaft noch k\u00fcndigen?"), ("de", "Kann ich den Vertrag innerhalb von 14 Tagen noch widerrufen oder k\u00fcndigen?"),
    ("fr", "Je d\u00e9m\u00e9nage. Puis-je encore r\u00e9silier mon abonnement ?"), ("es", "Han subido el precio por el aumento. \u00bfTodav\u00eda puedo cancelar mi contrato?"),
    ("it", "Ho traslocato. Sono ancora in tempo per la disdetta dell'abbonamento?"),
    ("tr", "Zam yap\u0131ld\u0131. \u00dcyeli\u011fimi iptal etmek i\u00e7in h\u00e2l\u00e2 vaktim var m\u0131?"), ("tr", "Hastaland\u0131m. \u00dcyeli\u011fi iptal etmek i\u00e7in \u00e7ok mu ge\u00e7?"),
    ("fa", "\u0628\u0647 \u062e\u0627\u0637\u0631 \u0627\u0641\u0632\u0627\u06cc\u0634 \u0642\u06cc\u0645\u062a \u0647\u0646\u0648\u0632 \u0648\u0642\u062a \u062f\u0627\u0631\u0645 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f"),
    ("fa", "\u0628\u06cc\u0645\u0627\u0631 \u0634\u062f\u0647\u200c\u0627\u0645. \u0628\u0631\u0627\u06cc \u0644\u063a\u0648 \u0639\u0636\u0648\u06cc\u062a \u062f\u06cc\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a\u061f"),
    ("ar", "\u0628\u0633\u0628\u0628 \u0632\u064a\u0627\u062f\u0629 \u0627\u0644\u0633\u0639\u0631\u060c \u0647\u0644 \u0645\u0627 \u0632\u0627\u0644 \u0644\u062f\u064a \u0648\u0642\u062a \u0644\u0625\u0644\u063a\u0627\u0621 \u0627\u0634\u062a\u0631\u0627\u0643\u064a\u061f"),
    ("zh", "因为涨价，我还来得及取消会员吗？"), ("ja", "引っ越します。まだ解約に間に合いますか？"),
]


@pytest.mark.parametrize("code, question", REASONS)
def test_a_special_reason_gets_no_fixed_yes_or_no(code, question):
    for today in (TODAY, date(2027, 3, 10)):
        order = _behind(question, _doc(GYM[code]), code, today)
        assert "Do not begin with yes or no" in order and "ordinary notice" in order and "Begin the answer" not in order
        assert ("it has passed" in order) is (today > TODAY)


@pytest.mark.parametrize("code", list(GYM))
def test_the_plain_questions_give_no_reason(code):
    from test_notice_before_the_end import TOO_LATE
    from app.services import notice_question
    assert not any(notice_question.REASON.search(q[code]) for q in (STILL, UNTIL, TOO_LATE))


# 4. two days of the month, and a question with both ends
@pytest.mark.parametrize("code, text", [
    ("en", "Notice: four weeks to the 15th or to the end of the month."), ("en", "Notice: four weeks to the fifteenth or the end of a calendar month."),
    ("en", "Notice: four weeks to the 15th of a month."),
    ("de", "K\u00fcndigungsfrist: vier Wochen zum 15. oder zum Ende des Monats."), ("de", "K\u00fcndigungsfrist: vier Wochen zum F\u00fcnfzehnten oder zum Monatsende."),
    ("de", "K\u00fcndigungsfrist: vier Wochen zum 15. eines Monats."),
    ("fr", "Pr\u00e9avis de quatre semaines pour le 15 ou la fin du mois."), ("es", "Preaviso de cuatro semanas para el d\u00eda 15 o el fin de mes."),
    ("it", "Preavviso di quattro settimane per il 15 o la fine del mese."),
    ("tr", "Fesih ihbar\u0131: ay\u0131n 15'ine veya ay sonuna 4 hafta kala."),
    ("fa", "\u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u0686\u0647\u0627\u0631 \u0647\u0641\u062a\u0647 \u062a\u0627 \u067e\u0627\u0646\u0632\u062f\u0647\u0645 \u0645\u0627\u0647 \u06cc\u0627 \u067e\u0627\u06cc\u0627\u0646 \u0645\u0627\u0647."),
    ("zh", "解约须提前4周通知，至每月15日或月末。"), ("ja", "解約は4週間前に通知し、毎月15日または月末とする。"),
])
def test_the_15th_or_the_end_of_the_month_gives_no_single_day(code, text):
    order = _behind(UNTIL[code], _doc(text), code)
    assert " 2027" not in order and " 2026" not in order and "No day can be worked out" in order
    assert " + " not in _facts(UNTIL[code], _doc(text))


def test_the_end_of_the_month_alone_keeps_its_day():
    for text in ("Notice: four weeks to the end of the month.", "K\u00fcndigungsfrist: vier (4) Wochen zum Monatsende."):
        assert "3 January 2027" in _behind(UNTIL["en"], _doc(text))


@pytest.mark.parametrize("code, question, in_time, late", [
    ("en", "Can I still cancel or is it too late?", "You still have time.", "It is too late."),
    ("en", "Is it too late or can I still cancel my membership?", "You still have time.", "It is too late."),
    ("de", "Kann ich noch k\u00fcndigen oder ist es zu sp\u00e4t?", "Sie haben noch Zeit.", "Daf\u00fcr ist es zu sp\u00e4t."),
    ("tr", "\u00dcyeli\u011fimi iptal etmek i\u00e7in h\u00e2l\u00e2 vaktim var m\u0131, yoksa \u00e7ok mu ge\u00e7?", None, None),
    ("fa", "\u0647\u0646\u0648\u0632 \u0648\u0642\u062a \u062f\u0627\u0631\u0645 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645 \u06cc\u0627 \u062f\u06cc\u0631 \u0634\u062f\u0647 \u0627\u0633\u062a\u061f", None, None),
])
def test_still_or_too_late_is_answered_without_yes_or_no(code, question, in_time, late):
    yes, no, over, left = notice_answer._OPEN[LANGUAGES[code]]
    for today, said in ((TODAY, in_time or left[0].upper() + left[1:]), (date(2027, 3, 10), late or over[0].upper() + over[1:])):
        assert f'exactly this sentence: "{said}"' in _behind(question, _doc(GYM[code]), code, today)


# 5. contract_end.py: no minimum term, and a start
NO_TERM = [
    "No fixed term, started 1 May 2024.", "Without a minimum term, start 1 January 2027.", "Minimum term: none. Start: 1 January 2027.",
    "Keine Mindestlaufzeit, Beginn 1. Januar 2027.", "Vertrag ohne Mindestlaufzeit, g\u00fcltig 1. Januar 2027.", "Mindestlaufzeit: keine, 1. Januar 2027",
    "Sans dur\u00e9e minimale, 1er janvier 2027.", "Dur\u00e9e d'engagement : aucune, 1 janvier 2027", "Sin permanencia m\u00ednima, 1 de enero de 2027.", "Compromiso de permanencia: no, 1 de enero de 2027",
    "Senza durata minima, 1 gennaio 2027.", "Durata minima: nessuna, 1 gennaio 2027", "Taahh\u00fct s\u00fcresi yoktur, 1 Ocak 2027.", "Asgari s\u00fcre: yok, 1 Ocak 2027",
    "\u0628\u062f\u0648\u0646 \u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645\u060c 1 \u064a\u0646\u0627\u064a\u0631 2027", "\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645: \u0644\u0627 \u064a\u0648\u062c\u062f\u060c 1 \u064a\u0646\u0627\u064a\u0631 2027",
    "\u0628\u062f\u0648\u0646 \u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a\u060c \u06f1\u06f1 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5", "\u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a \u0646\u062f\u0627\u0631\u062f\u060c \u06f1\u06f1 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5",
    "无最低使用期，2027年1月1日", "合约期：无，2027年1月1日", "最低利用期間なし、2027年1月1日", "最低利用期間はありません、2027年1月1日",
]
ONLY_A_START = [
    "Minimum term: 24 months, starting 1 May 2026", "Minimum term: 24 months from 1 May 2026", "Minimum term: 24 months, signed on 1 May 2026", "Minimum term 24 months (1 May 2026)",
    "Mindestlaufzeit: 24 Monate ab 1. Mai 2026", "Mindestlaufzeit 24 Monate, Beginn: 1. Januar 2027", "Dur\u00e9e minimale : 24 mois \u00e0 compter du 1 mai 2026",
    "Permanencia m\u00ednima: 24 meses desde el 1 de mayo de 2026", "Durata minima: 24 mesi dal 1 maggio 2026", "Taahh\u00fct s\u00fcresi: 1 May\u0131s 2026'dan itibaren 24 ay",
    "\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645: 24 \u0634\u0647\u0631\u0627\u064b \u0645\u0646 1 \u0645\u0627\u064a\u0648 2026", "\u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a: \u06f2\u06f4 \u0645\u0627\u0647 \u0627\u0632 \u06f1 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f5",
    "合约期：自2026年5月1日起24个月", "最低利用期間：2026年5月1日から24か月",
]


@pytest.mark.parametrize("line", NO_TERM + ONLY_A_START)
def test_no_end_of_a_minimum_term(line):
    assert contract_end.MIN_TERM.search(line), "the line has to reach the rule"
    assert contract_end.terms(_doc(line + " Notice period: 1 month.")) == []
    assert contract_end.section(TODAY, "Can I still cancel my contract?", _doc(line)) == ""


@pytest.mark.parametrize("line", [
    "Minimum term: 24 months from 1 May 2026 to 30 April 2028", "Minimum term: 24 months (until 30 April 2028), no early exit", "Mindestlaufzeit: 24 Monate, 01.05.2026 bis 30.04.2028",
    "Minimum term ends: 30 April 2028", "Dur\u00e9e minimale : 24 mois, du 1 mai 2026 au 30 avril 2028", "Taahh\u00fct s\u00fcresi: 24 ay, 30 Nisan 2028'e kadar", "最低利用期間：2026年5月1日から2028年4月30日まで",
])
def test_a_written_end_is_still_taken(line):
    assert [end for _, end, *_ in contract_end.terms(_doc(line))] == [date(2028, 4, 30)]
