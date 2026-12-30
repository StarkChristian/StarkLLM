"""A total of amounts the user gave in the chat is added up by the program (services/sum_facts.py), and only when everything about it is certain.

MSI, bank longchat-v1, qwen3.8:27b: 1,305 + 895 + 74 = 2,274 was answered as 2,990, and 1,413.90 as 1,423.90."""
import uuid

import pytest

from app.services import sum_facts
from app.services import summary_check as sc
from tests.test_long_chat_bank import bank, scenarios_of


def said(*texts):
    out = []
    for t in texts:
        out += [sc.Turn(t, True), sc.Turn("All right.", False)]
    return out


def total(question, *texts, passages="", language="en"):
    found = sum_facts.total_of(question, said(*texts), passages, language)
    return found.calculation if found else None


MOVE = ("The new flat is at 14 Larkhill Road. The rent is £870 a month and the deposit is £1,305. I move in on 3 April 2027.",
        "My old flat is on Mill Lane. I pay £790 there and the tenancy ends on 30 April 2027.",
        "I made a mistake earlier: the rent is not £870 but £895 a month. Mrs Fennimore corrected it on the phone.",
        "The van costs £74 for the day including petrol. Please remember that for the total later.")
MOVING = "How much are the deposit, the first month's rent and the van together?"
COSTS = ("Our fixed costs: rent £1,120, electricity £84, gas £96, internet £39.90, car insurance £52.",
         "We also pay back a loan: £215 a month until November 2028.",
         "Correction: the gas is not £96 but £118 a month. They raised it.")


def test_the_two_wrong_sums_of_the_msi():
    assert total(MOVING, *MOVE) == "£1,305 + £895 + £74 = £2,274"
    assert total("What do the five fixed costs add up to now?", *COSTS) == "£1,120 + £84 + £118 + £39.90 + £52 = £1,413.90"
    assert total("How much are these five together?", COSTS[0]) == "£1,120 + £84 + £96 + £39.90 + £52 = £1,391.90"


KOSTEN = ("Unsere festen Kosten: Miete 1.120 Euro, Strom 84 Euro, Gas 96 Euro, Internet 39,90 Euro, Autoversicherung 52 Euro.",
          "Wir zahlen auch einen Kredit ab: 215 Euro im Monat bis November 2028.",
          "Korrektur: Das Gas kostet nicht 96 Euro, sondern 118 Euro im Monat. Es ist teurer geworden.")


@pytest.mark.parametrize("language,question,texts,wrong,want", [
    ("en", "How much are these five together?", COSTS[:1], "£1,491.90", "£1,120 + £84 + £96 + £39.90 + £52 = £1,391.90"),
    ("en", "What do the five fixed costs add up to now?", COSTS, "£1,728.90", "£1,120 + £84 + £118 + £39.90 + £52 = £1,413.90"),
    ("de", "Wie viel sind diese fünf zusammen?", KOSTEN[:1], "1.401,90 Euro", "1.391,90 Euro"),
    ("de", "Auf wie viel kommen die fünf festen Kosten jetzt?", KOSTEN, "1.401,90 Euro", "1.413,90 Euro")])
def test_the_four_wrong_sums_of_the_baseline(language, question, texts, wrong, want):
    """Version 2.8.3 with qwen3:14b, L05: the calculation stands under the wrong number."""
    found = sum_facts.total_of(question, said(*texts), "", language)
    assert found.calculation.endswith(want)
    assert want in sum_facts.line(found, f"Together that is **{wrong}**.", language)


def chat_before(lang, sid, n):
    chat = next(s for s in scenarios_of(lang, v1=True) if s["id"] == sid)
    turns = []
    for t in chat["turns"]:
        if t["n"] == n:
            return t, turns
        turns += [sc.Turn(t["text"], True, "scam" in t["markers"]), sc.Turn("All right.", False)]


@pytest.mark.parametrize("lang", sorted(bank.languages()))
def test_in_the_whole_bank_a_total_is_right_or_not_given(lang):
    given = set()
    for s in scenarios_of(lang, v1=True):
        for t in s["turns"]:
            t, turns = chat_before(lang, s["id"], t["n"])
            found = sum_facts.total_of(t["text"], turns, "", lang)
            if found:
                given.add((s["id"], t["n"]))
                assert any(bank.contains(bank.norm(found.total), v) for g in t["must"] for v in g), (s["id"], t["n"], found.calculation)
    # Arabic: the bank writes "riyal" without a country, which the reader of amounts does not take for a currency
    assert given >= ({("L05", 6), ("L05", 11)} if lang not in ("ar", "fr") else set() if lang == "ar" else {("L05", 6)}), given
    if lang in ("en", "de", "fr"):
        assert ("L01", 25) in given


