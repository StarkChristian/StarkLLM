"""2.8.4/2.8.5 stranger test: after adding a dental invoice in the chat ("... is ready. Ask me about it") the typed
question "What does this letter want from me?" was answered about another letter. A question that points at one
document without naming it means the document added to this chat after its last answer (services/this_document.py)."""
import uuid
from datetime import datetime, timedelta

import pytest

from app.services import this_document
from app.services.this_document import points_at_one, prompt_note
from test_chat_answer_path import env  # noqa: F401  (the chat with a fake model)

# the stranger test (German, exact), the starter's own words, and the same kinds of question in the ten languages
POINTING = {
    "de": ["Was will dieser Brief von mir?", "was steht da drin und muss ich was machen", "Wie viel muss ich zahlen und bis wann?",
           "Ist das echt oder Betrug?", "Schreib mir bitte eine kurze Antwort darauf."],
    "en": ["What does this letter want from me?", "How much do I have to pay and by when?", "Is this real or a scam?",
           "Write me a short reply to it.", "What is it about?", "What does the letter want?"],
    "fr": ["Que veut de moi ce courrier ?", "Combien dois-je payer et avant quand ?", "Est-ce vrai ou une arnaque ?"],
    "es": ["¿Qué quiere esta carta de mí?", "¿Cuánto tengo que pagar y hasta cuándo?", "¿Es real o es una estafa?"],
    "it": ["Cosa mi chiede questa lettera?", "Quanto devo pagare ed entro quando?", "È vero o è una truffa?"],
    "pt": ["O que esta carta quer de mim?", "Quanto tenho que pagar e até quando?", "Isso é verdadeiro ou é golpe?",
           "Escreva uma resposta curta para isso."],
    "ru": ["Что это письмо хочет от меня?", "Сколько мне нужно заплатить и до какого числа?", "Это настоящее или мошенничество?",
           "Напишите на это короткий ответ."],
    "id": ["Surat ini mau apa dari saya?", "Berapa yang harus saya bayar dan sampai kapan?", "Ini asli atau penipuan?",
           "Tolong tuliskan balasan singkat untuk surat ini.", "Ini maksudnya apa ya?", "Kapan jatuh temponya?",
           "Gimana nih, harus bayar berapa?", "Dokumen yang baru itu isinya apa?"],
    "hi": ["यह पत्र मुझसे क्या चाहता है?", "मुझे कितना भुगतान करना है और कब तक?", "यह असली है या धोखाधड़ी?",
           "इसका एक छोटा जवाब लिख दें।"],
    "tr": ["Bu mektup benden ne istiyor?", "Ne kadar ödemem gerekiyor ve ne zamana kadar?", "Bu gerçek mi yoksa dolandırıcılık mı?"],
    "zh": ["这封信件要我做什么？", "这封信要我做什么？", "我要付多少钱，什么时候之前？", "它是真的还是诈骗？"],
    "ja": ["この手紙は私に何を求めていますか?", "いくら払う必要があって、期限はいつですか？", "これは本物ですか？"],
    "ar": ["\u0645\u0627\u0630\u0627 \u064a\u0631\u064a\u062f \u0645\u0646\u064a \u0647\u0630\u0627 \u0627\u0644\u062e\u0637\u0627\u0628\u061f",
           "\u0645\u0627\u0630\u0627 \u062a\u0631\u064a\u062f \u0645\u0646\u064a \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629\u061f",
           "\u0643\u0645 \u064a\u062c\u0628 \u0623\u0646 \u0623\u062f\u0641\u0639 \u0648\u062d\u062a\u0649 \u0645\u062a\u0649\u061f"],
    "fa": ["\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0627\u0632 \u0645\u0646 \u0686\u0647 \u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f\u061f",
           "\u0686\u0642\u062f\u0631 \u0628\u0627\u06cc\u062f \u0628\u067e\u0631\u062f\u0627\u0632\u0645 \u0648 \u062a\u0627 \u06a9\u06cc\u061f",
           "\u0627\u06cc\u0646 \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a \u06cc\u0627 \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc\u061f"],
}
# another document or kind, several or all letters, a subject of its own
OTHER = {
    "de": ["Und was war mit der Stromrechnung?", "Was steht in meinem Steuerbescheid?", "Was wollen alle meine Briefe?",
           "Was wollen diese Briefe von mir?", "Welche Fristen habe ich?", "Wann endet der Mietvertrag?"],
    "en": ["And what about the electricity bill?", "What does my tax notice say?", "Summarize all my letters",
           "What do these letters want?", "List my deadlines", "How much is the rent?"],
    "fr": ["Et la facture d'électricité ?", "Résume toutes mes lettres"],
    "es": ["¿Y la factura de la luz?", "Resume todas mis cartas"],
    "it": ["E la bolletta della luce?", "Riassumi tutte le mie lettere"],
    "pt": ["E a conta de luz?", "O que dizem todas as minhas cartas?"],
    "ru": ["А счет за электричество?", "Что написано во всех моих письмах?"],
    "id": ["Bagaimana dengan tagihan listrik?", "Apa isi semua surat saya?", "Surat pajak saya bilang apa?", "Berapa yang harus saya bayar bulan ini?",
           "Apa ibu kota Prancis?"],
    "hi": ["और बिजली का बिल?", "मेरे सभी पत्रों में क्या लिखा है?"],
    "tr": ["Peki elektrik faturası?", "Tüm mektuplarımı özetle"],
    "zh": ["电费账单呢？", "总结我所有的信"],
    "ja": ["電気代の請求書は？", "全部の手紙をまとめて"],
    "ar": ["\u0648\u0645\u0627\u0630\u0627 \u0639\u0646 \u0641\u0627\u062a\u0648\u0631\u0629 \u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621\u061f",
           "\u0644\u062e\u0635 \u0643\u0644 \u0631\u0633\u0627\u0626\u0644\u064a"],
    "fa": ["\u0642\u0628\u0636 \u0628\u0631\u0642 \u0686\u06cc \u0634\u062f\u061f",
           "\u0647\u0645\u0647 \u0646\u0627\u0645\u0647\u200c\u0647\u0627\u06cc\u0645 \u0631\u0627 \u062e\u0644\u0627\u0635\u0647 \u06a9\u0646"],
}


