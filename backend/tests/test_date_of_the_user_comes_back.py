"""A date of the user given back with another month or year is put right; every other date stays (services/user_dates.py).
MSI 19 Dec 2026: the user's "3 April" came back as "3 May". Arabic and Persian in escapes (docs/RULES.md, R2)."""
from datetime import date

import pytest

from app.services import weekday_fix
from app.services.user_dates import UserDates, dates

TODAY = date(2026, 12, 19)

# (what the user wrote, the answer with the slip, the answer as it must be); 3 April 2027 is a Saturday
SLIPS = {
    "en": ("My dentist appointment is on 3 April 2027 at 10:00. What should I bring?",
           "For your dentist appointment on Monday, 3 May 2027 at 10:00, bring your insurance card.",
           "For your dentist appointment on Saturday, 3 April 2027 at 10:00, bring your insurance card."),
    "de": ("Mein Zahnarzttermin ist am 3. April 2027 um 10 Uhr. Was brauche ich dort?",
           "Zum Zahnarzttermin am Montag, dem 3. Mai 2027, bringen Sie die Versichertenkarte mit.",
           "Zum Zahnarzttermin am Samstag, dem 3. April 2027, bringen Sie die Versichertenkarte mit."),
    "fr": ("Mon rendez-vous chez le dentiste est le 3 avril 2027. Que faut-il apporter ?",
           "Pour le dentiste le lundi 3 mai 2027, apportez votre carte vitale.",
           "Pour le dentiste le samedi 3 avril 2027, apportez votre carte vitale."),
    "es": ("Mi cita con el dentista es el 3 de abril de 2027. ¿Qué llevo?",
           "Para la cita con el dentista del lunes, 3 de mayo de 2027, lleve su tarjeta.",
           "Para la cita con el dentista del sábado, 3 de abril de 2027, lleve su tarjeta."),
    "it": ("Il mio appuntamento dal dentista è il 3 aprile 2027. Cosa porto?",
           "Per il dentista di lunedì 3 maggio 2027 porti la tessera sanitaria.",
           "Per il dentista di sabato 3 aprile 2027 porti la tessera sanitaria."),
    "tr": ("Diş hekimi randevum 3 Nisan 2027 saat 10'da. Yanımda ne getireyim?",
           "Diş hekimi randevunuz 3 Mayıs 2027 Pazartesi günü. Kimliğinizi getirin.",
           "Diş hekimi randevunuz 3 Nisan 2027 Cumartesi günü. Kimliğinizi getirin."),
    "ar": ("\u0645\u0648\u0639\u062f\u064a \u0639\u0646\u062f \u0637\u0628\u064a\u0628 \u0627\u0644\u0623\u0633\u0646\u0627\u0646 \u0641\u064a 3 \u0623\u0628\u0631\u064a\u0644 2027. \u0645\u0627\u0630\u0627 \u0623\u062d\u0636\u0631\u061f",
           "\u0645\u0648\u0639\u062f\u0643 \u0639\u0646\u062f \u0637\u0628\u064a\u0628 \u0627\u0644\u0623\u0633\u0646\u0627\u0646 \u064a\u0648\u0645 \u0627\u0644\u0627\u062b\u0646\u064a\u0646\u060c 3 \u0645\u0627\u064a\u0648 2027. \u0623\u062d\u0636\u0631 \u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u062a\u0623\u0645\u064a\u0646.",
           "\u0645\u0648\u0639\u062f\u0643 \u0639\u0646\u062f \u0637\u0628\u064a\u0628 \u0627\u0644\u0623\u0633\u0646\u0627\u0646 \u064a\u0648\u0645 \u0627\u0644\u0633\u0628\u062a\u060c 3 \u0623\u0628\u0631\u064a\u0644 2027. \u0623\u062d\u0636\u0631 \u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u062a\u0623\u0645\u064a\u0646."),
    "fa": ("\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u0645\u0646 \u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a. \u0686\u0647 \u0686\u06cc\u0632\u06cc \u0628\u0628\u0631\u0645\u061f",
           "\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u0634\u0645\u0627 \u062c\u0645\u0639\u0647 \u06f3 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a. \u062f\u0641\u062a\u0631\u0686\u0647 \u0628\u06cc\u0645\u0647 \u0631\u0627 \u0628\u0628\u0631\u06cc\u062f.",
           "\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u0634\u0645\u0627 \u0633\u0647\u200c\u0634\u0646\u0628\u0647 \u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a. \u062f\u0641\u062a\u0631\u0686\u0647 \u0628\u06cc\u0645\u0647 \u0631\u0627 \u0628\u0628\u0631\u06cc\u062f."),
    "zh": ("我的牙医预约是2027年4月3日。我要带什么？",
           "您的牙医预约在2027年5月3日星期一，请带医保卡。",
           "您的牙医预约在2027年4月3日星期六，请带医保卡。"),
    "ja": ("私の歯医者の予約は2027年4月3日です。何を持って行けばいいですか？",
           "歯医者の予約は2027年5月3日（月曜日）です。保険証をお持ちください。",
           "歯医者の予約は2027年4月3日（土曜日）です。保険証をお持ちください。"),
}


