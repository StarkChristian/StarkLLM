"""#619: the earliest end of a contract, the minimum term and the notice period kept apart (Topol 15 Dec 2026, Q17)."""
from datetime import date

import pytest

from app.services import contract_end, weekday_calendar

# the two lines of everyday-v1.1 04_phone_internet_contract.txt (minimum term, cancellation) and Q17, ten languages
DOCS = {
    "en": "Minimum term: 24 months (until 31 July 2027)\nCancellation: You can cancel with 30 days' notice to the end of the minimum term. After the minimum term the contract continues on a monthly rolling basis and can be cancelled at any time with 30 days' notice.",
    "de": "Mindestvertragslaufzeit: 24 Monate (bis 31.07.2027)\nKündigung: Sie können mit einer Frist von einem Monat zum Ende der Mindestvertragslaufzeit kündigen. Nach Ablauf der Mindestvertragslaufzeit läuft der Vertrag auf unbestimmte Zeit weiter und kann jederzeit mit einer Frist von einem Monat gekündigt werden.",
    "fr": "Durée d'engagement : 24 mois (jusqu'au 31 juillet 2027)\nRésiliation : vous pouvez résilier à tout moment par courrier ou depuis votre espace client. La résiliation prend effet 10 jours après la réception de votre demande. Si vous résiliez avant la fin de la période d'engagement, des frais de résiliation anticipée s'appliquent (article 9 des Conditions générales). Après la période d'engagement, le contrat se poursuit sans engagement.",
    "es": "Compromiso de permanencia: 24 meses (hasta el 31 de julio de 2027)\nBaja: puede solicitar la baja en cualquier momento con una antelación mínima de 2 días hábiles (teléfono, área de cliente o por escrito). Si la baja se produce antes de que finalice el compromiso de permanencia, se aplicará la penalización prevista en el apartado 9 de nuestras Condiciones Generales. Una vez finalizada la permanencia, el contrato se prorroga mes a mes y puede darse de baja sin penalización.",
    "it": "Durata minima promozionale (vincolo): 24 mesi, fino al 31 luglio 2027\nRecesso: puoi recedere in qualsiasi momento con un preavviso di 30 giorni. Se il contratto cessa prima del 31 luglio 2027, oltre al costo di disattivazione si applicano i costi di recesso anticipato indicati nell'art. 9 delle Condizioni Generali. Se il contratto cessa il 31 luglio 2027 o dopo, si paga solo il costo di disattivazione previsto dalla normativa. Al termine del vincolo il contratto prosegue a tempo indeterminato.",
    "tr": "Taahhüt süresi: 24 ay (31 Temmuz 2027'ye kadar)\nFesih: Aboneliğinizi dilediğiniz zaman sona erdirebilirsiniz; fesih talebiniz en geç 24 saat içinde işleme alınır. Taahhüt süresi dolmadan yapılan fesihlerde, Genel Abonelik Şartları'nın 9. bölümüne göre cayma bedeli uygulanır. Taahhüt süresi sonunda (31 Temmuz 2027) ya da sonrasında yapılan fesihlerde cayma bedeli alınmaz. Taahhüt süresi bitince aboneliğiniz taahhütsüz olarak aylık devam eder.",
    "ar": "\u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645 \u0627\u0644\u062f\u0646\u064a\u0627: 24 \u0634\u0647\u0631\u0627\u064b (\u062d\u062a\u0649 31 \u064a\u0648\u0644\u064a\u0648 2027)\n\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643: \u064a\u0645\u0643\u0646\u0643 \u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f \u0641\u064a \u0646\u0647\u0627\u064a\u0629 \u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645 \u0628\u0634\u0631\u0637 \u0625\u062e\u0637\u0627\u0631\u0646\u0627 \u0642\u0628\u0644\u0647\u0627 \u0628\u0640 30 \u064a\u0648\u0645\u0627\u064b \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644. \u0628\u0639\u062f \u0627\u0646\u062a\u0647\u0627\u0621 \u0645\u062f\u0629 \u0627\u0644\u0627\u0644\u062a\u0632\u0627\u0645 \u064a\u062a\u062c\u062f\u062f \u0627\u0644\u0639\u0642\u062f \u0634\u0647\u0631\u064a\u0627\u064b\u060c \u0648\u064a\u0645\u0643\u0646 \u0625\u0646\u0647\u0627\u0624\u0647 \u0641\u064a \u0623\u064a \u0648\u0642\u062a \u0628\u0625\u062e\u0637\u0627\u0631 \u0645\u062f\u062a\u0647 30 \u064a\u0648\u0645\u0627\u064b.",
    "fa": "\u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a \u062a\u0639\u0647\u062f: \u06f2\u06f4 \u0645\u0627\u0647 (\u062a\u0627 \u06f9 \u0645\u0631\u062f\u0627\u062f \u06f1\u06f4\u06f0\u06f6)\n\u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f: \u0634\u0645\u0627 \u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0628\u0627 \u0627\u0637\u0644\u0627\u0639 \u06a9\u062a\u0628\u06cc \u062d\u062f\u0627\u0642\u0644 \u06f3\u06f0 \u0631\u0648\u0632 \u067e\u06cc\u0634 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a \u062a\u0639\u0647\u062f\u060c \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0631\u0627 \u0628\u0631\u0627\u06cc \u067e\u0627\u06cc\u0627\u0646 \u0647\u0645\u0627\u0646 \u0645\u062f\u062a \u0641\u0633\u062e \u06a9\u0646\u06cc\u062f. \u067e\u0633 \u0627\u0632 \u067e\u0627\u06cc\u0627\u0646 \u062d\u062f\u0627\u0642\u0644 \u0645\u062f\u062a\u060c \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0628\u0647 \u0635\u0648\u0631\u062a \u0645\u0627\u0647\u200c\u0628\u0647\u200c\u0645\u0627\u0647 \u0627\u062f\u0627\u0645\u0647 \u0645\u06cc\u200c\u06cc\u0627\u0628\u062f \u0648 \u0647\u0631 \u0632\u0645\u0627\u0646 \u0628\u0627 \u06f3\u06f0 \u0631\u0648\u0632 \u0627\u0637\u0644\u0627\u0639 \u0642\u0628\u0644\u06cc \u0642\u0627\u0628\u0644 \u0641\u0633\u062e \u0627\u0633\u062a.",
    "zh": "合约期：24个月（至2027年7月31日）\n终止合约：您可在合约期届满时终止合约，但须至少提前30日提出。合约期满后，合约自动按月续延，您可随时提出终止，提前30日通知即可。",
    "ja": "■最低利用期間：24か月（2027年7月31日まで）\n最低利用期間の満了をもって解約する場合は、満了日の30日前までにお申し出ください。最低利用期間の経過後は1か月単位の自動更新となり、30日前までのお申し出によりいつでも解約できます。",
}
Q17 = {
    "en": "If I cancel my phone and internet contract today, when is the earliest date it can end?",
    "de": "Wenn ich meinen Telefon- und Internetvertrag heute kündige, wann endet er frühestens?",
    "fr": "Si je résilie aujourd'hui mon contrat box et mobile, à partir de quelle date au plus tôt peut-il prendre fin sans frais de résiliation anticipée ?",
    "es": "Si hoy pido la baja de mi contrato de teléfono e internet, ¿cuál es la primera fecha en la que puede terminar sin pagar penalización?",
    "it": "Se oggi do disdetta del contratto telefono e internet, qual è la prima data in cui può cessare senza pagare i costi di recesso anticipato?",
    "tr": "Telefon ve internet aboneliğimi bugün iptal etmek istesem, cayma bedeli ödemeden en erken hangi tarihte sona erebilir?",
    "ar": "\u0625\u0630\u0627 \u0623\u0644\u063a\u064a\u062a \u0639\u0642\u062f \u0627\u0644\u0625\u0646\u062a\u0631\u0646\u062a \u0648\u0627\u0644\u0645\u062d\u0645\u0648\u0644 \u0627\u0644\u064a\u0648\u0645\u060c \u0641\u0645\u0627 \u0623\u0642\u0631\u0628 \u062a\u0627\u0631\u064a\u062e \u064a\u0645\u0643\u0646 \u0623\u0646 \u064a\u0646\u062a\u0647\u064a \u0641\u064a\u0647\u061f",
    "fa": "\u0627\u06af\u0631 \u0647\u0645\u06cc\u0646 \u0627\u0645\u0631\u0648\u0632 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0627\u06cc\u0646\u062a\u0631\u0646\u062a \u0648 \u062a\u0644\u0641\u0646 \u0647\u0645\u0631\u0627\u0647\u0645 \u0631\u0627 \u0641\u0633\u062e \u06a9\u0646\u0645\u060c \u0632\u0648\u062f\u062a\u0631\u06cc\u0646 \u062a\u0627\u0631\u06cc\u062e\u06cc \u06a9\u0647 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062a\u0645\u0627\u0645 \u0645\u06cc\u200c\u0634\u0648\u062f \u06a9\u06cc \u0627\u0633\u062a\u061f",
    "zh": "如果我今天申请退订宽带和手机合约，最早什么时候能终止？",
    "ja": "今日、光回線とスマホの契約の解約を申し出たら、最短でいつ契約が終わりますか？",
}

