"""29 February without a year is the day of every leap year and never "does not exist": "Wie viele Tage hat ein
Schaltjahr?" got a right answer and then "Den 29. Februar gibt es nicht; der Februar hat 28 Tage." (31 Dec 2026, 2025 to
2027 have no leap year). With a year it is checked: 29 February 2027 does not exist, 29 February 2028 does. The same in
every language the check reads, and for the date in figures ("29.02.2027").

Non-Latin text is written with escapes; each case is a general sentence about leap years, then a deadline on 29 February."""
from datetime import date

import pytest

from app.services import date_check

TODAY = date(2026, 12, 31)
CASES = [
    ("en", "A leap year has 366 days, because 29 February is added.",
     "The deadline is 29 February {y}."),
    ("de", "Ein Schaltjahr hat 366 Tage. Der Februar hat dann 29 Tage, es gibt also den 29. Februar.",
     "Die Frist endet am 29. Februar {y}."),
    ("fr", "Une ann\u00e9e bissextile compte 366 jours, car le 29 f\u00e9vrier s'ajoute.",
     "Le d\u00e9lai expire le 29 f\u00e9vrier {y}."),
    ("es", "Un a\u00f1o bisiesto tiene 366 d\u00edas, porque se a\u00f1ade el 29 de febrero.",
     "El plazo vence el 29 de febrero de {y}."),
    ("it", "Un anno bisestile ha 366 giorni, perch\u00e9 si aggiunge il 29 febbraio.",
     "La scadenza \u00e8 il 29 febbraio {y}."),
    ("pt", "Um ano bissexto tem 366 dias, porque se acrescenta o dia 29 de fevereiro.",
     "O prazo termina a 29 de fevereiro de {y}."),
    ("id", "Tahun kabisat memiliki 366 hari, karena ada tanggal 29 Februari.",
     "Batas waktunya 29 Februari {y}."),
    ("tr", "Art\u0131k y\u0131l 366 g\u00fcnd\u00fcr, \u00e7\u00fcnk\u00fc 29 \u015eubat eklenir.",
     "Son g\u00fcn 29 \u015eubat {y}."),
    ("ru", "\u0412 \u0432\u0438\u0441\u043e\u043a\u043e\u0441\u043d\u043e\u043c \u0433\u043e\u0434\u0443 366 \u0434\u043d\u0435\u0439, \u043f\u043e\u0442\u043e\u043c\u0443 \u0447\u0442\u043e \u0434\u043e\u0431\u0430\u0432\u043b\u044f\u0435\u0442\u0441\u044f 29 \u0444\u0435\u0432\u0440\u0430\u043b\u044f.",
     "\u0421\u0440\u043e\u043a \u0438\u0441\u0442\u0435\u043a\u0430\u0435\u0442 29 \u0444\u0435\u0432\u0440\u0430\u043b\u044f {y} \u0433."),
    ("hi", "\u0932\u0940\u092a \u0935\u0930\u094d\u0937 \u092e\u0947\u0902 366 \u0926\u093f\u0928 \u0939\u094b\u0924\u0947 \u0939\u0948\u0902, \u0915\u094d\u092f\u094b\u0902\u0915\u093f 29 \u092b\u093c\u0930\u0935\u0930\u0940 \u091c\u0941\u0921\u093c\u0924\u0940 \u0939\u0948\u0964",
     "\u0905\u0902\u0924\u093f\u092e \u0924\u093f\u0925\u093f 29 \u092b\u093c\u0930\u0935\u0930\u0940 {y} \u0939\u0948\u0964"),
    ("ar", "\u0627\u0644\u0633\u0646\u0629 \u0627\u0644\u0643\u0628\u064a\u0633\u0629 \u0641\u064a\u0647\u0627 366 \u064a\u0648\u0645\u064b\u0627\u060c \u0644\u0623\u0646 29 \u0641\u0628\u0631\u0627\u064a\u0631 \u064a\u0636\u0627\u0641 \u0625\u0644\u064a\u0647\u0627.",
     "\u0622\u062e\u0631 \u0645\u0648\u0639\u062f \u0647\u0648 29 \u0641\u0628\u0631\u0627\u064a\u0631 {y}."),
    ("zh", "\u95f0\u5e74\u6709366\u5929\uff0c\u56e0\u4e3a\u591a\u4e862\u670829\u65e5\u3002",
     "\u622a\u6b62\u65e5\u671f\u662f{y}\u5e742\u670829\u65e5\u3002"),
    ("ja", "\u3046\u308b\u3046\u5e74\u306f366\u65e5\u3067\u30012\u670829\u65e5\u304c\u52a0\u308f\u308a\u307e\u3059\u3002",
     "\u671f\u9650\u306f{y}\u5e742\u670829\u65e5\u3067\u3059\u3002"),
]
FIGURES = [
    ("en", "The deadline is {d}."),
    ("de", "Die Frist endet am {d}."),
    ("fa", "\u0645\u0647\u0644\u062a \u062a\u0627 {d} \u0627\u0633\u062a."),
]


def _line(answer, lang):
    return date_check.check(answer, "", "", "", TODAY, lang)


@pytest.mark.parametrize("lang,general,with_year", CASES, ids=[c[0] for c in CASES])
def test_29_february_without_a_year_is_never_corrected(lang, general, with_year):
    assert _line(general, lang) == ""
    assert date_check.missing_dates(general, TODAY) == []


@pytest.mark.parametrize("lang,general,with_year", CASES, ids=[c[0] for c in CASES])
def test_29_february_in_a_year_that_is_no_leap_year_is_corrected(lang, general, with_year):
    assert [(m, d) for _, m, d in date_check.missing_dates(with_year.format(y=2027), TODAY)] == [(2, 28)]
    assert "2027" in _line(with_year.format(y=2027), lang)
    assert _line(with_year.format(y=2028), lang) == ""


@pytest.mark.parametrize("lang,sentence", FIGURES, ids=[f[0] for f in FIGURES])
def test_29_02_in_figures(lang, sentence):
    assert [(m, d) for _, m, d in date_check.missing_dates(sentence.format(d="29.02.2027"), TODAY)] == [(2, 28)]
    assert "29.02.2027" in _line(sentence.format(d="29.02.2027"), lang)
    assert _line(sentence.format(d="29.02.2028"), lang) == ""
    assert _line(sentence.format(d="28.02.2027"), lang) == ""


def test_dates_in_figures_that_are_no_dates_are_left_alone():
    for text in ("Version 31.12.2026 is out.", "Build 30.02.20271", "IP 10.31.02.2027", "Pay 1.250.000 by 28.02.2027."):
        assert date_check.missing_dates(text, TODAY) == [], text