def put_right(said, answer, code="en", given=(), sources=""):
    said = [said] if isinstance(said, str) else list(said)
    mine = UserDates(said, [*said, *given], code, sources)
    return weekday_fix.fix(answer, TODAY, code, said[-1], mine=mine)


class Plain:
    def feed(self, chunk):
        return chunk

    def finish(self):
        return ""


def streamed(said, answer, code, size):
    stream = weekday_fix.wrap(Plain(), TODAY, code, said, mine=UserDates([said], [said], code))
    return "".join(stream.feed(answer[i:i + size]) for i in range(0, len(answer), size)) + stream.finish()


@pytest.mark.parametrize("code", sorted(SLIPS))
def test_the_month_of_the_user_comes_back_with_its_weekday(code):
    said, slip, right = SLIPS[code]
    assert put_right(said, slip, code) == right
    assert put_right(said, right, code) == right
    assert streamed(said, slip, code, 1) == right and streamed(said, slip, code, 17) == right


@pytest.mark.parametrize("code", sorted(SLIPS))
def test_the_year_of_the_user_comes_back(code):
    said, slip, right = SLIPS[code]
    for year, other in (("2027", "2028"), ("\u06f1\u06f4\u06f0\u06f6", "\u06f1\u06f4\u06f0\u06f7")):
        if year in right:
            assert year in put_right(said, right.replace(year, other), code)
            assert other not in put_right(said, right.replace(year, other), code)


@pytest.mark.parametrize("said, slip, right", [
    ("My flight is on 3 April.", "Your flight is on **3 May**.", "Your flight is on **3 April**."),
    ("My flight is on 2027-04-03.", "Your flight: 2027-10-03.", "Your flight: 2027-04-03."),
    ("My flight is on 03.04.2027.", "Your flight is on 03.05.2027.", "Your flight is on 03.04.2027."),
    ("My flight is on April 3, 2027.", "Your flight is on May 3, 2027.", "Your flight is on April 3, 2027."),
    ("My dentist appointment is on 3 April, the tax papers are due on 10 June.", "Dentist appointment: 3 May.", "Dentist appointment: 3 April."),
    ("My flight is on 3 April.", "Your flight is on 3 May. Be there early on 3 May.", "Your flight is on 3 April. Be there early on 3 April."),
])
def test_other_ways_to_write_it(said, slip, right):
    assert put_right(said, slip) == right


def test_the_date_of_an_earlier_message():
    chat = ["My dentist appointment is on 3 April 2027.", "When is my dentist appointment?"]
    assert put_right(chat, "Your dentist appointment is on 3 May 2027.") == "Your dentist appointment is on 3 April 2027."


