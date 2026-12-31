"""Defects of 2.8.1-beta.2 (MSI qwen3.8:27b and Topol qwen3:14b, 12 Dec 2026), each at its root:

1. "No good source" left out a whole small workspace: "brief summary of my documents" shares no topic word with a rent
   contract, so the model got none of the four documents it had been sent whole ("WS context: 0 chars").
2. The model answered with a tool call written another way ("`tool_call {name: search_local_kb, ...}`"), shown as text.
3. Names of StarkLLM's lists in answers ("This is derived from the DATE FACTS provided:"), and the passage label
   "[Document: sms.txt (Chunk 1)]" in the text of an answer.
4. Persian answers gave Gregorian dates first and a wrong weekday (22 December 2026 is a Tuesday, 1 Dey 1405).
5. "L'affitto (780) e piu alto della fattura (1050)": which amount is larger is now worked out by the program.
Arabic and Persian script in escapes (scripts/check-languages.py).
"""
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from app.services import (amount_facts, refused_calls, retrieval_plan, source_quality, summaries, weekday_calendar,
                          whole_question)
from app.services.answer_sanitizer import AnswerSanitizer, as_citation, sanitize_answer
from chat_code import chat_source

TODAY = date(2026, 12, 12)
FA_DUE = "\u0645\u0647\u0644\u062a \u067e\u0631\u062f\u0627\u062e\u062a \u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628 \u0686\u0647 \u0631\u0648\u0632\u06cc \u0627\u0633\u062a\u061f"
TUESDAY_FA = "\u0633\u0647\u200c\u0634\u0646\u0628\u0647"
DEY = "\u062f\u06cc"


# ---- 1. the whole workspace is never left out --------------------------------------------------------------------

class _Collection:
    def __init__(self, pieces):
        self.pieces = pieces

    def count(self):
        return len(self.pieces)

    def get(self, include=None):
        return {"ids": [p[0] for p in self.pieces], "documents": [p[2] for p in self.pieces],
                "metadatas": [{"file_name": p[1], "source": p[1], "chunk": i} for i, p in enumerate(self.pieces)]}


class _Rag:
    def __init__(self, pieces):
        self.collection = _Collection(pieces)

    def get_or_create_collection(self, workspace_id, user_id):
        return self.collection

    def query_merged(self, n_results, max_ws_chars, **search):
        first = self.collection.pieces[0]
        return [{"id": first[0], "content": first[2], "metadata": {"file_name": first[1]}, "_vector_sim": 0.2}], []


def test_a_whole_workspace_is_marked_for_the_chat(monkeypatch):
    monkeypatch.setattr(retrieval_plan.context_budget, "window_for", lambda *a: 16384)
    rag = _Rag([("a_c0", "contract.txt", "Monthly rent: EUR 780."), ("b_c0", "bill.txt", "Amount: EUR 1,050."),
                ("c_c0", "sms.txt", "[3] Courier: pay EUR 1.50 redelivery.")])
    ws, kb = retrieval_plan.retrieve(rag, model="qwen3.8:27b", provider="ollama", base_url=None, workspace_id=1,
                                     user_id=1, query_text="Give me a brief summary of my documents.", use_kb=False)
    assert len(ws) == 3 and all(r.get("_whole_workspace") for r in ws)


def test_the_chat_never_leaves_a_whole_workspace_or_a_summary_out():
    from app.api import chat
    assert chat._answers_whole([], [{"_whole_workspace": True}], "How much is my gym membership?")
    assert chat._answers_whole([], [{"content": "x"}], "Give me a brief summary of my documents.")
    assert chat._answers_whole(["a.pdf (summary)"], [], "How does the book end?")
    assert not chat._answers_whole([], [{"content": "x"}], "How much is my gym membership?")
    assert not chat._answers_whole([], [], "Give me a brief summary of my documents.")
    assert "whole_document=_answers_whole(ct.summary_sources, ct.ws_results, req.message)" in chat_source()


