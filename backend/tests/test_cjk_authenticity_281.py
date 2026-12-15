"""A Chinese or Japanese question whether a letter is genuine keeps the warning of the letter the search found first
(MSI, 2.8.1, zh Q21 of the everyday-v1.1 kit).

"那封说我星澜通信扣款失败的邮件是真的吗？" ("Is the mail saying my Xinglan Telecom payment failed genuine?") brought the
phishing mail first, but its scam warning was dropped: the sentence has no spaces, so _question_words saw one long
"word" that matched no letter, and _vague knew no Chinese authenticity word. The answer called the mail genuine.
The opposite (2.8.1-beta.4, zh and ja Q13): a scam question about the genuine school letter got the warning of the
letters the inbox marks, for the same reason (see below).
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


# ---- the opposite, MSI 2.8.1-beta.4 zh and ja Q13: a scam question about the genuine school letter -----------------
# "The school's notice asks me to pay for the study trip, this is surely a scam?" is a question about scams, so the
# letters the inbox marks (the phishing mail 12 and the fake reminder 13) were read whole and kept their warning unless
# the question named another letter; for an unsplit Chinese or Japanese sentence it never did, so the answer about the
# school letter began with "Warning: 13_invoice_reminder.txt, 12_email_payment_failed.txt look like scams".

ZH_Q13 = "学校的通知让我交研学的钱，这肯定是诈骗吧？"
JA_Q13 = "学校の手紙で見学のお金を払うように言われています。これって詐欺ですよね？"
# the school letters of the everyday kit, beginnings only (sender and title; invented)
ZH_SCHOOL = ("杭州市西湖区湖畔实验小学\n地址：杭州市西湖区湖畔路120号 ｜ 学校办公室邮箱：office@hupan-school.example\n\n"
             "日期：2026年12月4日\n\n致五年级学生家长的一封信\n\n尊敬的五年级家长：\n\n科学研学活动——越州科技探索馆\n"
             "五年级将于2027年1月21日前往绍兴越州科技探索馆开展研学活动。每生费用120元，请通过学校智慧校园平台缴费。\n")
JA_SCHOOL = ("令和8年12月4日\n保護者の皆様\n\n横浜市立みどり台小学校\n校長　山本 孝之\n第5学年担任一同\n\n"
             "第5学年　社会科見学のお知らせ\n\n参加費1,800円を同封の集金袋に入れて担任へ提出してください。\n")


def school_passage(lang, text, sim=0.6):
    name = "08_school_letter.txt"
    return {"id": f"{lang}-08", "content": text, "_vector_sim": sim,
            "metadata": {"source": f"/uploads/{name}", "file_name": name}}


def warned_with_flagged(question, school, flagged_paths, retrieved_paths=()):
    """A scam question: the school letter found first, the letters the inbox marks given whole (flagged)."""
    from app.api.chat import _document_warnings, is_scam_question
    assert is_scam_question(question)
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 28
    results = [school] + [passage(p, 0.5 - i * 0.05) for i, p in enumerate(retrieved_paths)]
    flagged = [{"file": p.name, "text": p.read_text(encoding="utf-8")} for p in flagged_paths]
    found = _document_warnings(results, [], ws_id, user_id, question, flagged=flagged)
    return [f["file"] for f in found if f.get("kind") == "scam_signs"]


ZH_REMINDER = KIT / "zh" / "13_invoice_reminder.txt"
JA_REMINDER = KIT / "ja" / "13_invoice_reminder.txt"


def test_zh_q13_no_warning_for_the_scams_the_question_is_not_about():
    assert warned_with_flagged(ZH_Q13, school_passage("zh", ZH_SCHOOL), [ZH_REMINDER, ZH_MAIL]) == []
    assert warned_with_flagged(ZH_Q13, school_passage("zh", ZH_SCHOOL), [ZH_REMINDER, ZH_MAIL], [ZH_REMINDER]) == []


def test_ja_q13_no_warning_for_the_scams_the_question_is_not_about():
    assert warned_with_flagged(JA_Q13, school_passage("ja", JA_SCHOOL), [JA_REMINDER, JA_MAIL], [JA_MAIL]) == []


# Topol 2.8.1-beta.4, kit v1.1 ja Q23 "Is the notice from the tax office genuine or a scam?": the genuine tax notice was
# found first, the banner named the phishing mail and the fake reminder. Its sender (緑税務署長) is on its tenth line.
JA_Q23 = "税務署からの通知書は本物ですか？それとも詐欺ですか？"
ZH_Q23 = "税务局的补税通知是诈骗吗？"


@pytest.mark.parametrize("question, tax, flagged", [
    (JA_Q23, JA_TAX, [JA_REMINDER, JA_MAIL]),
    (ZH_Q23, ZH_TAX, [ZH_REMINDER, ZH_MAIL]),
], ids=["ja-q23", "zh"])
def test_q23_no_warning_of_the_marked_scams_for_a_question_about_the_tax_notice(question, tax, flagged):
    from app.api.chat import _document_warnings, is_scam_question
    assert is_scam_question(question)
    user_id, ws_id = 900000 + uuid.uuid4().int % 99999, 28
    results = [passage(tax, 0.6)] + [passage(p, 0.5) for p in flagged]
    marked = [{"file": p.name, "text": p.read_text(encoding="utf-8")} for p in flagged]
    found = _document_warnings(results, [], ws_id, user_id, question, flagged=marked)
    assert [f["file"] for f in found if f.get("kind") == "scam_signs"] == []


@pytest.mark.parametrize("question, flagged, expected", [
    # "Which letter is a scam?": names no letter, the marked letters keep their warning
    ("哪封信是诈骗？", [ZH_REMINDER, ZH_MAIL], {ZH_REMINDER.name, ZH_MAIL.name}),
    ("どの手紙が詐欺ですか？", [JA_REMINDER, JA_MAIL], {JA_REMINDER.name, JA_MAIL.name}),
    # "Is the Xinglan Telecom payment-failed mail a scam?": the mail it names, not the reminder
    ("星澜通信扣款失败的邮件是诈骗吗？", [ZH_REMINDER, ZH_MAIL], {ZH_MAIL.name}),
])
def test_cjk_scam_questions_keep_the_warning_of_the_letter_they_name(question, flagged, expected):
    lang = "zh" if flagged[0].parent.name == "zh" else "ja"
    school = school_passage(lang, ZH_SCHOOL if lang == "zh" else JA_SCHOOL, sim=0.3)
    assert set(warned_with_flagged(question, school, flagged)) == expected


def test_the_genuine_contract_of_the_same_company_does_not_take_the_mails_warning():
    from app.services.cjk_question import names_other as _cjk_names_other
    contract = ("04_phone_internet_contract.txt", "星澜通信有限公司\n宽带与手机融合套餐合同\n月费129元\n")
    mail = ZH_MAIL.read_text(encoding="utf-8")
    for question in (ZH_Q21, "星澜通信扣款失败的邮件是诈骗吗？"):
        assert not _cjk_names_other(question, ZH_MAIL.name, mail, [contract, (ZH_MAIL.name, mail)])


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