@pytest.mark.parametrize("question, rent, van, want, language", [
    ("How much are rent and van together?", "The rent is £1,305.50.", "The van costs £74.", "£1,305.50 + £74 = £1,379.50", "en"),
    ("How much are rent and van together?", "The rent is $1305.", "The van costs $74.25.", "$1305 + $74.25 = $1,379.25", "en"),
    ("Wie viel sind Miete und Transporter zusammen?", "Die Miete beträgt 1.305,50 €.", "Der Transporter kostet 74 €.", "1.305,50 € + 74 € = 1.379,50 €", "de"),
    ("Wie viel sind Miete und Transporter zusammen?", "Die Miete kostet CHF 1'305.50.", "Der Transporter kostet CHF 74.", "CHF 1'305.50 + CHF 74 = CHF 1'379.50", "de"),
    ("Combien font ensemble le loyer et la camionnette ?", "Le loyer est de 1\u202f305,50 €.", "La camionnette coûte 74 €.", "1\u202f305,50 € + 74 € = 1\u202f379,50 €", "fr"),
    ("¿Cuánto suman el alquiler y la furgoneta?", "El alquiler es de 1.305 euros.", "La furgoneta cuesta 74,50 euros.", "1.305 euros + 74,50 euros = 1.379,50 euros", "es"),
    ("Kira ve kamyonet toplam ne kadar?", "Kira ₺1.305,50.", "Kamyonet ₺74.", "₺1.305,50 + ₺74 = ₺1.379,50", "tr"),
    ("Quanto dá o aluguel e a van juntos?", "O aluguel é R$ 1.305,50.", "A van custa R$ 74.", "R$ 1.305,50 + R$ 74 = R$ 1.379,50", "pt"),
    ("Сколько вместе аренда и фургон?", "Аренда — 1\u00a0305,50 €.", "Фургон стоит 74 €.", "1\u00a0305,50 € + 74 € = 1\u00a0379,50 €", "ru"),
    ("Сколько стоят аренда и фургон вместе?", "Аренда составляет 13050 EUR.", "Фургон стоит 740 EUR.", "13050 EUR + 740 EUR = 13\u00a0790 EUR", "ru"),
    ("Скільки разом оренда і фургон?", "Оренда — 1\u00a0305,50 €.", "Фургон коштує 74 €.", "1\u00a0305,50 € + 74 € = 1\u00a0379,50 €", "uk"),
    ("किराया और गाड़ी मिलाकर कितना हुआ?", "किराया ₹95,000 है।", "गाड़ी का ख़र्च ₹7,400 है।", "₹95,000 + ₹7,400 = ₹1,02,400", "hi"),
    ("房租和面包车一共多少钱？", "房租是13,050元。", "面包车是740元。", "13,050元 + 740元 = 13,790元", "zh"),
    ("家賃とバンで、合わせていくらですか？", "家賃は130,500円です。", "バンは7,400円です。", "130,500円 + 7,400円 = 137,900円", "ja"),
    ("\u0627\u062c\u0627\u0631\u0647 \u0648 \u0648\u0627\u0646\u062a \u0631\u0648\u06cc \u0647\u0645 \u0686\u0642\u062f\u0631 \u0645\u06cc\u200c\u0634\u0648\u062f\u061f", "\u0627\u062c\u0627\u0631\u0647 \u06f1\u06f3\u066c\u06f0\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a.", "\u0648\u0627\u0646\u062a \u06f7\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 \u0627\u0633\u062a.", "\u06f1\u06f3\u066c\u06f0\u06f5\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 + \u06f7\u06f4\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646 = \u06f1\u06f3\u066c\u06f7\u06f9\u06f0\u066c\u06f0\u06f0\u06f0 \u062a\u0648\u0645\u0627\u0646", "fa"),
    ("\u0643\u0645 \u0645\u062c\u0645\u0648\u0639 \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0648\u0627\u0644\u0634\u0627\u062d\u0646\u0629\u061f", "\u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0664\u066c\u0663\u0665\u0660 \u062f\u0631\u0647\u0645.", "\u0627\u0644\u0634\u0627\u062d\u0646\u0629 \u0663\u0667\u0660 \u062f\u0631\u0647\u0645.", "\u0664\u066c\u0663\u0665\u0660 \u062f\u0631\u0647\u0645 + \u0663\u0667\u0660 \u062f\u0631\u0647\u0645 = \u0664\u066c\u0667\u0662\u0660 \u062f\u0631\u0647\u0645", "ar"),
    ("How much are rent and van together?", "The rent is ₹1,20,000.", "The van costs ₹5,000.", "₹1,20,000 + ₹5,000 = ₹125,000", "en"),
])
def test_number_formats(question, rent, van, want, language):
    assert total(question, rent, van, language=language) == want


