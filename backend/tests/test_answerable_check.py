"""Does a passage really answer the question? (answerable_check.py, harness idea B)"""
import json
import urllib.parse

import pytest

from app.services import answerable_check as ac
from app.services.chat_pipeline.answer_text import APP_LANGUAGES

from test_chat_pipeline_characterization import env  # noqa: F401 (the fixture)

CONTRACT_QUOTE = "Die Kaltmiete beträgt 850 EUR im Monat"


# ---- the quote, word for word ---------------------------------------------------------------------------------------

def test_a_quote_is_found_with_other_case_spaces_and_digits():
    passages = ["Rechnung Nr. 4711 über 120,00 EUR.", "Die Kaltmiete beträgt 850 EUR im Monat, die Nebenkosten 210 EUR."]
    assert ac.verified("die kaltmiete  beträgt\n850 EUR im Monat", passages) == 1
    assert ac.verified("„Die Kaltmiete beträgt \u06f8\u06f5\u06f0 EUR im Monat.“", passages) == 1  # Persian digits, quote marks
    assert ac.verified("Die Kaltmiete beträgt ... die Nebenkosten 210 EUR", passages) == 1  # both pieces in one passage


def test_a_quote_that_is_not_in_the_passages_is_not_found():
    passages = ["Die Kaltmiete beträgt 850 EUR im Monat."]
    assert ac.verified("Die Kaltmiete beträgt 900 EUR im Monat", passages) is None        # another number
    assert ac.verified("The basic rent is 850 EUR a month", passages) is None             # translated
    assert ac.verified("850", passages) is None and ac.verified("", passages) is None     # too short to prove anything
    assert ac.verified("Kaltmiete beträgt ... Wohngeld 300 EUR", passages) is None        # one piece invented


def test_persian_and_arabic_spellings_count_as_the_same():
    passage = "\u0645\u0628\u0644\u063a \u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u06f8\u06f5\u06f0 \u06cc\u0648\u0631\u0648"
    quote = "\u0645\u0628\u0644\u063a \u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 850 \u064a\u0648\u0631\u0648"
    assert ac.verified(quote, [passage]) == 0


def test_the_verdict_needs_json_and_a_found_quote():
    texts = ["Die Kaltmiete beträgt 850 EUR im Monat."]
    assert ac.judge("not json", texts) is None
    assert ac.judge('{"quote": "x"}', texts) is None
    yes = ac.judge(json.dumps({"answerable": True, "quote": CONTRACT_QUOTE}), texts)
    assert yes["answerable"] and yes["passage"] == 0
    assert not ac.judge(json.dumps({"answerable": True, "quote": "Wohngeld 300 EUR im Monat"}), texts)["answerable"]
    assert not ac.judge(json.dumps({"answerable": False, "quote": ""}), texts)["answerable"]


def test_an_error_of_the_model_changes_nothing():
    def broken(*a):
        raise TimeoutError("the model took too long")
    assert ac.check("Wie hoch ist meine Miete?", [{"content": "x"}], "qwen3:4b", ask=broken) is None


def test_the_check_reads_the_passages_and_the_question():
    seen = {}

    def ask(model, messages, schema, timeout):
        seen.update(model=model, messages=messages, schema=schema)
        return json.dumps({"answerable": True, "quote": CONTRACT_QUOTE})
    verdict = ac.check("How much is my rent?", [{"content": "Die Kaltmiete beträgt 850 EUR im Monat."}], "qwen3:4b", ask=ask)
    assert verdict["answerable"] and seen["model"] == "qwen3:4b" and seen["schema"] == ac.SCHEMA
    assert "[1] Die Kaltmiete" in seen["messages"][-1]["content"] and "How much is my rent?" in seen["messages"][-1]["content"]


# ---- when to ask ----------------------------------------------------------------------------------------------------

