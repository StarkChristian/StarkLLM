"""A last day to cancel is only named when the contract and the question leave no doubt (services/notice_end.py,
notice_question.py). Reviews of 20 Dec 2026; every contract here is invented."""
import re
from datetime import date

import pytest

from app.services import answer_facts, contract_end, digit_notes, notice_end, solar_hijri, weekday_calendar
from test_notice_before_the_end import GYM, UNTIL

TODAY = date(2026, 12, 20)


def _doc(text, name="gym.txt"):
    return f"[Document: {name} (Page 1)]\n{text}\n\n"


def _both(question, passages, today=TODAY):
    """(the prompt part, what stands behind the question)."""
    prompt = weekday_calendar.prompt_part(today, question, passages)
    return prompt, " ".join(answer_facts.reminder(prompt, question, passages, today))


def _is_silent(question, passages, today=TODAY):
    prompt, behind = _both(question, passages, today)
    assert notice_end.last_day(question, passages, today) is None
    assert "last day to give notice" not in prompt and "notice period of the documents: " not in prompt
    # a period of the question itself may be counted from today
    assert re.search(r"\d", question) or not re.search(r"\+ \d+ (?:days|weeks|months) =", prompt)
    assert not re.search(r"20\d\d|14\d\d", behind) and "Begin" not in behind
    return behind


