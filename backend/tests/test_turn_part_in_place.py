"""Small PC: the sections of a chat's turn part stay in the system prompt while they do not change, and only the ones
that change go next to the question (services/prompt_cache.py, K11 and K12).

Moved next to the question, the turn part stands after the history and is read again every turn; the move itself
reads the whole history once. On a small PC (about 20 prompt tokens per second) that cost about 20 s per answer in a
plain chat, whose turn part (the day, the rules) is the same from turn to turn."""
import os

import pytest

from app.services import context_budget, prompt_cache, prompt_units
from tests.test_side_question import env  # noqa: F401 (fixture)

M = prompt_cache.TURN_PART


@pytest.fixture(autouse=True)
def fresh():
    prompt_units._STATE.clear()
    yield
    prompt_units._STATE.clear()


def _history(turns, words=60):
    rows = []
    for i in range(turns):
        rows += [{"role": "user", "content": f"question {i} " + "word " * words},
                 {"role": "assistant", "content": f"answer {i} " + "word " * words}]
    return rows


def _ask(turn_part, turns, small=True, key="chat-1"):
    msgs = ([{"role": "system", "content": "lasting rules\n" + M + turn_part}] + _history(turns)
            + [{"role": "user", "content": f"question {turns}"}])
    return prompt_cache.arrange(msgs, chat_key=key, small=small)


def _moved(out):
    return any(m["role"] == "system" and m["content"].startswith(prompt_cache.TURN_HEAD) for m in out)


def test_a_long_chat_on_a_small_pc_keeps_an_unchanged_turn_part_in_place():
    for turns in (20, 21, 22):
        out = _ask("TODAY: Saturday\nLANGUAGE: German", turns)
        assert not _moved(out) and out[0]["content"].endswith("TODAY: Saturday\nLANGUAGE: German"), turns
        assert M not in str(out)


def test_from_its_first_change_on_it_goes_next_to_the_question_for_good():
    _ask("TODAY: Saturday", 20)
    changed = _ask("TODAY: Saturday\nMEMORY: the landlord is Mr Keller", 21)
    assert _moved(changed) and "Mr Keller" in changed[-2]["content"] and "Mr Keller" not in changed[0]["content"]
    again = _ask("TODAY: Saturday", 22)                       # back to the old one: no switch back and forth
    assert _moved(again)


BAR = "\u2550" * 39


def _section(title, body):
    return f"\n{BAR}\n{title}\n{BAR}\n{body}\n"


def test_only_the_lines_that_change_go_next_to_the_question():
    rules = _section("GENERAL CONVERSATION MODE", "Answer in a friendly way. " * 40)
    turn = lambda hit: _section("TODAY", "Today is Saturday.") + _section("LONG-TERM MEMORY", hit) + rules
    _ask(turn("- The landlord is Mr Keller."), 2)
    out = _ask(turn("- The rent is paid on the 1st."), 3)
    assert "Today is Saturday." in out[0]["content"] and "friendly way" in out[0]["content"]
    assert "rent is paid" in out[-2]["content"] and "rent is paid" not in out[0]["content"]
    assert out[-2]["content"].startswith(prompt_cache.TURN_HEAD + "[LONG-TERM MEMORY]")
    assert "friendly way" not in out[-2]["content"]
    nxt = _ask(turn("- The tax office is in Graz."), 4)
    assert nxt[0]["content"] == out[0]["content"]               # the system prompt stays the same: its cache too


def test_a_rule_line_that_changes_with_the_question_moves_alone():
    rules = lambda extra: _section("DOCUMENT-AWARE MODE", "- Answer from the passages and name the file.\n" + extra
                                   + "- For greetings answer normally and do not mention the documents.")
    _ask(rules("- When you write a letter, take the addresses from the documents.\n"), 2)
    out = _ask(rules("- When asked to summarize, cover the key terms.\n"), 3)
    assert "name the file" in out[0]["content"] and "For greetings" in out[0]["content"]
    assert "summarize" in out[-2]["content"] and "take the addresses" not in str(out)


def test_the_passages_go_next_to_the_question_and_their_rules_stay():
    from app.services import untrusted
    turn = lambda text: _section("DOCUMENT-AWARE MODE", "Use only the passages below. " * 30 + "\n" + untrusted.data_block(text))
    _ask(turn("[Document: lease.pdf] The rent is 850 EUR."), 2)
    out = _ask(turn("[Document: lease.pdf] The notice period is three months."), 3)
    assert "Use only the passages below." in out[0]["content"] and prompt_units.DOCS_HERE in out[0]["content"]
    assert "three months" in out[-2]["content"] and "three months" not in out[0]["content"]
    assert "Use only the passages below." not in out[-2]["content"]


