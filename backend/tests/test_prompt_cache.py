"""The prompt keeps a stable start so the engine can reuse its cache (context proposal P4.3)."""
from app.services import context_budget, prompt_cache

M = prompt_cache.TURN_PART


def _chat(n_turns, words=60):
    rows = []
    for i in range(n_turns):
        rows.append({"role": "user", "content": f"question {i} " + "word " * words})
        rows.append({"role": "assistant", "content": f"answer {i} " + "word " * words})
    return rows


def test_a_short_chat_is_sent_as_before_without_the_marker():
    msgs = [{"role": "system", "content": "lasting rules\n" + M + "LANGUAGE: English"}] + _chat(1)[:1]
    out = prompt_cache.arrange(msgs)
    assert out[0]["content"] == "lasting rules\nLANGUAGE: English"
    assert len(out) == 2 and M not in str(out)


def test_in_a_long_chat_the_part_of_this_turn_goes_right_before_the_question():
    history = _chat(20) + [{"role": "user", "content": "the new question"}]
    msgs = ([{"role": "system", "content": "lasting rules\n" + M + "DOCUMENTS: passage 7\nLANGUAGE: English"},
             {"role": "system", "content": "summary"}] + history + [{"role": "system", "content": "reminder"}])
    out = prompt_cache.arrange(msgs)
    assert out[0]["content"] == "lasting rules\n\n" + prompt_cache.OWN_WORDS_RULE and out[1]["content"] == "summary"
    assert out[-3]["role"] == "system" and out[-3]["content"].startswith(prompt_cache.TURN_HEAD)
    assert "passage 7" in out[-3]["content"] and out[-2]["content"] == "the new question"
    assert out[-1]["content"] == "reminder" and M not in str(out)
    # the next turn: everything up to the question before is the same, so the engine reads only the new part
    nxt = prompt_cache.arrange([dict(msgs[0], content="lasting rules\n" + M + "DOCUMENTS: passage 9"), msgs[1]]
                               + history + [{"role": "assistant", "content": "a"}, {"role": "user", "content": "q2"}])
    assert nxt[:len(out) - 3] == out[:-3]


def test_messages_without_the_marker_stay_as_they_are():
    msgs = [{"role": "system", "content": "rules"}] + _chat(20)
    assert prompt_cache.arrange(msgs) == msgs


def test_summarised_messages_are_left_out_in_steps_so_the_start_stays():
    """With a summary over the first 40 messages, the first message sent moves only every STABLE_STEP messages."""
    starts = []
    for turns in range(30, 46):
        history = _chat(turns, words=40)
        budget = context_budget.estimate_messages(history[-50:])
        fitted, _ = context_budget.fit_history(history, budget, settled=40)
        starts.append(history.index(fitted[0]))
    assert len(set(starts)) <= 1 + len(starts) * 2 // context_budget.STABLE_STEP, starts
    assert all(s % 2 == 0 for s in starts), starts


def test_without_a_summary_nothing_more_is_left_out():
    history = _chat(30, words=40)
    budget = context_budget.estimate_messages(history[-21:])
    a, _ = context_budget.fit_history(history, budget)
    b, _ = context_budget.fit_history(history, budget, settled=0)
    assert a == b and len(a) >= 20


def test_a_chat_with_earlier_turns_says_the_user_s_own_words_may_be_given_back():
    first = prompt_cache.arrange([{"role": "system", "content": "rules\n" + M + "turn"},
                                  {"role": "user", "content": "My lock code is 4711."}])
    assert prompt_cache.OWN_WORDS_RULE not in first[0]["content"]
    later = prompt_cache.arrange([{"role": "system", "content": "rules\n" + M + "turn"},
                                  {"role": "user", "content": "My lock code is 4711."},
                                  {"role": "assistant", "content": "Noted."},
                                  {"role": "user", "content": "What was my lock code?"}])
    assert prompt_cache.OWN_WORDS_RULE in later[0]["content"] and "do not refuse" in later[0]["content"]


