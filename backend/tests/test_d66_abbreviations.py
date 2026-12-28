"""D66 (StarkEval-1 R1, en-self-assessment): "How much do I have to pay HMRC?" about a letter that writes "HM Revenue
and Customs" found nothing, and the answer gave the energy bill's amount. Short names and full names match both ways
(services/abbreviations.py), and a subject that is in no document is said to be missing (services/asked_subject.py)."""
from types import SimpleNamespace

import pytest

from app.services import abbreviations, asked_subject, retrieval_plan, source_quality
from app.services.chat_pipeline import letter_checks

QUESTION = "How much do I have to pay HMRC, and by when?"
HMRC_LETTER = ("HM Revenue and Customs\nSelf Assessment statement\nTax year 2025 to 2026\n"
               "Amount due: £1,240.00. Pay by 31 January 2027. Self Assessment unique taxpayer reference 12345 67890.")
ENERGY_BILL = "Brightfield Energy\nYour energy bill\nPlease pay £143.62 by 20 January 2027 from your account."


def test_the_table_is_data_with_a_full_name_for_every_short_name():
    rows = abbreviations.table()
    assert rows and all(short and full and all(full) for short, full in rows)
    assert ("HMRC", ) == tuple(s for s, f in rows if "HM Revenue and Customs" in f)


@pytest.mark.parametrize("question,letter", [
    (QUESTION, HMRC_LETTER),
    ("When must I pay HM Revenue and Customs?", "HMRC\nSelf Assessment statement"),
    ("Wann zahlt die DRV meine Rente?", "Deutsche Rentenversicherung Bund\nRentenbescheid"),
    ("Combien me verse la CAF ?", "Caisse d'allocations familiales du Rhône"),
    ("¿Cuánto debo a la AEAT?", "Agencia Tributaria\nNotificación"),
    ("Quanto pago all'INPS?", "Istituto Nazionale della Previdenza Sociale"),
    ("SGK borcum ne kadar?", "Sosyal Güvenlik Kurumu\nBorç bildirimi"),
    ("How much do I owe the IRS?", "Department of the Treasury\nInternal Revenue Service"),
    ("Сколько я должен ФНС?", "Федеральная налоговая служба\nУведомление об уплате налога"),
    ("Berapa tagihan PLN saya?", "PT Perusahaan Listrik Negara (Persero)\nTagihan listrik"),
    ("我要交多少国税局的税？", "国家税务总局北京市税务局\n税务事项通知书"),
    ("日本年金機構からの通知はいつ？", "年金機構\nねんきん定期便"),
    ("What is my EPFO balance?", "Employees' Provident Fund Organisation\nMember passbook"),
    ("How much do I owe DEWA?", "Dubai Electricity and Water Authority\nBill"),
])
def test_short_and_full_name_match_both_ways(question, letter):
    named = abbreviations.groups(question)
    assert named and any(abbreviations.in_text(g, letter) for g in named)


def test_a_file_name_counts_in_any_case():
    (group,) = abbreviations.groups(QUESTION)
    assert abbreviations.in_text(group, "", "en01_hmrc_self_assessment.txt")


@pytest.mark.parametrize("text", ["Ada and ade went home.", "The caf\u00e9 on the corner", "Please ask the trade union."])
def test_ordinary_words_are_no_short_names(text):
    assert abbreviations.groups(text) == []


def test_the_search_gets_the_other_form():
    assert abbreviations.expanded(QUESTION) == QUESTION + " (HM Revenue and Customs)"
    assert abbreviations.expanded("When must I pay HM Revenue and Customs?").endswith("(HMRC)")
    assert abbreviations.expanded("When is the gas bill due?") == "When is the gas bill due?"


def test_retrieve_searches_with_the_expanded_question(monkeypatch):
    seen = {}

    class Rag:
        def get_or_create_collection(self, *a):
            return SimpleNamespace(count=lambda: 30)

        def query_merged(self, n_results, max_ws_chars, **kw):
            seen.update(kw)
            return [], []

        def _compress_context(self, r):
            return r

    monkeypatch.setattr(retrieval_plan, "window", lambda *a: 32768)
    retrieval_plan.retrieve(Rag(), model="m", provider="ollama", base_url=None, few=2, workspace_id=1, user_id=1,
                            query_text=QUESTION)
    assert seen["query_text"] == QUESTION + " (HM Revenue and Customs)"


def test_the_letter_checks_see_the_hmrc_letter_and_not_the_energy_bill():
    assert letter_checks._matched(QUESTION, "en01_self_assessment.txt", HMRC_LETTER, generic=False) == {"hmrc"}
    others = [("en01_self_assessment.txt", HMRC_LETTER), ("en04_energy.txt", ENERGY_BILL)]
    assert letter_checks._is_about(QUESTION, "en01_self_assessment.txt", HMRC_LETTER, others)
    assert not letter_checks._is_about(QUESTION, "en04_energy.txt", ENERGY_BILL, others)


