"""#559: the start of the system prompt is the same, byte for byte, for every question, every turn and every day.

Ollama reads again only what comes after the first changed character of the prompt (prompt_cache.py). The part of
the system prompt before prompt_cache.TURN_PART must therefore hold nothing of this turn: no date, no memory hits, no
tool list, no documents, no web results, no language rule. This test sends very different questions through chat()
(with the fake model of the characterization tests) and compares that part, and the start of what the model got."""
import json
from pathlib import Path

from app.services import prompt_cache

from test_chat_pipeline_characterization import LIST_DIR, chat_of, env  # noqa: F401 (env is the fixture)

# Persian text lives in a fixture file (scripts/check-languages.py: no Arabic script in code)
FA = json.loads((Path(__file__).parent / "fixtures" / "context_fa" / "stable_prefix.json").read_text(encoding="utf-8"))


def _record_lasting_parts(monkeypatch):
    """The part before TURN_PART of every system prompt chat() builds."""
    seen = []
    real = prompt_cache.arrange

    def arrange(messages, chat_key=None, small=False):
        first = str((messages or [{}])[0].get("content") or "")
        assert prompt_cache.TURN_PART in first, "the system prompt has no turn part"
        seen.append(first.partition(prompt_cache.TURN_PART)[0])
        return real(messages, chat_key, small)

    monkeypatch.setattr(prompt_cache, "arrange", arrange)
    return seen


def test_the_start_of_the_system_prompt_never_changes(env, monkeypatch):  # noqa: F811
    seen = _record_lasting_parts(monkeypatch)
    ask = env["ask"]
    r = ask("Hello, how are you?")
    ask("Und was kannst du alles?", chat_id=chat_of(r))
    r = ask("What does the invoice say about the amount?", workspace="letters")
    ask("And how much is the rent in the contract?", workspace="letters", chat_id=chat_of(r))
    ask("Write me a short poem about winter.", workspace="letters")
    r = ask("Which files are in the folder?", workspace="letters", extra_tools=[LIST_DIR])
    ask("Result of the tool list_directory:\n\n[FILE] a.pdf\n[FILE] notes.txt", workspace="letters",
        chat_id=chat_of(r), extra_tools=[LIST_DIR])
    ask("What is the capital of France?", use_web_search=True)
    ask(FA["what_day_is_today"], language="fa")
    ask("What is due in 3 weeks?", workspace="letters", today="2026-12-15")   # another day
    env["memory"]["text"] = "- The user prefers short answers.\n- The user lives in Berlin."
    ask("Wie geht es dir heute?", language="de", temperature=0.3)

    assert len(seen) >= 10 and len(set(seen)) == 1, "the start of the system prompt changed between questions"
    lasting = seen[0]
    for turn_only in ("2026", "Today is", "LOCAL TOOLS", "Berlin", "Rechnung", "Paris", "LANGUAGE:", "MODE", "TOOL RESULT"):
        assert turn_only not in lasting, f"{turn_only!r} is in the start that must stay the same"
    # what the model got starts with that part too (the marker itself is never sent)
    start = lasting.rstrip()
    calls = env["model"].calls
    assert calls and all(c["messages"][0]["content"].startswith(start) for c in calls)
    assert all(prompt_cache.TURN_PART not in str(c["messages"]) for c in calls)


def test_the_tools_are_left_out_of_a_second_try_wherever_the_turn_part_stands():
    """The tool list is in the part of the turn now; the retry without tools (chat.py _no_tools) finds it in the system
    prompt of a short chat and in the turn part next to the question of a long one (prompt_cache.arrange)."""
    tools = "\n=====\nLOCAL TOOLS (MCP; EACH CALL WAITS FOR THE USER'S YES)\n- `list_directory`\n"
    system = "lasting rules\n" + prompt_cache.TURN_PART + "TODAY\n- Today is ...\n" + tools + "\nLANGUAGE: English\n"
    history = []
    for i in range(20):
        history += [{"role": "user", "content": f"question {i} " + "word " * 60},
                    {"role": "assistant", "content": f"answer {i} " + "word " * 60}]
    short = prompt_cache.arrange([{"role": "system", "content": system}, {"role": "user", "content": "q"}])
    long = prompt_cache.arrange([{"role": "system", "content": system}] + history + [{"role": "user", "content": "q"}])
    assert tools in short[0]["content"] and tools not in long[0]["content"] and tools in long[-2]["content"]
    for msgs in (short, long):
        out = prompt_cache.without(msgs, tools)
        assert "LOCAL TOOLS" not in str(out) and len(out) == len(msgs) and "LANGUAGE: English" in str(out)
    assert prompt_cache.without(short, "") == short