def _turn(docs: str, question: str, history):
    return ([{"role": "system", "content": "lasting rules\n" + M + "RAG MODE\n" + docs + "\nLANGUAGE: English"}]
            + history + [{"role": "user", "content": question}])


def test_the_same_whole_workspace_documents_move_up_and_stay():
    from app.services import untrusted
    docs = untrusted.data_block("[Document: contract.md (Chunk 1)]\n" + "The rent is 2850 dollars. " * 300)
    history = _chat(20)
    first = prompt_cache.arrange(_turn(docs, "q1", history), chat_key="chat-a")
    assert first[1]["role"] == "user" and docs in first[-2]["content"]          # turn 1 of it: next to the question
    second = prompt_cache.arrange(_turn(docs, "q2", history + [{"role": "user", "content": "q1"},
                                                               {"role": "assistant", "content": "a1"}]), chat_key="chat-a")
    assert second[1]["content"].startswith(prompt_cache.DOCS_HEAD) and docs in second[1]["content"]
    assert docs not in second[-2]["content"] and prompt_cache.DOCS_POINTER in second[-2]["content"]
    third = prompt_cache.arrange(_turn(docs, "q3", history + [{"role": "user", "content": "q1"},
                                                              {"role": "assistant", "content": "a1"},
                                                              {"role": "user", "content": "q2"},
                                                              {"role": "assistant", "content": "a2"}]), chat_key="chat-a")
    assert third[:len(second) - 2] == second[:-2]                              # the start of the prompt is reused


def test_the_rule_that_names_the_markers_is_not_taken_for_the_documents():
    # the rules of document mode name the markers in a sentence before the passages; the passages still move up
    from app.services import untrusted
    docs = untrusted.data_block("[Document: lease.txt (Chunk 1)]\n" + "The deposit is 350 million. " * 300)
    history = _chat(20)

    def turn(q, h):
        return ([{"role": "system", "content": "lasting rules\n" + M + "RAG MODE\n" + untrusted.UNTRUSTED_RULE + "\n"
                  + "[passages]\n" + docs + "\nLANGUAGE: English"}] + h + [{"role": "user", "content": q}])
    prompt_cache.arrange(turn("q1", history), chat_key="chat-rule")
    second = prompt_cache.arrange(turn("q2", history + [{"role": "user", "content": "q1"},
                                                        {"role": "assistant", "content": "a1"}]), chat_key="chat-rule")
    assert second[1]["content"].startswith(prompt_cache.DOCS_HEAD) and docs in second[1]["content"]
    assert docs not in second[-2]["content"] and untrusted.UNTRUSTED_RULE in second[-2]["content"]


def test_a_summarised_chat_keeps_its_order_when_few_turns_are_left():
    # right after a summary only a turn or two are left: the part of this turn still goes next to the question
    from app.services.chat_compaction import PROMPT_HEAD
    summary = {"role": "system", "content": PROMPT_HEAD + "\nearlier: the rent and the school letter"}
    messages = ([{"role": "system", "content": "lasting rules\n" + M + "TODAY\nCALENDAR\n" + "rule " * 200},
                 summary] + _chat(1, words=10) + [{"role": "user", "content": "and the school meeting?"}])
    out = prompt_cache.arrange(messages, chat_key="chat-sum")
    assert "CALENDAR" not in out[0]["content"] and out[1] == summary
    assert out[-2]["content"].startswith(prompt_cache.TURN_HEAD) and "CALENDAR" in out[-2]["content"]


def test_passages_that_change_with_the_question_stay_next_to_it():
    from app.services import untrusted
    history = _chat(20)
    a = untrusted.data_block("passage about rent " * 400)
    b = untrusted.data_block("passage about the dog " * 400)
    prompt_cache.arrange(_turn(a, "q1", history), chat_key="chat-b")
    out = prompt_cache.arrange(_turn(b, "q2", history), chat_key="chat-b")
    assert b in out[-2]["content"] and not out[1]["content"].startswith(prompt_cache.DOCS_HEAD)
