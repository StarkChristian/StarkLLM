"""#663: "What does she need to bring, and by when do I have to pay?" keeps the letter of the question before it, and a
question about a payment of October is not answered with November's (everyday-v1.1 Q12 zh, Q26 tr). Ten languages;
Arabic and Persian in escapes (R2)."""
from datetime import date

import pytest

from app.services import answer_facts, follow_up, month_covered

TODAY = date(2026, 12, 15)
Q12 = {
    "en": "What does she need to bring, and by when do I have to pay?",
    "de": "Was muss sie mitnehmen, und bis wann muss ich bezahlen?",
    "es": "¿Qué tiene que llevar y hasta cuándo tengo que pagar?",
    "fr": "Qu'est-ce qu'elle doit emporter, et jusqu'à quand dois-je payer ?",
    "it": "Cosa deve portare e entro quando devo pagare?",
    "tr": "Yanında ne götürmesi gerekiyor ve ödemeyi en geç ne zaman yapmalıyım?",
    "zh": "她需要带什么？我要在什么时候之前交钱？",
    "ja": "持ち物は何で、費用はいつまでに払えばいいですか？",
    "ar": "\u0645\u0627\u0630\u0627 \u064a\u062c\u0628 \u0623\u0646 \u062a\u0623\u062e\u0630 \u0645\u0639\u0647\u0627\u060c \u0648\u0645\u0627 \u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0644\u0644\u062f\u0641\u0639\u061f",
    "fa": "\u0686\u0647 \u0686\u06cc\u0632\u0647\u0627\u06cc\u06cc \u0628\u0627\u06cc\u062f \u0647\u0645\u0631\u0627\u0647\u0634 \u0628\u0627\u0634\u062f \u0648 \u062a\u0627 \u06a9\u06cc \u0628\u0627\u06cc\u062f \u0647\u0632\u06cc\u0646\u0647 \u0631\u0627 \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f",
}
OWN_SUBJECT = [
    "How old is Lily and when is her birthday?", "Wie alt ist Tom und wann hat er Geburtstag?",
    "Quand la facture est-elle due ?", "How much is the bill and when did she send it?",
    "Wie können sie mir helfen?", "Was können sie?",
    "When does Lily leave, and what does she need?", "How much is the rent in my contract?",
    "Wann fährt Emilia ab, und was muss sie mitnehmen?", "Können Sie mir den Vertrag erklären?",
    "können sie mir den vertrag erklären?", "¿Qué tiene que pagar el inquilino?", "¿Cuándo tengo que pagar la luz?",
    "Combien de jours de congé me reste-t-il ?", "Que faut-il faire pour résilier ?", "Quando devo pagare la bolletta?",
    "Defne'nin yanında ne götürmesi gerekiyor?", "小雨的学校活动她需要带什么？", "还有其他账单吗？",
    "結衣の社会科見学の持ち物は何ですか？", "\u0645\u062a\u0649 \u0645\u0648\u0639\u062f \u0631\u062d\u0644\u0629 \u0633\u0644\u0645\u0649 \u0648\u0645\u0627\u0630\u0627 \u062a\u0623\u062e\u0630 \u0645\u0639\u0647\u0627\u061f",
]
Q26 = {
    "en": "How much did I pay for car insurance in October?",
    "de": "Wie viel habe ich im Oktober für die Kfz-Versicherung bezahlt?",
    "es": "¿Cuánto pagué de seguro del coche en octubre?",
    "fr": "Combien ai-je payé pour l'assurance auto en octobre ?",
    "it": "Quanto ho pagato di assicurazione auto a ottobre?",
    "tr": "Ekim ayında kasko için ne kadar ödedim?",
    "zh": "我10月份交了多少车险？",
    "ja": "10月に自動車保険をいくら払いましたか？",
    "ar": "\u0643\u0645 \u062f\u0641\u0639\u062a \u0644\u062a\u0623\u0645\u064a\u0646 \u0627\u0644\u0633\u064a\u0627\u0631\u0629 \u0641\u064a \u0634\u0647\u0631 \u0623\u0643\u062a\u0648\u0628\u0631\u061f",
    "fa": "\u062f\u0631 \u0645\u0647\u0631 \u0645\u0627\u0647 \u0686\u0642\u062f\u0631 \u0642\u0633\u0637 \u0628\u06cc\u0645\u0647 \u062e\u0648\u062f\u0631\u0648 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0631\u062f\u0645\u061f",
}
NOVEMBER = {
    "en": "How much did I pay for car insurance in November?",
    "de": "Wie viel habe ich im November für die Kfz-Versicherung bezahlt?",
    "tr": "Kasım'da kasko için ne kadar ödedim?",
    "ja": "11月に自動車保険をいくら払いましたか？",
}
STATEMENT = """[Document: 03_bank_statement.txt (Chunk 1)]
Statement period: 1 November 2026 to 30 November 2026
01.11   RENT                 850.00
03.11   NOVATEL               32.99
18.11   CAR INSURANCE 5/9     41.50
24.11   STREAMING             10.99
"""
PERSIAN = """[Document: 03_bank_statement.txt (Chunk 1)]
1405/08/01 \u062a\u0627 1405/08/30
1405/08/02   A   150,000,000
1405/08/05   B   2,500,000
1405/08/20   C   8,700,000
1405/08/25   D   900,000
"""


@pytest.mark.parametrize("code", sorted(Q12))
def test_a_person_named_only_before_makes_a_follow_up(code):
    assert follow_up.is_follow_up(Q12[code])
    assert "previous question" in follow_up.prompt_note("Q11", Q12[code])
    assert follow_up.search_text(Q12[code], "Q11").startswith("Q11\n")


@pytest.mark.parametrize("question", OWN_SUBJECT)
def test_a_question_with_its_own_subject_is_none(question):
    assert not follow_up.names_nobody(question)


@pytest.mark.parametrize("code", sorted(Q26))
def test_october_is_not_in_the_statement_of_november(code):
    said = month_covered.reminder(Q26[code], PERSIAN if code == "fa" else STATEMENT, TODAY)
    assert "03_bank_statement.txt" in said and "do not show it" in said
    assert ("1405" if code == "fa" else "October 2026") in said
    assert said in answer_facts.reminder("", Q26[code], PERSIAN if code == "fa" else STATEMENT, TODAY) or code == "fa"


@pytest.mark.parametrize("code", sorted(NOVEMBER))
def test_nothing_is_said_about_a_covered_month(code):
    assert month_covered.reminder(NOVEMBER[code], STATEMENT, TODAY) == ""


def test_nothing_is_said_otherwise():
    said = month_covered.reminder
    assert said(Q26["en"], STATEMENT.replace("November", "October"), TODAY) == ""  # the statement of that month
    october = STATEMENT.replace("03_bank", "04_bank").replace("November", "October")
    assert said(Q26["en"], STATEMENT + "\n" + october, TODAY) == ""  # beside another one
    assert said("How much do I have to pay in January?", STATEMENT, TODAY) == ""  # a month ahead
    assert said("How much may I pay by card?", STATEMENT, TODAY) == ""  # the verb "may"
    assert said("When is the school trip in October?", STATEMENT, TODAY) == ""  # no question about money
    assert said("What did I pay on 18 October 2026?", STATEMENT, TODAY) == ""  # a day, not a month
    assert said(Q26["en"], "[Document: bill.txt (Chunk 1)]\n1 November 2025 to 31 August 2026\nTotal 286.40", TODAY) == ""
    assert "October 2025" in said("How much did I pay in October 2025?", STATEMENT, TODAY)
