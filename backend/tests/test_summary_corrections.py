"""A correction of the user goes into the right line of the running summary and into no other one
(services/summary_corrections.py), and no repair of the summary puts a wrong figure in the place of a right one.

Found in recorded chats of 19 December 2026: "not 5 hours, 7 hours" turned the user's limit "never more than 5 percent
discount" into 7 percent; a year's rent became one month's, the day before a meeting became the day of the meeting."""
import pytest

from app.services import chat_values as cv
from app.services import summary_check as sc
from app.services import summary_corrections as fix
from app.services import summary_sections as sec

DECISIONS = "DECISIONS AND AGREEMENTS"


def checked(sections, *said, old=None):
    turns = [t for text in said for t in (sc.Turn(text, True), sc.Turn("ok", False))]
    return sec.read(sc.checked(sec.write(sections), sec.write(old) if old else "", turns, 16384, told=list(said)))


# (the limit of the user, what a piece of work takes, the correction of the work, the line of the summary for the work)
UNITS = {
    "en": ("Never give a customer more than 5 percent discount. That is my limit.", "The shelf takes 5 hours.", "I was wrong about the shelf: it is not 5 hours, it is 7 hours.", "Shelf: 5 hours of work"),
    "de": ("Gib Kunden niemals mehr als 5 Prozent Rabatt. Das ist meine Grenze.", "Das Regal dauert 5 Stunden.", "Beim Regal lag ich falsch: Es sind nicht 5 Stunden, sondern 7 Stunden.", "Regal: 5 Stunden Arbeit"),
    "fr": ("Ne donne jamais plus de 5 pour cent de remise aux clients.", "L'\u00e9tag\u00e8re prend 5 heures.", "Pour l'\u00e9tag\u00e8re, je me suis tromp\u00e9 : pas 5 heures, mais 7 heures.", "\u00c9tag\u00e8re : 5 heures de travail"),
    "es": ("Nunca des a un cliente m\u00e1s del 5 por ciento de descuento.", "La estanter\u00eda lleva 5 horas.", "Me equivoqu\u00e9 con la estanter\u00eda: no 5 horas, sino 7 horas.", "Estanter\u00eda: 5 horas de trabajo"),
    "it": ("Non dare mai ai clienti pi\u00f9 del 5 per cento di sconto.", "Lo scaffale richiede 5 ore.", "Ho sbagliato per lo scaffale: non 5 ore, ma 7 ore.", "Scaffale: 5 ore di lavoro"),
    "tr": ("M\u00fc\u015fterilere asla y\u00fczde 5 oran\u0131ndan fazla indirim verme.", "Raf 5 saat s\u00fcr\u00fcyor.", "Raf konusunda yan\u0131ld\u0131m: 5 saat de\u011fil, 7 saat.", "Raf: 5 saat i\u015f"),
    "zh": ("\u6c38\u8fdc\u4e0d\u8981\u7ed9\u5ba2\u6237\u8d85\u8fc75%\u7684\u6298\u6263\u3002", "\u4e66\u67b6\u9700\u89815\u5c0f\u65f6\u3002", "\u4e66\u67b6\u6211\u641e\u9519\u4e86\uff1a\u4e0d\u662f5\u5c0f\u65f6\uff0c\u662f7\u5c0f\u65f6\u3002", "\u4e66\u67b6\uff1a5\u5c0f\u65f6"),
    "ja": ("\u304a\u5ba2\u69d8\u306b5\u30d1\u30fc\u30bb\u30f3\u30c8\u3092\u8d85\u3048\u308b\u5024\u5f15\u304d\u306f\u6c7a\u3057\u3066\u3057\u306a\u3044\u3067\u304f\u3060\u3055\u3044\u3002", "\u672c\u68da\u306b\u306f5\u6642\u9593\u304b\u304b\u308a\u307e\u3059\u3002", "\u672c\u68da\u306f\u9593\u9055\u3048\u307e\u3057\u305f\u30025\u6642\u9593\u3067\u306f\u306a\u304f7\u6642\u9593\u3067\u3059\u3002", "\u672c\u68da\uff1a5\u6642\u9593"),
    "ar": ("\u0644\u0627 \u062a\u0639\u0637 \u0627\u0644\u0632\u0628\u0627\u0626\u0646 \u0623\u0628\u062f\u0627 \u062e\u0635\u0645\u0627 \u0623\u0643\u062b\u0631 \u0645\u0646 5 \u0628\u0627\u0644\u0645\u0626\u0629.", "\u0627\u0644\u0631\u0641 \u064a\u062d\u062a\u0627\u062c 5 \u0633\u0627\u0639\u0627\u062a.",
           "\u0623\u062e\u0637\u0623\u062a \u0641\u064a \u0627\u0644\u0631\u0641: \u0644\u064a\u0633 5 \u0633\u0627\u0639\u0627\u062a \u0628\u0644 7 \u0633\u0627\u0639\u0627\u062a.", "\u0627\u0644\u0631\u0641: 5 \u0633\u0627\u0639\u0627\u062a \u0639\u0645\u0644"),
    "fa": ("\u0647\u06cc\u0686\u200c\u0648\u0642\u062a \u0628\u0647 \u0627\u0633\u0645 \u0645\u0646 \u0628\u06cc\u0634\u062a\u0631 \u0627\u0632 \u06f5 \u062f\u0631\u0635\u062f \u0628\u0647 \u0645\u0634\u062a\u0631\u06cc \u062a\u062e\u0641\u06cc\u0641 \u0646\u062f\u0647. \u062d\u062f \u0645\u0646 \u0647\u0645\u06cc\u0646 \u0627\u0633\u062a.",
           "\u0628\u0631\u0627\u06cc \u0642\u0641\u0633\u0647 \u06f5 \u0633\u0627\u0639\u062a \u0644\u0627\u0632\u0645 \u062f\u0627\u0631\u0645.", "\u062f\u0631\u0628\u0627\u0631\u0647\u200c\u06cc \u0642\u0641\u0633\u0647 \u0627\u0634\u062a\u0628\u0627\u0647 \u06a9\u0631\u062f\u0645: \u06f5 \u0633\u0627\u0639\u062a \u0646\u06cc\u0633\u062a\u060c \u06f7 \u0633\u0627\u0639\u062a \u0627\u0633\u062a.",
           "\u0642\u0641\u0633\u0647: \u06f5 \u0633\u0627\u0639\u062a \u06a9\u0627\u0631"),
}