@pytest.mark.parametrize("question", [q for qs in POINTING.values() for q in qs])
def test_a_question_that_points_at_one_document_is_recognised(question):
    assert points_at_one(question)


@pytest.mark.parametrize("question", [q for qs in OTHER.values() for q in qs])
def test_a_question_about_another_document_or_all_of_them_is_not(question):
    assert not points_at_one(question)


def test_every_language_has_both_kinds_of_case():
    assert set(POINTING) == set(OTHER) == {"en", "de", "zh", "ar", "fa", "es", "fr", "it", "pt", "ru", "hi", "id", "tr", "ja"}


def test_the_note_names_one_document_or_says_that_two_are_open():
    one = prompt_note(["06-zahnarzt.pdf"])
    assert "[06-zahnarzt.pdf]" in one and "means" in one
    two = prompt_note(["a.pdf", "b.pdf"])
    assert "[a.pdf]" in two and "[b.pdf]" in two and "Do not pick one silently" in two
    assert prompt_note([]) == ""


# ---- through the chat: the fresh letter is searched as named and named in the prompt

def _prompts(seen):
    return [m for m in seen if m and "CORE IDENTITY" in (m[0].get("content") or "")]


def _add(ws_id, name, minutes_ago=0, status=None):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        d = models.Document(workspace_id=ws_id, filename=name, filepath=f"/d/{uuid.uuid4().hex[:8]}_{name}",
                            file_type="txt", status=status or models.DocStatus.INDEXED,
                            created_at=datetime.utcnow() - timedelta(minutes=minutes_ago))
        db.add(d)
        db.commit()
        return d.id, d.filepath
    finally:
        db.close()


@pytest.fixture
def chat(env, monkeypatch):  # noqa: F811
    client, headers, ws_id, seen, reply, history = env
    searched = []
    from app.services.rag_service import rag_service

    def query_merged(*a, **k):
        searched.append(k)
        return [], []
    monkeypatch.setattr(rag_service, "query_merged", query_merged)
    old = [_add(ws_id, n, minutes_ago=600) for n in ("versicherung-verlaengerung.pdf", "paket-zoll-sms.txt",
                                                       "stromrechnung-2026.pdf")]
    body = {"workspace_id": ws_id, "stream": False, "model": "m", "language": "de"}

    def ask(message, **extra):
        r = client.post("/api/v1/chat/", headers=headers, json={**body, "message": message, **extra})
        assert r.status_code == 200, r.text
        return int(r.headers["X-Chat-ID"]), _prompts(seen)[-1], searched[-1]
    ask.ws_id = ws_id
    return ask, old


NOTE = "has just added the document"


