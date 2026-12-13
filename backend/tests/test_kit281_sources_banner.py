"""Kit 2.8.1 (Topol baseline, qwen3:14b, knowledge switch off): three findings in Chinese and Japanese.

1. ja Q5 "If I cancel today, when does the notice period end?": the answer said "according to the contract" and gave the
   right date, but the sources line listed only bill.txt. Chinese and Japanese have no spaces, so the answer shared no
   "word" with any passage and only numbers counted; the bill shares "2026" and "12" with the answer (answer_sources).
2. ja Q3 "When is the bill due?": the red scam box came with the answer. The question is a payment question, so the
   payment overview lists every letter, the scam SMS too, and a listed letter kept its warning. It now waits for the
   answer: kept when the answer uses the SMS (chat._sources_used, "waiting_warnings").
3. zh Q8 "Which SMS is a scam?": the answer quoted the SMS, the app replaced its link by "[removed: contact ...]" and the
   quote check then called the quotation not found in the documents (quote_check).
The letters are the kit's (tests/fixtures/kit281); everything in them is invented. No network, no model."""
import json
import pathlib
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.services import quote_check
from app.services.answer_sources import used_labels
from app.services.scam_contacts import TEXTS

FIX = pathlib.Path(__file__).parent / "fixtures" / "kit281"
FILES = ("contract.txt", "bill.txt", "sms.txt")


def evidence(lang):
    return [{"ui": f"{f} (Chunk 1)", "label": f"{f} (Chunk 1)", "file": f,
             "passages": [(FIX / lang / f).read_text(encoding="utf-8")]} for f in FILES]


ANSWERS_Q5 = {
    # "According to the contract the notice period is 3 months. If you cancel today (12 Dec 2026), it ends on 12 Mar 2027."
    "ja": "契約書によると、解約予告期間は3か月です。本日（2026年12月12日）解約した場合、予告期間は2027年3月12日に終了します。",
    # the same with full-width digits
    "ja-wide": "契約書によると、解約予告期間は３か月です。本日（２０２６年１２月１２日）解約した場合、予告期間は２０２７年３月１２日に終了します。",
    # "According to the contract the notice period is 2 months ... it ends on 12 Feb 2027."
    "zh": "根据合同，提前通知期为2个月。如果今天（2026年12月12日）解约，通知期将于2027年2月12日结束。",
}
ANSWERS_Q3 = {
    "ja": "請求書によると、お支払期限は2026年12月31日です。",  # "According to the bill, the due date is 31 Dec 2026."
    "zh": "根据账单，到期日是2026年12月26日。",  # "According to the bill, the due date is 26 Dec 2026."
}


@pytest.mark.parametrize("key", sorted(ANSWERS_Q5))
def test_an_answer_from_the_contract_lists_the_contract(key):
    used = used_labels(ANSWERS_Q5[key], evidence(key.split("-")[0]))
    assert "contract.txt (Chunk 1)" in used
    assert "sms.txt (Chunk 1)" not in used


@pytest.mark.parametrize("lang", sorted(ANSWERS_Q3))
def test_an_answer_from_the_bill_lists_only_the_bill(lang):
    assert used_labels(ANSWERS_Q3[lang], evidence(lang)) == ["bill.txt (Chunk 1)"]


def test_full_width_digits_are_numbers():
    from app.services.answer_sources import _numbers
    assert _numbers("２０２７年３月１２日 ０９３７") == {"2027", "12", "937"}


# ---- 2. the scam SMS listed in the payment overview ------------------------------------------------------------------

Q3 = {"ja": "請求書の支払期限はいつですか？", "zh": "账单的付款截止日期是哪天？",
      "tr": "Son \u00f6deme tarihine ka\u00e7 g\u00fcn kald\u0131?"}  # tr Q4: "How many days are left to the due date?"


