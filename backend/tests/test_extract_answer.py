"""Extract, then answer (services/extract_answer.py, harness idea C)."""
import asyncio
import json
from types import SimpleNamespace

from app.services import extract_answer as X

BILL = ("Stadtwerke Musterstadt GmbH. Rechnung Nr. 2026-4471. Gesamtbetrag: 84,20 EUR. "
        "Bitte zahlen Sie bis zum 01.12.2026 auf das Konto DE89 3704 0044 0532 0130 00.")
RENT = "Mietvertrag. Die Kaltmiete beträgt 738,00 EUR monatlich, fällig am dritten Werktag des Monats."
PASSAGES = [("bill.pdf", BILL), ("rent.pdf", RENT)]
CONTEXT = "[Document: bill.pdf (Page 1)]\n" + BILL + "\n\n[Document: rent.pdf (Page 1)]\n" + RENT
QUESTION = "\u062a\u0627 \u06a9\u06cc \u0628\u0627\u06cc\u062f \u0642\u0628\u0636 \u0628\u0631\u0642 \u0631\u0627 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645\u061f"


def ct(message=QUESTION, model="qwen3:4b", **kw):
    req = SimpleNamespace(message=message, provider="ollama", base_url=None, use_web_search=False)
    base = dict(req=req, model_name=model, is_rag_intent=True, ws_context=CONTEXT,
                ws_results=[{"content": BILL, "metadata": {"source": "/u/bill.pdf"}}], tool_result_turn=False,
                no_source=None, overview_section="")
    base.update(kw)
    return SimpleNamespace(**base)


def answer(*facts):
    return json.dumps({"facts": [dict(zip(("document", "fact", "quote"), f)) for f in facts]})


def run(c, reply, language="fa"):
    calls = []

    def ask(msgs, schema, limit):
        calls.append((msgs, schema, limit))
        if isinstance(reply, Exception):
            raise reply
        return reply
    out = asyncio.run(X.for_prompt(c, "<<PASSAGES>>", language, PASSAGES, ask=ask))
    return out, calls


def test_model_sizes_and_the_switch(monkeypatch):
    assert X.billions("qwen3:4b") == 4 and X.billions("gemma3n:e4b") == 4 and X.billions("phi3:3.8b") == 3.8
    assert X.billions("qwen3:14b") == 14 and X.billions("llama3") is None
    monkeypatch.delenv("STARKLLM_EXTRACT_ANSWER", raising=False)
    assert not X.wanted("qwen3:4b", "fa")
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "weak")
    assert X.wanted("qwen3:14b", "fa") and X.wanted("qwen3:4b", "de") and not X.wanted("qwen3:14b", "de")
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "on")
    assert X.wanted("qwen3:14b", "de")


def test_only_facts_whose_words_and_numbers_stand_in_the_document_are_kept():
    facts = X.parse(answer(
        ("bill.pdf (Page 1)", "The total due is 84,20 EUR.", "Gesamtbetrag: 84,20 EUR"),
        ("bill.pdf", "Pay by 01.12.2026.", "Bitte zahlen Sie bis zum 01.12.2026"),
        ("bill.pdf", "The total due is 94,20 EUR.", "Gesamtbetrag: 84,20 EUR"),            # number made up
        ("bill.pdf", "A late fee applies.", "Bei Verzug fallen Mahngebühren an"),          # quote made up
        ("bill.pdf", "The rent is 738,00 EUR.", "Die Kaltmiete beträgt 738,00 EUR"),       # other file named
    ))
    kept, dropped = X.verify(facts, PASSAGES)
    assert [k["fact"] for k in kept] == ["The total due is 84,20 EUR.", "Pay by 01.12.2026.", "The rent is 738,00 EUR."]
    assert kept[-1]["file"] == "rent.pdf" and dropped == 2


def test_a_long_quote_with_a_made_up_value_at_its_end_does_not_vouch_for_it():
    # the quote is found with 85 % of its words; its last value (a date not in the letter) must not count
    facts = X.parse(answer(("bill.pdf", "Pay by 01.12.2027.", "Stadtwerke Musterstadt GmbH. Rechnung Nr. 2026-4471. "
                                                           "Gesamtbetrag: 84,20 EUR. Bitte zahlen Sie bis zum 01.12.2027")))
    assert X.verify(facts, PASSAGES) == ([], 1)


def test_digits_in_another_script_are_the_same_value():
    facts = X.parse(answer(("bill.pdf", "Total \u06f8\u06f4,\u06f2\u06f0 EUR", "Gesamtbetrag: \u06f8\u06f4,\u06f2\u06f0 EUR")))
    assert X.verify(facts, PASSAGES)[0]


def test_not_the_expected_json_is_no_facts():
    assert X.parse("not json") is None and X.parse(json.dumps({"x": 1})) is None
    assert X.parse(json.dumps({"facts": [{"fact": "", "quote": "x"}, "y"]})) == []


def test_the_model_reads_the_verified_facts_instead_of_the_passages(monkeypatch):
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "weak")
    c = ct()
    out, calls = run(c, answer(("bill.pdf", "Pay 84,20 EUR by 01.12.2026.", "Bitte zahlen Sie bis zum 01.12.2026")))
    assert len(calls) == 1 and calls[0][1]["properties"]["facts"]["maxItems"] == X.MAX_FACTS
    assert calls[0][2] == X.TIMEOUT_S
    assert QUESTION in calls[0][0][1]["content"] and BILL in calls[0][0][1]["content"]
    assert "<<PASSAGES>>" not in out and "Pay 84,20 EUR by 01.12.2026." in out and "Gesamtbetrag" not in out
    assert c.extracted_facts[0]["file"] == "bill.pdf"


def test_any_doubt_keeps_the_passages(monkeypatch):
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "on")
    assert run(ct(), TimeoutError("slow"))[0] == "<<PASSAGES>>"
    assert run(ct(), "{broken")[0] == "<<PASSAGES>>"
    assert run(ct(), answer())[0] == "<<PASSAGES>>"
    # as many facts made up as verified
    half = answer(("bill.pdf", "Total 84,20 EUR", "Gesamtbetrag: 84,20 EUR"), ("bill.pdf", "Fee 5 EUR", "Mahngebühr 5,00 EUR"))
    assert run(ct(), half)[0] == "<<PASSAGES>>"


def test_not_asked_where_it_does_not_apply(monkeypatch):
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "weak")
    reply = answer(("bill.pdf", "Total 84,20 EUR", "Gesamtbetrag: 84,20 EUR"))
    for c, lang in ((ct(model="qwen3:14b", message="Bis wann muss ich zahlen?"), "de"),  # big model, strong language
                    (ct(message="Summarise all my letters"), "en"),                       # a summary needs the text
                    (ct(tool_result_turn=True), "fa"),
                    (ct(no_source={"score": 0}), "fa"),
                    (ct(ws_results=[{"content": "card", "_card": True}]), "fa"),
                    (ct(req=SimpleNamespace(message=QUESTION, provider="openai", base_url=None, use_web_search=False)), "fa")):
        out, calls = run(c, reply, lang)
        assert out == "<<PASSAGES>>" and not calls
    monkeypatch.setenv("STARKLLM_EXTRACT_ANSWER", "off")
    out, calls = run(ct(), reply)
    assert out == "<<PASSAGES>>" and not calls
