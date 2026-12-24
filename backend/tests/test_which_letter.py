"""2.9.0-beta.1, Windows test PC: eleven letters in several languages, nothing attached, and "Combien dois-je payer
pour cette lettre uniquement ?" was answered with the amount of a German fine (147,00 EUR), without saying which letter
it was. "This letter" with no letter attached and no letter in front of the user now gets the question which letter is
meant, or, when one letter clearly fits the question's words, that letter alone, named in front of the answer
(services/which_letter.py). Persian is stored escaped (scripts/check-languages.py)."""
import uuid
from datetime import datetime, timedelta

import pytest

from app.services import this_document, which_letter
from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)

FA_LETTER = ("\u0627\u062e\u0637\u0627\u0631\u06cc\u0647 \u0634\u0647\u0631\u062f\u0627\u0631\u06cc \u062a\u0647\u0631\u0627\u0646: "
             "\u0639\u0648\u0627\u0631\u0636 \u0646\u0648\u0633\u0627\u0632\u06cc \u0633\u0627\u0644 \u06f1\u06f4\u06f0\u06f5 "
             "\u0628\u0647 \u0645\u0628\u0644\u063a \u06f2\u066c\u06f5\u06f0\u06f0\u066c\u06f0\u06f0\u06f0 \u0631\u06cc\u0627\u0644 "
             "\u0631\u0627 \u062a\u0627 \u067e\u0627\u06cc\u0627\u0646 \u0645\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f.")
LETTERS = {
    "bussgeld-de.txt": "Bu\u00dfgeldbescheid der Stadt Leipzig. Geschwindigkeits\u00fcberschreitung am 02.12.2026. "
                       "Gesamtbetrag: 147,00 EUR, zahlbar bis 30.12.2026.",
    "amende-fr.txt": "Avis de contravention, Pr\u00e9fecture de Lyon. Stationnement g\u00eanant. Montant de l'amende : "
                     "90 \u20ac \u00e0 r\u00e9gler avant le 15 janvier 2027.",
    "awarez-fa.txt": FA_LETTER,
    "dentist-en.txt": "Smile Dental Practice, invoice 2291 for a cleaning on 4 December 2026. Amount due: 85.00 GBP.",
}
MARK = {"bussgeld-de.txt": "147,00", "amende-fr.txt": "Pr\u00e9fecture", "awarez-fa.txt": "\u062a\u0647\u0631\u0627\u0646",
        "dentist-en.txt": "Smile Dental"}
FR = "Combien dois-je payer pour cette lettre uniquement ?"
DE = "Wie viel muss ich f\u00fcr diesen Brief bezahlen?"
FA = "\u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0686\u0642\u062f\u0631 \u0628\u0627\u06cc\u062f \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f"
FA_NAMED_SUBJECT = ("\u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0634\u0647\u0631\u062f\u0627\u0631\u06cc "
                    "\u0686\u0642\u062f\u0631 \u0628\u0627\u06cc\u062f \u0628\u067e\u0631\u062f\u0627\u0632\u0645\u061f")
# the start of the question back, per language
ASKED = {"fr": "Aucune lettre n\u2019est jointe", "de": "An Ihrer Frage h\u00e4ngt kein Brief",
         "fa": "\u0647\u06cc\u0686 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc"}


# ------------------------------------------------------------------------------------------------ the words

@pytest.mark.parametrize("question", [FR, DE, FA, "How much do I have to pay for this letter only?",
                                      "\u00bfCu\u00e1nto tengo que pagar por esta carta?", "Bu mektup i\u00e7in ne kadar \u00f6demeliyim?",
                                      "\u8fd9\u5c01\u4fe1\u6211\u8981\u4ed8\u591a\u5c11\u94b1\uff1f"])
def test_this_letter_is_recognised_in_every_language(question):
    assert this_document.says_this(question)


@pytest.mark.parametrize("question", ["How much do I have to pay for all my letters?", "Was steht in meiner Stromrechnung?",
                                      "Combien dois-je payer ?"])
def test_other_letters_or_no_letter_are_not_this_letter(question):
    assert not this_document.says_this(question)


def test_only_subject_words_can_choose_a_letter():
    assert this_document.subject(FR).split() == ["uniquement"]
    assert this_document.subject(DE).split() == []


def test_the_question_back_exists_in_all_eleven_languages_with_the_names():
    assert set(which_letter.TEXTS) == {"en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt"}
    for code in which_letter.TEXTS:
        text = which_letter.question_text(["a.txt", "b.txt", "c.txt", "d.txt"], code)
        assert "a.txt" in text and "c.txt" in text and "d.txt" not in text and "{" not in text
        assert "{" not in which_letter._texts(code)[1].format(name="a.txt")


def test_no_clear_best_letter_means_asking():
    order, clear = which_letter.ranked(FR, list(LETTERS), LETTERS)
    assert not clear and order == list(LETTERS)  # nothing fits: the search's order


def test_a_subject_word_only_one_letter_has_makes_it_the_clear_one():
    order, clear = which_letter.ranked(FA_NAMED_SUBJECT, list(LETTERS), LETTERS)
    assert clear and order[0] == "awarez-fa.txt"


