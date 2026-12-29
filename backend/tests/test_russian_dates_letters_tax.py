"""Russian (ru, the 12th language of the app) in the date checks of answers, the reply letters and the package for the
tax advisor: a Russian answer, letter or package is written in Russian, not English, and Russian dates ("14 декабря
2026 г."), months in their forms, weekdays and periods are read like those of the other languages."""
import re
from datetime import date
from decimal import Decimal

from app.services import (date_check, date_facts, letter_periods, locale_rules, month_covered, relative_weekday,
                          reply_letters as rl, source_weekdays, tax_pack, user_dates)

FACTS = {"type": {"value": "invoice"}, "date": {"value": "2026-12-01"}, "amounts": [{"value": "96,00 EUR"}],
         "references": [{"kind": "invoice_number", "value": "2026-118", "page": 1, "text": "Счет № 2026-118"}],
         "sender": None, "dates": []}
TODAY = date(2026, 12, 21)  # a Monday


# ---- reply letters -----------------------------------------------------------------------------------------------

def test_a_reply_letter_in_russian_is_a_formal_russian_letter():
    d = rl.draft("objection", FACTS, {1: ""}, {}, "2026-12-15", language="ru")
    text = d["text"]
    assert d["language"] == "ru" and d["language_from"] == "choice"
    assert "Уважаемые дамы и господа!" in text and "С уважением," in text
    assert "Тема: Возражение — ваше письмо от 1 декабря 2026 г." in text
    assert "Настоящим оспариваю ваш счет от 1 декабря 2026 г. на сумму 96,00 EUR." in text
    assert "Номер счета: 2026-118" in text and "15 декабря 2026 г." in text
    assert "[Ваше имя]" in text and "Dear Sir" not in text and not re.search(r"[{}]", text)
    assert d["ai_note"] == "Создано с помощью ИИ (StarkLLM)"


def test_every_kind_of_reply_letter_has_a_russian_body():
    for kind in rl.KINDS:
        body = rl.template_body(kind, "ru", FACTS)
        assert re.search("[а-я]", body) and not re.search(r"[{}]", body) and body[0].isupper(), kind
        assert "ё" not in body.lower(), kind
    assert rl.template_body("correction", "ru", FACTS).startswith("Ваш счет от 1 декабря 2026 г. на сумму 96,00 EUR содержит ошибку:")


def test_the_russian_body_of_the_model_keeps_no_invented_date_or_time_limit():
    checked = rl.check_body("Прошу оплатить в течение 30 дней. Я заплачу до 15 января 2027 г. "
                            "Благодарю за внимание.", "ru", "", [], ["2026-12-01"])
    assert checked == {"text": "Благодарю за внимание.", "removed": 2}
    assert rl.check_body("Ссылаюсь на ваше письмо от 1 декабря 2026 г.", "ru", "", [], ["2026-12-01"])["removed"] == 0
    assert rl.month_number("Март") == rl.month_number("марта") == rl.month_number("марте") == 3
    assert rl.month_number("мая") == rl.month_number("май") == 5 and rl.month_number("março") == 3


# ---- the dates of an answer --------------------------------------------------------------------------------------

def test_russian_dates_and_periods_are_read():
    assert date_facts.dates_in("Сегодня 15 декабря 2026 г.; срок истекает 1 марта 2027 года.") == [
        date(2026, 12, 15), date(2027, 3, 1)]
    assert date_facts.stated_today("Сегодня вторник, 15 декабря 2026 г. Когда заканчивается срок?") == date(2026, 12, 15)
    assert date_facts.periods("срок уведомления два месяца, или один месяц, 30 дней, 3 недели; в течение четырнадцати "
                              "дней") == [(2, "months"), (1, "months"), (30, "days"), (3, "weeks"), (14, "days")]


def test_the_corrections_after_a_russian_answer_are_russian():
    assert date_check.line("ru", date(2027, 2, 13)) == ("\n\n**Исправление:** по датам в ваших документах последний день "
                                                       "срока уведомления о расторжении — суббота, 13 февраля 2027 г.")
    assert date_check.weekday_line("Прием в понедельник, 12 января 2027 г.", TODAY, "ru") == (
        "\n\n**Исправление:** 12 января 2027 г. — это вторник.")
    assert date_check.weekday_line("Срок истекает 15 января 2027 г., это среда.", TODAY, "ru") == (
        "\n\n**Исправление:** 15 января 2027 г. — это пятница.")
    assert date_check.weekday_line("Срок истекает 15 января 2027 года и приходится на среду.", TODAY, "ru") == ""
    assert date_check.weekday_line("15 января 2027 г. приходится на среду.", TODAY, "ru") == (
        "\n\n**Исправление:** 15 января 2027 г. — это пятница.")
    assert date_check.weekday_line("Срок истекает 15 января 2027 г. — это пятница.", TODAY, "ru") == ""
    assert date_check.missing_line("Оплатите до 31 июня 2027 г.", TODAY, "ru") == (
        "\n\n**Исправление:** даты «31 июня 2027» не существует; дней в месяце июнь — 30.")
    assert date_check.local_notes("15 Bahman 1405 (= Sunday, 31 January 2027)", "Russian") == (
        "15 Bahman 1405 (= воскресенье, 31 января 2027 г.)")
    assert date_check.strip("Текст.\n\n**Исправление:** 12 января 2027 г. — это вторник.") == "Текст."
    assert date_check.weekday_name(2, "ru") == "среда"


