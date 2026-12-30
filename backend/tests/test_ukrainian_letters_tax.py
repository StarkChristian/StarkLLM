"""Ukrainian in the texts the engine writes: the reply letters (their layout, bodies and dates) and the package for the
tax advisor. The action cards are in test_action_cards.py."""
import re
from decimal import Decimal

from app.services import reply_letters as rl, tax_pack
from app.services.reply_letter_bodies import BODIES

RUSSIAN_ONLY = re.compile("[ыэёъЫЭЁЪ]")
FACTS = {"type": {"value": "invoice"}, "date": {"value": "2027-01-12"}, "amounts": [],
         "references": [{"kind": "invoice_number", "value": "2027-118", "page": 1, "text": "Рахунок № 2027-118"}]}


def test_a_reply_letter_in_ukrainian_is_a_formal_ukrainian_letter():
    body = rl.template_body("objection", "uk", FACTS)
    assert body.startswith("Цим заперечую ваш рахунок від 12.01.2027.")
    text = rl.compose("objection", "uk", FACTS, ["ТОВ «Київенерго»"], {"full_name": "Олена Коваль", "city": "Київ"}, body,
                      "2027-01-15")
    for part in ("Київ, 15.01.2027", "Тема: Заперечення — ваш лист від 12.01.2027", "Номер рахунку: 2027-118",
                 "Шановні пані та панове!", "З повагою,"):
        assert part in text
    assert not RUSSIAN_ONLY.search(text)


def test_every_kind_of_reply_letter_has_a_ukrainian_body_with_the_russian_placeholders():
    facts = {**FACTS, "amounts": [{"value": "3 120,45 UAH", "number": "3120.45"}]}
    for kind in rl.KINDS:
        assert sorted(re.findall(r"\{\w+\}|\[", BODIES[kind]["uk"])) == sorted(re.findall(r"\{\w+\}|\[", BODIES[kind]["ru"])), kind
        body = rl.template_body(kind, "uk", facts)
        assert "{" not in body and not RUSSIAN_ONLY.search(body), kind
        assert rl.subject_line(kind, "uk", facts) != rl.subject_line(kind, "en", facts)
    assert "[номер мандата]" in rl.template_body("sepa_revoke", "uk", FACTS, careful=True)
    for table in (rl.REFERENCE_WORDS, rl.SUBJECTS, rl.NOUNS):
        assert all("uk" in row for row in table.values())


def test_the_model_body_in_ukrainian_keeps_no_invented_date_or_time_limit():
    letter = "Рахунок від 12 січня 2027 р. Строк оплати: 14 днів."
    body = ("Прошу перевірити рахунок від 12 січня. Оплата можлива протягом 14 днів. Я відповім протягом трьох тижнів. "
            "Я сплачу до 3 лютого. Є ще 30 календарних днів. Дякую за розуміння.")
    checked = rl.check_body(body, "uk", letter, [], ["2027-01-12"])
    assert checked["removed"] == 3
    assert checked["text"] == "Прошу перевірити рахунок від 12 січня. Оплата можлива протягом 14 днів. Дякую за розуміння."


def test_ukrainian_months_and_the_letterhead_words():
    for name, month in (("січня", 1), ("Лютий", 2), ("березні", 3), ("травня", 5), ("листопада", 11), ("грудень", 12)):
        assert rl.month_number(name) == month, name
    assert rl.MONTHS["uk"][0] == "січня" and len(rl.MONTHS["uk"]) == 12
    assert rl.DATE_LIKE.search("5 жовтня")
    assert rl._LEGAL_FORM.search("ТОВ «Київенерго»") and rl._CONTACT.search("ел. пошта: info")
    assert len(rl._sentences("Перше речення. Інше речення. Є третє.")) == 3


def test_the_tax_package_in_ukrainian():
    assert tax_pack.lang_code("uk-UA") == "uk"
    assert tax_pack.folder_name("health", "uk") == "Health"  # files and folders of a package in Cyrillic are English
    assert tax_pack.counted("uk", "made", 1, date="x") == "Створено x. Документів: 1."
    assert tax_pack.counted("uk", "left_duplicate", 2) == "Дублікати: 2"
    assert tax_pack._local_date("2027-03-05", "uk") == "05.03.2027" and tax_pack._local_number("12.50", "uk") == "12,50"
    assert tax_pack._money(Decimal("1234.5"), "uk") == "1\u202f234,50"
    for category, text in (("tax", "Податкове повідомлення"), ("work", "Розрахунковий листок за листопад"),
                           ("insurance", "Страховий поліс"), ("health", "Міська лікарня"),
                           ("housing", "Комунальні послуги за квартиру")):
        assert tax_pack._RULE_RES[category].search(tax_pack._fold(text)), category
    assert tax_pack.RECEIPT.search(tax_pack._fold("Квитанція про сплату"))
    assert tax_pack.TOTAL_LINE.search(tax_pack._fold("Всього до сплати: 3 120,45 грн"))
