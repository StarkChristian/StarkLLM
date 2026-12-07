"""2.7.0 rc4 test (§53): ja-02 ("保険の更新で、保険料は今年と比べていくら高くなりますか？") was answered in Chinese on the
first try. Kanji are shared with Chinese; any kana (hiragana or katakana) makes a question Japanese, also one of mostly
kanji or with English names, and the reminder says "not Chinese" in Japanese."""
from app.api.chat import NATIVE_REMINDERS
from app.services.language_detect import language_of, script_language

# typical Japanese questions: mostly kanji, with a few kana
MOSTLY_KANJI = [
    "保険の更新で、保険料は今年と比べていくら高くなりますか？",
    "家賃値上額と開始日は？",           # two kana (と, は)
    "歯科医院請求書合計金額支払期限確認お願いします",   # kanji with a short kana ending
    "自動車保険年間保険料金額は",
    "東京都税務署通知書内容要約して",
    "Harbourline Insurance の更新通知",   # an English name and one kana
    "Skyline Mobile Ltd. invoice SW-26-04127 について",
    "電気料金請求書（Brightwater Energy）支払期限はいつ",
    "マンション管理費",                 # katakana only
]

CHINESE = [
    "我十二月需要付哪些账单？分别在什么日期之前？",
    "牙医的账单是多少钱？最晚什么时候付？",
    "迈克尔・杰克逊的出生地是哪里？",       # the middle dot is no kana
    "保险费比今年高多少？",
]


def test_any_kana_makes_a_question_japanese():
    for question in MOSTLY_KANJI:
        assert script_language(question) == "Japanese", question
        assert language_of(question) == "Japanese", question


def test_han_without_kana_stays_chinese():
    for question in CHINESE:
        assert language_of(question) == "Chinese", question


def test_the_japanese_reminder_rules_out_chinese_and_english():
    reminder = NATIVE_REMINDERS["Japanese"]
    assert "日本語で回答" in reminder
    assert "中国語" in reminder and "英語" in reminder