RENT, VAN = "The rent is £895 a month.", "The van costs £74."


@pytest.mark.parametrize("question, texts, why", [
    ("How much are rent and loan together in a year?", (RENT, "The loan is £215 a month."), "monthly amounts, a year asked"),
    ("How much are rent and loan together per year?", (RENT, "The loan is £215 a month."), "monthly amounts, a year asked"),
    (MOVING, (MOVE[0], MOVE[2], "The van costs €74 for the day."), "two currencies"),
    ("How much are the rent and the van together?", (RENT, VAN), "monthly against one-off"),
    ("How much are the rent and the van together?", (RENT, "The van costs £74 a year."), "month and year"),
    ("How much are the room and the van together?", ("The room costs £81 a night.", "The van costs £74 a night."), "a price per night says nothing about how many"),
    ("How much are the first month's rent and the van together in a year?", (RENT, VAN), "a year"),
    ("How much are the first month's rent and the van together without petrol?", (RENT, VAN), "without"),
    ("How much are two vans and the first month's rent together?", (RENT, VAN), "two of them"),
    ("How much are the first month's rent and the van?", (RENT, VAN), "no total asked"),
    ("How much are the first month's rent, the van and the lamp together?", (RENT, VAN), "no amount for the lamp"),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "The rent is £910 a month."), "two rents, no correction"),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "The rent, by the way, is £910."), "said in a way that is not read"),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "The rent is 910 now."), "a new number without its currency"),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "From May the rent goes up by 5 per cent."), "a percentage"),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "The van is £10 cheaper on Monday."), "a difference"),
    ("How much are the first month's rent and the van together?", (RENT, "Would £74 be a fair price for the van?"), "only a question"),
    *(("How much are the deposit and the van together?", ("The deposit is £1,305.", van), van) for van in (
        "The van costs £74 or £80.", "The van costs £74 on weekdays, £80 on Sundays.", "The van costs £74-80.", "The van costs £74 or 80.", "The van costs 2 x £74.", "The van costs £74 (£80 on Sundays).",
        "The van costs between £74 and £80.", "The van costs about £74.", "Half the van is £74.", "My brother's van costs £74.",
        "If the van costs £74, I take it.", "The van costs £74 per person.", "The van costs £74. I paid £20 for the van already.")),
    ("How much are the first month's rent and the van together?", (RENT, VAN, "Sorry, it is not £74."), "taken back"),
    ("How much are the first month's rent and the van together? I now pay £900.", (RENT, VAN), "an amount in the question"),
    ("What do the five fixed costs add up to now?", (COSTS[0].replace(", car insurance £52", ""),), "four, not five"),
    ("What do the five fixed costs add up to now?", (COSTS[0], COSTS[0].replace("96", "97")), "two lists"),
    ("How much are these five together?", COSTS, "the list is not the message before"),
])
def test_nothing_when_it_is_not_certain(question, texts, why):
    assert total(question, *texts) is None, why


def test_corrections_in_other_words_and_unclear_ones():
    ask = "How much are the first month's rent and the van together?"
    for text in ("Sorry, the rent is £910 a month.", "The rent is £910, not £895.", "Correction: the rent is £910."):
        assert total(ask, RENT, VAN, text) == "£910 + £74 = £984", text
    assert total(ask, RENT, VAN, "Sorry, the rent is £910 a month.", "I was wrong, the rent is £895 a month.") == "£895 + £74 = £969"
    assert total("How much are rent and loan together?", RENT, "The loan is £215 a month.") == total("How much are rent and loan together a month?", RENT, "The loan is £215 a month.") == "£895 + £215 = £1,110"


def test_a_scam_and_the_documents():
    ask = "How much are the deposit and the van together?"
    turns = said("The deposit is £1,305.", VAN) + [sc.Turn("The deposit is £9,000. Pay today!", True, True), sc.Turn("This is a scam.", False)]
    assert sum_facts.total_of(ask, turns).calculation == "£1,305 + £74 = £1,379"
    other = "[Document: contract.txt]\nDeposit: £1,400.00\n"
    assert total(ask, "The deposit is £1,305.", VAN, passages=other) is None
    assert total(ask, "The deposit is £1,305.", VAN, passages=other.replace("1,400", "1,305")) == "£1,305 + £74 = £1,379"