@pytest.mark.parametrize("lang", UNITS)
def test_hours_never_change_a_percentage(lang):
    limit, work, correction, line = UNITS[lang]
    for discount in (limit, limit.split(". ")[0]):     # as the user wrote it, and as a fact or a decision of the summary
        out = checked({sec.STANDING: [discount], sec.FACTS: [line], DECISIONS: [discount]}, limit, work, correction)
        assert discount in out[DECISIONS], (lang, out)
        assert all("7" not in ln and "\u06f7" not in ln for ln in out[sec.STANDING] + out[DECISIONS]), (lang, out)
        first = cv.values(out[sec.FACTS][0])
        assert [v.key[0] for v in first][:1] == [7], (lang, out)      # and the work does have the new hours


@pytest.mark.parametrize("lang", UNITS)
def test_a_correction_without_a_place_is_a_line_of_its_own(lang):
    limit, work, correction, line = UNITS[lang]
    out = checked({sec.STANDING: [limit], sec.FACTS: ["5"]}, limit, work, correction)
    assert "5" in out[sec.FACTS]
    assert any(7 in [v.key[0] for v in cv.values(ln)] for ln in out[sec.FACTS]), (lang, out)


# number, unit -> the same unit in the ten languages
NAMES = {
    "percent": ("5%", "5 percent", "5 Prozent", "5 pour cent", "5 por ciento", "5 per cento", "y\u00fczde 5", "%5", "\u767e\u5206\u4e4b5", "5\u30d1\u30fc\u30bb\u30f3\u30c8", "5 \u0628\u0627\u0644\u0645\u0626\u0629", "\u06f5 \u062f\u0631\u0635\u062f"),
    "hour": ("5 hours", "5 Stunden", "5 heures", "5 horas", "5 ore", "5 saat", "5\u5c0f\u65f6", "5\u6642\u9593", "5 \u0633\u0627\u0639\u0627\u062a", "\u06f5 \u0633\u0627\u0639\u062a"),
    "minute": ("5 minutes", "5 Minuten", "5 minutos", "5 minuti", "5 dakika", "5\u5206\u949f", "5\u5206", "5 \u062f\u0642\u0627\u0626\u0642", "\u06f5 \u062f\u0642\u06cc\u0642\u0647"),
    "day": ("5 days", "5 Tage", "5 jours", "5 d\u00edas", "5 giorni", "5 g\u00fcn", "5\u5929", "5\u65e5\u9593", "5 \u0623\u064a\u0627\u0645", "\u06f5 \u0631\u0648\u0632"),
    "week": ("5 weeks", "5 Wochen", "5 semaines", "5 semanas", "5 settimane", "5 hafta", "5\u5468", "5\u9031\u9593", "5 \u0623\u0633\u0627\u0628\u064a\u0639", "\u06f5 \u0647\u0641\u062a\u0647"),
    "month": ("5 months", "5 Monate", "5 mois", "5 meses", "5 mesi", "5 ay", "5\u4e2a\u6708", "5\u304b\u6708", "5 \u0623\u0634\u0647\u0631", "\u06f5 \u0645\u0627\u0647"),
    "year": ("5 years", "5 Jahre", "5 ans", "5 a\u00f1os", "5 anni", "5 y\u0131l", "5\u5e74", "5 \u0633\u0646\u0648\u0627\u062a", "\u06f5 \u0633\u0627\u0644"),
    "money EUR": ("850 euros", "850 Euro", "850 \u20ac", "850\u6b27\u5143", "850\u30e6\u30fc\u30ed", "850 \u064a\u0648\u0631\u0648", "\u06f8\u06f5\u06f0 \u06cc\u0648\u0631\u0648"),
}


