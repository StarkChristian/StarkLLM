"""One letter only (services/one_letter.py) and the date calculator (services/date_tool.py) in the same turn: a
question about the working days of the letter just added gets that letter's passages alone, the calculator is
offered, the sum in the prompt is counted for that letter and no other, and a call of the calculator is worked out
by the engine while the letter stays the only one in the context."""
import pytest

from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)
from test_one_letter import FILES, MARK, chat  # noqa: F401  (four letters in a workspace)

EN = "This letter gives me 15 working days for my defence. I got it on 18 December 2026. What is the last day?"
PT = "Esta carta d\u00e1-me 15 dias \u00fateis para a defesa. Recebi-a em 18 de dezembro de 2026. Qual \u00e9 o \u00faltimo dia?"
CALL = ('```tool_call\n{"name": "date_calculator", "arguments": {"operation": "add_days", "date": "2026-12-18", '
        '"days": 15, "working_days": true}}\n```')
LAST = "Friday, 8 January 2027 (2027-01-08)"


@pytest.mark.parametrize("question", [EN, PT])
def test_a_working_day_question_about_this_letter_gets_that_letter_and_the_calculator(chat, question):  # noqa: F811
    ask, ids = chat
    _, given, text = ask(question, fresh_document_ids=[ids["fine-pt.txt"]])
    assert given == {"fine-pt.txt"}
    assert "DATE CALCULATOR" in text and '"date_calculator"' in text
    assert "DATE FACTS" in text and LAST in text
    # no line of the sums names another letter
    assert not [n for n in FILES if n != "fine-pt.txt" and f"- {n}:" in text]


def test_a_call_of_the_calculator_about_this_letter_is_worked_out_and_the_letter_stays_alone(chat, env):  # noqa: F811
    ask, ids = chat
    client, headers, ws_id, seen, reply, history = env
    reply["text"] = CALL
    _, given, text = ask(EN, fresh_document_ids=[ids["fine-pt.txt"]])
    assert given == {"fine-pt.txt"}
    assert "DATE RESULT" in text and LAST in text
    assert "DATE CALCULATOR" not in text  # the second time no tool is offered
    assert MARK["fine-pt.txt"] in text
