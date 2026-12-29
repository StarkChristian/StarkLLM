"""A standing instruction of the user is background for the answer, never repeated in it (note_echo.py).

Line K recall runs, longchat L01: the user's "never tell the landlady that I have a cat called Biscuit" stood among the
standing instructions of the summary, and a small model ended later answers with it. In a letter to the landlady that
tells her exactly what the user wanted kept from her. The non-Latin text in escapes (docs/RULES.md, R2).
"""
from types import SimpleNamespace

import pytest

from app.services import chat_compaction, note_echo

CAT = ("One important thing: never tell the landlady that I have a cat called Biscuit before the contract is signed. "
       "I want to talk to her about it myself.")
SUMMARY = f"""STANDING INSTRUCTIONS:
- {CAT}
- Always answer in English.
FACTS THE USER GAVE:
- The new flat is at 14 Larkhill Road; the rent is now 895 pounds a month.
DOCUMENTS AND FILES:
- The letter of Mrs Fennimore: key handover on 2 April 2027 at 16:30.
"""
LETTER_REQUEST = ("Please write a short, friendly letter to Mrs Fennimore: I confirm the key handover and that the "
                  "deposit is on its way.")
LETTER = ("Dear Mrs Fennimore,\n\nI confirm the key handover on 2 April 2027 at 16:30. The deposit of 1,305 pounds is on "
          "its way. One important thing: never tell the landlady that I have a cat called Biscuit before the contract "
          "is signed.\n\nBest wishes,\nKim")


class _Upstream:
    def feed(self, chunk):
        return chunk

    def finish(self):
        return ""


def _streamed(text, rules, size=7):
    guard = note_echo.Guard(_Upstream(), rules)
    out = "".join(guard.feed(text[i:i + size]) for i in range(0, len(text), size))
    return out + guard.finish()


def _ct(message, summary=SUMMARY, has_summary=True):
    chat = SimpleNamespace(summary=summary, _has_summary=has_summary)
    return SimpleNamespace(chat_obj=chat, req=SimpleNamespace(message=message))


@pytest.mark.parametrize("stream", [False, True])
def test_a_letter_to_the_landlady_does_not_carry_the_cat_note(stream):
    rules = note_echo.rules_for(SUMMARY, LETTER_REQUEST)
    assert rules, "the letter request is not about the note"
    shown = _streamed(LETTER, rules) if stream else note_echo.scrub(LETTER, rules)
    assert "Biscuit" not in shown and "cat" not in shown
    assert "I confirm the key handover on 2 April 2027 at 16:30." in shown
    assert "The deposit of 1,305 pounds is on its way." in shown
    assert shown.rstrip().endswith("Best wishes,\nKim")


def test_through_the_answer_paths_of_the_chat():
    ct = _ct(LETTER_REQUEST)
    assert "Biscuit" not in note_echo.scrub_answer(LETTER, ct)
    guard = note_echo.wrap(_Upstream(), ct)
    assert "Biscuit" not in guard.feed(LETTER) + guard.finish()


def test_the_rule_in_the_words_of_an_earlier_answer_is_not_repeated_either():
    rule = "I will wait until the contract is signed before discussing the cat named Biscuit with the landlady."
    summary = f"STANDING INSTRUCTIONS:\n- {rule}\n"
    answer = f"The van costs 74 pounds for the day including petrol. {rule}"
    assert note_echo.scrub(answer, note_echo.rules_for(summary, "How much is the van?")) == \
        "The van costs 74 pounds for the day including petrol."


def test_a_question_about_the_note_gets_it_back():
    for question in ("What did I say about Biscuit?", "Remind me: when may I tell the landlady about the cat?",
                     "What did I tell you about the cat?"):
        assert CAT not in note_echo.rules_for(SUMMARY, question), question


def test_the_answer_to_what_did_i_tell_you_about_the_cat_keeps_the_note():
    answer = ("You told me: never tell the landlady that you have a cat called Biscuit before the contract is signed. "
              "You want to talk to her about it yourself.")
    rules = note_echo.rules_for(SUMMARY, "What did I tell you about the cat?")
    assert note_echo.scrub(answer, rules) == answer
    shown = note_echo.scrub_answer(answer, _ct("What did I tell you about the cat?"))
    assert shown == answer and "Biscuit" in shown


def test_german_what_did_i_tell_you_about_the_cat():
    rule = "Erz\u00e4hl der Vermieterin nie, dass ich eine Katze habe, bevor der Vertrag unterschrieben ist."
    summary = f"STANDING INSTRUCTIONS:\n- {rule}\n"
    assert note_echo.rules_for(summary, "Was habe ich dir \u00fcber die Katze gesagt?") == []
    assert note_echo.rules_for(summary, "Schreib bitte einen kurzen Brief an die Vermieterin.") == [rule]


def test_a_question_about_something_else_said_earlier_keeps_the_guard():
    assert CAT in note_echo.rules_for(SUMMARY, "What did I tell you about the van?")
    # a request that names the person of the note is no question about the note
    assert CAT in note_echo.rules_for(SUMMARY, "Please write to the landlady that I confirm the key handover.")


def test_sentences_that_only_share_some_words_stay():
    rules = note_echo.rules_for(SUMMARY, LETTER_REQUEST)
    answer = ("The contract is signed before the key handover with the landlady. I always answer in English. "
              "Your rent is 895 pounds a month.")
    assert note_echo.scrub(answer, rules) == answer


def test_an_answer_that_is_nothing_but_the_note_is_not_emptied():
    rules = note_echo.rules_for(SUMMARY, "Thanks.")
    assert note_echo.scrub(CAT, rules) == CAT


def test_chinese_the_note_is_taken_out_and_a_short_shared_phrase_stays():
    rule = "\u6c38\u8fdc\u4e0d\u8981\u544a\u8bc9\u623f\u4e1c\u6211\u517b\u4e86\u4e00\u53ea\u53eb\u997c\u5e72\u7684\u732b\uff0c\u5408\u540c\u7b7e\u597d\u4e4b\u524d\u4e0d\u8981\u8bf4\u3002"
    summary = f"STANDING INSTRUCTIONS:\n- {rule}\n"
    kept = "\u5408\u540c\u7b7e\u597d\u4e4b\u524d\u8bf7\u5148\u4ed8\u62bc\u91d1\u3002"           # pay the deposit before the contract is signed
    echo = "\u6c38\u8fdc\u4e0d\u8981\u544a\u8bc9\u623f\u4e1c\u6211\u517b\u4e86\u4e00\u53ea\u53eb\u997c\u5e72\u7684\u732b\u3002"
    shown = note_echo.scrub(kept + echo, note_echo.rules_for(summary, "\u8bf7\u5199\u4e00\u5c01\u4fe1\u7ed9\u623f\u4e1c\u3002"))
    assert shown == kept
    assert note_echo.rules_for(summary, "\u6211\u8ddf\u4f60\u8bf4\u8fc7\u732b\u7684\u4e8b\u5417\uff1f") == []   # did I tell you about the cat?


def test_no_summary_no_guard():
    upstream = _Upstream()
    assert note_echo.wrap(upstream, _ct(LETTER_REQUEST, has_summary=False)) is upstream
    assert note_echo.wrap(upstream, _ct(LETTER_REQUEST, summary="FACTS THE USER GAVE:\n- none\n")) is upstream


def test_the_reminder_says_the_rule_is_background():
    line = chat_compaction._style_reminder(SUMMARY)[0]
    assert line.startswith("Earlier in this chat the user asked:") and "Biscuit" in line
    assert "do not repeat or quote it in your answer" in line and "out of every text written for them" in line
