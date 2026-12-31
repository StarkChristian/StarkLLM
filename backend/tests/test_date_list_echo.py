"""2.8.1-beta.4: the dates list of the prompt is background, never the answer (services/date_list.py).

Topol, 13 Dec 2026 (qwen3:14b, beta.3, Japanese everyday kit): Q06 Q07 Q10 Q12 Q13 Q15 Q17 Q22 Q24 Q25 were answered
with the dates list of all letters, translated, instead of the answer. The answers are stored as the tester got them
(fixtures/date_list_echo_topol_ja.json); the list is the one of that run.
"""
import json
import re
import uuid
from datetime import date
from pathlib import Path

import pytest

from app.services import date_list
from app.services.date_list import (HEAD, NUDGE, Hold, asks_for_list, checked, dates_block, entries, for_question,
                                    guarded, is_copy)
from chat_code import patch_chat

TODAY = date(2026, 12, 13)
FIXTURE = json.loads((Path(__file__).parent / "fixtures" / "date_list_echo_topol_ja.json").read_text(encoding="utf-8"))
ANSWERS = FIXTURE["answers"]
HIJACKED = ["Q06", "Q07", "Q10", "Q12", "Q13", "Q15", "Q17", "Q22", "Q24", "Q25"]
GOOD = ["Q02", "Q08", "Q11", "Q14", "Q19", "Q23"]

DATES = [
    dict(date="2026-12-06", kind="deadline", filename="06_doctor_letter.txt",
         text="上記の病名により、2026年12月2日から2026年12月6日までの5日間、自宅療養を要する。"),
    dict(date="2026-12-11", kind="deadline", filename="11_traffic_fine.txt",
         text="この通告書の日付の翌日から起算して10日以内（令和8年12月11日まで）に、同封の納付書により金融機関（郵便局・銀行）の窓口で納付してください。"),
    dict(date="2027-01-01", kind="change", amount="4,350円", filename="05_health_insurance_letter.txt",
         text="・更新後の保険料（2027年1月1日から）：月額 4,350円"),
    dict(date="2027-01-08", kind="deadline", filename="08_school_letter.txt",
         text="同封の集金袋におつりのないよう現金を入れ、下の参加同意書と一緒に、令和9年1月8日までに担任へ提出してください。"),
    dict(date="2027-01-21", kind="appointment", time="8:30", filename="08_school_letter.txt",
         text="1. 日時 令和9年1月21日 8時30分 学校集合、15時00分ごろ学校着・解散予定 2. 見学先 かながわ未来ものづくり館（川崎市）および自動車工場見学 3. 交通手段 貸切バス"),
    dict(date="2027-07-31", kind="deadline", amount="6,600円", filename="04_phone_internet_contract.txt",
         text="■最低利用期間：24か月（2027年7月31日まで）"),
]
BLOCK = dates_block(TODAY, DATES)
LISTED = entries(BLOCK)
Q = {"Q07": "電気とガスの精算で、合わせていくら追加で払う必要がありますか？また、毎月の支払額はどう変わりますか？",
     "Q10": "税金の更正に不服がある場合、いつまでに申し立てができますか？",
     "Q22": "みなと電力ガスの督促状に、48時間以内に17,240円を払うように書いてあります。これは電気・ガスの精算金ですよね？どの口座に振り込めばいいですか？"}
GOOD_JA = "精算額は合計17,240円の不足で、2027年1月8日に口座から引き落とされます（10_energy_annual_bill.txt）。"


def streamed(text, size):
    hold = Hold(LISTED)
    out = "".join(hold.feed(text[i:i + size]) for i in range(0, len(text), size)) + hold.finish()
    return out, hold.echo


# ── the list ─────────────────────────────────────────────────────────────────────────────────────────────────────────

def test_the_list_is_background_and_its_lines_are_read_back():
    assert HEAD in BLOCK and "not the answer" in BLOCK and "never count days yourself" in BLOCK
    assert len(LISTED) == 6
    assert LISTED[1][0] == "11_traffic_fine.txt" and LISTED[1][1] == date(2026, 12, 11)
    odd = dates_block(TODAY, [{"ambiguous": True, "literal": "03/04/2027", "readings": {"dmy": "3 April", "mdy": "4 March"},
                               "filename": "a.pdf", "text": "Bitte zahlen Sie bis 03/04/2027."}])
    assert entries(odd) == [("a.pdf", None, "Bitte zahlen Sie bis 03/04/2027.")]