def test_only_when_on_local_about_documents_and_not_clearly_answerable(monkeypatch):
    weakish = [{"content": "Die Kaltmiete beträgt 850 EUR im Monat.", "_rerank_score": 0.4}]
    args = dict(about_documents=True, local=True, other_paths=False)
    monkeypatch.delenv("STARKLLM_ANSWERABLE_CHECK", raising=False)
    assert not ac.should_check(weakish, "How much is my subsidy?", **args)                 # off by default
    monkeypatch.setenv("STARKLLM_ANSWERABLE_CHECK", "1")
    assert ac.should_check(weakish, "How much is my subsidy?", **args)
    assert not ac.should_check(weakish, "How much is my subsidy?", **{**args, "local": False})
    assert not ac.should_check(weakish, "How much is my subsidy?", **{**args, "about_documents": False})
    assert not ac.should_check(weakish, "How much is my subsidy?", **{**args, "other_paths": True})
    assert not ac.should_check([{**weakish[0], "_whole_workspace": True}], "How much is my subsidy?", **args)
    assert not ac.should_check([{**weakish[0], "_exact_code": True}], "What is in letter ZK-4100?", **args)
    strong = [{"content": "Die Kaltmiete beträgt 850 EUR im Monat.", "_rerank_score": 0.9}]
    assert not ac.should_check(strong, "Wie hoch ist meine Kaltmiete?", **args)            # high score, shared word
    many = [{"content": "x" * 2000}] * 13
    assert not ac.should_check(many, "How much is my subsidy?", **args)                    # too long to check quickly


def test_the_not_found_answer_exists_in_every_app_language():
    assert set(APP_LANGUAGES) <= set(ac.NOT_FOUND)
    assert len(set(ac.NOT_FOUND.values())) == len(ac.NOT_FOUND)
    assert ac.not_found_text("fa") == ac.NOT_FOUND["fa"] and ac.not_found_text("pt-BR") == ac.NOT_FOUND["pt"]
    assert ac.not_found_text(None) == ac.not_found_text("xx") == ac.NOT_FOUND["en"]


# ---- in the chat ----------------------------------------------------------------------------------------------------

def _json_model(monkeypatch, reply):
    from app.services.llm_service import llm_service
    calls = []

    def generate_json(model, messages, schema, timeout=90, cancelled=None):
        if schema == ac.SCHEMA:
            calls.append(messages)
        return json.dumps(reply)
    monkeypatch.setattr(llm_service, "generate_json", generate_json)
    return calls


@pytest.mark.parametrize("stream", [False, True], ids=["json", "stream"])
def test_not_answerable_is_said_by_rule_with_the_notice(env, monkeypatch, stream):  # noqa: F811
    monkeypatch.setenv("STARKLLM_ANSWERABLE_CHECK", "1")
    calls = _json_model(monkeypatch, {"answerable": False, "quote": ""})
    before = len(env["model"].calls)
    r = env["ask"]("How much is the monthly subsidy in my rent contract?", workspace="letters", stream=stream)
    text = r.text if stream else r.json()["response"]
    assert len(calls) == 1 and text == ac.NOT_FOUND["en"]
    assert len(env["model"].calls) == before                                  # no answer by the model
    warnings = json.loads(urllib.parse.unquote(r.headers["x-doc-warnings"]))
    assert [w["kind"] for w in warnings] == ["no_good_source"] and warnings[0]["signal"] == "answerable"
    assert r.headers["x-answer-kind"] == "rule"
    saved = env["saved"](int(r.headers["x-chat-id"]))[-1]
    assert saved["content"] == ac.NOT_FOUND["en"] and saved["sources"]["warnings"][0]["kind"] == "no_good_source"


def test_an_invented_quote_counts_as_not_answerable(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("STARKLLM_ANSWERABLE_CHECK", "1")
    _json_model(monkeypatch, {"answerable": True, "quote": "Das Wohngeld beträgt 300 EUR im Monat"})
    r = env["ask"]("How much is the monthly subsidy in my rent contract?", workspace="letters")
    assert r.json()["response"] == ac.NOT_FOUND["en"]


def test_a_verified_quote_goes_to_the_answer_as_key_evidence(env, monkeypatch):  # noqa: F811
    monkeypatch.setenv("STARKLLM_ANSWERABLE_CHECK", "1")
    _json_model(monkeypatch, {"answerable": True, "quote": CONTRACT_QUOTE})
    r = env["ask"]("How much is my rent?", workspace="letters")
    assert "850 EUR" in r.json()["response"]
    system = env["model"].calls[-1]["messages"][0]["content"]
    assert "KEY EVIDENCE" in system and CONTRACT_QUOTE in system and "Mietvertrag.txt" in system


def test_switched_off_the_model_is_not_asked(env, monkeypatch):  # noqa: F811
    monkeypatch.delenv("STARKLLM_ANSWERABLE_CHECK", raising=False)
    calls = _json_model(monkeypatch, {"answerable": False, "quote": ""})
    r = env["ask"]("How much is the monthly subsidy in my rent contract?", workspace="letters")
    assert not calls and r.json()["response"] != ac.NOT_FOUND["en"]
