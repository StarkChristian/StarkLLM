"""A turn about the chat itself searches no letter, or only a few passages, and the chat keeps its share of the window
(services/document_need.py, context_budget.HISTORY_SHARE). Test laptop, 20 Dec 2026: a German 32-turn budget chat got
3,500-6,000 tokens of letters every turn and gemma4:e4b answered "I could not find the budget in your documents".
No model, no network."""
from types import SimpleNamespace

import pytest

from app.services import context_budget as cb
from app.services import document_need as dn
from app.services import retrieval_plan
from app.services.untrusted import BEGIN_DATA, END_DATA


def row(role, content):
    return SimpleNamespace(role=role, content=content)


BUDGET = [row("user", t) if i % 2 == 0 else row("assistant", "Gut, notiert.") for i, t in enumerate([
    "Ich bekomme 2.310 Euro netto im Monat, mein Mann Elias 1.485 Euro.", "",
    "Unsere festen Kosten: Miete 1.120 Euro, Strom 84 Euro, Gas 96 Euro, Internet 39,90 Euro.", "",
    "Korrektur: Das Gas kostet nicht 96 Euro, sondern 118 Euro im Monat.", "",
    "Wir zahlen einen Kredit ab: 215 Euro im Monat bis November 2028.", "",
    "Miras Musikstunden kosten 48 Euro im Monat.", "",
    "Ich möchte jeden Monat 200 Euro für den Urlaub zurücklegen.", "",
    "Meine Mutter gibt uns 50 Euro im Monat dazu.", "",
])]


def route(message, rows=BUDGET, chat_answers=False):
    return dn.route(message, rows, names_documents=dn.names_documents(message), chat_answers=chat_answers)


# follow-ups about what the user said in this chat, ten languages: no letter is searched
@pytest.mark.parametrize("message", [
    "Welche Miete habe ich dir für die neue Wohnung genannt?", "What did I tell you about the rent?",
    "Qu'est-ce que je t'ai dit pour le loyer ?", "¿Qué te dije del alquiler?", "Cosa ti ho detto dell'affitto?",
    "Kira için sana ne söyledim?", "我跟你说过房租是多少？", "私が言った家賃はいくらですか？",
    "\u0645\u0627\u0630\u0627 \u0642\u0644\u062a \u0644\u0643 \u0639\u0646 \u0627\u0644\u0625\u064a\u062c\u0627\u0631\u061f",
    "\u062f\u0631\u0628\u0627\u0631\u0647 \u0627\u062c\u0627\u0631\u0647 \u0686\u06cc \u06af\u0641\u062a\u0645\u061f",
    "Danke, super!", "Thanks!", "Merci beaucoup", "Gracias", "Grazie mille", "Teşekkürler", "谢谢", "ありがとう",
    "\u0634\u0643\u0631\u0627", "\u0645\u0645\u0646\u0648\u0646",
])
def test_questions_about_the_chat_search_no_letter(message):
    assert route(message) == dn.NONE


def test_what_the_chat_answers_by_chat_reference_searches_no_letter():
    assert route("Wie viel bleibt dann übrig?", chat_answers=True) == dn.NONE


# the letter questions stay as they were, in ten languages
@pytest.mark.parametrize("message", [
    "Was steht im Brief der Vermieterin?", "What does the letter from the landlord say?",
    "Que dit la lettre du propriétaire ?", "¿Qué dice la carta del casero?", "Cosa dice la lettera del padrone di casa?",
    "Ev sahibinin mektubunda ne yazıyor?", "房东的信里写了什么？", "大家さんからの手紙には何と書いてありますか？",
    "\u0645\u0627\u0630\u0627 \u062a\u0642\u0648\u0644 \u0631\u0633\u0627\u0644\u0629 \u0627\u0644\u0645\u0627\u0644\u0643\u061f",
    "\u0646\u0627\u0645\u0647\u0654 \u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647 \u0686\u0647 \u0645\u06cc\u200c\u06af\u0648\u06cc\u062f\u061f",
    "Was habe ich dir über den Brief der Vermieterin gesagt?", "Danke! Was steht in meinem Mietvertrag?",
])
def test_letter_questions_are_searched_as_before(message):
    assert route(message) == dn.FULL


def test_a_question_whose_figure_the_user_gave_gets_few_passages():
    assert route("Wie viel kostet unser Gas jetzt im Monat?") == dn.FEW


def test_a_short_chat_or_a_new_topic_gets_the_search_as_before():
    assert route("Wie viel kostet unser Gas jetzt im Monat?", rows=BUDGET[:4]) == dn.FULL   # two messages of the user
    assert route("Wann muss ich die Stromnachzahlung überweisen?") == dn.FULL               # nothing of it in the chat
    assert route("Wie hoch ist unsere Wasserrechnung?") == dn.FULL
    assert route("Danke! Und wann muss ich zahlen?") == dn.FULL                              # a question after the thanks
    assert route("Welche Miete habe ich dir genannt?", rows=[]) == dn.FULL                   # no chat before


