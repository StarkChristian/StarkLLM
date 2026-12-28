"""Documents that leave the question no room (MSI, 2.8.1-beta.5 fa Q07): the last passages are left out, the
question stays, the system prompt's own text stays."""
from app.services import context_budget as cb
from app.services.untrusted import BEGIN_DATA, END_DATA


def _passage(n: int, chars: int = 800) -> str:
    return f"[Document: payslip-{n}.pdf (Chunk 1)]\n" + ("\u062d\u0642\u0648\u0642 " * (chars // 5))


def _prompt(passages: int, question: str = "\u062d\u0642\u0648\u0642 \u0645\u0646 \u0686\u0642\u062f\u0631 \u0627\u0633\u062a\u061f"):
    body = "\n\n".join(_passage(i) for i in range(passages))
    system = f"RULES before\n<<<{BEGIN_DATA}>>>\n{body}\n<<<{END_DATA}>>>\nRULES after"
    return [{"role": "system", "content": system},
            {"role": "user", "content": "earlier question"}, {"role": "assistant", "content": "earlier answer"},
            {"role": "user", "content": question},
            {"role": "system", "content": "Answer in Persian."}]


def test_documents_too_large_lose_their_last_passages_and_the_question_stays():
    messages = _prompt(40)
    out = cb.fit_chat_messages(messages, 16384)
    system = out[0]["content"]
    assert out[-2]["content"] == messages[3]["content"]          # the question is still there
    assert system.startswith("RULES before") and system.endswith("RULES after")
    # the last (lowest ranked) passages went; the note after the documents names them
    assert "[Document: payslip-0.pdf" in system and "[Document: payslip-39.pdf" not in system
    assert "payslip-39.pdf" in system[system.index(f"<<<{END_DATA}>>>"):]
    head, history, tail = cb.split_prompt(out)
    budget = 16384 - cb.estimate_messages(head + tail) - cb.answer_tokens(None) - cb.safety_margin(16384)
    assert budget >= cb.estimate_messages(history[-1:])


def test_documents_that_fit_are_not_touched():
    messages = _prompt(5)
    out = cb.fit_chat_messages(messages, 16384)
    assert out[0]["content"] == messages[0]["content"]


def test_the_first_passage_of_a_block_always_stays():
    head = [{"role": "system", "content": f"<<<{BEGIN_DATA}>>>\n{_passage(0)}\n\n{_passage(1)}\n<<<{END_DATA}>>>"}]
    out, freed, dropped = cb.trim_documents(head, 10 ** 6)
    assert dropped == 1 and "payslip-0.pdf" in out[0]["content"] and "payslip-1.pdf" not in out[0]["content"]
    assert out[0]["content"].endswith(f"<<<{END_DATA}>>>")