def test_a_wrong_result_date_of_a_russian_answer_is_found():
    assert date_check.wrong_date("Срок уведомления заканчивается 20 февраля 2027 г.", date(2027, 2, 13), "", TODAY,
                                 "Если я расторгну договор сегодня, когда закончится срок уведомления?") == date(2027, 2, 20)


def test_a_russian_date_of_the_user_comes_back_with_its_month():
    dates = user_dates.UserDates(["Моя запись к стоматологу на 3 апреля 2027 г. Что взять с собой?"], [], "ru")
    assert dates.fix("Ваша запись к стоматологу на 3 мая 2027 г. Возьмите полис.") == (
        "Ваша запись к стоматологу на 3 апреля 2027 г. Возьмите полис.")


def test_a_wrong_weekday_beside_tomorrow_in_russian():
    text = "Завтра, в субботу, магазин открывается в 9:00."
    (right, start, end), = relative_weekday.wrong(text, TODAY, "ru")
    assert right == 1 and text[start:end] == "субботу"
    assert relative_weekday.wrong("Завтра, во вторник, магазин открывается в 9:00.", TODAY, "ru") == []
    assert relative_weekday.wrong("Послезавтра — это среда, магазин закрыт.", TODAY, "ru") == []
    assert relative_weekday.wrong("Послезавтра — это пятница.", TODAY, "ru")[0][0] == 2


def test_russian_weekdays_of_web_pages():
    places = source_weekdays._places("Закрыто по понедельникам. Открыто по субботам.")
    assert sorted(places.values()) == [0, 5]
    assert source_weekdays._places("Окружающая среда и рабочая среда программы.") == {}


def test_a_question_about_a_russian_month():
    assert month_covered.asked_month("Сколько я заплатил за аренду в октябре?") == (10, None, "gregorian")
    assert month_covered.asked_month("Сколько я заплатила в марте 2026 года?") == (3, 2026, "gregorian")


# ---- periods of a letter and the roles of its dates ---------------------------------------------------------------

def test_a_period_counted_from_a_russian_letter():
    # "Date:": the date line of a letter (dates_service) does not know the Russian "Дата:" yet
    text = ("[Document: uvedomlenie.txt]\nDate: 20.11.2026\nВозражение можно подать в течение 60 дней с даты настоящего "
            "уведомления. Если последний день приходится на субботу или воскресенье, срок переносится на ближайший "
            "рабочий день.")
    (period,) = letter_periods.found(text)
    assert (period.n, period.unit, period.end, period.letter_moves) == (60, "days", date(2027, 1, 19), True)
    assert letter_periods.counted_periods("Возврат: принимаем товар в течение 30 дней.") == {(30, "days")}


def test_the_russian_words_of_the_date_roles():
    from app.services import date_roles  # adds its rules to locale_rules.RULES
    assert "ru" in locale_rules.RULES["signed"] and date_roles.SIGNED
    for name, text in (("signed", "Договор подписан"), ("booking_date", "Дата списания"),
                       ("contract_term", "Минимальный срок договора 12 месяцев"), ("renewal", "автоматическое продление"),
                       ("recurring", "каждый год"), ("act_window", "подать заявление")):
        assert re.search(locale_rules.rule(name, ["ru"]), text, re.IGNORECASE), name


# ---- the package for the tax advisor --------------------------------------------------------------------------------

def test_the_tax_package_in_russian():
    assert tax_pack.lang_code("ru-RU") == "ru"
    assert tax_pack.folder_name("health", "ru") == "Health"  # files and folders of a package in Cyrillic are English
    assert tax_pack.counted("ru", "made", 1, date="x") == "Создано x. Документов: 1."
    assert tax_pack.counted("ru", "made", 5, date="x") == "Создано x. Документов: 5."
    assert tax_pack.counted("ru", "left_duplicate", 2) == "Дубликаты: 2"
    assert tax_pack._local_date("2026-03-05", "ru") == "05.03.2026" and tax_pack._local_number("12.50", "ru") == "12,50"
    assert tax_pack._money(Decimal("1234.5"), "ru") == "1\u202f234,50"
    assert tax_pack._RULE_RES["work"].search(tax_pack._fold("Расчетный листок за ноябрь"))
    assert tax_pack._RULE_RES["housing"].search(tax_pack._fold("Арендная плата за квартиру"))
    assert tax_pack.RECEIPT.search(tax_pack._fold("Кассовый чек"))
