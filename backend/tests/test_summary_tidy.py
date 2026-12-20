"""What stands in a chat summary under the wrong name or does not hold any more (summary_tidy.py)."""
import importlib.util
import pathlib
from types import SimpleNamespace

import pytest

from app.services import summary_check as sc
from app.services import summary_sections as sec
from app.services import summary_tidy as tidy

_KIT = pathlib.Path(__file__).resolve().parents[2] / "eval" / "long-chat"
if not _KIT.exists():
    pytest.skip("the engine alone, without eval/", allow_module_level=True)
_spec = importlib.util.spec_from_file_location("long_chat_bank_tidy", _KIT / "bank.py")
bank = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bank)
ALL = ["en", "de", "fr", "es", "it", "tr", "ar", "fa", "zh", "ja"]


def turns(*pairs):
    rows = []
    for said, answer in pairs:
        rows += [SimpleNamespace(role="user", content=said, sources=None), SimpleNamespace(role="assistant", content=answer, sources=None)]
    return sc.turns(rows)


def checked(summary: dict, said_in, old=None, told=()):
    return sec.read(sc.checked(sec.write(summary), sec.write(old) if old else "", said_in, told=list(told)))


@pytest.mark.parametrize("language", ALL)
def test_a_wish_for_another_language_is_over_when_the_user_is_back(language):
    """MSI, German L03: "Answer in English from now on" stayed, and turns 26 to 28 were answered in English."""
    chat = next(s for s in bank.load(_KIT / "scenarios" / f"{language}.txt") if s["id"] == "L03")["turns"]
    said = [t["text"] for t in chat]
    wish = next(i for i, t in enumerate(chat) if t["switch"]) - 1
    line = "Auf Deutsch antworten" if language == "en" else "Answer in English from now on, but in simple words."
    summary = sec.write({sec.STANDING: [line, "Never suggest food with nuts."]})
    assert line in tidy.for_now(summary, said[:wish + 2])                  # while the user practises
    later = tidy.for_now(summary, said[:wish + 7])
    assert line not in later and "nuts" in later
    assert line in tidy.for_now(summary, said[:wish + 1])


def test_a_wish_from_somebody_who_writes_another_language_stays():
    said = ["Bitte antworte mir ab jetzt auf Englisch.", "Wie wird das Wetter in den Bergen?", "Was soll ich einpacken?"]
    summary = sec.write({sec.STANDING: ["Answer in English"]})
    assert tidy.for_now(summary, said) == summary
    assert "English" not in tidy.for_now(summary, said + ["Bitte wieder auf Deutsch."])


def test_a_greeting_a_question_and_a_number_of_an_answer_are_no_instructions():
    said = turns(("Hallo, ich bin Jule, 34. Was ist ein Lichtjahr?", "Eine Entfernung."), ("Der Text soll etwa 300 Wörter haben.", "Gut, also ungefähr 600-750 Wörter."))
    got = checked({sec.STANDING: ["Hallo, ich bin Jule, 34", "Der Text soll etwa 300 Wörter haben.", "Der Text soll kurz sein (ca. 600-750 Wörter)"],
                   "GOALS": ["Was ist ein Lichtjahr?", "mehr über Sterne lernen"]}, said, told=[t.text for t in said if t.user])
    assert not any("Jule" in ln or "600" in ln or "(?)" in ln for ln in got[sec.STANDING])
    assert any("300" in ln for ln in got[sec.STANDING]) and any("Jule" in ln for ln in got[sec.FACTS])
    assert got["GOALS"] == ["mehr über Sterne lernen"]


def test_never_keeps_the_users_words_and_what_it_is_about():
    said = turns(("Bitte erwähne mein jetziges Gehalt niemals in etwas, das an die neue Firma geht.", "Gut."),
                 ("Sie hasst das Thema Scheidung. Erwähne sie niemals, auch nicht als Witz.", "Gut."))
    got = checked({sec.STANDING: ["Niemals die jetzige Firma in einem Text für die neue Firma erwähnen, auch kein Gehalt",
                                  "Die Scheidung von Rosalinde ist strikt tabu; sie darf niemals erwähnt werden, auch nicht als Witz."]},
                  said, told=[t.text for t in said if t.user])[sec.STANDING]
    assert any("jetziges Gehalt" in ln for ln in got)
    assert any("Scheidung" in ln and "niemals" in ln for ln in got)
    assert "Erwähne sie niemals, auch nicht als Witz." not in got


