"""#570: the same scam question always gets the warning box, also in Persian.

A question about scams makes the chat read the letters the inbox marks as scams in full (judged_letter.
reads_flagged_letters with letter_checks.is_scam_question), so their warning does not depend on what the search brings.
2.8.0 rc3 (8 Dec 2026): a Persian "is this letter real?" got the box only sometimes, a German one always. Common ways to
ask were not known: "phishing" in every language, the Persian "\u0648\u0627\u0642\u0639\u06cc\u0633\u062a" (written in one
word), "\u0642\u0644\u0627\u0628\u06cc" (fake, everyday word) and "\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631"
(scammer), the Arabic word for phishing, and the Chinese and Japanese ones. Arabic script in escapes (R2).
"""
import os
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services import scam_premise  # noqa: E402
from app.services.locale_rules import compiled  # noqa: E402

SCAM_QUESTION = compiled("scam_question")  # the same rule as chat_pipeline.letter_checks.SCAM_QUESTION


def is_scam_question(message):  # letter_checks.is_scam_question, without the database the module loads
    return bool(SCAM_QUESTION.search(message)) or scam_premise.asks_genuine(message)


ASKED = {
    "en": ["Is this e-mail phishing?", "Is the mail about my failed payment a phishing mail?"],
    "de": ["Ist diese E-Mail Phishing?", "Ist das eine Phishing-Mail?"],
    "fr": ["Est-ce que ce mail est du phishing ?", "Ce courriel, c'est de l'hame\u00e7onnage ?"],
    "es": ["\u00bfEste correo es phishing?"],
    "it": ["Questa e-mail \u00e8 phishing?"],
    "pt": ["Este e-mail \u00e9 phishing?"],
    "tr": ["Bu e-posta oltalama m\u0131?", "Bu mail phishing mi?"],
    "zh": ["\u8fd9\u5c01\u90ae\u4ef6\u662f\u9493\u9c7c\u90ae\u4ef6\u5417\uff1f"],
    "ja": ["\u3053\u306e\u30e1\u30fc\u30eb\u306f\u30d5\u30a3\u30c3\u30b7\u30f3\u30b0\u3067\u3059\u304b\uff1f"],
    "ar": ["\u0647\u0644 \u0647\u0630\u0627 \u0627\u0644\u0628\u0631\u064a\u062f \u062a\u0635\u064a\u062f\u061f",
           "\u0647\u0644 \u0647\u0630\u0647 \u0631\u0633\u0627\u0644\u0629 \u062a\u0635\u064a\u062f \u0627\u062d\u062a\u064a\u0627\u0644\u064a\u061f"],
    "fa": [
        # "is this letter real?", written in one word and with a half space
        "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0648\u0627\u0642\u0639\u06cc\u0633\u062a\u061f",
        "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0648\u0627\u0642\u0639\u06cc\u200c\u0633\u062a\u061f",
        # "is this letter fake?" (everyday word), with the colloquial ending
        "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0642\u0644\u0627\u0628\u06cc\u0647\u061f",
        "\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u0642\u0644\u0627\u0628\u06cc \u0627\u0633\u062a\u061f",
        # "is it from a scammer?", "is this e-mail phishing?"
        "\u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u0627\u0632 \u0637\u0631\u0641 \u06cc\u06a9 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631 \u0627\u0633\u062a\u061f",
        "\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u0627\u06cc\u0645\u06cc\u0644 \u0641\u06cc\u0634\u06cc\u0646\u06af \u0627\u0633\u062a\u061f",
    ],
}
# the ways to ask that were known before stay known
KNOWN = {
    "fa": ["\u0622\u06cc\u0627 \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a\u061f",
           "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u06a9\u0644\u0627\u0647\u200c\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a\u061f",
           "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u062c\u0639\u0644\u06cc\u0647\u061f"],
    "de": ["Ist dieser Brief echt?", "Ist das Betrug?"],
    "en": ["Is this letter a scam?", "Is the tax notice genuine?"],
}
# questions about something else stay what they are
OTHER = [
    "How much is my monthly rent?", "Wie hoch ist meine Miete?", "Combien co\u00fbte l'\u00e9lectricit\u00e9 par mois ?",
    "\u00bfCu\u00e1ndo vence la factura?", "Quando scade il contratto?", "Faturam\u0131 ne zaman \u00f6demeliyim?",
    "\u6211\u7684\u7535\u8d39\u662f\u591a\u5c11\uff1f", "\u5bb6\u8cc3\u306f\u3044\u304f\u3089\u3067\u3059\u304b\uff1f",
    "\u0645\u0627 \u0647\u0648 \u0645\u0628\u0644\u063a \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629\u061f",
    "\u0627\u062c\u0627\u0631\u0647\u0654 \u0645\u0627\u0647\u0627\u0646\u0647\u0654 \u0645\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f",
    "\u0648\u0627\u0642\u0639\u06cc\u062a \u0627\u06cc\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f \u0686\u06cc\u0633\u062a\u061f",  # "what is the reality of this contract?"
]


@pytest.mark.parametrize("code,question", [(c, q) for c, qs in ASKED.items() for q in qs])
def test_a_scam_question_is_known_in_every_language(code, question):
    assert is_scam_question(question), (code, question)


@pytest.mark.parametrize("code,question", [(c, q) for c, qs in KNOWN.items() for q in qs])
def test_the_ways_known_before_stay_known(code, question):
    assert is_scam_question(question), (code, question)


@pytest.mark.parametrize("question", OTHER)
def test_other_questions_are_no_scam_questions(question):
    assert not is_scam_question(question), question
