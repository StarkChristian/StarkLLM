"""A 3 read as the Cyrillic letter Ze in a photo or scan still gives the date (cyrillic_digits.py)."""
import pytest

from app.services.cyrillic_digits import ze_as_three
from app.services.dates_service import find_dates, letter_date

ZE = "\u0417"


@pytest.mark.parametrize("text, read", [
    (f"Оплатить до {ZE} февраля 2027 г.", "Оплатить до 3 февраля 2027 г."),
    (f"до 2{ZE} февраля", "до 23 февраля"),
    (f"Срок: {ZE}0.03.2027", "Срок: 30.03.2027"),
    (f"Срок: 1{ZE}.03.2027", "Срок: 13.03.2027"),
    (f"до 03.0{ZE}.2027", "до 03.03.2027"),
    (f"сплатити до {ZE} лютого 2027 р.", "сплатити до 3 лютого 2027 р."),
    (f"м. Вільхівськ, {ZE} лютого 2027 р.", "м. Вільхівськ, 3 лютого 2027 р."),
])
def test_a_ze_in_a_date_is_read_as_three(text, read):
    assert ze_as_three(text) == read


@pytest.mark.parametrize("text", [
    f"{ZE} лютого 2027 р. діє новий тариф.",  # Ukrainian "from February 2027"
    f"{ZE} 1 квітня 2027 р. плата становитиме 14 500 грн",  # "from 1 April"
    f"{ZE} повагою, відділ",  # "with respect"
    f"Номер: В{ZE}-0099",
    f"{ZE}АО «{ZE}везда»",
    f"{ZE}2 января",  # no day 32
    "вул. З'їздівська, 9",
])
def test_a_ze_that_is_a_letter_stays(text):
    assert ze_as_three(text) == text


def test_the_text_keeps_its_length_and_positions():
    text = f"г. Ольховск, {ZE} февраля 2027 г.\nОплатить до 1{ZE}.03.2027 сумму 12 000 руб."
    read = ze_as_three(text)
    assert len(read) == len(text)
    assert [i for i, (a, b) in enumerate(zip(text, read)) if a != b] == [text.index(ZE), text.rindex(ZE)]


def test_the_deadline_and_the_letter_date_of_a_photographed_letter():
    # ru02 of tests/fixtures/ocr_cyrillic as Tesseract read it with Russian, Ukrainian and English
    page = (f"Уведомление об изменении арендной платы\nг. Ольховск, {ZE} февраля 2027 г.\n"
            f"Оплатить до 1{ZE}.03.2027 сумму 25 000,00 руб.")
    assert letter_date(page) == "2027-02-03"
    assert [d.date for d in find_dates(page)] == ["2027-03-13"]


def test_the_place_and_date_of_a_ukrainian_letter():
    assert letter_date("Повідомлення\nм. Вільхівськ, 3 лютого 2027 р.\nОрендар: Петро") == "2027-02-03"
