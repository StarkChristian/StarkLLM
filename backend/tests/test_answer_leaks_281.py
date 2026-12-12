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
import inspect
from datetime import date
from decimal import Decimal

import pytest

from app.services import amount_facts, refused_calls, retrieval_plan, summaries, weekday_calendar
from app.services.answer_sanitizer import AnswerSanitizer, as_citation, sanitize_answer

TODAY = date(2026, 12, 12)
FA_DUE = "مهلت پرداخت صورتحساب چه روزی است؟"
TUESDAY_FA = "سه‌شنبه"
DEY = "دی"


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
    assert "whole_document=_answers_whole(summary_sources, ws_results, req.message)" in inspect.getsource(chat)


@pytest.mark.parametrize("question", [
    "Give me a brief summary of my documents.", "Fasse meine Dokumente kurz zusammen.", "Résume mes documents.",
    "Riassumi i miei documenti.", "Resume mis documentos.", "Belgelerimin kısa bir özetini ver.",
    "خلاصه‌ای از سندهای من بده",
    "لخّص مستنداتي", "总结一下我的文件",
    "私の書類を要約して"])
def test_a_summary_question_is_known_in_the_ten_languages(question):
    assert summaries.is_whole_document_question(question)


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
    line = next(ln for ln in part.splitlines() if ln.startswith("- 22 December 2026 = "))
    assert line == f"- 22 December 2026 = {TUESDAY_FA} 1 {DEY} 1405"
    assert next(ln for ln in part.splitlines() if ln.startswith("- 12 December 2026 = ")).endswith("1405 (today)")


def test_other_languages_get_no_solar_hijri_list():
    assert weekday_calendar.solar_dates(TODAY, "When is the bill due?", "Due date: 22 December 2026") == ""


# ---- 5. which amount is larger --------------------------------------------------------------------------------------

CONTEXT = {
    "it": "[Document: contract.txt (Chunk 1)]\nCanone mensile: € 780 (euro)\n\n[Document: bill.txt (Chunk 1)]\nImporto: € 1.050 (euro)",
    "de": "[Document: vertrag.txt]\nMiete: 1.234,56 EUR\n\n[Document: rechnung.txt]\nBetrag: 987,65 EUR",
    "fa": "[Document: contract.txt]\nاجاره: ۷۸۰ یورو\n\n"
          "[Document: bill.txt]\nمبلغ: ۱٬۰۵۰ یورو",
    "ar": "[Document: contract.txt]\nالإيجار: ٧٨٠ يورو\n\n"
          "[Document: bill.txt]\nالمبلغ: ١٠٥٠ يورو",
    "zh": "[Document: contract.txt]\n月租：780欧元\n\n[Document: bill.txt]\n金额：1,050欧元",
}
QUESTION = {
    "it": "È più alto l'affitto o la fattura?",
    "de": "Ist die Miete höher als die Rechnung?",
    "fa": "اجاره بیشتر است یا صورتحساب؟",
    "ar": "أيهما أعلى، الإيجار أم الفاتورة؟",
    "zh": "房租和账单哪个更高？",
}
LARGER = {"it": ("bill.txt", "contract.txt"), "de": ("vertrag.txt", "rechnung.txt"), "fa": ("bill.txt", "contract.txt"),
          "ar": ("bill.txt", "contract.txt"), "zh": ("bill.txt", "contract.txt")}


@pytest.mark.parametrize("lang", sorted(CONTEXT))
def test_the_amounts_of_a_comparison_come_in_order(lang):
    part = amount_facts.section(QUESTION[lang], CONTEXT[lang])
    assert "AMOUNT ORDER (worked out by StarkLLM" in part, part
    line = next(ln for ln in part.splitlines() if ln.startswith("- "))
    big, small = LARGER[lang]
    assert " > " in line and line.index(f"[{big}]") < line.index(f"[{small}]"), line


def test_the_values_are_read_with_every_separator():
    values = sorted(v for v, *_ in amount_facts.amounts(CONTEXT["de"] + "\n" + CONTEXT["it"]))
    assert values == [Decimal("780"), Decimal("987.65"), Decimal("1050"), Decimal("1234.56")]


def test_no_amount_order_for_other_questions_or_a_single_amount():
    assert amount_facts.section("When is the bill due?", CONTEXT["it"]) == ""
    assert amount_facts.section("Is the rent higher than the bill?", "[Document: a.txt]\nRent: EUR 780") == ""


def test_a_sentence_naming_the_amount_order_is_not_shown():
    instructions = amount_facts.section(QUESTION["it"], CONTEXT["it"])
    answer = "La fattura (1.050 €) è più alta dell'affitto (780 €).\nSecondo l'AMOUNT ORDER fornito:\n- 1.050 > 780"
    out = sanitize_answer(answer, instructions, "Italian")
    assert "AMOUNT ORDER" not in out and "più alta" in out