STAYS = [
    # two dates of the user fit
    ("My flight is on 3 April, the hotel starts on 3 June.", "Your flight is on 3 May."),
    ("My exam is on 3 April 2027 and my flight on 3 April 2029.", "Your exam is on 3 April 2028."),
    # another date, worked out or meant
    ("My rent is due on 3 April 2027.", "The next rent is due on 3 May 2027."),
    ("My rent is due on 3 April 2027. When is it due after that?", "Your rent is due on 3 May 2027."),
    ("My course starts on 3 April 2027 and takes one month.", "Your course ends on 3 May 2027."),
    ("My course starts on 3 April 2027.", "Your course ends on 3 May 2027."),
    ("My course starts on 3 April 2027. When does it end?", "The course: 3 May 2027."),
    ("The invoice is dated 3 April 2027, payable within 30 days.", "The invoice must be paid by 3 May 2027, the deadline."),
    ("I gave notice on 3 April 2027.", "With one month of notice, your notice takes effect on 3 May 2027."),
    ("My flight is on 3 April 2027.", "If you change your flight to 3 May 2027, it is cheaper."),
    ("My flight is on 3 April 2027.", "Your flight is on 3 April 2027. The flight on 3 May 2027 is cheaper."),
    ("My flight is on 3 April 2027, or some day in May.", "Your flight is on 3 May 2027."),
    ("My insurance began on 3 April 2026.", "Your insurance renews on 3 April 2027."),
    ("My insurance began on 3 April 2026. It was extended by a year.", "Your insurance is valid to 3 April 2027."),
    ("My loan: first payment 3 April 2027.", "Loan payments: 3 April 2027, 3 May 2027, 3 June 2027."),
    ("My loan: first payment 3 April 2027.", "Loan payments: 3 May 2027, 3 June 2027."),
    ("My holiday runs from 3 April to 10 April 2027.", "Your holiday runs from 3 May to 10 May 2027."),
    # another matter
    ("My dentist appointment is on 3 April 2027.", "The museum opens on 3 May 2027."),
    ("My dentist appointment is on 3 April, the tax papers are due on 10 June.", "The tax papers: 3 May."),
    ("Is there a concert on 3 April 2027?", "There is a concert on 3 May 2027."),
    ("My sister's birthday is 3 April 1990.", "Her birthday party was on 3 April 2020 at the zoo, as everyone remembers."),
    ("My sister was born on 3 April 2026.", "Your sister's birthday was on 3 April 2025."),
    ("My flight is on 3 April 2027.", "You could also take the flight on 3 May 2027."),
    # more than the month differs
    ("My flight is on 3 April 2027.", "Your flight is on 4 May 2027."),
    ("My flight is on 3 April 2027.", "Your flight is on 3 May 2028."),
    ("My flight is on 3 April 2027.", "Your flight is on 5 April 2027."),
    # its form does not say which number is the month, or it is a quotation
    ("My flight is on 04/03/2027.", "Your flight is on 05/03/2027."),
    ("My flight is on 3 April 2027.", "The ticket for your flight reads \"3 May 2027\"."),
    # the user put it right, or moved it
    (["My flight is on 3 April 2027.", "Sorry, it was moved by one month. When is my flight?"], "Your flight is on 3 May 2027."),
    (["My flight is on 3 April 2027.", "No, 3 May 2027. When is my flight?"], "Your flight is on 3 May 2027."),
]


@pytest.mark.parametrize("said, answer", STAYS)
def test_every_other_date_stays(said, answer):
    assert put_right(said, answer) == answer