TODAY = date(2026, 12, 15)
# the notice period each contract gives (es: two working days, tr: 24 hours; none counted)
LAST_DAY = {"en": "Thursday, 1 July 2027", "de": "Wednesday, 30 June 2027", "fr": "Wednesday, 21 July 2027",
            "es": None, "it": "Thursday, 1 July 2027", "tr": None, "ar": "Thursday, 1 July 2027",
            "fa": "Thursday, 1 July 2027", "zh": "Thursday, 1 July 2027", "ja": "Thursday, 1 July 2027"}


def _doc(code):
    return "[Document: 04_phone_internet_contract.txt]\n" + DOCS[code]


@pytest.mark.parametrize("code", list(DOCS))
def test_q17_the_end_of_the_minimum_term_and_the_last_day_for_notice(code):
    facts = contract_end.section(TODAY, Q17[code], _doc(code), "solar" if code == "fa" else "gregorian")
    assert facts.startswith("CONTRACT END FACTS")
    assert "[04_phone_internet_contract.txt]: the minimum term ends on" in facts and "Saturday, 31 July 2027" in facts
    assert "never add the notice period to the end of the minimum term" in facts
    assert "the contract ends at the earliest on" in facts
    if LAST_DAY[code]:
        assert f"the notice must reach them by {LAST_DAY[code]}" in facts or f"(= {LAST_DAY[code]})" in facts
        assert "notice given today is in time" in facts
    else:
        assert "Notice period" not in facts


def test_too_late_for_the_end_of_the_minimum_term():
    facts = contract_end.section(date(2027, 7, 10), Q17["en"], _doc("en"))
    assert "later than Thursday, 1 July 2027: too late for an end on Saturday, 31 July 2027" in facts


def test_a_minimum_term_that_is_over():
    facts = contract_end.section(date(2027, 9, 1), Q17["en"], _doc("en"))
    assert "the minimum term ended on Saturday, 31 July 2027; it is over" in facts


@pytest.mark.parametrize("question", ["What is my monthly price?", "Wie hoch ist die Aktivierungsgebühr?",
                                      "\u6708\u8d39\u662f\u591a\u5c11\uff1f"])
def test_no_facts_for_other_questions(question):
    assert contract_end.section(TODAY, question, _doc("en")) == ""


def test_no_facts_without_a_minimum_term():
    assert contract_end.section(TODAY, Q17["en"], "[Document: lease.txt]\nNotice period: 3 months.") == ""


def test_in_the_prompt_with_the_date_facts():
    part = weekday_calendar.prompt_part(TODAY, Q17["de"], _doc("de"))
    assert "CONTRACT END FACTS" in part and "Wednesday, 30 June 2027" in part
