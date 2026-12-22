"""Asked whether it can write with the user in a language, the app says yes itself: also for "with me", for Persian and Arabic
typed in Latin letters, and against the denials a small model wrote (qwen3:8b, 20 December 2026: 10 of 12 in German)."""
import pytest

from app.services import about_languages, about_question
from app.services.about_facts import model_info

ASKED = [
    ("Kannst du mit mir auf Persisch schreiben?", "de", ("fa",)), ("Können Sie mit mir auf Farsi chatten?", "de", ("fa",)),
    ("Can you chat with me in Farsi?", "en", ("fa",)), ("Could you please write to me in Persian?", "en", ("fa",)),
    ("Peux-tu discuter avec moi en persan ?", "fr", ("fa",)), ("¿Puedes chatear conmigo en persa?", "es", ("fa",)),
    ("Puoi chattare con me in persiano?", "it", ("fa",)), ("Benimle Farsça sohbet edebilir misin?", "tr", ("fa",)),
    ("你能和我用波斯语聊天吗？", "zh", ("fa",)), ("私とペルシア語で話せますか？", "ja", ("fa",)),
    ("\u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u0627\u0644\u062a\u062d\u062f\u062b \u0645\u0639\u064a \u0628\u0627\u0644\u0641\u0627\u0631\u0633\u064a\u0629\u061f", "ar", ("fa",)),
    ("\u0645\u06cc\u200c\u062a\u0648\u0646\u06cc \u0628\u0627 \u0645\u0646 \u0641\u0627\u0631\u0633\u06cc \u0686\u062a \u06a9\u0646\u06cc\u061f", "fa", ("fa",)), ("\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0628\u0627 \u0645\u0646 \u0628\u0647 \u0632\u0628\u0627\u0646 \u0641\u0627\u0631\u0633\u06cc \u0635\u062d\u0628\u062a \u06a9\u0646\u06cc\u062f\u061f", "fa", ("fa",)),
    ("mitooni ba man farsi chat koni?", "fa", ("fa",)), ("mitoni ba man farsi harf bezani", "fa", ("fa",)), ("Salam, farsi baladi?", "fa", ("fa",)),
    ("mumkin tehki arabi?", "ar", ()), ("momken te7ki ma3i 3arabi?", "ar", ()),
]
DENIED = [
    "Leider kann ich nicht mit Ihnen auf Persisch schreiben.", "Leider kann ich nicht direkt mit Ihnen auf Persisch schreiben.",
    "I cannot assist with Farsi chat.", "I'm sorry, but I cannot assist with Farsi chat requests.",
    "\u062f\u0631 \u062d\u0627\u0644 \u062d\u0627\u0636\u0631\u060c \u0645\u0646 \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0628\u0647 \u0632\u0628\u0627\u0646 \u0641\u0627\u0631\u0633\u06cc \u0686\u062a \u06a9\u0646\u0645.", "\u062e\u06cc\u0631\u060c \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0628\u0627 \u0634\u0645\u0627 \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u0686\u062a \u06a9\u0646\u0645.",
    "Je ne peux pas discuter avec vous en persan.", "No puedo chatear con usted en persa.", "Non posso chattare con lei in persiano.",
    "Sizinle Farsça sohbet edemiyorum.", "我无法和您用波斯语交流。", "あなたとペルシア語でチャットできません。",
]
OTHER_QUESTIONS = [
    "Kannst du mir den Brief auf Persisch schreiben?", "Can you write to the landlord in Persian?", "Can you help me with my Arabic homework?",
    "Can you chat with me about Farsi poetry?", "mitooni in name ro farsi tarjome koni?", "arabi coffee kitchen recipe", "farsi",
    "Kannst du mit mir den Vertrag auf Deutsch durchgehen?", "mumkin arabi", "Mumkin is a word in Turkish and in Arabic.",
]
OTHER_SENTENCES = [
    "I cannot help with Persian carpets.", "I cannot assist with Farsi chat requests that ask for personal data of others.",
    "Leider kann ich nicht mit Ihnen auf den Termin warten.", "Ich kann nicht direkt mit Ihnen auf der Karte suchen.",
    "Non posso chattare con lei in ufficio.",
]


@pytest.mark.parametrize("question,code,asked", ASKED)
def test_the_question_is_recognised(question, code, asked):
    found = about_question.find(question)
    assert found and found.kinds == ("languages",) and found.pure and found.code == code and found.asked == asked, found
    assert about_question.only_about_app(question)


@pytest.mark.parametrize("question", [q for q, c, _ in ASKED if c in ("fa", "ar") and q.isascii()])
def test_persian_and_arabic_in_latin_letters_are_answered_in_their_own_script(question):
    ready = about_question.turn(question, model_info("qwen3:8b"), "en").ready()
    letters = [c for c in ready if c.isalpha()]
    assert sum("\u0600" <= c <= "\u06ff" for c in letters) > 0.8 * len(letters), ready


@pytest.mark.parametrize("sentence", DENIED)
def test_the_denial_is_caught(sentence):
    assert about_languages.denied(sentence) and about_languages.denied(sentence, {"fa"})


@pytest.mark.parametrize("question", OTHER_QUESTIONS)
def test_a_task_is_no_question_about_the_languages(question):
    assert not about_question.only_about_app(question)


@pytest.mark.parametrize("sentence", OTHER_SENTENCES)
def test_another_sentence_is_no_denial(sentence):
    assert not about_languages.denied(sentence)