@pytest.mark.parametrize("question", [
    "Give me a brief summary of my documents.", "Fasse meine Dokumente kurz zusammen.", "Résume mes documents.",
    "Riassumi i miei documenti.", "Resume mis documentos.", "Belgelerimin kısa bir özetini ver.",
    "\u062e\u0644\u0627\u0635\u0647\u200c\u0627\u06cc \u0627\u0632 \u0633\u0646\u062f\u0647\u0627\u06cc \u0645\u0646 \u0628\u062f\u0647",
    "\u0644\u062e\u0651\u0635 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u064a", "\u603b\u7ed3\u4e00\u4e0b\u6211\u7684\u6587\u4ef6",
    "\u79c1\u306e\u66f8\u985e\u3092\u8981\u7d04\u3057\u3066"])
def test_a_summary_question_is_known_in_the_ten_languages(question):
    assert summaries.is_whole_document_question(question) and whole_question.is_summary_question(question)


def test_a_question_about_one_thing_is_no_summary_question():
    assert not whole_question.is_summary_question("What is the letter about the household insurance?")
    assert whole_question.is_summary_question("What is in all my documents?")


# ---- 2. a tool call written another way ----------------------------------------------------------------------------

LOOSE = ["tool_call {name: search_local_kb, arguments: {query: brief summary}}",
         '`tool_call {"name": "search_local_kb", "arguments": {"query": "brief summary"}}`',
         '```json\n{"name": "search_local_kb", "arguments": {"query": "brief summary"}}\n```',
         '{"name": "search_local_kb", "arguments": {"query": "brief summary"}}']


@pytest.mark.parametrize("text", LOOSE)
def test_a_loose_call_of_an_offered_tool_becomes_a_real_call(text):
    call = refused_calls.as_call(text, ["search_local_kb"])
    assert call.startswith("```tool_call\n") and refused_calls.parse_call(call) == {
        "name": "search_local_kb", "arguments": {"query": "brief summary"}}


@pytest.mark.parametrize("text", LOOSE)
def test_a_loose_call_of_a_tool_not_offered_shows_nothing(text):
    assert refused_calls.as_call(text, []) == ""


@pytest.mark.parametrize("text", ["The rent is EUR 780.", '```tool_call\n{"name": "x", "arguments": {}}\n```',
                                  '{"rent": 780}', "tool_call is a word I use. Rent: 780."])
def test_other_answers_are_no_loose_call(text):
    assert refused_calls.as_call(text, ["search_local_kb"]) is None


def _stream(text, tools):
    hold = refused_calls.LeadingCall(tools)
    shown = "".join(hold.feed(text[i:i + 5]) for i in range(0, len(text), 5))
    return shown + hold.finish(), hold.held


def test_a_streamed_loose_call_is_held_and_never_shown_as_text():
    shown, held = _stream(LOOSE[0], [])
    assert shown == "" and held == ""
    shown, held = _stream(LOOSE[1], ["search_local_kb"])
    assert shown == held and shown.startswith("```tool_call")
    shown, _ = _stream("Today the rent is EUR 780.", [])
    assert shown == "Today the rent is EUR 780."


# ---- 3. names of the prompt's lists and passage labels -----------------------------------------------------------

def test_a_sentence_naming_the_date_facts_is_not_shown():
    instructions = weekday_calendar.prompt_part(TODAY, "If I cancel today, when does the 3 months notice end?", "")
    assert "DATE FACTS (worked out by StarkLLM" in instructions and "never name these lists" in instructions
    answer = ("The notice period ends on 12 March 2027.\n\nThis is derived from the DATE FACTS provided:\n"
              "- 12 December 2026 + 3 months = 12 March 2027.")
    out = sanitize_answer(answer, instructions, "English")
    assert "DATE FACTS" not in out and "12 March 2027" in out


@pytest.mark.parametrize("text, expected", [
    ("The scam is message [3] [Document: sms.txt (Chunk 1)].", "The scam is message [3] [sms.txt]."),
    ("La fattura [Document: bill.txt] è più alta.", "La fattura [bill.txt] è più alta."),
    ("See [Document: a.pdf (Page 2)].", "See [a.pdf (Page 2)]."),
    ("No label [3] here.", "No label [3] here.")])