def test_a_section_that_comes_and_goes_goes_next_to_the_question():
    tools = _section("LOCAL TOOLS (MCP)", "tool list")
    base = _section("TODAY", "Today is Saturday.")
    _ask(base, 2)
    with_tools = _ask(base + tools, 3)
    assert "tool list" in with_tools[-2]["content"] and "tool list" not in with_tools[0]["content"]
    without_tools = _ask(base, 4)
    assert without_tools[0]["content"] == with_tools[0]["content"] and not _moved(without_tools)


def test_the_tools_are_taken_out_also_when_their_sections_stand_apart():
    listed = _section("LOCAL TOOLS (MCP)", "- read_file: reads a file of the workspace")
    tools = listed + _section("DATE CALCULATOR", "- date_sum: counts days from the date of the question")
    _ask(_section("TODAY", "Today is Saturday.") + listed + _section("DATE CALCULATOR", "- date_sum: an older line of it"), 2)
    out = _ask(_section("TODAY", "Today is Saturday.") + tools, 3)    # one line of the calculator changed: it moved
    assert "read_file" in out[0]["content"] and "counts days" in out[-2]["content"]
    assert "[DATE CALCULATOR]" in out[-2]["content"] and "counts days" not in out[0]["content"]
    cleaned = prompt_cache.without(out, tools)
    assert "read_file" not in str(cleaned) and "date_sum" not in str(cleaned) and "DATE CALCULATOR\n" not in str(cleaned)
    assert "Today is Saturday." in cleaned[0]["content"]


def test_other_pcs_and_requests_without_a_chat_are_as_before():
    assert _moved(_ask("TODAY: Saturday", 20, small=False))
    assert _moved(_ask("TODAY: Saturday", 20, small=True, key=None))
    assert not _moved(_ask("TODAY: Saturday", 2, small=False))


def _flat(messages):
    return "".join(f"<{m['role']}>{m['content']}" for m in messages)


QUESTIONS = [
    "Ich habe einen Brief von meiner Hausverwaltung bekommen. Sie wollen die Miete ab März um 45 Euro erhöhen. Darf das sein?",
    "Wie lange habe ich Zeit, um zu widersprechen?", "Kannst du mir einen kurzen Widerspruch schreiben?",
    "Bitte etwas höflicher und mit Datum von heute.", "Was passiert, wenn ich einfach nicht zahle?",
    "Und wenn ich die Erhöhung annehme, ab wann gilt sie?", "Wie viel zahle ich dann im Jahr mehr?",
    "Danke. Noch eine Frage: muss ich den Brief per Einschreiben schicken?", "Was kostet ein Einschreiben ungefähr?",
    "Fass bitte alles in drei Sätzen zusammen.",
]
ANSWER = ("Eine Mieterhöhung ist nur unter bestimmten Bedingungen erlaubt: Die Vermieterin muss sie schriftlich begründen, "
          "zum Beispiel mit dem Mietspiegel, und die Kappungsgrenze beachten. Sie haben bis zum Ende des zweiten Monats "
          "nach dem Zugang Zeit, um zuzustimmen. Prüfen Sie den Brief genau und fragen Sie bei Unklarheiten nach. ") * 2


def test_a_ten_turn_chat_on_the_small_profile_reads_only_the_new_turn(env, monkeypatch):  # noqa: F811
    """Through the real chat path: what a one-slot cache would read anew per answer (before K11: about 670 tokens per
    turn once the history passed 1500 tokens, and 1900 at the move)."""
    from app.services.llm_service import llm_service
    client, headers, ws_id, _, _ = env
    monkeypatch.setenv("STARKLLM_SMALL_CPU", "1")
    prompts = []

    def model(model_name, messages, stream=False, options=None, *a, **k):
        if "You are StarkLLM" in str(messages[0].get("content")):
            prompts.append([dict(m) for m in messages])
        return {"message": {"content": ANSWER}}
    monkeypatch.setattr(llm_service, "generate_chat", model)
    chat_id = None
    for q in QUESTIONS:
        body = {"workspace_id": ws_id, "message": q, "stream": False, "model": "qwen3:4b-instruct"}
        r = client.post("/api/v1/chat/", headers=headers, json=dict(body, **({"chat_id": chat_id} if chat_id else {})))
        assert r.status_code == 200, r.text
        chat_id = int(r.headers["X-Chat-ID"])
    assert len(prompts) == len(QUESTIONS)
    assert context_budget.estimate_messages(prompts[-1][1:]) > prompt_cache.MOVE_FROM_TOKENS   # the chat got long
    anew = [context_budget.estimate_tokens(_flat(p)[len(os.path.commonprefix([_flat(a), _flat(p)])):])
            for a, p in zip(prompts, prompts[1:])]
    assert max(anew[1:]) < 400, anew                         # the last answer and the new question, nothing more
    assert not any(_moved(p) for p in prompts)
