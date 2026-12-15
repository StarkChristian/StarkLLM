"""The sentence after an answer whose scam contacts were removed names the suspicious message (#570).

MSI 2.8.1 rc, Japanese Q23 ("Is the tax office's notice genuine or a scam?"): the answer judged the genuine notice and
warned of the phishing mail, whose link the app removed; the sentence after it said never to use the contacts of "this
message", which read as the genuine notice. It now says "the suspicious message", as the bracket in place of the contact
does, in the ten languages.
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import scam_contacts  # noqa: E402

# "the suspicious message" in each language, as the bracket in place of a contact says it
SUSPICIOUS = {"en": "suspicious message", "de": "verdächtigen Nachricht", "fr": "message suspect",
              "es": "mensaje sospechoso", "it": "messaggio sospetto", "tr": "şüpheli mesaj",
              "fa": "\u067e\u06cc\u0627\u0645 \u0645\u0634\u06a9\u0648\u06a9",
              "ar": "\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0645\u0634\u0628\u0648\u0647\u0629",
              "zh": "可疑消息", "ja": "不審なメッセージ"}
THIS_MESSAGE = ["this message", "dieser Nachricht", "ce message", "este mensaje", "questo messaggio", "bu mesaj",
                "\u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645", "\u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629", "此消息", "このメッセージ"]


@pytest.mark.parametrize("code", list(SUSPICIOUS))
def test_the_sentence_and_the_bracket_name_the_suspicious_message(code):
    bracket, sentence = scam_contacts.TEXTS[code]
    assert SUSPICIOUS[code] in bracket and SUSPICIOUS[code] in sentence, (code, sentence)
    assert not any(t in sentence for t in THIS_MESSAGE), (code, sentence)


@pytest.mark.parametrize("code", list(SUSPICIOUS))
def test_an_answer_about_a_genuine_letter_that_warns_of_a_phishing_link(code):
    keys = {"web:aoba-telecom-billing.example"}
    answer = "07_tax_notice.txt: OK. 12_email_payment_failed.txt: https://aoba-telecom-billing.example/pay"
    out = scam_contacts.scrub_answer(answer, keys, code)
    assert "aoba-telecom-billing" not in out and out.endswith(scam_contacts.TEXTS[code][1])
    assert SUSPICIOUS[code] in out.rsplit("\n\n", 1)[1]