def test_a_passage_label_in_the_text_is_a_plain_citation(text, expected):
    assert as_citation(text) == expected
    assert sanitize_answer(text, "", None) == expected


# ---- 4. Persian answers: Solar Hijri dates with the program's weekdays --------------------------------------------

def test_a_persian_question_gets_solar_hijri_dates_with_their_weekdays():
    part = weekday_calendar.prompt_part(TODAY, FA_DUE, "[Document: bill.txt]\nDue date: 22 December 2026")
    assert "PERSIAN DATES" in part and "Solar Hijri" in part
    solar = part[part.index("SOLAR HIJRI DATES"):].splitlines()
    line = next(ln for ln in solar if "= Tuesday, 22 December 2026" in ln)
    assert line.startswith(f"- {TUESDAY_FA} 1 {DEY} 1405 (22 ") and line.endswith(", in 10 days")
    assert next(ln for ln in solar if "12 December 2026" in ln).startswith("- today: ")


def test_other_languages_get_no_solar_hijri_list():
    assert weekday_calendar.solar_dates(TODAY, "When is the bill due?", "Due date: 22 December 2026") == ""


# ---- 5. which amount is larger --------------------------------------------------------------------------------------

CONTEXT = {
    "it": "[Document: contract.txt (Chunk 1)]\nCanone mensile: \u20ac 780 (euro)\n\n[Document: bill.txt (Chunk 1)]\nImporto: \u20ac 1.050 (euro)",
    "de": "[Document: vertrag.txt]\nMiete: 1.234,56 EUR\n\n[Document: rechnung.txt]\nBetrag: 987,65 EUR",
    "fa": "[Document: contract.txt]\n\u0627\u062c\u0627\u0631\u0647: \u06f7\u06f8\u06f0 \u06cc\u0648\u0631\u0648\n\n"
          "[Document: bill.txt]\n\u0645\u0628\u0644\u063a: \u06f1\u066c\u06f0\u06f5\u06f0 \u06cc\u0648\u0631\u0648",
    "ar": "[Document: contract.txt]\n\u0627\u0644\u0625\u064a\u062c\u0627\u0631: \u0667\u0668\u0660 \u064a\u0648\u0631\u0648\n\n"
          "[Document: bill.txt]\n\u0627\u0644\u0645\u0628\u0644\u063a: \u0661\u0660\u0665\u0660 \u064a\u0648\u0631\u0648",
    "zh": "[Document: contract.txt]\n\u6708\u79df\uff1a780\u6b27\u5143\n\n[Document: bill.txt]\n\u91d1\u989d\uff1a1,050\u6b27\u5143",
}
QUESTION = {
    "it": "È più alto l'affitto o la fattura?",
    "de": "Ist die Miete höher als die Rechnung?",
    "fa": "\u0627\u062c\u0627\u0631\u0647 \u0628\u06cc\u0634\u062a\u0631 \u0627\u0633\u062a \u06cc\u0627 \u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628\u061f",
    "ar": "\u0623\u064a\u0647\u0645\u0627 \u0623\u0639\u0644\u0649\u060c \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0623\u0645 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629\u061f",
    "zh": "\u623f\u79df\u548c\u8d26\u5355\u54ea\u4e2a\u66f4\u9ad8\uff1f",
}
LARGER = {"it": ("bill.txt", "contract.txt"), "de": ("vertrag.txt", "rechnung.txt"), "fa": ("bill.txt", "contract.txt"),
          "ar": ("bill.txt", "contract.txt"), "zh": ("bill.txt", "contract.txt")}


@pytest.mark.parametrize("lang", sorted(CONTEXT))
def test_the_amounts_of_a_comparison_come_in_order(lang):
    part = amount_facts.section(QUESTION[lang], CONTEXT[lang])
    assert "AMOUNT ORDER (worked out by StarkLLM" in part or "AMOUNT COMPARISON (worked out by StarkLLM" in part, part
    line = next(ln for ln in part.splitlines() if " > " in ln)
    big, small = LARGER[lang]
    assert line.index(f"[{big}") < line.index(f"[{small}"), line