# ---------------------------------------------------------------------------------- the chat, with a fake model

def _add(ws_id, name, hours_ago=10):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        d = models.Document(workspace_id=ws_id, filename=name, filepath=f"/d/{uuid.uuid4().hex[:8]}_{name}",
                            file_type="txt", status=models.DocStatus.INDEXED,
                            created_at=datetime.utcnow() - timedelta(hours=hours_ago))
        db.add(d)
        db.commit()
        return d.id, d.filepath
    finally:
        db.close()


@pytest.fixture
def chat(env, monkeypatch):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    from app.services import retrieval_plan
    from app.services.chat_pipeline import letter_checks
    letters = dict(LETTERS)
    docs = {}

    def pieces():
        return [{"id": f"{n}_c1", "content": t, "metadata": {"file_name": n, "chunk": 1, "source": docs[n][1]}}
                for n, t in letters.items()]

    def use(names):
        letters.clear()
        letters.update({n: LETTERS[n] for n in names})
        docs.update({n: _add(ws_id, n, 0 if n == "amende-fr.txt" else 10) for n in names if n not in docs})
    use(LETTERS)
    # (the French fine was added just now: the one "just added" when the page names it)
    # a small workspace goes to the model whole: the search gives every letter, in the order of the file names
    monkeypatch.setattr(retrieval_plan, "retrieve", lambda rag, **k: (pieces(), []))
    monkeypatch.setattr(letter_checks, "_document_heads", lambda results, *a, **k: {
        r["metadata"]["file_name"]: r["content"] for r in results})
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "en"}

    def ask(message, **extra):
        before = len(seen)
        r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": message, **extra})
        assert r.status_code == 200, r.text
        prompts = [m for m in seen[before:] if m and "CORE IDENTITY" in (m[0].get("content") or "")]
        text = "\n".join(m.get("content") or "" for m in prompts[-1]) if prompts else None
        given = {n for n in LETTERS if text and MARK[n] in text}
        return int(r.headers["X-Chat-ID"]), r.json()["response"], given, text
    return ask, docs, use


@pytest.mark.parametrize("question, code", [(FR, "fr"), (DE, "de"), (FA, "fa")])
def test_this_letter_with_none_attached_asks_which_letter_and_does_not_guess(chat, question, code):
    ask, _, _ = chat
    _, answer, _, prompt = ask(question)
    assert prompt is None  # no model answer: nothing was picked silently
    assert answer.startswith(ASKED[code])
    assert "147,00" not in answer
    assert sum(name in answer for name in LETTERS) == which_letter.SHOWN


@pytest.mark.parametrize("value", ["0", "off"])
def test_the_switch_off_answers_as_before(chat, monkeypatch, value):
    """STARKLLM_THIS_LETTER_ASK=0: no question back and no line that names a letter; the model gets what the search
    gave, as before the fix."""
    monkeypatch.setenv("STARKLLM_THIS_LETTER_ASK", value)
    assert not which_letter.enabled()
    ask, _, _ = chat
    _, answer, given, prompt = ask(FR)
    assert prompt is not None and given == set(LETTERS)
    assert not answer.startswith(ASKED["fr"])
    _, answer, _, prompt = ask(FA_NAMED_SUBJECT)
    assert prompt is not None
    assert not answer.startswith(which_letter.TEXTS["fa"][1].format(name="awarez-fa.txt"))


def test_the_switch_is_on_unless_turned_off(monkeypatch):
    monkeypatch.delenv("STARKLLM_THIS_LETTER_ASK", raising=False)
    assert which_letter.enabled()
    monkeypatch.setenv("STARKLLM_THIS_LETTER_ASK", "1")
    assert which_letter.enabled()


def test_a_subject_only_one_letter_has_answers_from_it_and_names_it(chat):
    ask, _, _ = chat
    _, answer, given, _ = ask(FA_NAMED_SUBJECT)
    assert given == {"awarez-fa.txt"}
    assert answer.startswith(which_letter.TEXTS["fa"][1].format(name="awarez-fa.txt"))


def test_the_letter_just_added_is_still_the_one_meant(chat):
    ask, docs, _ = chat
    _, answer, given, _ = ask(FR, fresh_document_ids=[docs["amende-fr.txt"][0]])
    assert given == {"amende-fr.txt"}
    assert not answer.startswith(ASKED["fr"])


def test_the_only_letter_of_the_workspace_is_the_one_meant(chat):
    ask, _, use = chat
    use(["bussgeld-de.txt"])
    _, answer, given, _ = ask(DE)
    assert given == {"bussgeld-de.txt"}
    assert not answer.startswith(ASKED["de"])


def test_after_an_answer_about_one_letter_this_letter_is_that_letter(chat):
    ask, _, _ = chat
    chat_id, _, given, _ = ask("Que dit amende-fr.txt ?")
    assert given == {"amende-fr.txt"}
    _, answer, given, _ = ask(FR, chat_id=chat_id)
    assert given == {"amende-fr.txt"}
    assert not answer.startswith(ASKED["fr"])