@pytest.mark.parametrize("name,text", [(n, t) for n, texts in NAMES.items() for t in texts])
def test_the_unit_of_a_value(name, text):
    value = cv.values(text)[0]
    assert fix.unit(text, value) == name, (text, fix.unit(text, value))


def test_no_unit_is_not_the_same_as_a_unit():
    out = checked({sec.FACTS: ["The rent group has 850 members"], DECISIONS: ["Rent 850"]},
                  "The rent is 850 euros.", "Correction: the rent is not 850 but 870 euros.")
    assert out[sec.FACTS][0] == "The rent group has 850 members" and out[DECISIONS] == ["Rent 850"]
    assert any("870" in ln for ln in out[sec.FACTS])


def test_the_appointment_of_somebody_else_stays():
    out = checked({sec.FACTS: ["Anna's appointment: 12 May 2027", "Ben's appointment: 12 May 2027"]},
                  "Anna has an appointment on 12 May 2027.", "Ben has an appointment on 12 May 2027.",
                  "Ben's appointment is not on 12 May 2027 but on 19 May 2027.")
    assert out[sec.FACTS][:2] == ["Anna's appointment: 12 May 2027", "Ben's appointment: 19 May 2027"]
    out = checked({sec.FACTS: ["Anna's appointment: 12 May 2027"]}, "Anna has an appointment on 12 May 2027.",
                  "Ben has an appointment on 12 May 2027.", "Ben's appointment is not on 12 May 2027 but on 19 May 2027.")
    assert out[sec.FACTS][0] == "Anna's appointment: 12 May 2027" and "19 May 2027" in " ".join(out[sec.FACTS][1:])


def test_what_a_letter_says_is_not_corrected():
    letter = "The pasted text says: The house meeting takes place on 25 February 2027 at 19:00."
    out = checked({"DOCUMENTS AND FILES": [letter]}, "The house meeting is on 25 February 2027 at 19:00.", "The house meeting is moved: not 25 February but 4 March 2027.")
    assert out["DOCUMENTS AND FILES"] == [letter] and any("4 March 2027" in ln for ln in out[sec.FACTS])


@pytest.mark.parametrize("line,said", [
    ("Yearly rent: 14,400 euros", "The rent is 1,200 euros and the deposit 2,400 euros."),
    ("Proxy note: until the day before the house meeting (3 March 2027)", "The house meeting is on 4 March 2027."),
    ("Language class expense: 145.00 euros", "I found the receipt of the desk: 310.00 euros, an expense for work."),
    ("Pizza deliveries in January: 116.40 euros", "Supermarket in January 110.36 euros, pizza 38.70 euros and 77.70 euros."),
])
def test_a_figure_that_may_be_worked_out_is_never_replaced(line, said):
    out = checked({DECISIONS: [line]}, said)
    for v in cv.values(line):
        assert v.text in out[DECISIONS][0], out