def test_the_values_are_read_with_every_separator():
    values = sorted(v for v, *_ in amount_facts.amounts(CONTEXT["de"] + "\n" + CONTEXT["it"]))
    assert values == [Decimal("780"), Decimal("987.65"), Decimal("1050"), Decimal("1234.56")]


def test_no_amount_order_for_other_questions_or_a_single_amount():
    assert amount_facts.section("When is the bill due?", CONTEXT["it"]) == ""
    assert amount_facts.section("Is the rent higher than the bill?", "[Document: a.txt]\nRent: EUR 780") == ""


def test_a_sentence_naming_the_amount_order_is_not_shown():
    instructions = amount_facts.section(QUESTION["it"], CONTEXT["it"])
    answer = "La fattura (1.050 \u20ac) è più alta dell'affitto (780 \u20ac).\nSecondo l'AMOUNT ORDER fornito:\n- 1.050 > 780"
    out = sanitize_answer(answer, instructions, "Italian")
    assert "AMOUNT ORDER" not in out and "più alta" in out


# ---- weekdays in the language of the question (MSI, 12 Dec 2026, fr: 12 March 2027 called "jeudi") ---------------

@pytest.mark.parametrize("question, friday", [
    ("Si je résilie le bail aujourd'hui, quand se termine le préavis de 3 mois ?", "vendredi"),
    ("Si cancelo el contrato hoy, ¿cuándo termina el preaviso de 3 meses?", "viernes"),
    ("Wenn ich heute kündige, wann endet die Kündigungsfrist von 3 Monaten?", "Freitag")])
def test_the_weekdays_come_in_the_language_of_the_question(question, friday):
    part = weekday_calendar.prompt_part(TODAY, question, "[Document: contract.txt]\nNotice period: 3 months.")
    assert "- 12 March 2027 = " + friday in part.splitlines()
    assert "WEEKDAY NAMES (worked out by StarkLLM" in part
    assert "last day of the notice period" in part  # the end of the notice period is no fixed end of the contract


def test_english_gets_no_weekday_names_list():
    part = weekday_calendar.prompt_part(TODAY, "If I cancel today, when does the 3 months notice end?", "")
    assert "DATE FACTS" in part and "WEEKDAY NAMES" not in part


# ---- a comparison is no subject (MSI, 12 Dec 2026, tr Q7: contract and bill left out, "no rent amount") ------------

KIT_TR = Path(__file__).parent / "fixtures" / "kit281" / "tr"
TR_Q7 = "Kira mı yoksa fatura mı daha yüksek?"


def _kit(*names):
    return [{"content": (KIT_TR / n).read_text(encoding="utf-8"), "_vector_sim": 0.30,
             "metadata": {"file_name": n, "source": f"/data/{n}"}} for n in names]


def test_the_words_of_a_comparison_are_no_topic():
    assert source_quality.topic_words(TR_Q7) == []
    assert source_quality.topic_words("Which is higher, the rent or the bill?") == []


def test_a_turkish_comparison_keeps_the_contract_and_the_bill():
    found = _kit("contract.txt", "bill.txt", "sms.txt")
    # the worst case: no word of the question is anywhere else in the workspace
    assert source_quality.no_good_source(found, TR_Q7, strict_document_mode=True, present=lambda w: False) is None
    order = amount_facts.section(TR_Q7, "\n\n".join(f"[Document: {r['metadata']['file_name']}]\n{r['content']}"
                                                    for r in found))
    line = next(ln for ln in order.splitlines() if " > " in ln)
    assert line.index("[contract.txt") < line.index("[bill.txt")  # 9.500 TL rent > 4.200 TL bill


def test_a_subject_no_document_has_still_gets_the_notice():
    question = "Spor salonu üyeliğim ne kadar?"  # "How much is my gym membership?"
    notice = source_quality.no_good_source(_kit("contract.txt", "bill.txt"), question, strict_document_mode=True,
                                           present=lambda w: False)
    assert notice