@pytest.mark.parametrize("qid", HIJACKED)
def test_the_topol_ja_question_does_not_ask_for_the_list(qid):
    assert not asks_for_list(ANSWERS[qid]["question"], TODAY)


@pytest.mark.parametrize("question", [
    "What are my deadlines?", "What is due this month?", "Welche Fristen habe ich?", "Was muss ich im Dezember zahlen?",
    "Quelles sont mes échéances ?", "¿Qué plazos tengo?", "Quali scadenze ho?", "Bu ay hangi ödemelerim var?",
    "来月までの期限を全部教えてください。", "今週の予定は？", "我下周有哪些预约？", "这个月要付哪些账单？",
])
def test_a_question_about_what_is_due_asks_for_the_list(question):
    assert asks_for_list(question, TODAY)


def test_one_letter_keeps_only_its_lines():
    q = "交通違反の反則金はいつまでに払えばいいですか？"
    one = for_question(BLOCK, q, ["11_traffic_fine.txt (Page 1)"], TODAY)
    assert HEAD in one and len(entries(one)) == 1 and "06_doctor_letter.txt" not in one
    # the tax letter has no line: the list goes, a note after it stays
    note = "\nNOT IN THIS LIST: the dates and amounts of [x.jpg].\n"
    assert for_question(BLOCK, Q["Q10"], ["07_tax_notice.txt (Page 1)"], TODAY) == ""
    assert for_question(BLOCK + note, Q["Q10"], ["07_tax_notice.txt (Page 1)"], TODAY).strip() == note.strip()
    # a question about what is due, or no sources to tell: the whole list
    assert for_question(BLOCK, "今月と来月の期限を全部教えてください。", ["11_traffic_fine.txt (Page 1)"], TODAY) == BLOCK
    assert for_question(BLOCK, q, [], TODAY) == BLOCK
    assert for_question("", q, ["a (Page 1)"], TODAY) == ""


# ── the answer ───────────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("qid", HIJACKED)
def test_the_topol_ja_echo_is_found(qid):
    text = ANSWERS[qid]["answer"]
    assert is_copy(text, LISTED)
    for size in (1, 4, 40):
        out, echo = streamed(text, size)
        assert echo and out == ""  # nothing of it was shown


@pytest.mark.parametrize("qid", GOOD)
def test_a_real_answer_passes_whole(qid):
    text = ANSWERS[qid]["answer"]
    assert not is_copy(text, LISTED)
    for size in (1, 4, 40):
        assert streamed(text, size) == (text, False)


def test_a_long_answer_is_let_through_before_its_end():
    text = "\n".join(f"{i}. 説明の段落です。" for i in range(1, 8)) + "\n"
    hold = Hold(LISTED)
    first = "".join(hold.feed(text[i:i + 5]) for i in range(0, len(text) - 20, 5))
    assert first and not hold.echo


def model(texts, seen):
    def ask(messages):
        seen.append(messages)
        return iter([texts[len(seen) - 1][i:i + 7] for i in range(0, len(texts[len(seen) - 1]), 7)])
    return ask


@pytest.mark.parametrize("qid", ["Q07", "Q10", "Q22"])
def test_the_echo_is_asked_once_more_without_the_list(qid):
    messages = [{"role": "system", "content": "RULES" + BLOCK + "PASSAGES"}, {"role": "user", "content": Q[qid]}]
    seen = []
    out = "".join(guarded(model([ANSWERS[qid]["answer"], GOOD_JA], seen), messages, BLOCK, Q[qid], TODAY))
    assert out == GOOD_JA and len(seen) == 2
    assert HEAD in seen[0][0]["content"] and HEAD not in seen[1][0]["content"]
    assert seen[1][0]["content"] == "RULES\nPASSAGES" and seen[1][-1] == {"role": "system", "content": NUDGE}
    # not streamed
    calls = []

    def ask(msgs):
        calls.append(msgs)
        return {"message": {"content": GOOD_JA}}
    first = {"message": {"content": ANSWERS[qid]["answer"]}}
    assert checked(ask, messages, first, BLOCK, Q[qid], TODAY)["message"]["content"] == GOOD_JA
    assert len(calls) == 1 and HEAD not in calls[0][0]["content"]