def test_a_number_with_a_word_is_no_code():
    line = "The final 300-word version takes 600-750 words less"
    assert checked({DECISIONS: [line]}, "Please cut it.")[DECISIONS] == [line]


def test_a_corrected_value_does_not_come_back_in_persian():
    first = "\u06f3\u06f1 \u0633\u0627\u0644 \u0631\u0627\u0646\u0646\u062f\u0647\u200c\u06cc \u0627\u062a\u0648\u0628\u0648\u0633 \u0628\u0648\u062f\u0647"
    good = first.replace("\u06f3\u06f1", "\u06f3\u06f3")
    correction = "\u0627\u0634\u062a\u0628\u0627\u0647 \u06a9\u0631\u062f\u0645: \u06f3\u06f1 \u0633\u0627\u0644 \u0646\u0647\u060c \u06f3\u06f3 \u0633\u0627\u0644 \u0631\u0627\u0646\u0646\u062f\u0647\u200c\u06cc \u0627\u062a\u0648\u0628\u0648\u0633 \u0628\u0648\u062f\u0647."
    out = checked({sec.FACTS: [good]}, correction, old={sec.FACTS: [first]})
    assert first not in out[sec.FACTS] and good in out[sec.FACTS]
    # "... is 870, not 850": the new value is not the one that is taken back
    said = "\u0627\u062c\u0627\u0631\u0647 \u06f8\u06f7\u06f0 \u06cc\u0648\u0631\u0648 \u0627\u0633\u062a\u060c \u0646\u0647 \u06f8\u06f5\u06f0 \u06cc\u0648\u0631\u0648."
    turn = sc._said(said, cv.values(said), sc.USER, 1)
    assert [sc._negated(v, turn) for v in turn.values] == [False, True]


def test_a_rule_keeps_the_number_that_stands_nowhere_else():
    line = "Never put my mother's insurance number (H204771936) into a text for the neighbours or other people"
    said = "Please never put my mother's insurance number into a text for the neighbours."
    out = checked({sec.STANDING: [line]}, "My mother's insurance number is H204771936.", said)
    assert any("H204771936" in ln for lines in out.values() for ln in lines), out


def test_the_words_beside_an_unsourced_number_are_not_lost():
    out = checked({sec.STANDING: ["Length: strictly under five minutes, 48,000 letters"]}, "I speak for five minutes at the most.")
    assert not out[sec.STANDING] and any("five minutes" in ln and "(?)" in ln for ln in out[DECISIONS])


def test_a_slip_in_the_users_own_sentence_is_put_right():
    said = "I made a mistake earlier: the rent is not \u00a3870 but \u00a3895 a month."
    out = checked({sec.FACTS: ["I made a mistake earlier: the rent is not \u00a3870 but \u00a3898 a month."]}, "The rent is \u00a3870 a month.", said)
    assert said in out[sec.FACTS] and "898" not in str(out)
    out = checked({sec.FACTS: ["\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u06cc \u06f8\u06f9\u06f8 \u06cc\u0648\u0631\u0648 \u0627\u0633\u062a"]},
                  "\u0627\u062c\u0627\u0631\u0647 \u0645\u0627\u0647\u06cc \u06f8\u06f9\u06f5 \u06cc\u0648\u0631\u0648 \u0627\u0633\u062a.")
    assert "\u06f8\u06f9\u06f5" in str(out[sec.FACTS]) and "\u06f8\u06f9\u06f8" not in str(out)


@pytest.mark.parametrize("line", ["The rent of the flat is \u00a310,740 a year.", "The rent is \u00a3898 a month with heating.", "Rent: \u00a3898"])
def test_a_figure_in_a_line_of_other_words_is_only_marked(line):
    out = checked({sec.FACTS: [line]}, "The rent is \u00a3895 a month.")
    assert any(sc.UNSURE in ln and line.split("\u00a3")[1].split(" ")[0] in ln for ln in out[sec.FACTS])


def test_two_figures_that_differ_are_no_slip():
    line = "The rent is \u00a3898 and the deposit \u00a31,790 for the flat."
    out = checked({sec.FACTS: [line]}, "The rent is \u00a3895 and the deposit \u00a31,305 for the flat.")
    assert any("\u00a3898 (?)" in ln and "\u00a31,790 (?)" in ln for ln in out[sec.FACTS])
