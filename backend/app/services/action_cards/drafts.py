"""Draft letters of the action cards: German, because they go to a German company or office.

Fixed text with the facts of the letter (who sent it, its reference numbers) and the user's details from the letter
profile filled in; every part that only the user knows stays in [brackets]. No model writes here and no date is
invented: a draft only names the date of the letter and the day the user typed in as the day it arrived, never until
when the contract runs or that a period was kept. The card marks each draft as
made automatically by StarkLLM, an AI app (EU AI Act Art. 50), to be checked before it is sent. Nothing is sent.
"""
from datetime import date
from typing import Dict, List, Optional


def _de(day: Optional[date]) -> Optional[str]:
    return day.strftime("%d.%m.%Y") if day else None


def _head(profile: Dict, recipient: Optional[str], today: date, subject: str, refs: List[str]) -> List[str]:
    me = [profile.get("full_name") or "[Ihr Name]", profile.get("street") or "[Straße und Hausnummer]",
          " ".join(p for p in (profile.get("postal_code"), profile.get("city")) if p) or "[PLZ Ort]"]
    place = (profile.get("city") or "[Ort]") + ", " + today.strftime("%d.%m.%Y")
    ref_lines = [f"Ihr Zeichen / Nummer: {r}" for r in refs[:2]]
    return me + ["", recipient or "[Empfänger und Anschrift]", "", place, "", subject] + ref_lines + \
        ["", "Sehr geehrte Damen und Herren,", ""]


def _foot(profile: Dict) -> List[str]:
    return ["", "Mit freundlichen Grüßen", "", "", profile.get("full_name") or "[Ihr Name]"]


def withdrawal(profile: Dict, recipient: Optional[str], refs: List[str], today: date,
               dates: Optional[Dict] = None) -> str:
    dates = dates or {}
    # "Bestellt am" is the day the contract was made, "Erhalten am" the day the goods arrived: each filled only when the
    # user typed in exactly that day
    letter, goods, ordered = _de(dates.get("letter_date")), _de(dates.get("goods")), _de(dates.get("contract"))
    body = ["hiermit widerrufe ich den von mir abgeschlossenen Vertrag über [Ware oder Dienstleistung]."]
    if letter:
        body += ["", f"Ihr Schreiben vom: {letter}"]
    body += ["",
             f"Bestellt am: {ordered or '[Datum]'}  /  Erhalten am: {goods or '[Datum]'}",
             "",
             "Bitte bestätigen Sie mir den Eingang dieses Widerrufs und erstatten Sie mir die gezahlten Beträge."]
    return "\n".join(_head(profile, recipient, today, "Widerruf", refs) + body + _foot(profile))


def contract_cancel(profile: Dict, recipient: Optional[str], refs: List[str], today: date, **_) -> str:
    body = ["hiermit kündige ich den oben genannten Vertrag zum nächstmöglichen Zeitpunkt.",
            "",
            "Bitte bestätigen Sie mir die Kündigung schriftlich und nennen Sie mir den Tag, an dem der Vertrag endet."]
    return "\n".join(_head(profile, recipient, today, "Kündigung", refs) + body + _foot(profile))


def broadcast_exemption(profile: Dict, recipient: Optional[str], refs: List[str], today: date, **_) -> str:
    # a cover letter for the signed form of rundfunkbeitrag.de, never an application without it: no official page says
    # that an informal application is accepted
    body = ["anbei sende ich Ihnen meinen ausgefüllten und unterschriebenen Antrag auf Befreiung von der "
            "Rundfunkbeitragspflicht (Formular von rundfunkbeitrag.de).",
            "",
            "Ich erhalte [Name der Leistung, z. B. Grundsicherungsgeld] seit dem [Datum]. Den Bescheid lege ich als Kopie bei.",
            "",
            "Meine Beitragsnummer: [Beitragsnummer, falls vorhanden]",
            "",
            "Anlagen: Antragsformular (unterschrieben), Kopie des Bescheids"]
    # the letter that led here is the benefit decision: its sender is not the recipient of this application
    return "\n".join(_head(profile, "ARD ZDF Deutschlandradio Beitragsservice\n[Anschrift: siehe rundfunkbeitrag.de]",
                           today, "Antrag auf Befreiung von der Rundfunkbeitragspflicht", []) + body + _foot(profile))


DRAFTS = {"withdrawal": withdrawal, "contract_cancel": contract_cancel, "broadcast_exemption": broadcast_exemption}