def test_a_short_name_in_no_document_is_an_absent_subject():
    only_energy = [{"content": ENERGY_BILL}]
    assert source_quality.absent_topic(QUESTION, only_energy, present=lambda w: False) == ["HMRC"]
    assert source_quality.absent_topic(QUESTION, only_energy + [{"content": HMRC_LETTER}], present=lambda w: False) == []
    # the letter the search did not bring: found in the documents under its full name
    assert source_quality.absent_topic(QUESTION, only_energy, present=lambda w: w == "Customs") == []


def _ct(results, monkeypatch, found=False, rag=True):
    monkeypatch.setattr(letter_checks, "_topic_lookup", lambda *a: (lambda w: found))
    req = SimpleNamespace(message=QUESTION, workspace_id=1, use_knowledge_base=False, use_web_search=False)
    return SimpleNamespace(req=req, ws_results=[{**r, "_whole_workspace": True} for r in results], kb_results=[],
                           no_source=None, is_rag_intent=rag, current_user=SimpleNamespace(id=1), tool_result_turn=False,
                           ext_tools=None, overview_rows=None, matched_filepaths=[], fresh_names=set(), focus_kept=set(),
                           chat_obj=None, db=None)


def test_whole_workspace_without_the_subject_the_answer_says_so(monkeypatch):
    fact = asked_subject.prompt_fact(_ct([{"content": ENERGY_BILL}], monkeypatch))
    assert "HMRC = HM Revenue and Customs" in fact
    assert "NOT IN THE DOCUMENTS" in fact and '"HMRC"' in fact and "Never give an amount" in fact


def test_a_question_that_names_an_office_counts_as_one_about_the_documents(monkeypatch):
    # the chat does not see "How much do I have to pay HMRC?" as a document question (no "letter", no "my")
    fact = asked_subject.prompt_fact(_ct([{"content": ENERGY_BILL}], monkeypatch, rag=False))
    assert "NOT IN THE DOCUMENTS" in fact
    ct = _ct([{"content": ENERGY_BILL}], monkeypatch, rag=False)
    ct.req.message = "How much does a new phone cost?"
    assert "NOT IN THE DOCUMENTS" not in asked_subject.prompt_fact(ct)


def test_whole_workspace_with_the_letter_only_the_name_is_given(monkeypatch):
    fact = asked_subject.prompt_fact(_ct([{"content": ENERGY_BILL}, {"content": HMRC_LETTER}], monkeypatch))
    assert "HMRC = HM Revenue and Customs" in fact and "NOT IN THE DOCUMENTS" not in fact


def test_a_summary_of_all_documents_is_never_told_something_is_missing(monkeypatch):
    ct = _ct([{"content": ENERGY_BILL}], monkeypatch)
    ct.req.message = "Summarise all my documents"
    assert asked_subject.prompt_fact(ct) == ""


# ---- through the chat: a made-up UK tax letter and an unrelated bill, the question names HMRC ------------------------

from test_leading_scam_and_self_talk_281 import _passage, chat_env  # noqa: E402,F401  (the fixture)

TAX = "uk_tax_statement.txt"
ENERGY = "brightfield_energy_bill.txt"


def test_through_the_chat_the_hmrc_question_is_tied_to_the_tax_letter(chat_env):  # noqa: F811
    state, prompts, store, ask = chat_env
    store({TAX: HMRC_LETTER, ENERGY: ENERGY_BILL})
    state["found"] = [_passage(ENERGY, ENERGY_BILL, 0.66), _passage(TAX, HMRC_LETTER, 0.61)]
    state["reply"] = "You have to pay £1,240.00 by 31 January 2027 [uk_tax_statement.txt]."
    shown, _, _ = ask(QUESTION)
    system = prompts[-1][0]["content"]
    assert "HMRC = HM Revenue and Customs" in system
    assert "NOT IN THE DOCUMENTS" not in system
    assert "£1,240.00" in shown


def test_through_the_chat_without_the_tax_letter_no_amount_of_the_bill_is_asked_for(chat_env):  # noqa: F811
    state, prompts, store, ask = chat_env
    store({ENERGY: ENERGY_BILL})
    state["found"] = [_passage(ENERGY, ENERGY_BILL, 0.66)]
    ask(QUESTION)
    system = prompts[-1][0]["content"]
    assert "HMRC = HM Revenue and Customs" in system
    assert "NOT IN THE DOCUMENTS" in system and "Never give an amount" in system