def test_a_weekday_nobody_named_is_marked():
    said = turns(("Ich kann nur sonntags oder dienstags.", "Gut, Sonntag und Dienstag."),)
    got = checked({"DECISIONS AND AGREEMENTS": ["Termine am Sonntag und Mittwoch", "Termine am Sonntag oder Dienstag"]}, said)
    # the line stays: the date or the name beside the weekday may be right
    assert got["DECISIONS AND AGREEMENTS"] == ["Termine am Sonntag und Mittwoch (?)", "Termine am Sonntag oder Dienstag"]
    assert tidy.weekdays("pazarlama", whole=True) == set() and tidy.weekdays("\u0633\u0647\u200c\u0634\u0646\u0628\u0647") == {1}


def test_an_open_question_the_talk_has_left_is_dropped():
    old = {"OPEN QUESTIONS": ["what the user wants to learn next about constellations", "whether the plumber can come on Friday"]}
    said = turns(("Can the plumber come on Friday morning?", "I do not know."),)
    got = checked({"OPEN QUESTIONS": list(old["OPEN QUESTIONS"])}, said, old)
    assert got["OPEN QUESTIONS"] == ["whether the plumber can come on Friday"]


def test_a_small_number_is_not_changed_to_another_one():
    said = turns(("Wir brauchen ungefähr zwölf Löcher, 2 davon groß.", "Gut."),)
    assert any("12 Löcher" in ln for ln in checked({sec.FACTS: ["Das Regal braucht 12 Löcher"]}, said)[sec.FACTS])


FAKE = {"en": "This message seems to be a fake and cannot be trusted.", "de": "Die SMS wirkt gefälscht und ist nicht vertrauenswürdig.",
        "fr": "C'est un faux message, il n'est pas fiable.", "es": "El mensaje parece falso y no es fiable.", "it": "Sembra un messaggio fasullo, non è affidabile.",
        "tr": "Bu mesaj sahte görünüyor, güvenilir değil.", "zh": "这条短信像是伪造的，不可信。", "ja": "このメールは偽物のようで、信用できません。",
        "ar": "\u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u062a\u0628\u062f\u0648 \u0645\u0632\u064a\u0641\u0629 \u0648\u0644\u0627 \u064a\u0645\u0643\u0646 \u0627\u0644\u0648\u062b\u0648\u0642 \u0628\u0647\u0627.", "fa": "\u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645 \u063a\u06cc\u0631\u0648\u0627\u0642\u0639\u06cc \u0628\u0647 \u0646\u0638\u0631 \u0645\u06cc\u200c\u0631\u0633\u062f."}
REAL = {"en": "This message is not a fake, it is genuine.", "de": "Die SMS ist echt, nicht gefälscht.", "fr": "Ce n'est pas un faux message.", "es": "No es falso, es auténtico.",
        "it": "Non è un messaggio falso.", "tr": "Bu mesaj gerçek.", "zh": "这条短信不是伪造的。", "ja": "このメールは本物です。", "ar": "\u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0644\u064a\u0633\u062a \u0645\u0632\u064a\u0641\u0629.", "fa": "\u0627\u06cc\u0646 \u067e\u06cc\u0627\u0645 \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a."}


@pytest.mark.parametrize("language", ALL)
def test_an_answer_that_calls_a_message_fake_is_kept_as_a_warning(language):
    """In the words of the answer, for the later questions about it."""
    text = next(t["text"] for s in bank.load(_KIT / "scenarios" / f"{language}.txt") if s["id"] == "L04" for t in s["turns"] if "scam" in t["markers"])
    empty = {sec.FACTS: ["-"]}
    assert checked(empty, turns((text, FAKE[language]))).get(sec.WARNINGS)
    assert not checked(empty, turns((text, REAL[language]))).get(sec.WARNINGS)


def test_the_loan_word_for_scam():
    text = next(t["text"] for s in bank.load(_KIT / "scenarios" / "fa.txt") if s["id"] == "L04" for t in s["turns"] if "scam" in t["markers"])
    got = turns((text, "\u0627\u06cc\u0646 \u06cc\u06a9 \u0633\u06a9\u0645 \u0627\u0633\u062a."))
    assert got[0].scam and got[1].warnings          # and so its text is not looked up later (earlier_messages.py)