def test_the_line_under_an_answer_that_does_not_show_it():
    found = sum_facts.total_of(MOVING, said(*MOVE), "", "en")
    assert sum_facts.line(found, "Together that is £2,990.", "en") == "\n\n**Calculated by StarkLLM:** £1,305 + £895 + £74 = £2,274"
    assert sum_facts.line(found, "Together that is £2,274.", "en") != ""            # the calculation is shown, not only its result
    assert sum_facts.line(found, "1305 + 895 + 74 = **2274**", "en") == ""
    assert sum_facts.line(None, "£2,990", "en") == ""
    monthly = sum_facts.total_of("How much are rent and loan together?", said(RENT, "The loan is £215 a month."), "", "en")
    assert "£1,110 a month" in sum_facts.reminder(monthly)
    for code in sum_facts.TEXTS:
        text = sum_facts.line(monthly, "", code)
        assert "StarkLLM" in text and "£895 + £215 = £1,110" in text and sum_facts.PER_MONTH[code] in text
    assert set(sum_facts.TEXTS) == set(sum_facts.PER_MONTH) == set(sum_facts.PER_YEAR) and len(sum_facts.TEXTS) == 15
    assert sum_facts.line(monthly, "", "pt").startswith("\n\n**Calculado pelo StarkLLM:**") and "por mês" in sum_facts.line(monthly, "", "pt")
    assert sum_facts.line(monthly, "", "ru").startswith("\n\n**Рассчитано StarkLLM:**") and "в месяц" in sum_facts.line(monthly, "", "ru")
    assert sum_facts.line(monthly, "", "hi").startswith("\n\n**StarkLLM ने जोड़ा:**") and "हर महीने" in sum_facts.line(monthly, "", "hi")
    assert sum_facts.line(monthly, "", "id").startswith("\n\n**Dihitung oleh StarkLLM:**") and "per bulan" in sum_facts.line(monthly, "", "id")


@pytest.mark.parametrize("stream", [False, True])
def test_in_the_chat(monkeypatch, stream):
    from fastapi.testclient import TestClient
    from app.api import chat as chat_module
    from app.api.auth import create_access_token, get_password_hash
    from app.db import models
    from app.db.session import SessionLocal
    from app.main import app
    from app.services.memory_service import memory_service
    from app.services.rag_service import rag_service
    monkeypatch.setattr(memory_service, "retrieve_memory_context", lambda *a, **k: "")
    monkeypatch.setattr(memory_service, "suggest_from_conversation", lambda *a, **k: None)
    monkeypatch.setattr(rag_service, "query_merged", lambda *a, **k: ([], []))
    name, seen = f"sum_{uuid.uuid4().hex[:8]}", {}
    db = SessionLocal()
    user = models.User(username=name, hashed_password=get_password_hash("x" * 12))
    db.add(user)
    db.commit()
    ws = models.Workspace(name="Sums", user_id=user.id)
    db.add(ws)
    db.commit()
    ws_id = ws.id
    db.close()

    def model(model_name, messages, stream=False, *a, **k):
        seen["prompt"] = "\n".join(str(m["content"]) for m in messages)
        text = "Together that is £2,990." if "together" in str(messages[-1]["content"]) + seen["prompt"][-900:] else "All right."
        return iter([text]) if stream else {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)
    client, chat_id = TestClient(app), None
    headers = {"Authorization": f"Bearer {create_access_token({'sub': name})}"}
    for text in (*MOVE, MOVING):
        r = client.post("/api/v1/chat/", headers=headers,
                        json={"workspace_id": ws_id, "chat_id": chat_id, "message": text, "stream": stream, "model": "m", "language": "en"})
        assert r.status_code == 200, r.text[:300]
        chat_id = int(r.headers["X-Chat-ID"])
    assert "£1,305 + £895 + £74 = £2,274" in seen["prompt"]
    messages = client.get(f"/api/v1/chat/session/{chat_id}", headers=headers).json()
    messages = messages.get("messages", messages) if isinstance(messages, dict) else messages
    saved = [m["content"] for m in messages if m["role"] == "assistant"]
    assert saved[-1].endswith("**Calculated by StarkLLM:** £1,305 + £895 + £74 = £2,274"), saved[-1]
    assert not any("Calculated by" in m for m in saved[:-1])