def test_decide_never_routes_a_document_turn_away(monkeypatch):
    monkeypatch.setattr(dn, "_earlier", lambda ct: BUDGET)
    base = dict(tool_result_turn=False, is_rag_intent=False, matched_filepaths=[], fresh_names=set())
    req = SimpleNamespace(chat_id=5, message="Welche Miete habe ich dir genannt?", use_web_search=False)
    assert dn.decide(SimpleNamespace(req=req, **base, chat_obj=None)) == dn.NONE
    assert dn.decide(SimpleNamespace(req=req, **{**base, "matched_filepaths": ["/a.pdf"]})) == dn.FULL  # follow-up of a letter answer
    assert dn.decide(SimpleNamespace(req=req, **{**base, "fresh_names": {"brief.pdf"}})) == dn.FULL     # "this letter"
    assert dn.decide(SimpleNamespace(req=SimpleNamespace(chat_id=None, message=req.message, use_web_search=False), **base)) == dn.FULL
    monkeypatch.setattr(dn, "_earlier", lambda ct: 1 / 0)
    assert dn.decide(SimpleNamespace(req=req, **base, chat_obj=None)) == dn.FULL   # any error: as before


def test_few_never_reads_the_whole_workspace(monkeypatch):
    calls = {}

    class Collection:
        def count(self):
            return 30

        def get(self, **kw):
            raise AssertionError("the whole workspace was read")

    class Rag:
        def get_or_create_collection(self, *a):
            return Collection()

        def query_merged(self, n_results, max_ws_chars, **kw):
            calls.update(n=n_results, chars=max_ws_chars)
            return [{"content": f"passage {i}", "metadata": {"source": f"f{i}.pdf"}} for i in range(n_results)], []

        def _compress_context(self, r):
            return r

    monkeypatch.setattr(retrieval_plan, "window", lambda *a: 32768)
    ws, _ = retrieval_plan.retrieve(Rag(), model="m", provider="ollama", base_url=None, few=dn.FEW_PASSAGES,
                                    workspace_id=1, user_id=1, query_text="Gas")
    assert len(ws) <= dn.FEW_PASSAGES and calls["n"] == 2 * dn.FEW_PASSAGES


def _passage(n: int, chars: int = 1400) -> str:
    return f"[Document: letter-{n}.pdf (Chunk 1)]\n" + ("Miete Nebenkosten Abrechnung " * (chars // 29))


def test_large_passages_never_crowd_the_chat_out():
    body = "\n\n".join(_passage(i) for i in range(16))
    system = f"RULES\n<<<{BEGIN_DATA}>>>\n{body}\n<<<{END_DATA}>>>\nEND"
    chat = []
    for i in range(16):
        chat += [{"role": "user", "content": f"Turn {i}: unser Budget für Posten {i} sind {100 + i} Euro. " * 6},
                 {"role": "assistant", "content": f"Notiert: Posten {i} mit {100 + i} Euro. " * 4}]
    messages = [{"role": "system", "content": system}] + chat + [{"role": "user", "content": "Wie viel ist das zusammen?"}]
    window = 8192
    out = cb.fit_chat_messages(messages, window)
    head, history, _ = cb.split_prompt(out)
    assert cb.estimate_messages(history) >= int(window * cb.HISTORY_SHARE) - 200   # the chat kept its share
    assert history[-1]["content"] == "Wie viel ist das zusammen?" and "Turn 15" in history[-3]["content"]
    # the last passages went (the note after the documents names them)
    assert "[Document: letter-0.pdf" in head[0]["content"] and "[Document: letter-15.pdf" not in head[0]["content"]
    assert head[0]["content"].startswith("RULES") and head[0]["content"].endswith("END")


def test_a_short_chat_with_passages_that_fit_is_not_touched():
    system = f"RULES\n<<<{BEGIN_DATA}>>>\n{_passage(0)}\n<<<{END_DATA}>>>\nEND"
    messages = [{"role": "system", "content": system}, {"role": "user", "content": "Hallo"}]
    assert cb.fit_chat_messages(messages, 16384) == messages


def test_the_prompt_says_the_chat_is_a_source_in_every_mode():
    from app.api import chat
    import inspect
    source = inspect.getsource(chat._fit_mode)
    assert source.count("document_need.CHAT_RULE") == 3
    assert "not in the documents" in dn.CHAT_RULE and "chat" in dn.CHAT_RULE