STAYS_LOCAL = [
    ("de", "Meine Miete ist am 3. April 2027 fällig.", "Die nächste Miete ist am 3. Mai 2027 fällig."),
    ("de", "Mein Kurs beginnt am 3. April 2027.", "Der Kurs endet am 3. Mai 2027."),
    ("fr", "Mon loyer est dû le 3 avril 2027.", "Le prochain loyer est dû le 3 mai 2027."),
    ("es", "Mi alquiler vence el 3 de abril de 2027.", "El siguiente alquiler vence el 3 de mayo de 2027."),
    ("it", "Il mio affitto scade il 3 aprile 2027.", "Il prossimo affitto scade il 3 maggio 2027."),
    ("tr", "Kira ödemem 3 Nisan 2027.", "Sonraki kira ödemeniz 3 Mayıs 2027."),
    ("ar", "\u0625\u064a\u062c\u0627\u0631\u064a \u0645\u0633\u062a\u062d\u0642 \u0641\u064a 3 \u0623\u0628\u0631\u064a\u0644 2027.", "\u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0627\u0644\u0642\u0627\u062f\u0645 \u0645\u0633\u062a\u062d\u0642 \u0641\u064a 3 \u0645\u0627\u064a\u0648 2027."),
    ("ar", "\u0625\u064a\u062c\u0627\u0631\u064a \u0645\u0633\u062a\u062d\u0642 \u0641\u064a 3 \u0623\u0628\u0631\u064a\u0644 2027.", "\u0628\u0639\u062f \u0634\u0647\u0631 \u0648\u0627\u062d\u062f \u064a\u0633\u062a\u062d\u0642 \u0627\u0644\u0625\u064a\u062c\u0627\u0631 \u0641\u064a 3 \u0645\u0627\u064a\u0648 2027."),
    ("fa", "\u0627\u062c\u0627\u0631\u0647 \u0645\u0646 \u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a.", "\u0627\u062c\u0627\u0631\u0647 \u0628\u0639\u062f\u06cc \u0634\u0645\u0627 \u06f3 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a."),
    ("fa", "\u0627\u062c\u0627\u0631\u0647 \u0645\u0646 \u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a.", "\u06cc\u06a9 \u0645\u0627\u0647 \u0628\u0639\u062f\u060c \u0627\u062c\u0627\u0631\u0647 \u0634\u0645\u0627 \u06f3 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a."),
    ("fa", "\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u0645\u0646 \u06f3 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a.", "\u0648\u0642\u062a \u062f\u0646\u062f\u0627\u0646\u067e\u0632\u0634\u06a9\u06cc \u0634\u0645\u0627 3 \u0645\u0647 2027 \u0627\u0633\u062a."),
    ("zh", "我的房租2027年4月3日到期。", "下次房租2027年5月3日到期。"),
    ("ja", "私の家賃の支払いは2027年4月3日です。", "次回の家賃の支払いは2027年5月3日です。"),
    (None, "Moja wizyta u dentysty jest 3 April 2027.", "Wizyta u dentysty: 3 May 2027."),
]


@pytest.mark.parametrize("code, said, answer", STAYS_LOCAL)
def test_every_other_date_stays_in_the_other_languages(code, said, answer):
    assert put_right(said, answer, code) == answer


def test_a_date_from_a_source_stays():
    said, answer = "My dentist appointment is on 3 April 2027.", "Your dentist appointment is on 3 May 2027."
    assert put_right(said, answer, sources="Dentist: we confirm your appointment on 3 May 2027.") == answer
    assert put_right(said, answer, sources="Dentist: Mon, 03.05.2027, 10:00") == answer
    assert put_right(said, answer, sources="Dentist: open again in May.") == answer
    assert put_right(said, answer, given=["DATE FACTS: ... = Monday, 3 May 2027"]) == answer
    assert put_right(said, answer, given=["Your appointment is on 3 May."]) == answer  # an earlier answer


def test_the_list_holds_enough_cases_where_nothing_changes():
    assert len(STAYS) + len(STAYS_LOCAL) >= 20


def test_ranges_and_times_are_no_dates():
    assert not dates("10-12 May, 3.5 km, 12:30 may be") and len(dates("3. April, 2027-04-03, 4月3日")) == 3


def test_a_tool_result_or_a_document_is_not_the_user():
    from types import SimpleNamespace
    from app.services import untrusted, user_dates
    ct = SimpleNamespace(_tool_question="", req=SimpleNamespace(message="When is my flight?"), _answer_code="en", _passages="",
                         messages=[{"role": "user", "content": untrusted.tool_result("Tool result\nYour flight is on 3 April 2027.")},
                                   {"role": "user", "content": "When is my flight?\n\n(The day after: 3 June 2027.)"}])
    assert not user_dates.for_turn(ct).places
