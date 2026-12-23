"""A date only an answer gave does not stand beside the right one in the summary of a chat (services/summary_dates.py).
MSI, 20 December 2026: the wrong date stood in 10 of 12 summaries. All examples invented."""
from datetime import date

import pytest

from app.services import summary_check as sc
from app.services import summary_sections as sec

TODAY = date(2026, 12, 20)
AZAR, DEY = "\u06f2\u06f9 \u0622\u0630\u0631 \u06f1\u06f4\u06f0\u06f5", "\u06f2\u06f0 \u062f\u06cc \u06f1\u06f4\u06f0\u06f5"


def run(summary, turns, old=""):
    told = [t.text for t in turns if t.user]
    return sec.read(sc.checked(summary, old, turns, 16384, told=told))


def u(text, **k):
    return sc.Turn(text, True, day=TODAY, **k)


def a(text, **k):
    return sc.Turn(text, False, day=TODAY, alone=True, **k)


# language: (the user says it, the line with the right date, the line an answer made up)
LINES = {
    "en": ("The boiler inspection is on 14 May 2027.", "Boiler inspection: 14 May 2027", "Boiler inspection: 4 June 2027"),
    "de": ("Die Kesselpr\u00fcfung ist am 14. Mai 2027.", "Kesselpr\u00fcfung: 14. Mai 2027", "Kesselpr\u00fcfung: 4. Juni 2027"),
    "fr": ("Le contr\u00f4le de la chaudi\u00e8re est le 14 mai 2027.", "Contr\u00f4le de la chaudi\u00e8re : 14 mai 2027", "Contr\u00f4le de la chaudi\u00e8re : 4 juin 2027"),
    "es": ("La revisi\u00f3n de la caldera es el 14 de mayo de 2027.", "Revisi\u00f3n de la caldera: 14 de mayo de 2027", "Revisi\u00f3n de la caldera: 4 de junio de 2027"),
    "it": ("Il controllo della caldaia \u00e8 il 14 maggio 2027.", "Controllo della caldaia: 14 maggio 2027", "Controllo della caldaia: 4 giugno 2027"),
    "tr": ("Kazan kontrol\u00fc 14 May\u0131s 2027 tarihinde.", "Kazan kontrol\u00fc: 14 May\u0131s 2027", "Kazan kontrol\u00fc: 4 Haziran 2027"),
    "zh": ("\u9505\u7089\u68c0\u67e5\u57282027\u5e745\u670814\u65e5\u3002", "\u9505\u7089\u68c0\u67e5\uff1a2027\u5e745\u670814\u65e5", "\u9505\u7089\u68c0\u67e5\uff1a2027\u5e746\u67084\u65e5"),
    "ja": ("\u30dc\u30a4\u30e9\u30fc\u70b9\u691c\u306f2027\u5e745\u670814\u65e5\u3067\u3059\u3002", "\u30dc\u30a4\u30e9\u30fc\u70b9\u691c\uff1a2027\u5e745\u670814\u65e5", "\u30dc\u30a4\u30e9\u30fc\u70b9\u691c\uff1a2027\u5e746\u67084\u65e5"),
    "ar": ("\u0641\u062d\u0635 \u0627\u0644\u0645\u0631\u062c\u0644 \u0641\u064a 14 \u0645\u0627\u064a\u0648 2027.", "\u0641\u062d\u0635 \u0627\u0644\u0645\u0631\u062c\u0644: 14 \u0645\u0627\u064a\u0648 2027", "\u0641\u062d\u0635 \u0627\u0644\u0645\u0631\u062c\u0644: 4 \u064a\u0648\u0646\u064a\u0648 2027"),
    "fa": ("\u0628\u0627\u0632\u0631\u0633\u06cc \u062f\u06cc\u06af \u06f2\u06f4 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6 \u0627\u0633\u062a.", "\u0628\u0627\u0632\u0631\u0633\u06cc \u062f\u06cc\u06af: \u06f2\u06f4 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u06f1\u06f4\u06f0\u06f6", "\u0628\u0627\u0632\u0631\u0633\u06cc \u062f\u06cc\u06af: \u06f1\u06f4 \u062e\u0631\u062f\u0627\u062f \u06f1\u06f4\u06f0\u06f6"),
}


@pytest.mark.parametrize("code", sorted(LINES))
def test_the_doubtful_date_goes_beside_the_right_one(code):
    said, right, wrong = LINES[code]
    out = run(f"{sec.FACTS}:\n- {right}\nDECISIONS AND AGREEMENTS:\n- {wrong}", [u(said), a(wrong)])
    assert out[sec.FACTS] == [right] and wrong not in str(out)
    # with nothing better it stays, marked
    alone = run(f"{sec.FACTS}:\n- none\nDECISIONS AND AGREEMENTS:\n- {wrong}", [u("?"), a(wrong)])
    assert wrong in str(alone) and "(?)" in str(alone)


def test_another_thing_keeps_its_doubtful_date():
    out = str(run(f"{sec.FACTS}:\n- Boiler inspection: 14 May 2027\nDECISIONS AND AGREEMENTS:\n- Deadline for the boiler grant: 4 June 2027",
                  [u("The boiler inspection is on 14 May 2027."), a("Deadline for the boiler grant: 4 June 2027")]))
    assert "4 June 2027 (?)" in out and "14 May 2027" in out
    payment = str(run(f"{sec.FACTS}:\n- Payment date: 14 May 2027\nDECISIONS AND AGREEMENTS:\n- Payment deadline: 4 June 2027",
                      [u("The payment date is 14 May 2027."), a("Payment deadline: 4 June 2027")]))
    assert "4 June 2027 (?)" in payment


def test_the_persian_half_follows_the_calendar():
    line = f"\u062a\u0627\u0631\u06cc\u062e \u0635\u062f\u0648\u0631: {DEY} (\u06f2\u06f0 \u062f\u0633\u0627\u0645\u0628\u0631 \u06f2\u06f0\u06f2\u06f6)"
    out = str(run(f"{sec.FACTS}:\n- none\nDOCUMENTS AND FILES:\n- {line}", [u("\u0641\u0627\u06a9\u062a\u0648\u0631 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633"), a(line)]))
    assert AZAR in out and DEY not in out


def test_a_wrong_weekday_is_put_right_but_not_the_users_own():
    out = str(run(f"{sec.FACTS}:\n- The painter comes on Tuesday, 14 May 2027", [u("The painter comes on 14 May 2027."), a("Noted.")]))
    assert "Friday, 14 May 2027" in out
    own = str(run(f"{sec.FACTS}:\n- The painter comes on Tuesday, 14 May 2027", [u("The painter comes on Tuesday, 14 May 2027."), a("Noted.")]))
    assert "Tuesday, 14 May 2027" in own


def test_a_mark_lost_in_copying_comes_back():
    old = f"{sec.FACTS}:\n- none\nDOCUMENTS AND FILES:\n- Draft of the offer, valid until 4 June 2027 (?)"
    out = run(f"{sec.FACTS}:\n- none\nDOCUMENTS AND FILES:\n- Draft of the offer, valid until 4 June 2027", [u("Thanks."), a("You are welcome.")], old)
    assert out["DOCUMENTS AND FILES"] == ["Draft of the offer, valid until 4 June 2027 (?)"]
