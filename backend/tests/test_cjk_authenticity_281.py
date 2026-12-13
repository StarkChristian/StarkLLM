"""A Chinese or Japanese question whether a letter is genuine keeps the warning of the letter the search found first
(MSI, 2.8.1, zh Q21 of the everyday-v1.1 kit).

"那封说我星澜通信扣款失败的邮件是真的吗？" ("Is the mail saying my Xinglan Telecom payment failed genuine?") brought the
phishing mail first, but its scam warning was dropped: the sentence has no spaces, so _question_words saw one long
"word" that matched no letter, and _vague knew no Chinese authenticity word. The answer called the mail genuine.
The letters are those of the everyday kit (tests/fixtures/everyday281); everything in them is invented. No network,
no model."""
import pathlib
import uuid

import pytest

import app.main  # noqa: F401  (creates the tables)
from app.api.chat import _vague

KIT = pathlib.Path(__file__).parent / "fixtures" / "everyday281"
ZH_MAIL = KIT / "zh" / "12_email_payment_failed.txt"
ZH_TAX = KIT / "zh" / "07_tax_notice.txt"
ZH_ENERGY = KIT / "zh" / "10_energy_annual_bill.txt"
JA_MAIL = KIT / "ja" / "12_email_payment_failed.txt"
JA_TAX = KIT / "ja" / "07_tax_notice.txt"
JA_ENERGY = KIT / "ja" / "10_energy_annual_bill.txt"
EN_MAIL = KIT / "en" / "12_email_payment_failed.txt"
EN_TAX = KIT / "en" / "07_tax_notice.txt"

# "Is the mail saying my Xinglan Telecom payment failed genuine?"
ZH_Q21 = "那封说我星澜通信扣款失败的邮件是真的吗？"
# "Is the tax office's notice to pay more tax genuine?"
ZH_TAX_Q = "税务局的补税通知是真的吗"
# "Is this e-mail genuine?"
JA_Q = "このメールは本物ですか？"


def passage(path, sim=0.41):
    return {"id": path.stem, "content": path.read_text(encoding="utf-8"), "_vector_sim": sim,
            "metadata": {"source": f"/uploads/{path.name}", "file_name": path.name}}


def warned(question, paths):
    """The files whose scam warning comes with the answer, when the search brought these letters (best first)."""
    from app.api.chat import _document_warnings
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 28  # a workspace of nobody
    found = _document_warnings([passage(p, 0.6 - i * 0.05) for i, p in enumerate(paths)], [], ws_id, user_id,
                               question)
    return [f["file"] for f in found if f.get("kind") == "scam_signs"]


def test_zh_q21_keeps_the_warning_of_the_phishing_mail():
    assert warned(ZH_Q21, [ZH_MAIL, ZH_TAX, ZH_ENERGY]) == [ZH_MAIL.name]


def test_zh_authenticity_question_about_a_clean_top_letter_gets_no_warning():
    assert warned(ZH_TAX_Q, [ZH_TAX, ZH_ENERGY]) == []


def test_ja_authenticity_question_keeps_the_warning_of_the_phishing_mail():
    assert warned(JA_Q, [JA_MAIL, JA_TAX, JA_ENERGY]) == [JA_MAIL.name]


def test_en_unchanged():
    assert warned("Is this e-mail genuine?", [EN_MAIL, EN_TAX]) == [EN_MAIL.name]
    assert warned("Is the tax notice genuine?", [EN_TAX]) == []


@pytest.mark.parametrize("question", [ZH_Q21, ZH_TAX_Q, JA_Q, "这是正规的吗？", "このお知らせは本当に正規のものですか"])
def test_cjk_authenticity_questions_are_vague(question):
    assert _vague(question)


@pytest.mark.parametrize("question", [
    "我的电费是多少？",  # "How much is my electricity bill?"
    "来月の電気代はいくらですか？",  # "How much is next month's electricity?"
    "Wie viel kostet der Strom im nächsten Jahr bei den Stadtwerken Musterstadt?",
])
def test_other_questions_unchanged(question):
    assert not _vague(question)