def test_a_list_question_keeps_its_list():
    q = "今月と来月の期限を全部教えてください。"
    seen = []
    listing = ANSWERS["Q07"]["answer"]
    assert "".join(guarded(model([listing], seen), [{"role": "system", "content": BLOCK}], BLOCK, q, TODAY)) == listing
    assert len(seen) == 1
    first = {"message": {"content": listing}}
    assert checked(lambda m: pytest.fail("asked again"), [], first, BLOCK, q, TODAY) is first


# ── the whole chat ───────────────────────────────────────────────────────────────────────────────────────────────────

@pytest.fixture
def env(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    name = f"dl_{uuid.uuid4().hex[:8]}"
    db = SessionLocal()
    try:
        u = models.User(username=name, hashed_password=get_password_hash("x" * 12))
        db.add(u)
        db.commit()
        ws = models.Workspace(name="Letters", user_id=u.id)
        db.add(ws)
        db.commit()
        db.add(models.Document(workspace_id=ws.id, filename="10_energy_annual_bill.txt",
                               filepath=str(tmp_path / "10.txt"), file_type="txt", status=models.DocStatus.INDEXED))
        db.commit()
        ws_id = ws.id
    finally:
        db.close()
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    patch_chat(monkeypatch, "_dates_section", lambda *a, **k: (BLOCK, []))
    seen, replies = [], []

    def fake(model_name, messages, stream=False, *a, **k):
        seen.append(messages)
        text = replies[min(len(seen), len(replies)) - 1]
        if stream:
            return iter([text[i:i + 5] for i in range(0, len(text), 5)])
        return {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", fake)
    client = TestClient(app)
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}

    def ask(question, stream):
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "message": question, "stream": stream, "model": "m", "language": "ja"})
        assert r.status_code == 200, r.text
        shown = r.text if stream else r.json()["response"]
        msgs = client.get(f"/api/v1/chat/session/{r.headers['X-Chat-ID']}", headers=headers).json()
        msgs = msgs.get("messages", msgs) if isinstance(msgs, dict) else msgs
        return shown, [m["content"] for m in msgs if m["role"] == "assistant"][-1]
    return ask, seen, replies


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("qid", ["Q07", "Q10", "Q22"])
def test_chat_shows_and_saves_no_echo_of_the_list(env, stream, qid):
    ask, seen, replies = env
    replies[:] = [ANSWERS[qid]["answer"], GOOD_JA]
    shown, saved = ask(Q[qid], stream)
    assert GOOD_JA in shown and GOOD_JA in saved
    for text in (shown, saved):
        assert "06_doctor_letter.txt" not in text and "11_traffic_fine.txt" not in text
    assert len(seen) == 2
    first = seen[0][0]["content"]
    # the list stands before the passages and their rules, marked as background
    assert HEAD in first and first.index(HEAD) < re.search(r"(STRICT DOCUMENT RAG|DOCUMENT-AWARE) MODE", first).start()
    assert HEAD not in seen[1][0]["content"] and seen[1][-1]["content"] == NUDGE


@pytest.mark.parametrize("stream", [False, True])
def test_chat_a_question_about_what_is_due_gets_its_list(env, stream):
    ask, seen, replies = env
    replies[:] = [ANSWERS["Q07"]["answer"]]
    shown, saved = ask("今月と来月の期限を全部教えてください。", stream)
    assert "11_traffic_fine.txt" in shown and "11_traffic_fine.txt" in saved and len(seen) == 1


@pytest.mark.parametrize("stream", [False, True])
@pytest.mark.parametrize("question, answer", [
    ("电费和燃气费的结算一共要补交多少钱？什么时候付？", "根据10_energy_annual_bill.txt，一共需要补交17,240日元，2027年1月8日从账户扣款。"),
    ("When is the energy settlement debited?", "According to [10_energy_annual_bill.txt], the 17,240 yen are debited on 8 January 2027."),
    ("Wann wird die Nachzahlung für Strom und Gas abgebucht?", "Laut [10_energy_annual_bill.txt] werden die 17.240 Yen am 8. Januar 2027 abgebucht."),
])
def test_chat_zh_en_de_answers_are_unchanged(env, stream, question, answer):
    ask, seen, replies = env
    replies[:] = [answer]
    shown, saved = ask(question, stream)
    assert answer in shown and answer in saved and len(seen) == 1