@pytest.mark.parametrize("question", POINTING["de"] + POINTING["en"][:1])
def test_the_letter_added_after_the_last_answer_is_named_in_search_and_prompt(chat, question):
    ask, old = chat
    chat_id, _, _ = ask("Was steht in der Stromrechnung?")   # an answer about another letter first
    new_id, new_path = _add(_ws(chat_id), "06-zahnarzt-rechnung.pdf")
    _, prompt, searched = ask(question, chat_id=chat_id, fresh_document_ids=[new_id])
    assert searched["named_sources"] == [new_path]
    assert searched["query_text"] == question   # not searched together with the question before it
    assert "[06-zahnarzt-rechnung.pdf] to this chat" in prompt[-1]["content"]
    assert all("follows on from" not in (m.get("content") or "") for m in prompt)


def _ws(chat_id):
    from app.db import models
    from app.db.session import SessionLocal
    db = SessionLocal()
    try:
        return db.query(models.Chat.workspace_id).filter(models.Chat.id == chat_id).scalar()
    finally:
        db.close()


def test_a_question_about_another_letter_is_not_forced_onto_the_new_one(chat):
    ask, _ = chat
    chat_id, _, _ = ask("Was steht in der Versicherung?")
    new_id, _ = _add(_ws(chat_id), "06-zahnarzt-rechnung.pdf")
    _, prompt, searched = ask("Und was war mit der Stromrechnung?", chat_id=chat_id, fresh_document_ids=[new_id])
    assert not searched["named_sources"] or "zahnarzt" not in " ".join(searched["named_sources"])
    assert all(NOTE not in (m.get("content") or "") for m in prompt)


def test_an_upload_before_the_last_answer_is_no_longer_fresh(chat):
    ask, _ = chat
    chat_id, _, _ = ask("Was steht in der Stromrechnung?")
    new_id, _ = _add(_ws(chat_id), "06-zahnarzt-rechnung.pdf", minutes_ago=5)   # before that answer
    _, prompt, searched = ask("Wie viel muss ich zahlen und bis wann?", chat_id=chat_id, fresh_document_ids=[new_id])
    assert all(NOTE not in (m.get("content") or "") for m in prompt)


def test_a_document_id_of_another_workspace_is_ignored(chat):
    ask, _ = chat
    chat_id, _, _ = ask("Hallo")
    other_id, _ = _add(_ws(chat_id) + 100000, "fremd.pdf")
    _, prompt, searched = ask("Was will dieser Brief von mir?", chat_id=chat_id, fresh_document_ids=[other_id])
    assert all("fremd.pdf" not in (m.get("content") or "") for m in prompt)


def test_two_uploads_at_once_both_count_and_none_is_picked(chat):
    ask, _ = chat
    chat_id, _, _ = ask("Hallo")
    ws = _ws(chat_id)
    a, pa = _add(ws, "zahnarzt.pdf")
    b, pb = _add(ws, "kfz-steuer.pdf")
    _, prompt, searched = ask("Was will dieser Brief von mir?", chat_id=chat_id, fresh_document_ids=[a, b])
    assert sorted(searched["named_sources"]) == sorted([pa, pb])
    assert "Do not pick one silently" in prompt[-1]["content"]


def test_a_new_chat_with_a_fresh_upload_and_no_answer_yet(chat):
    ask, old = chat
    new_id, new_path = _add(ask.ws_id, "06-zahnarzt-rechnung.pdf", minutes_ago=2)
    _, prompt, searched = ask("Ist das echt oder Betrug?", fresh_document_ids=[new_id])
    assert searched["named_sources"] == [new_path] and NOTE in prompt[-1]["content"]


def test_without_a_list_from_the_client_only_a_chat_without_an_answer_uses_the_newest_own_upload(env):  # noqa: F811
    from app.db import models
    from app.db.session import SessionLocal
    client, headers, ws_id, seen, reply, history = env
    db = SessionLocal()
    try:
        user_id = db.query(models.Workspace.user_id).filter(models.Workspace.id == ws_id).scalar()
        d = models.Document(workspace_id=ws_id, filename="neu.pdf", filepath="/d/neu.pdf", added_by=user_id,
                            status=models.DocStatus.INDEXED, created_at=datetime.utcnow() - timedelta(minutes=1))
        db.add(d)
        db.commit()
        assert this_document.fresh_documents(db, None, ws_id, user_id, None) == [("neu.pdf", "/d/neu.pdf")]
        assert this_document.fresh_documents(db, None, ws_id, user_id, []) == []
        assert this_document.fresh_documents(db, None, ws_id, user_id + 1, None) == []
    finally:
        db.close()
