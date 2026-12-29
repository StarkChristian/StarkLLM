"""Russian letters like the Portuguese ones (test_letters_pt.py): the signs of a scam the other languages have too (gift
cards, a parcel held for a fee, an account to lose, a prize), whether money comes in or is owed, and a sum to work out."""
import re

import pytest

from app.services import money_direction
from app.services.document_checks import SCAM_THRESHOLD, scam_signs
from app.services.locale_rules import ARITHMETIC


def _signs(text):
    return {s["sign"]: s["weight"] for s in scam_signs(text)}


def test_a_fake_tax_letter_that_wants_gift_cards():
    signs = _signs("Федеральная налоговая служба. У вас задолженность по налогу 18 400 руб. Оплатите её подарочными "
                   "картами Google Play в течение 24 часов и пришлите нам коды карт по SMS. Никому не сообщайте об этом, "
                   "иначе будет возбуждено уголовное дело.")
    assert {"voucher_payment", "arrest_threat", "urgency", "secrecy"} <= set(signs), signs
    assert sum(signs.values()) >= SCAM_THRESHOLD


def test_a_genuine_office_that_warns_of_gift_cards_asks_for_none():
    assert scam_signs("ФНС России. Уведомление об уплате налога. Сумма к оплате: 4 120 руб., срок оплаты до 01.12.2027. "
                      "Налоговая служба никогда не просит оплачивать налоги подарочными картами.") == []
    assert scam_signs("Счёт за электроэнергию за ноябрь 2027. Сумма к оплате: 2 340,50 руб. Оплатить до 15.12.2027.") == []


@pytest.mark.parametrize("text, sign", [
    ("Почта России. Ваша посылка задержана на таможне. Для доставки оплатите таможенный сбор 149 руб.", "parcel_fee"),
    ("Ваш аккаунт будет заблокирован. Во избежание блокировки подтвердите ваши данные.", "account_threat"),
    ("Поздравляем! Вы выиграли iPhone. Позвоните по номеру, чтобы получить приз.", "prize_win"),
])
def test_signs_the_other_languages_know(text, sign):
    assert sign in _signs(text)


def test_a_parcel_held_at_customs_is_no_arrest():
    assert "arrest_threat" not in _signs("Ваша посылка задержана на таможне.")


@pytest.mark.parametrize("text, incoming, owed, debit, not_incoming", [
    ("Переплата 1 200 руб. будет возвращена на ваш счёт.", True, False, False, False),
    ("Сумма к оплате: 2 340 руб.", False, True, False, False),
    ("Сумма будет списана с вашей карты 05.12.2027.", False, False, True, False),
    ("Депозит не подлежит возврату.", False, False, False, True),
])
def test_whether_money_comes_in_or_is_owed(text, incoming, owed, debit, not_incoming):
    assert money_direction.is_incoming(text) is incoming
    assert bool(money_direction.OWED.search(text)) is owed
    assert money_direction.is_debit(text) is debit
    assert bool(money_direction.NOT_INCOMING.search(text)) is not_incoming


def test_a_sum_in_russian_words():
    assert re.search(ARITHMETIC, "Сколько будет 12 умножить на 7?")


def test_a_bill_that_offers_a_gift_card_is_no_voucher_payment():
    assert "voucher_payment" not in _signs("Оплатите счёт 1 240 руб. до 15 декабря и получите подарочную карту на 500 руб.")
