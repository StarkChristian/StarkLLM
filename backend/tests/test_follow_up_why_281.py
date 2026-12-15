"""2.8.1-beta.2, ja F2 (MSI, qwen3.8:27b): "When is the bill due?" -> "What late fee applies?" -> 「なぜ請求されるのですか」
("Why would it be charged?"). The last question names nothing and has no pronoun; it was searched alone and answered
about the bill itself (the Q4 management fee) instead of the late fee. A short "why" question is a follow-up in the ten
languages, it is searched with the question before it, and the prompt names that question as its subject."""
import json

import pytest

from app.services.follow_up import is_follow_up, names_no_subject, previous_turn, prompt_note, search_text
from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)

WHY = {
    "en": "Why would I be charged?",
    "de": "Warum muss ich das zahlen?",
    "es": "¿Por qué se cobra?",
    "fr": "Pourquoi est-ce facturé ?",
    "it": "Perché viene addebitata?",
    "tr": "Neden ödemem gerekiyor?",
    "ar": "\u0644\u0645\u0627\u0630\u0627 \u064a\u062a\u0645 \u062a\u062d\u0635\u064a\u0644\u0647\u0627\u061f",
    "fa": "\u0686\u0631\u0627 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u0648\u062f\u061f",
    "zh": "为什么要收这笔钱？",
    "ja": "なぜ請求されるのですか",
}

# (the first question, the follow-up naming the late fee, the "why" follow-up) as in the kit of 2.8.1
CHAINS = {
    "ja": ("請求書の支払期限はいつですか？", "延滞金はいくらですか？", "なぜ請求されるのですか"),
    "de": ("Bis wann muss die Rechnung bezahlt sein?", "Welche Mahngebühr fällt an?", "Warum wird sie berechnet?"),
    "fa": ("\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u0642\u0628\u0636 \u06a9\u06cc \u0627\u0633\u062a\u061f",
           "\u062c\u0631\u06cc\u0645\u0647 \u062f\u06cc\u0631\u06a9\u0631\u062f \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f",
           "\u0686\u0631\u0627 \u0628\u0627\u06cc\u062f \u067e\u0631\u062f\u0627\u062e\u062a \u0634\u0648\u062f\u061f"),
}


@pytest.mark.parametrize("lang", sorted(WHY))
def test_a_short_why_question_is_a_follow_up_in_every_language(lang):
    assert is_follow_up(WHY[lang])


@pytest.mark.parametrize("question", [
    "Why is the notice period of my rental contract with Kranich three months long?",
    "Warum ist die Kündigungsfrist im Mietvertrag mit Kranich & Söhne drei Monate lang?",
    "なぜ賃貸借契約書の解約予告期間は三か月なのですか",
    "Neden kira sözleşmemdeki fesih bildirim süresi iki ay olarak belirlenmiş ve değiştirilemiyor?",
    "Who sent the letter about the late fee?",   # no "why", no pointing word
])
def test_a_long_why_question_or_a_question_that_names_its_subject_is_not(question):
    assert not is_follow_up(question)


@pytest.mark.parametrize("lang", sorted(CHAINS))
def test_the_why_follow_up_is_searched_with_the_late_fee_question_before_it(lang):
    first, late_fee, why = CHAINS[lang]
    history = [("user", first, None), ("assistant", "…", json.dumps({"evidence": []})),
               ("user", late_fee, None), ("assistant", "…", json.dumps({"evidence": []}))]
    question, _ = previous_turn(history)
    assert question == late_fee, "the immediately previous question, not the first one"
    assert search_text(why, question) == f"{late_fee}\n{why}"
    note = prompt_note(question)
    assert f'"{late_fee}"' in note and "same thing as that previous question" in note


def test_the_note_is_empty_without_a_previous_question_and_short_for_a_long_one():
    assert prompt_note(None) == "" and prompt_note("  \n ") == ""
    long_note = prompt_note("Wie viel " * 200)
    assert "…" in long_note and len(long_note) < 700
    assert "\n" not in prompt_note("Welche\nMahngebühr?")


def _chat_prompts(seen):
    return [m for m in seen if m and "CORE IDENTITY" in (m[0].get("content") or "")]


@pytest.mark.parametrize("lang", sorted(CHAINS))
def test_the_chat_names_the_previous_question_as_the_subject_of_a_why_follow_up(env, lang):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    first, late_fee, why = CHAINS[lang]
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "en"}
    r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": first})
    assert r.status_code == 200, r.text
    chat_id = int(r.headers["X-Chat-ID"])
    assert "follows on from" not in _chat_prompts(seen)[-1][-1]["content"]
    for message in (late_fee, why):
        r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": message, "chat_id": chat_id})
        assert r.status_code == 200, r.text
    prompt = _chat_prompts(seen)[-1]
    note = prompt_note(late_fee)
    # the last words before the answer, and behind the question itself
    assert prompt[-1]["role"] == "system" and note in prompt[-1]["content"]
    assert prompt[-2]["role"] == "user" and prompt[-2]["content"].startswith(why) and note in prompt[-2]["content"]
    assert note not in prompt[0]["content"]


@pytest.mark.parametrize("question", list(WHY.values()) + ["Und daf\u00fcr?", "And that one?", "What about it?"])
def test_a_follow_up_without_a_subject_of_its_own_gets_the_note(question):
    assert names_no_subject(question) and prompt_note("Welche Mahngeb\u00fchr f\u00e4llt an?", question)


@pytest.mark.parametrize("question", ["And how much is the rent in the contract?", "Und was kannst du alles?",
                                      "And when does this contract end, according to the letter?"])
def test_a_follow_up_with_a_subject_of_its_own_gets_no_note(question):
    assert not names_no_subject(question) and prompt_note("What does the invoice say about the amount?", question) == ""


def test_the_rent_question_after_the_invoice_question_is_answered_for_the_rent(env):  # noqa: F811
    # characterization "with_documents": the note pulled the answer back to the invoice (Rechnung.txt instead of
    # Mietvertrag.txt) although the question names the rent
    client, headers, ws_id, seen, reply, history = env
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "en"}
    r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": "What does the invoice say about the amount?"})
    assert r.status_code == 200, r.text
    chat_id = int(r.headers["X-Chat-ID"])
    r = client.post("/api/v1/chat/", headers=headers,
                    json={**body, "message": "And how much is the rent in the contract?", "chat_id": chat_id})
    assert r.status_code == 200, r.text
    prompt = _chat_prompts(seen)[-1]
    assert prompt[-2]["content"].startswith("And how much is the rent in the contract?")
    assert all("follows on from" not in (m.get("content") or "") for m in prompt)