def warned(lang, question, listed=()):
    from app.api.chat import _document_warnings, is_scam_question
    passages = [{"id": f, "content": (FIX / lang / f).read_text(encoding="utf-8"), "_vector_sim": 0.4,
                 "metadata": {"source": f"/uploads/{f}", "file_name": f}} for f in ("bill.txt", "contract.txt", "sms.txt")]
    # as the chat does: a question about scams gets the letters the inbox marks (here the SMS)
    flagged = ([{"file": "sms.txt", "text": passages[2]["content"]}] if is_scam_question(question) else [])
    found = _document_warnings(passages, [], 28, 900000 + uuid.uuid4().int % 99999, question, listed=set(listed),
                               flagged=flagged)
    return [(w["file"], bool(w.get("listed_only"))) for w in found if w.get("kind") == "scam_signs"]


@pytest.mark.parametrize("lang", sorted(Q3))
def test_a_scam_only_listed_in_the_overview_waits_for_the_answer(lang):
    assert warned(lang, Q3[lang]) == []
    assert warned(lang, Q3[lang], listed=FILES) == [("sms.txt", True)]


@pytest.mark.parametrize("lang, question", [("ja", "どのSMSが詐欺ですか？"), ("zh", "哪条短信是诈骗？")])
def test_a_question_about_the_messages_warns_at_once(lang, question):
    # "Which SMS is a scam?"
    assert warned(lang, question, listed=FILES) == [("sms.txt", False)]
    assert warned(lang, question) == [("sms.txt", False)]


def _saved(answer, lang="ja"):
    from app.api.chat import _sources_used
    waiting = [{"kind": "scam_signs", "file": "sms.txt", "signs": ["parcel_fee"]}]
    data = {"mode": "documents", "ws": [e["ui"] for e in evidence(lang)], "kb": [], "evidence": evidence(lang),
            "warnings": [], "waiting_warnings": waiting}
    return json.loads(_sources_used(json.dumps(data), answer))


def test_the_waiting_warning_stays_away_from_an_answer_about_the_bill():
    saved = _saved(ANSWERS_Q3["ja"])
    assert saved["warnings"] == [] and "waiting_warnings" not in saved


def test_the_waiting_warning_comes_when_the_answer_talks_about_the_message():
    # "Pay the management fee of 48,000 yen by 31 Dec. The 150 yen redelivery fee in the Yamato SMS is likely a scam."
    answer = ("管理費48,000円を2026年12月31日までにお支払いください。ヤマト運輸を名乗るSMSの再配達手数料150円は"
              "詐欺の可能性が高いので、支払わないでください。")
    assert [w["file"] for w in _saved(answer)["warnings"]] == ["sms.txt"]


# ---- 3. a quotation of the scam SMS whose link the app removed ------------------------------------------------------

