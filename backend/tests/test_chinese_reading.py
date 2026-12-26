"""Chinese pages: a page osd takes for Japanese is read again as Chinese, and amounts in the formal numerals count."""
from decimal import Decimal

import pytest

from app.services import cjk_capital, picture_text
from app.services.facts_service import document_facts

CHINESE = "尊敬的业主：您好！根据物业服务合同，本期物业服务费按建筑面积计算，请于缴费截止日前到物业服务中心缴纳，逾期将按规定收取滞纳金。"
JAPANESE = "いつもご利用いただきありがとうございます。今月の電気料金のお支払いが確認できておりません。お支払い期限までにお振込みください。"


def test_a_page_without_kana_is_chinese():
    assert picture_text.chinese_not_japanese(CHINESE)
    assert not picture_text.chinese_not_japanese(JAPANESE)
    assert not picture_text.chinese_not_japanese("物业费 1,716.00")          # too few characters to tell
    assert not picture_text.chinese_not_japanese("")


@pytest.mark.parametrize("text,value", [
    ("壹仟柒佰壹拾陆元整", "1716.00"), ("肆仟捌佰元整", "4800.00"), ("贰万零伍佰元伍角", "20500.50"),
    ("壹拾元零伍分", "10.05"), ("玖佰玖拾玖元玖角玖分", "999.99"), ("拾元整", "10.00"), ("壹亿贰仟万元整", "120000000.00"),
    ("伍佰圆正", "500.00"), ("壹佰零伍元整", "105.00"), ("叁万伍仟元", "35000.00"),
])
def test_formal_numerals(text, value):
    assert cjk_capital.parse(text) == Decimal(value)


@pytest.mark.parametrize("text", ["壹贰元", "零元整", "壹仟柒佰", "元整", "壹拾元伍角伍分伍", ""])
def test_not_an_amount(text):
    assert cjk_capital.parse(text) is None


def test_figures_are_added_behind_a_written_amount_only():
    text = "合计金额（大写）：人民币壹仟柒佰壹拾陆元整，小写：¥1,716.00"
    assert cjk_capital.with_figures(text) == "合计金额（大写）：人民币壹仟柒佰壹拾陆元整 (1716.00元)，小写：¥1,716.00"
    assert cjk_capital.with_figures("壹贰元") == "壹贰元"
    assert cjk_capital.with_figures("Total 50,00 EUR") == "Total 50,00 EUR"
    assert cjk_capital.with_figures(None) is None


def test_a_written_amount_is_found_when_the_figures_are_missing():
    facts = document_facts({1: "翠湖苑物业服务有限公司\n本期物业费合计：人民币壹仟柒佰壹拾陆元整"}, "a.pdf", "2027-01-12")
    assert "1716.00" in [a["number"] for a in facts["amounts"]]


def test_written_and_figures_agree_on_one_amount():
    facts = document_facts({1: "合计金额（大写）：人民币壹仟柒佰壹拾陆元整，小写：¥1,716.00"}, "a.pdf", "2027-01-12")
    assert {a["number"] for a in facts["amounts"]} == {"1716.00"}


def test_full_width_figures_and_yuan_signs_still_read():
    for text in ("合计：￥１，７１６．００", "合计：１，７１６．００元", "合计：¥1,716.00"):
        assert [a["number"] for a in document_facts({1: text}, "a.pdf", "2027-01-12")["amounts"]] == ["1716.00"]