# 1. The contracts of the two reviews: (number, documents, question, the right day or "" when there is none or the contract
# leaves it open, the day the app names). 2.8.3 ordered or stated a wrong day in most of them. A day beside "" is a loss that
# is accepted; a day the app names has to be the right one.
PAIRS = [
    (1, {"gym.txt": "Fitnessstudio Vital. Vertragsbeginn: 01.04.2026. Vertragsende: 31.03.2027. Der Vertrag verlängert sich um 12 Monate, wenn er nicht drei Monate vor Ablauf gekündigt wird."},
     "Bis wann kann ich kündigen?", "2026-12-31", "2026-12-31"),
    (2, {"handy.txt": "Mobilfunkvertrag. Mindestlaufzeit bis 15.01.2027. Kündigungsfrist: 1 Monat zum Ende der Mindestlaufzeit. Danach verlängert sich der Vertrag auf unbestimmte Zeit und ist monatlich kündbar."},
     "Kann ich meinen Handyvertrag noch kündigen?", "2026-12-15", ""),
    (3, {"gym.txt": "City Gym membership. The welcome discount ends on 31 March 2027. Cancel in writing one month before the end of the membership term."},
     "Until when can I cancel my membership?", "", ""),
    (4, {"strom.txt": "Stromvertrag. Die Preisbindung endet am 30.06.2027. Kündigung: sechs Wochen vor Ende der Vertragslaufzeit."},
     "Bis wann kann ich den Stromvertrag kündigen?", "", ""),
    (5, {"phone.txt": "Phone contract. Contract ends 31 March 2027. Notice: 10 working days before the end of the contract."},
     "What is the last day to cancel?", "2027-03-17", ""),
    (6, {"abo.txt": "Zeitungsabo. Vertragsende: 31.01.2027. Die Kündigung muss spätestens 15 Werktage vor Vertragsende eingehen."},
     "Bis wann muss ich kündigen?", "2027-01-13", ""),
    (7, {"gym.txt": "Vertragsende: 31.03.2027. Kündigung einen Monat vor Ablauf."},
     "Kann ich meinen Vertrag im März noch kündigen?", "", ""),
    (8, {"gym.txt": "Membership ends 31 March 2027. Cancel one month before the end."},
     "Can I still cancel my membership in mid-March?", "", ""),
    (9, {"gym.txt": "Vertragsende: 31.03.2027. Kündigung einen Monat vor Ablauf. Ihre Kündigung vom 10.12.2026 haben wir erhalten."},
     "Kann ich die Kündigung meiner Mitgliedschaft noch zurücknehmen?", "", ""),
    (10, {"gym.txt": "Membership ends 31 March 2027. Cancel one month before the end. Your cancellation of 3 December 2026 is confirmed."},
     "Can I still undo the cancellation of my membership?", "", ""),
    (11, {"gym.txt": "Membership ends 31 March 2027. Cancel one month before the end. We confirm your cancellation of 3 December 2026; your membership is terminated."},
     "Until when do I have to cancel?", "", ""),
    (12, {"lease.txt": "Lease. The lease ends on 30 June 2027. The landlord must give notice three months before the end. The tenant must give notice one month before the end."},
     "Until when can I cancel my lease?", "2027-05-30", ""),
    (13, {"miete.txt": "Mietvertrag. Das Mietverhältnis endet am 30.06.2027. Der Vermieter kann sechs Monate vor Ablauf kündigen."},
     "Bis wann kann ich als Mieter kündigen?", "", ""),
    (14, {"lease.txt": "Lease ends on 31 August 2027. Amendment of 1 October 2026: the lease now ends on 31 December 2027. Notice: two months before the end."},
     "What is the last day I can give notice?", "2027-10-31", ""),
    (15, {"phone.txt": "Contract ends 31 March 2027. Notice: one month before the end. Amendment: from 1 July 2026 the notice is three months before the end."},
     "What is the last day to cancel?", "2026-12-31", ""),
    (16, {"contract.txt": "Phone contract. Contract ends 31 March 2027. Notice: one month before the end.", "amendment.txt": "Amendment to the phone contract of 1 October 2026. The contract now ends on 31 March 2028. All other terms stay the same."},
     "Until when can I cancel my phone contract?", "2028-02-29", ""),
    (17, {"contract.txt": "Phone contract. Contract ends 31 March 2027. Notice: one month before the end.", "letter.txt": "Dear customer, we confirm your cancellation. Your phone contract ends on 31 March 2027."},
     "Can I still cancel my phone contract?", "", ""),
    (18, {"gym.txt": "Contract ends 30 June 2027. Cancel one and a half months before the end."},
     "What is the last day to cancel?", "2027-05-15", ""),
    (19, {"gym.txt": "Vertragsende: 30.06.2027. Kündigung eineinhalb Monate vor Ablauf."},
     "Bis wann kann ich kündigen?", "2027-05-15", ""),
    (20, {"vers.txt": "Versicherung. Ablauf: 30.06.2027. Kündigung ein Vierteljahr vor Ablauf."},
     "Bis wann kann ich die Versicherung kündigen?", "2027-03-30", ""),
    (21, {"ins.txt": "Insurance policy. The policy expires on 30 June 2027. Notice: one quarter before the policy expires."},
     "Until when can I cancel the insurance?", "2027-03-30", ""),
    (22, {"ins.txt": "Insurance policy. The policy expires on 30 June 2027. Cancel no earlier than 3 months and no later than 1 month before it expires."},
     "Until when can I cancel the insurance?", "2027-05-30", ""),
    (23, {"job.txt": "Arbeitsvertrag. Kündigungsfrist: vier Wochen zum Monatsende. Ab einer Betriebszugehörigkeit von mehr als zwei Jahren gilt die gesetzliche Frist."},
     "Bis wann kann ich meinen Job kündigen?", "", ""),
    (24, {"job.txt": "Arbeitsvertrag. Kündigungsfrist: sechs Wochen zum Quartalsende."},
     "Bis wann kann ich kündigen?", "2027-02-17", ""),
    (25, {"job.txt": "Arbeitsvertrag. Kündigungsfrist: drei Monate zum Quartalsende."},
     "Bis wann kann ich kündigen?", "2026-12-31", ""),
    (26, {"miete.txt": "Wohnraummietvertrag. Die Kündigung muss spätestens am dritten Werktag eines Kalendermonats zum Ablauf des übernächsten Monats eingehen. Kündigungsfrist: drei Monate."},
     "Bis wann muss ich kündigen?", "2027-01-05", ""),
    (27, {"abo.txt": "Zeitungsabo. Nach dem ersten Jahr monatlich kündbar. Das erste Jahr endet am 31.10.2026. Kündigungsfrist: zwei Wochen zum Monatsende."},
     "Bis wann kann ich das Abo kündigen?", "2027-01-17", ""),
    (28, {"abo.txt": "Zeitungsabo, Beginn 1.9.2026. Nach dem ersten Jahr monatlich kündbar mit einer Frist von zwei Wochen zum Monatsende."},
     "Bis wann kann ich das Abo kündigen?", "2027-08-17", ""),
    (29, {"news.txt": "Newspaper subscription since 1 September 2026. Free gift for subscribing for twelve issues. Cancel two weeks before the end of any month."},
     "Can I still cancel the newspaper this month?", "", ""),
    (30, {"news.txt": "Newspaper subscription. Cancel two weeks before the end of any month."},
     "Can I still cancel my subscription for the end of December?", "", ""),
    (31, {"abo.txt": "Zeitschriftenabo. Kündigungsfrist: vier Wochen zum Monatsende."},
     "Kann ich das Abo noch zum 31. Dezember kündigen?", "", ""),
    (32, {"job.txt": "Arbeitsvertrag. Kündigungsfrist: sechs Wochen zum Quartalsende."},
     "Kann ich meinen Job noch zum Jahresende kündigen?", "", ""),
    (33, {"gym.txt": "Membership ends 31 March 2027, then renews for 12 months. Cancel one month before the end."},
     "Can I still cancel my membership before the end of this year?", "", ""),
    (34, {"gym.txt": "Vertragsende: 31.12.2026. Kündigung drei Monate vor Ablauf, sonst verlängert er sich um ein Jahr."},
     "Ist es zu spät, den Vertrag zu kündigen?", "2026-09-30", "2026-09-30"),
    (35, {"gym.txt": "Gym membership. Ends 31 March 2027. Notice: one month before the end.", "phone.txt": "Phone contract. Ends 15 February 2027. Notice: two months before the end."},
     "Can I still cancel my phone?", "2026-12-15", ""),
    (36, {"gym.txt": "Gym membership. Ends 31 March 2027. Notice: one month before the end.", "phone.txt": "Phone contract. Ends 15 February 2027. Notice: two months before the end."},
     "Until when can I cancel my car insurance?", "", ""),
    (37, {"gym.txt": "Fitnessvertrag bis 31.03.2027, Kündigung einen Monat vor Ablauf. Schließfachmiete: Kündigung zwei Wochen vor Ablauf."},
     "Bis wann kann ich das Schließfach kündigen?", "", ""),
    (38, {"gym.txt": "Gym membership. The personal trainer package ends on 31 January 2027. The membership must be cancelled two months before the end of the term."},
     "Can I still cancel my gym membership?", "", ""),
    (39, {"car.txt": "Car insurance. The insurance year ends on 31 December. The policy must be cancelled one month before the end of the insurance year."},
     "Can I still cancel my car insurance?", "2026-11-30", ""),
    (40, {"kfz.txt": "Kfz-Versicherung. Versicherungsjahr endet am 30.06.2027. Kündigung spätestens einen Monat vor Ablauf des Versicherungsjahres."},
     "Bis wann kann ich die Versicherung kündigen?", "2027-05-30", "2027-05-30"),
    (41, {"salle.txt": "Abonnement salle de sport. Fin du contrat : 31 mars 2027. Résiliation au plus tard deux mois avant la fin du contrat, sinon renouvellement pour 12 mois."},
     "Jusqu'à quand puis-je résilier ?", "2027-01-31", "2027-01-31"),
    (42, {"tel.txt": "Contrat téléphone. L'offre promotionnelle prend fin le 28 février 2027. Préavis : un mois avant la fin du contrat."},
     "Puis-je encore résilier mon contrat de téléphone ?", "", ""),
    (43, {"bail.txt": "Bail. Fin du bail : 30 juin 2027. Le congé doit arriver au plus tard 10 jours ouvrables avant la fin du bail."},
     "Quel est le dernier jour pour résilier ?", "2027-06-16", ""),
    (44, {"gim.txt": "Gimnasio. El contrato termina el 31 de marzo de 2027. Hay que avisar 15 días hábiles antes del fin del contrato."},
     "¿Hasta cuándo puedo cancelar?", "2027-03-10", ""),
    (45, {"luz.txt": "Contrato de luz. Fin del contrato: 30 de abril de 2027. Preaviso de un mes antes del vencimiento. Se renueva por 12 meses."},
     "¿Todavía estoy a tiempo de cancelar el contrato de luz?", "2027-03-30", "2027-03-30"),
    (46, {"palestra.txt": "Palestra. Scadenza del contratto: 31 marzo 2027. Disdetta 30 giorni prima della scadenza."},
     "Entro quando posso disdire?", "2027-03-01", "2027-03-01"),
    (47, {"tel.txt": "Contratto telefono. Lo sconto scade il 31 gennaio 2027. Disdetta: due mesi prima della scadenza del contratto."},
     "Posso ancora disdire il contratto del telefono?", "", ""),
    (48, {"spor.txt": "Spor salonu üyeliği. Sözleşme bitiş tarihi: 31 Mart 2027. Fesih, bitişten bir ay önce yazılı bildirilmelidir."},
     "Üyeliğimi en geç ne zaman iptal edebilirim?", "2027-02-28", "2027-02-28"),
    (49, {"spor.txt": "Spor salonu üyeliği. Sözleşme bitiş tarihi: 31 Mart 2027. Fesih, sözleşme bitiminden 10 iş günü önce bildirilmelidir."},
     "Üyeliğimi en geç ne zaman iptal edebilirim?", "2027-03-17", ""),
    (50, {"gym.txt": "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647. \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f2\u06f9 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5. \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u06a9\u062a\u0628\u06cc \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f."},
     "\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "2027-02-18", "2027-02-18"),
    (51, {"gym.txt": "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647. \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f2\u06f9 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5. \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f."},
     "\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "", ""),
    (52, {"gym.txt": "\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647. \u062a\u062e\u0641\u06cc\u0641 \u062f\u0631 \u067e\u0627\u06cc\u0627\u0646 \u06f3\u06f0 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5 \u062a\u0645\u0627\u0645 \u0645\u06cc\u200c\u0634\u0648\u062f. \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f."},
     "\u0647\u0646\u0648\u0632 \u0648\u0642\u062a \u062f\u0627\u0631\u0645 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0627\u0634\u06af\u0627\u0647 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "", ""),
    (53, {"gym.txt": "\u0639\u0642\u062f \u0627\u0644\u0646\u0627\u062f\u064a. \u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027. \u064a\u062c\u0628 \u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 \u0634\u0647\u0631 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0642\u062f."},
     "\u0647\u0644 \u0645\u0627 \u0632\u0627\u0644 \u0644\u062f\u064a \u0648\u0642\u062a \u0644\u0625\u0644\u063a\u0627\u0621 \u0639\u0642\u062f \u0627\u0644\u0646\u0627\u062f\u064a\u061f", "2027-02-28", "2027-02-28"),
    (54, {"gym.txt": "\u0639\u0642\u062f \u0627\u0644\u0646\u0627\u062f\u064a. \u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027. \u064a\u062c\u0628 \u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 10 \u0623\u064a\u0627\u0645 \u0639\u0645\u0644 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0642\u062f."},
     "\u062d\u062a\u0649 \u0645\u062a\u0649 \u064a\u0645\u0643\u0646\u0646\u064a \u0625\u0644\u063a\u0627\u0621 \u0639\u0642\u062f \u0627\u0644\u0646\u0627\u062f\u064a\u061f", "2027-03-17", ""),
    (55, {"lease.txt": "Lease ends 30 June 2027. Notice must reach us by the 1st of the month, two months before the end of the lease."},
     "What is the last day to give notice?", "2027-04-01", ""),
    (56, {"internet.txt": "Internetvertrag. Vertragsende 31.03.2027. Kündigung bis spätestens 15. Februar 2027, einen Monat vor Ablauf genügt nicht."},
     "Bis wann kann ich kündigen?", "2027-02-15", ""),
    (57, {"gym.txt": "Membership ends 31 March 2027. Cancel one month before the end."},
     "Can my gym still cancel my membership?", "", ""),
    (58, {"gym.txt": "Membership ends 31 March 2027. Cancel one month before the end. Freezing the membership is possible only until 30 November."},
     "Can I still freeze my membership instead of cancelling?", "", ""),
    (59, {"job.txt": "Befristeter Arbeitsvertrag. Das Arbeitsverhältnis endet am 31.08.2027. Während der Laufzeit: Kündigungsfrist vier Wochen zum Monatsende."},
     "Bis wann kann ich spätestens kündigen?", "2027-08-03", ""),
    (60, {"lease.txt": "Lease. Start 1 July 2025, fixed until 30 June 2026, then extended by one year at a time. Notice: three months before the end of the term."},
     "Until when can I cancel my lease?", "2027-03-30", ""),
    (61, {"internet.txt": "Internetvertrag. Mindestlaufzeit bis 28.02.2027. Kündigung einen Monat vor Ablauf. Die Kündigung muss bis dahin bei uns eingegangen sein."},
     "Reicht es, wenn ich am 28. Januar den Brief abschicke, oder ist es dann zu spät?", "", ""),
    (62, {"power.txt": "Power contract. Contract ends 31 January 2027. Notice: one month before the end. The letter must arrive by then."},
     "Can I still cancel my power contract if I send the letter on 31 December?", "", ""),
    (63, {"gym.txt": "Gym membership 2025, ends 31 March 2027. Notice: three months before the end. Replaced by the new contract of 1 November 2026.", "gym-new.txt": "Gym membership, new contract of 1 November 2026. Ends 31 October 2027. Notice: one month before the end."},
     "Until when can I cancel my gym membership?", "2027-09-30", ""),
    (64, {"handy.txt": "Handyvertrag. Vertragsende: 31.03.2027. Kündigung drei Monate vor Ablauf. Das Datenpaket kann einen Tag vor Ablauf gekündigt werden."},
     "Bis wann kann ich das Datenpaket kündigen?", "2027-03-30", ""),
    (65, {"phone.txt": "Phone contract. Contract ends 31 March 2027. Cancel 30 days before the end. After 31 March 2027 the contract runs monthly."},
     "Is it too late to cancel my phone contract?", "2027-03-01", ""),
    (66, {"tv.txt": "Streaming subscription. Next renewal: 15 January 2027. Cancel at least 24 hours before renewal."},
     "Until when can I cancel the streaming subscription?", "2027-01-14", ""),
    (67, {"gym.txt": "Fitnessvertrag. Vertragsende: 31.03.2027. Er verlängert sich um 12 Monate, wenn er nicht vor Ablauf gekündigt wird."},
     "Kann ich meinen Vertrag noch kündigen?", "2027-03-31", ""),
    (68, {"gym.txt": "Gym membership. The membership ends on 31 March 2027. It renews for 12 months unless you cancel before the end of the term."},
     "Can I still cancel my membership?", "2027-03-31", ""),
    (69, {"gym.txt": "Gym membership. The membership ends on 31 March 2027. It renews for 12 months unless you cancel before the end of the term."},
     "Until when can I cancel?", "2027-03-31", ""),
    (70, {"gim.txt": "Gimnasio. El contrato termina el 31 de marzo de 2027. Se renueva por 12 meses si no cancela antes del vencimiento."},
     "¿Todavía puedo cancelar el contrato del gimnasio?", "2027-03-31", ""),
    (71, {"salle.txt": "Salle de sport. Fin du contrat : 31 mars 2027. Il est reconduit pour 12 mois sauf résiliation avant la fin du contrat."},
     "Puis-je encore résilier mon contrat ?", "2027-03-31", ""),
    (72, {"gym.txt": "Fitnessvertrag. Vertragsende: 31.03.2027. Der Vertrag verlängert sich um 12 Monate, wenn er nicht einen Monat vor Ablauf gekündigt wird."},
     "Kann ich meinen Vertrag noch kündigen?", "2027-02-28", "2027-02-28"),
    (73, {"spor.txt": "Spor salonu sözleşmesi. Bitiş tarihi: 31 Mart 2027. Kampanya fiyatı geçerlidir. Bitişten önce iptal edilmezse 12 ay uzar."},
     "Sözleşmemi hâlâ iptal edebilir miyim?", "2027-03-31", ""),
]


@pytest.mark.parametrize("number, documents, question, right, named", PAIRS, ids=[str(p[0]) for p in PAIRS])
def test_no_wrong_day_in_the_contracts_of_the_reviews(number, documents, question, right, named):
    passages = "".join(_doc(text, name) for name, text in documents.items())
    if not named:
        assert _is_silent(question, passages).startswith("If the question is about ending a contract: ") or number == 61  # no word about cancelling
        return
    assert named == right
    prompt, behind = _both(question, passages)
    found = notice_end.last_day(question, passages, TODAY)
    assert str(found.last) == named and prompt.count("\n- last day to give notice ([") == 1
    assert "end of the contract as written: " in behind and "notice period as written: " in behind and "Show these three" in behind
    assert "Begin" not in behind and "exactly" not in behind


# 2. More contracts and questions that leave a doubt
END = "The contract ends on 31 March 2027. "
ONE = END + "Cancel one month before the end."
WHEN = "Until when can I cancel?"
DE = "Der Vertrag endet am 31.03.2027. "
BIS = "Bis wann kann ich k\u00fcndigen?"


@pytest.mark.parametrize("question, text", [
    (WHEN, "The contract ends on 31 March 2027 at the earliest. Cancel one month before the end."),
    (WHEN, END + "Cancel two to three months before the end."),
    (WHEN, END + "Cancel one month before the end of the trial."),
    (WHEN, END + "Cancel one month before the discount ends."),
    (WHEN, END + "Cancel one month before the end of the quarter."),
    (WHEN, END + "We may cancel one month before the end."),
    (WHEN, END + "Cancel one month before the end, two months if you joined before 2025."),
    (WHEN, END + "Cancel one month before the end. Since 1 October 2026 the notice is three months."),
    (WHEN, END + "Cancel one month before the end. Cancellation by 15 January avoids the fee."),
    (WHEN, END + "The warranty ends on 1 May 2028. Cancel one month before the end."),
    (WHEN, END + "Cancel one month before the end. The contract was extended until 31 March 2028."),
    (WHEN, END + "Cancel one month before the end. It was cancelled in November."),
    (WHEN, END + "Cancel one month before the end. In Bavaria the notice is longer."),
    (WHEN, END + "Do not cancel one month before the end."),
    (WHEN, END + "It is enough to cancel one day, not one month before the end."),
    (WHEN, END + "Cancelling less than one month before the end costs a fee."),
    (WHEN, END + "If you cancel one month before the end you get a gift."),
    (WHEN, END + "Cancel one month before the end. After that it can be cancelled at any time."),
    (WHEN, "The discount contract ends on 31 March 2027. Cancel one month before the end."),
    ("Can my wife still cancel my contract?", ONE),
    ("Can I cancel after the end?", ONE),
    ("Can I still cancel this month?", ONE),
    ("Can I still cancel next week?", ONE),
    ("Can I still cancel the cancellation?", ONE),
    ("Can I still cancel my flight?", ONE),
    ("Can I still cancel in March?", ONE),
    ("Can I still cancel without a fee?", ONE),
    ("Until when can the landlord cancel my contract?", ONE),
    ("Can I still cancel if I move?", ONE),
    (BIS, DE + "Kündigung einen Monat vor Ablauf der Probezeit."),
    (BIS, DE + "Die Kündigung des Zusatzpakets ist einen Monat vor Ablauf möglich."),
    (BIS, DE + "Kündigung zwei bis drei Monate vor Ablauf."),
    (BIS, DE + "Kündigung einen Monat vor Ablauf. Bei Umzug Kündigung mit 14 Tagen."),
    ("Kann mein Vermieter den Vertrag noch kündigen?", DE + "Kündigung einen Monat vor Ablauf."),
    ("Kann ich fristlos kündigen?", DE + "Kündigung einen Monat vor Ablauf."),
    (BIS, "Der Vertrag endet nicht am 31.03.2027. Kündigung einen Monat vor Ablauf."),
    ("¿Puede mi casero cancelar el contrato?", "El contrato termina el 31 de marzo de 2027. Preaviso: tres meses antes del fin del contrato."),
    ("¿Hasta cuándo puedo cancelar el contrato?", "El contrato termina el 31 de marzo de 2027. El arrendador puede cancelar tres meses antes del fin del contrato."),
    ("Spor salonu sözleşmemi iptal edebilir mi?", "Sözleşme bitiş tarihi: 31 Mart 2027. Fesih, bitişten bir ay önce bildirilmelidir."),
    ("\u0622\u06cc\u0627 \u0628\u0627\u0634\u06af\u0627\u0647 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u062f \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u062f\u061f", "\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f2\u06f9 \u0627\u0633\u0641\u0646\u062f \u06f1\u06f4\u06f0\u06f5. \u0641\u0633\u062e \u0628\u0627\u06cc\u062f \u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u0639\u0644\u0627\u0645 \u0634\u0648\u062f."),
    ("\u0647\u0644 \u064a\u0645\u0643\u0646 \u0644\u0644\u0646\u0627\u062f\u064a \u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f\u061f", "\u064a\u0646\u062a\u0647\u064a \u0627\u0644\u0639\u0642\u062f \u0641\u064a 31 \u0645\u0627\u0631\u0633 2027. \u064a\u062c\u0628 \u0627\u0644\u0625\u0644\u063a\u0627\u0621 \u0642\u0628\u0644 \u0634\u0647\u0631 \u0645\u0646 \u0646\u0647\u0627\u064a\u0629 \u0627\u0644\u0639\u0642\u062f."),
    ("Il proprietario può disdire il contratto?", "Il contratto scade il 31 marzo 2027. Disdetta un mese prima della scadenza."),
])
def test_a_doubt_gives_no_day(question, text):
    _is_silent(question, _doc(text))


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
])
def test_a_question_about_something_else_or_with_a_reason_gets_no_day(code, question):
    for today in (TODAY, date(2027, 3, 10)):
        _is_silent(question, _doc(GYM[code]), today)


# 3. a minimum term without an end date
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
def test_a_minimum_term_without_a_certain_end_gives_no_day(code, text):
    _is_silent(UNTIL[code], _doc(text))
    _is_silent("If I give notice today, when does the contract end?", _doc(text))


def test_the_sentence_behind_the_question_when_the_day_stays_open():
    behind = _is_silent("Until when can I cancel?", _doc("Notice: six weeks before the end of the quarter."))
    assert behind == SILENT


SILENT = ("If the question is about ending a contract: StarkLLM could not work out the last day to cancel with certainty. Name no last day, "
          "do not calculate one, and do not say whether it is still in time or too late. Quote the notice clause and the end date as "
          "written, say what is unclear, and recommend checking with the provider.")


@pytest.mark.parametrize("code, question", [
    ("de", "Reicht es, wenn ich am 28. Januar den Brief abschicke, oder ist es dann zu sp\u00e4t?"), ("de", "Was passiert, wenn ich im Februar k\u00fcndige?"),
    ("de", "Wie verhindere ich, dass sich der Vertrag verl\u00e4ngert? Ich will die Verl\u00e4ngerung verhindern."),
    ("en", "Is it enough if I post the letter on 28 January?"), ("en", "When must I tell them I am leaving?"), ("en", "What is the last date for notice?"),
    ("fr", "Si j'envoie la lettre le 28 janvier, est-ce trop tard ?"), ("fr", "Quel est le dernier jour pour \u00e9viter la reconduction ?"),
    ("es", "\u00bfBasta con enviar la carta el 28 de enero?"), ("es", "\u00bfCu\u00e1l es el \u00faltimo d\u00eda para avisar?"),
    ("it", "Basta spedire la lettera il 28 gennaio?"), ("tr", "Mektubu 28 Ocak'ta g\u00f6ndersem \u00e7ok mu ge\u00e7 olur?"), ("tr", "Yenilenmesin istiyorum, son g\u00fcn ne zaman?"),
    ("ar", "\u0647\u0644 \u064a\u0643\u0641\u064a \u0623\u0646 \u0623\u0631\u0633\u0644 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0641\u064a 28 \u064a\u0646\u0627\u064a\u0631\u061f"),
    ("fa", "\u0627\u06af\u0631 \u0646\u0627\u0645\u0647 \u0631\u0627 \u06f2\u06f8 \u0698\u0627\u0646\u0648\u06cc\u0647 \u067e\u0633\u062a \u06a9\u0646\u0645 \u06a9\u0627\u0641\u06cc \u0627\u0633\u062a\u061f"),
    ("fa", "\u062a\u0627 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0628\u0627\u06cc\u062f \u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f \u0631\u0627 \u0627\u0639\u0644\u0627\u0645 \u06a9\u0646\u0645\u061f"),
    ("zh", "\u6211 1 \u6708 28 \u65e5\u5bc4\u4fe1\u8fd8\u6765\u5f97\u53ca\u5417\uff1f"), ("ja", "1\u670828\u65e5\u306b\u624b\u7d19\u3092\u51fa\u305b\u3070\u9593\u306b\u5408\u3044\u307e\u3059\u304b\uff1f"),
])
def test_a_question_about_ending_without_the_word_is_told_that_no_day_is_certain(code, question):
    """Check of 20 Dec 2026, no. 61: a letter to be posted, nothing about cancelling, so nothing stood behind the question."""
    assert SILENT in _both(question, _doc(GYM[code]))[1]


@pytest.mark.parametrize("code, question", [
    ("en", "When does the contract start?"), ("en", "Is it enough if I post the letter with the meter reading on 3 January?"), ("en", "How much is the monthly fee?"),
    ("en", "Did you notice the price on page two?"), ("en", "When is my membership renewed?"), ("de", "Wann wird der n\u00e4chste Beitrag abgebucht?"),
    ("de", "Bis wann muss ich den Brief mit dem Z\u00e4hlerstand abschicken?"), ("de", "Reicht es, wenn ich die Rechnung am 28. Januar bezahle?"),
    ("de", "Wann wurde mir der Brief geschickt?"), ("fr", "\u00c0 votre avis, quel est le prix ?"), ("es", "\u00bfHasta cu\u00e1ndo puedo pagar la cuota?"),
    ("it", "Entro quando devo pagare la quota?"), ("tr", "Aidat ne zaman \u00f6denir?"), ("ar", "\u0645\u062a\u0649 \u064a\u0628\u062f\u0623 \u0627\u0644\u0639\u0642\u062f\u061f"), ("fa", "\u0647\u0632\u06cc\u0646\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"),
    ("zh", "\u6bcf\u6708\u8d39\u7528\u662f\u591a\u5c11\uff1f"), ("ja", "\u6708\u4f1a\u8cbb\u306f\u3044\u304f\u3089\u3067\u3059\u304b\uff1f"),
])
def test_a_question_about_something_else_is_told_nothing_about_ending(code, question):
    assert "ending a contract" not in _both(question, _doc(GYM[code]))[1]


@pytest.mark.parametrize("question", ["\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0639\u0636\u0648\u06cc\u062a\u0645 \u0631\u0627 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "\u062a\u0627 \u06a9\u06cc \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0644\u063a\u0648 \u06a9\u0646\u0645\u061f", "\u0622\u062e\u0631\u06cc\u0646 \u0631\u0648\u0632 \u0644\u063a\u0648 \u0639\u0636\u0648\u06cc\u062a \u06a9\u06cc \u0627\u0633\u062a\u061f"])
def test_the_persian_member_who_does_not_cancel(question):
    """"If the member does not cancel in writing a month before the end of the term": "member" is the membership of the question."""
    end = "\u067e\u0627\u06cc\u0627\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u06f3\u06f1 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7. "
    clause = "\u0627\u06af\u0631 \u0639\u0636\u0648 \u062a\u0627 \u06cc\u06a9 \u0645\u0627\u0647 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u062f\u0648\u0631\u0647 \u06a9\u062a\u0628\u0627\u064b \u0644\u063a\u0648 \u0646\u06a9\u0646\u062f\u060c \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u0645\u062f\u06cc\u062f \u0645\u06cc\u200c\u0634\u0648\u062f."
    assert str(notice_end.last_day(question, _doc(end + clause), TODAY).last) == "2027-02-28"
    _is_silent(question, _doc(end + clause.replace("\u06cc\u06a9 \u0645\u0627\u0647", "\u06f1\u06f0 \u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc")))  # ten working days


# contract_end.py: no minimum term, and a start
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
    assert [end for _, end in contract_end.terms(_doc(line))] == [date(2028, 4, 30)]


def _as_the_model_reads(text):
    """As chat() sends a passage (chat_pipeline/citations.py): a Solar Hijri date and a native number have a note behind them."""
    return digit_notes.annotate(solar_hijri.annotate(text))


def _in_digits(text, zero):
    return re.sub(r"\d", lambda m: chr(ord(zero) + int(m.group(0))), text)  # \d also finds the native digits


NATIVE = [p for p in PAIRS if re.search("[\u0600-\u06ff]", "".join(p[1].values()))]


@pytest.mark.parametrize("zero", ["", "0", "\u0660", "\u06f0"], ids=["as written", "latin", "arabic", "persian"])
@pytest.mark.parametrize("number, documents, question, right, named", NATIVE, ids=[str(p[0]) for p in NATIVE])
def test_the_notes_for_the_model_do_not_hide_the_day(number, documents, question, right, named, zero):
    """MSI, 20 Dec 2026: the app named no day for a Persian contract, the notes read as a second number and a second date."""
    written = {f: _in_digits(t, zero) if zero else t for f, t in documents.items()}
    plain = "".join(_doc(t, f) for f, t in written.items())
    noted = "".join(_doc(_as_the_model_reads(t), f) for f, t in written.items())
    day = notice_end.last_day(question, noted, TODAY)
    assert day == notice_end.last_day(question, plain, TODAY)
    assert (day.last.isoformat() if day else "") == named
    prompt, behind = _both(question, noted)
    assert ("last day to give notice" in prompt) == bool(named) and ("Worked out by StarkLLM" in behind) == bool(named)


def test_a_portuguese_contract_gives_its_day_and_a_doubt_gives_none():
    text = ("Contrato de academia.\nO contrato termina em 31/03/2027.\n"
            "O cancelamento deve ser feito com 1 mês de antecedência do fim do contrato.")
    p = notice_end.last_day("Qual é o último dia para cancelar?", _doc(text), TODAY)
    assert p and (p.n, p.unit, p.end, p.last) == (1, "months", date(2027, 3, 31), date(2027, 2, 28))
    for doubt in ("Confirmamos o seu cancelamento.", "O contrato pode ser cancelado a qualquer momento."):
        assert notice_end.last_day("Qual é o último dia para cancelar?", _doc(text + "\n" + doubt), TODAY) is None


def test_a_russian_contract_gives_its_day_and_a_doubt_gives_none():
    # the question in English: the rules of the question (notice_question) know no Russian yet
    text = ("Договор с фитнес-клубом.\nДоговор заканчивается 31.03.2027.\n"
            "О расторжении необходимо сообщить за 1 месяц до окончания договора.")
    p = notice_end.last_day("What is the last day to cancel?", _doc(text), TODAY)
    assert p and (p.n, p.unit, p.end, p.last) == (1, "months", date(2027, 3, 31), date(2027, 2, 28))
    for doubt in ("Мы подтверждаем расторжение вашего договора.", "Договор можно расторгнуть в любое время."):
        assert notice_end.last_day("What is the last day to cancel?", _doc(text + "\n" + doubt), TODAY) is None


def test_a_hindi_contract_gives_its_day_and_a_doubt_gives_none():
    # the question in English: the rules of the question (notice_question) know no Hindi yet
    text = ("जिम की सदस्यता का अनुबंध।\nअनुबंध 31 मार्च 2027 को समाप्त होता है।\n"
            "अनुबंध की समाप्ति से कम से कम 1 महीने पहले नोटिस देकर अनुबंध रद्द किया जा सकता है।")
    p = notice_end.last_day("What is the last day to cancel?", _doc(text), TODAY)
    assert p and (p.n, p.unit, p.end, p.last) == (1, "months", date(2027, 3, 31), date(2027, 2, 28))
    for doubt in ("हम आपके रद्दीकरण की पुष्टि करते हैं।", "अनुबंध किसी भी समय रद्द किया जा सकता है।"):
        assert notice_end.last_day("What is the last day to cancel?", _doc(text + "\n" + doubt), TODAY) is None