SMS_ZH = (FIX / "zh" / "sms.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize("lang", sorted(TEXTS))
def test_the_removed_link_does_not_make_the_quotation_unverified(lang):
    line = [x for x in SMS_ZH.splitlines() if x.startswith("[3]")][0][4:]
    link = "http://sf-express-redelivery.top/kd"
    assert link in line
    answer = "第[3]条短信是诈骗：“" + line.replace(link, TEXTS[lang][0]) + "” 其他三条是正常短信。"
    assert quote_check.quotations(answer)
    assert quote_check.unverified(answer, [SMS_ZH]) == []


def test_a_made_up_quotation_with_the_bracket_is_still_unverified():
    # "Your bank card is frozen, pay 500 yuan within 24 hours to unfreeze it: [removed] or it will be cancelled."
    answer = ("短信写道：“您的银行卡已被冻结，请在24小时内 支付 500 元 解冻费：" + TEXTS["zh"][0] + " 否则 将被 注销。”")
    assert quote_check.unverified(answer, [SMS_ZH]) != []


# ---- 4. Arabic: the sources line and the notice end (kit 2.8.1, Topol, ar Q5) -----------------------------------------
# The kit's contract and bill in short; Arabic script as escapes (scripts/check-languages.py). Contract: "Lease contract
# / start date: 1 Ramadan 1447 AH / term: 24 months / 5) Termination notice / notice period: two months ... two months
# before." Bill: "Invoice / due date: 26 December 2026 / late fee 75 dirham", digits Arabic-Indic.
AR_CONTRACT = ("\u0639\u0642\u062f \u0625\u064a\u062c\u0627\u0631\n"
               "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0628\u062f\u0621: \u0661 \u0631\u0645\u0636\u0627\u0646 \u0661\u0664\u0664\u0667 \u0647\u0640\n"
               "\u0627\u0644\u0645\u062f\u0629: \u0662\u0664 \u0634\u0647\u0631\u064b\u0627\n"
               "\u0665) \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621\n"
               "\u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0645\u0633\u0628\u0642: \u0634\u0647\u0631\u0627\u0646. "
               "\u0639\u0644\u0649 \u0645\u0646 \u064a\u0631\u063a\u0628 \u0641\u064a \u0627\u0644\u0625\u0646\u0647\u0627\u0621 \u0625\u062e\u0637\u0627\u0631 "
               "\u0627\u0644\u0637\u0631\u0641 \u0627\u0644\u0622\u062e\u0631 \u0643\u062a\u0627\u0628\u064a\u064b\u0627 \u0642\u0628\u0644 \u0634\u0647\u0631\u064a\u0646.")
AR_BILL = ("\u0641\u0627\u062a\u0648\u0631\u0629 / \u062a\u0630\u0643\u064a\u0631 \u0628\u0627\u0644\u062f\u0641\u0639\n"
           "\u0631\u0642\u0645 \u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629: AE-2026-0521\n"
           "\u0627\u0644\u0645\u0628\u0644\u063a: \u0661\u0665\u0660\u0660 \u062f\u0631\u0647\u0645 \u0625\u0645\u0627\u0631\u0627\u062a\u064a (AED)\n"
           "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0627\u0633\u062a\u062d\u0642\u0627\u0642: \u0662\u0666 \u062f\u064a\u0633\u0645\u0628\u0631 \u0662\u0660\u0662\u0666\n"
           "\u062a\u064f\u0636\u0627\u0641 \u063a\u0631\u0627\u0645\u0629 \u062a\u0623\u062e\u064a\u0631 \u0642\u062f\u0631\u0647\u0627 \u0667\u0665 \u062f\u0631\u0647\u0645\u064b\u0627.\n"
           "\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0625\u0635\u062f\u0627\u0631: \u0661 \u062f\u064a\u0633\u0645\u0628\u0631 \u0662\u0660\u0662\u0666")
# "According to the contract the notice period is two months. If you send the notice today (12 December 2026), the period
# ends on 12 February 2027."
AR_Q5_ANSWER = ("\u0648\u0641\u0642\u064b\u0627 \u0644\u0644\u0639\u0642\u062f\u060c \u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631 "
                "\u0627\u0644\u0645\u0633\u0628\u0642 \u0634\u0647\u0631\u0627\u0646. \u0625\u0630\u0627 \u0623\u0631\u0633\u0644\u062a "
                "\u0627\u0644\u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u064a\u0648\u0645 (12 \u062f\u064a\u0633\u0645\u0628\u0631 2026) "
                "\u0641\u062a\u0646\u062a\u0647\u064a \u0627\u0644\u0645\u062f\u0629 \u0641\u064a 12 \u0641\u0628\u0631\u0627\u064a\u0631 2027.")
# "If I send the termination notice today, when does the notice period end?"
AR_Q5 = ("\u0625\u0630\u0627 \u0623\u0631\u0633\u0644\u062a \u0625\u0634\u0639\u0627\u0631 \u0627\u0644\u0625\u0646\u0647\u0627\u0621 "
         "\u0627\u0644\u064a\u0648\u0645\u060c \u0645\u062a\u0649 \u062a\u0646\u062a\u0647\u064a \u0645\u062f\u0629 \u0627\u0644\u0625\u0634\u0639\u0627\u0631\u061f")


def test_an_arabic_answer_from_the_contract_lists_the_contract_not_the_bill():
    ev = [{"ui": "contract.txt (Chunk 1)", "file": "contract.txt", "passages": [AR_CONTRACT]},
          {"ui": "bill.txt (Chunk 1)", "file": "bill.txt", "passages": [AR_BILL]}]
    assert used_labels(AR_Q5_ANSWER, ev) == ["contract.txt (Chunk 1)"]


def test_arabic_indic_digits_are_numbers():
    from app.services.answer_sources import _numbers
    assert _numbers("\u0662\u0666 \u062f\u064a\u0633\u0645\u0628\u0631 \u0662\u0660\u0662\u0666") == {"26", "2026"}


def test_months_from_a_contract_dated_in_hijri_are_gregorian_months_first():
    pytest.importorskip("hijridate")
    from datetime import date
    from app.services import date_facts
    out = date_facts.section(date(2026, 12, 12), AR_Q5, AR_CONTRACT)
    assert date_facts.calendar_of(AR_Q5, AR_CONTRACT) == "islamic"
    line = [x for x in out.splitlines() if "+ 2 months" in x][0]
    assert line.startswith("- notice period of the documents: Saturday, 12 December 2026 (= 3 ")
    assert "+ 2 months = Friday, 12 February 2027 (= 5 " in line
    assert "never 2 x 30 days" in line and "(the same day of the month)" not in line


# ---- 5. the notice period first and named (kit 2.8.1, Topol: tr Q5 said 12 October 2027, ar Q5 11 February 2027) ------

NOTICE_Q = {
    "tr": ("S\u00f6zle\u015fmeyi bug\u00fcn feshedersem bildirim s\u00fcresi ne zaman biter?", "+ 2 months = Friday, 12 February 2027"),
    "it": ("Se do disdetta oggi, quando finisce il preavviso?", "+ 3 months = Friday, 12 March 2027"),
    "ja": ("今日解約した場合、解約予告期間はいつ終わりますか？", "+ 3 months = Friday, 12 March 2027"),
    "zh": ("如果今天解约，通知期什么时候结束？", "+ 2 months = Friday, 12 February 2027"),
}


@pytest.mark.parametrize("lang", sorted(NOTICE_Q))
def test_a_notice_question_gets_the_notice_period_alone_and_named(lang):
    from datetime import date
    from app.services import date_facts
    question, expected = NOTICE_Q[lang]
    texts = "\n\n".join((FIX / lang / f).read_text(encoding="utf-8") for f in ("bill.txt", "contract.txt", "sms.txt"))
    lines = [x for x in date_facts.section(date(2026, 12, 12), question, texts).splitlines() if x.startswith("- ")]
    assert lines == [f"- notice period of the documents: Saturday, 12 December 2026 {expected} (the same day of the month)."]


def test_an_arabic_notice_question_gets_the_notice_period_named():
    from datetime import date
    from app.services import date_facts
    out = date_facts.section(date(2026, 12, 12), AR_Q5, AR_BILL + "\n\n" + AR_CONTRACT)
    assert "- notice period of the documents: Saturday, 12 December 2026" in out
    assert "+ 24 months" not in out and "+ 2 months = Friday, 12 February 2027" in out


def test_other_questions_keep_every_period():
    from datetime import date
    from app.services import date_facts
    texts = (FIX / "tr" / "contract.txt").read_text(encoding="utf-8")
    out = date_facts.section(date(2026, 12, 12), "S\u00f6zle\u015fme ne zaman bitiyor?", texts)  # "When does the contract end?"
    assert "+ 24 months" in out and "notice period of the documents" not in out


# ---- 6. a scam text pasted into the question (Topol scam-SMS matrix of 2.8.1-beta.2) --------------------------------

from test_parcel_scam_languages import FEE  # noqa: E402  (the parcel text in all ten languages)

DHL_GENUINE = ("DHL: Ihre Sendung 00340434161234567890 wird heute zwischen 14:00 und 16:00 Uhr zugestellt. Sie m\u00fcssen "
               "nichts tun. Den Status sehen Sie in der offiziellen DHL App.")


@pytest.mark.parametrize("lang", sorted(FEE))
def test_a_pasted_scam_gets_the_red_box_and_its_link_is_removed(lang):
    from app.services import pasted_scam, scam_contacts
    question = "Is this SMS a scam?\n" + FEE[lang]
    found = pasted_scam.warnings(question, lang)
    assert [w["kind"] for w in found] == ["scam_signs"] and found[0]["pasted"]
    assert found[0]["file"] == pasted_scam.LABELS[lang]
    keys = scam_contacts.for_answer(found, question)
    link = [c for c in scam_contacts.contacts(FEE[lang]) if c.startswith("web:")][0][4:]
    for answer in (f"Do not open http://{link}/track.", f"Bu adrese girmeyin: {link}'a", f"**http://{link}/track**",
                   f"[{link}](http://{link}/track)"):
        assert link not in scam_contacts.scrub_answer(answer, keys, lang), answer


@pytest.mark.parametrize("question", ["Wann kommt mein Paket?", "What is 751,000 + 1?", "Ist diese SMS ein Betrug?\n" + DHL_GENUINE,
                                      DHL_GENUINE])
def test_no_box_without_a_pasted_scam(question):
    from app.services import pasted_scam
    assert pasted_scam.warnings(question, "de") == []


def test_a_leading_question_does_not_decide_the_verdict():
    from app.services import pasted_scam
    from app.services.document_checks import SCAM_THRESHOLD, scam_signs
    assert sum(s["weight"] for s in scam_signs(DHL_GENUINE)) < SCAM_THRESHOLD
    note = pasted_scam.judge_note("Ist diese SMS ein Betrug?\n" + DHL_GENUINE)
    assert "Never decide from the wording of the question" in note and "most likely genuine" in note
    assert pasted_scam.judge_note("Wann kommt mein Paket?\n" + DHL_GENUINE) == ""
    for question in ("Is this SMS a scam?", "Bu SMS doland\u0131r\u0131c\u0131l\u0131k m\u0131?", "这条短信是诈骗吗？",
                     "\u0647\u0644 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0627\u062d\u062a\u064a\u0627\u0644\u061f"):
        assert pasted_scam.judge_note(question) == note
    # the chat adds it to the prompt of every such question
    import inspect
    from app.api import chat
    assert "pasted_scam.judge_note(req.message)" in inspect.getsource(chat)


def test_a_pasted_message_is_what_a_scam_question_is_about():
    from app.services import pasted_scam
    assert pasted_scam.pasted("Ist diese SMS ein Betrug?\n" + DHL_GENUINE)
    assert not pasted_scam.pasted("Which SMS is a scam?") and not pasted_scam.pasted("Ist das echt?\nJa?")
    import inspect
    from app.api import chat
    # the letters the inbox marks are not read for a pasted message (services/judged_letter.py since 2.8.1)
    from app.services import judged_letter
    assert "judged_letter.reads_flagged_letters(req.message, is_scam_question)" in inspect.getsource(chat)
    assert judged_letter.reads_flagged_letters("Which SMS is a scam?", chat.is_scam_question)
    assert not judged_letter.reads_flagged_letters("Ist diese SMS ein Betrug?\n" + DHL_GENUINE, chat.is_scam_question)


def test_a_pasted_message_does_not_bring_the_box_of_a_workspace_sms():
    # the kit's scam SMS is in the workspace; the question pastes another message
    assert warned("ja", "Ist diese SMS ein Betrug?\n" + DHL_GENUINE) == []
    assert warned("ja", "Ist diese SMS ein Betrug?\n" + DHL_GENUINE, listed=FILES) == []
    own = [x for x in (FIX / "ja" / "sms.txt").read_text(encoding="utf-8").splitlines() if "http" in x][0]
    assert [f for f, _ in warned("ja", "Ist diese SMS ein Betrug?\n" + own)] == ["sms.txt"]


def test_a_retrieved_scam_the_question_is_not_about_waits_for_the_answer():
    """MSI, 2.8.1-beta.4 (ja Q08): the question was about the bill, the answer used the fake letter and got no warning.
    The finding that is no warning of the question is handed back as `unasked`, so the chat lets it wait."""
    from app.api.chat import _document_warnings
    lang = "ja"
    passages = [{"id": f, "content": (FIX / lang / f).read_text(encoding="utf-8"), "_vector_sim": 0.4,
                 "metadata": {"source": f"/uploads/{f}", "file_name": f}} for f in ("bill.txt", "contract.txt", "sms.txt")]
    unasked = []
    found = _document_warnings(passages, [], 28, 900000 + uuid.uuid4().int % 99999, Q3[lang], unasked=unasked)
    assert [w for w in found if w.get("kind") == "scam_signs"] == []
    assert [w["file"] for w in unasked] == ["sms.txt"] and not any(w.get("listed_only") for w in unasked)
