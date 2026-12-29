"""Which situation a letter is about (a CLOSED list), and the dates the card's rule needs, read from the letter text.

Fixed rules first: German words of the letters these cards are for. A situation is only taken when its words are in
the letter; the dates are only dates that are written in the letter, picked by the words of their sentence. The local
model may be asked when no rule matched (model_check.py), but it can only pick a situation of this list and dates that
are in the text: code decides the card and counts the deadline.
"""
import re
from datetime import date
from typing import Dict, List, Optional, Tuple

from app.services.dates_service import DATE_PATTERNS, _parse

# the situations, each with the cards it brings (cards/<id>.json). Nothing outside this list is ever shown.
SITUATIONS: Dict[str, Tuple[str, ...]] = {
    "job_end": ("de.sgb3.job_seeking", "de.sgb3.unemployment"),
    "employer_dismissal": ("refer.de.dismissal",),
    "consumer_contract": ("de.bgb.contract_cancel",),
    "distance_contract": ("de.bgb.withdrawal",),
    "benefit_decision": ("de.rundfunk.exemption",),
    "benefit_period_end": ("de.sgb2.renewal",),
    "birth": ("de.estg.child_benefit",),
    "move_in": ("de.bmg.registration",),
    "residence_permit": ("de.aufenthg.renewal",),
    "rail_delay": ("de.eu.rail_compensation",),
    "landlord_termination": ("refer.de.tenancy",),
    "social_decision": ("de.sgg.objection",),
    "tax_decision": ("de.ao.objection",),
    "rent_increase": ("de.bgb.rent_increase",),
}
# shown instead of the withdrawal card when the letter says there is no right of withdrawal
NO_WITHDRAWAL_NOTE = "note.de.no_withdrawal"
# what the user can be asked for when the letter does not say it (also what the model may extract)
INPUTS = ("end", "known", "received", "goods", "contract", "start", "birth", "moved_in", "expiry", "period_end", "letter_date")

_I = re.IGNORECASE


def _rx(*words: str):
    return re.compile(r"(?<![\wÄÖÜäöüß])(?:" + "|".join(words) + r")", _I)


# a word that must end there: "Zug" is no "Zugang" or "zugleich", "zum" no "zumutbar", "Ende" no "Endbetrag"
_END = r"(?![\wÄÖÜäöüß])"


_JOB = _rx(r"Arbeitsverh[äa]ltnis", r"Arbeitsvertrag", r"Besch[äa]ftigungsverh[äa]ltnis", r"Anstellungsvertrag",
           r"(?:Berufs)?ausbildungsverh[äa]ltnis")
_JOB_END = _rx(r"K[üu]ndigung", r"k[üu]ndigen", r"Aufhebungsvertrag", r"Auflösungsvertrag", r"Beendigung")
# "befristet" and "endet" count only in a sentence about the job itself that does not extend it: "Ihre Probezeit
# endet" or "wir verlängern Ihren befristeten Vertrag" end no job
_JOB_END_WEAK = _rx(r"befristet", r"endet")
_JOB_GOES_ON = _rx(r"verl[äa]nger", r"Entfristung", r"[üu]bernehmen\s+wir", r"[üu]bernommen")
_EMPLOYER_NOTICE = _rx(r"k[üu]ndigen\s+wir", r"wir\s+k[üu]ndigen", r"hiermit\s+(?:\w+\s+){0,4}k[üu]ndig",
                       r"ordentliche\s+K[üu]ndigung", r"fristlose\s+K[üu]ndigung", r"au[ßs]erordentliche\s+K[üu]ndigung",
                       r"sprechen\s+(?:wir\s+)?(?:\w+\s+){0,3}die\s+K[üu]ndigung")
_OWN_NOTICE = _rx(r"Ihre[rn]?\s+K[üu]ndigung" + _END, r"Eigenk[üu]ndigung", r"K[üu]ndigungsbest[äa]tigung")
# a plain "Ausbildungsverhältnis" may be a school one, which has the duty: the card stays for it
_COMPANY_TRAINING = _rx(r"Berufsausbildungsverh[äa]ltnis", r"betriebliche[sn]?\s+Ausbildungsverh[äa]ltnis")
_CONSUMER = _rx(r"verl[äa]ngert\s+sich", r"Vertragsverl[äa]ngerung", r"Mindestlaufzeit", r"Vertragslaufzeit",
                r"Preisanpassung", r"Preiserh[öo]hung", r"Beitragsanpassung", r"Abonnement", r"Mitgliedschaft")
_DISTANCE = _rx(r"Widerrufsbelehrung", r"Widerrufsrecht", r"Widerrufsformular")
# the letter itself says there is no right of withdrawal for this contract: then no withdrawal card, only a neutral note.
# Only plain statements count, not the general list of exceptions in a Widerrufsbelehrung ("besteht nicht bei
# Verträgen ...", "erlischt vorzeitig, wenn ...") and not "nicht ausgeschlossen"
_WR = r"Widerruf(?:srecht|srechts)?" + _END
_NO_WITHDRAWAL = _rx(r"kein(?:e[nms]?)?\s+" + _WR,
                     _WR + r"\s+(?:[\wÄÖÜäöüß]+\s+){0,4}(?:ist|sind|wird|bleibt)\s+(?:[\wÄÖÜäöüß]+\s+){0,2}"
                           r"(?:ausgeschlossen|erloschen)",
                     _WR + r"\s+(?:[\wÄÖÜäöüß]+\s+){0,3}besteht\s+nicht",
                     _WR + r"\s+(?:ist|wäre|waere)\s+nicht\s+m[öo]glich",
                     _WR + r"\s*:?\s+ausgeschlossen")
# ... and it is about this contract (or a short statement of its own): "Für Waren nach Maß besteht kein Widerrufsrecht"
# may only be the general list, and hiding the card for a normal order would hide a real deadline
_THIS_CONTRACT = _rx(r"Ihr(?:e[mnrs]?)?" + _END, r"Sie" + _END, r"Ihnen", r"diese[mnrs]?" + _END, r"hier" + _END,
                     r"vorliegend")
_NO_WITHDRAWAL_ONLY_IF = _rx(r"wenn", r"sofern", r"falls", r"soweit", r"vorzeitig", r"bei\s+(?:folgenden\s+)?Vertr[äa]gen",
                             r"f[üu]r\s+(?:folgende\s+)?Vertr[äa]ge", r"bei\s+der\s+Lieferung", r"nicht\s+ausgeschlossen",
                             r"nicht\s+erloschen")
_ORDER = _rx(r"Bestellung", r"Bestellbest[äa]tigung", r"Auftragsbest[äa]tigung", r"Vertragsbest[äa]tigung",
             r"Ihr\s+Vertrag", r"Vertragsschluss", r"Kaufvertrag")
# no Wohngeld: housing benefit is no ground for the broadcasting-fee exemption, so its decision brings no card
_BENEFIT = _rx(r"B[üu]rgergeld", r"Grundsicherung", r"BAf[öo]G", r"Sozialhilfe",
               r"Asylbewerberleistung", r"Ausbildungsf[öo]rderung")
_DECISION = _rx(r"Bewilligungsbescheid", r"Bescheid", r"bewilligt", r"Bewilligung")
# a decision that refuses, ends or claims back a benefit grants nothing to be freed with
_NO_GRANT = _rx(r"Ablehnung", r"abgelehnt", r"lehnen\s+wir", r"Aufhebung", r"aufgehoben", r"Erstattung", r"R[üu]ckforderung",
                r"zur[üu]ckfordern", r"zur[üu]ckzuzahlen")
_PERIOD_END = _rx(r"Bewilligungszeitraum", r"Weiterbewilligung")
_JOBCENTER = _rx(r"Jobcenter", r"B[üu]rgergeld", r"Grundsicherungsgeld")
_BIRTH = _rx(r"Geburtsurkunde", r"Geburtsbescheinigung", r"Geburtsanzeige")
_MOVE_IN = _rx(r"Wohnungsgeberbest[äa]tigung", r"Wohnungsgeberbescheinigung", r"Best[äa]tigung\s+des\s+Wohnungsgebers",
               r"Einzugsbest[äa]tigung")
_PERMIT = _rx(r"Aufenthaltstitel", r"Aufenthaltserlaubnis", r"Niederlassungserlaubnis", r"Blaue\s+Karte\s+EU",
              r"Daueraufenthalt", r"Ausl[äa]nderbeh[öo]rde", r"Landesamt\s+f[üu]r\s+Einwanderung")
_PERMIT_EXPIRY = _rx(r"g[üu]ltig\s+bis", r"l[äa]uft\s+(?:\w+\s+){0,6}ab", r"abl[äa]uft", r"Ablauf", r"G[üu]ltigkeit",
                     r"Verl[äa]ngerung")
_RAIL = _rx(r"Fahrgastrechte", r"Versp[äa]tung", r"Zugausfall")
_RAIL_CONTEXT = _rx(r"Deutsche\s+Bahn", r"DB\s+Fernverkehr", r"DB\s+Regio", r"Fahrkarte", r"(?<!im\s)Z[üu]g(?:es|s|e)?" + _END, r"ICE" + _END, r"Bahnhof",
                    r"Servicecenter\s+Fahrgastrechte")
_TENANCY = _rx(r"Mietverh[äa]ltnis", r"Mietvertrag", r"Wohnung")
_LANDLORD_NOTICE = _rx(r"Eigenbedarf", r"k[üu]ndigen\s+wir", r"k[üu]ndige\s+ich", r"hiermit\s+(?:\w+\s+){0,4}k[üu]ndig",
                       r"R[äa]umungs(?:klage|frist|aufforderung|urteil)", r"R[äa]umung\s+(?:der|Ihrer)\s+Wohnung")
# a decision with its note on legal remedies: Widerspruch (social offices, § 84 SGG) or Einspruch (tax office and
# Familienkasse, § 355 AO). A decision ON an objection is the next step (court), not this card
_DECISION_ANY = _rx(r"[\wÄÖÜäöüß]*bescheid" + _END, r"[\wÄÖÜäöüß]*bescheides", r"[\wÄÖÜäöüß]*bescheids")
_AFTER_OBJECTION = _rx(r"Widerspruchsbescheid", r"Einspruchsentscheidung")
# only offices whose decisions go to the social courts (§ 51 SGG); BAföG, Wohngeld and Unterhaltsvorschuss go to the
# administrative courts, where some Länder have no Widerspruch at all, so their letters get no card even from a Sozialamt
_SOCIAL_OFFICE = _rx(r"Jobcenter", r"Agentur\s+f[üu]r\s+Arbeit", r"[\wÄÖÜäöüß]*krankenkasse", r"Pflegekasse",
                     r"AOK" + _END, r"BKK" + _END, r"IKK" + _END, r"Rentenversicherung", r"Sozialamt",
                     r"Elterngeldstelle")
_NOT_SGG = _rx(r"Wohngeld", r"BAf[öo]G", r"Ausbildungsf[öo]rderung", r"Unterhaltsvorschuss")
_WIDERSPRUCH = _rx(r"Widerspruch" + _END, r"widersprechen")
_TAX_OFFICE = _rx(r"Finanzamt", r"Familienkasse")
_EINSPRUCH = _rx(r"Einspruch" + _END)
# a request to agree to a higher rent up to the local comparable rent (§ 558 BGB); increases after modernisation and
# stepped or index rents need no consent and are not this card
_RENT_UP = _rx(r"Mieterh[öo]hung", r"Erh[öo]hung\s+(?:der|Ihrer)\s+(?:Netto|Grund|Kalt)?miete", r"orts[üu]bliche[n]?\s+Vergleichsmiete")
_CONSENT = _rx(r"Zustimmung", r"zuzustimmen", r"zustimmen")
_NO_CONSENT_RENT = _rx(r"Modernisierung", r"§\s*559", r"Staffelmiete", r"Indexmiete", r"Verbraucherpreisindex",
                       r"Sozialwohnung", r"[öo]ffentlich\s+gef[öo]rdert", r"Wohnberechtigungsschein", r"Kostenmiete")

# the words of the sentence a needed date stands in
_END_WORDS = _rx(r"zum" + _END, r"endet", r"enden", r"Ende[sn]?" + _END, r"beendet", r"Beendigung", r"letzte[rn]?\s+Arbeitstag", r"Ablauf",
                 r"Austritt")
_BIRTH_WORDS = _rx(r"geboren", r"Geburt(?!surkunde|sbescheinigung)", r"Geburtsdatum", r"Geburtstag")
_MOVE_WORDS = _rx(r"Einzug", r"eingezogen", r"Einzugsdatum", r"bezogen", r"Einzugstermin")
_EXPIRY_WORDS = _PERMIT_EXPIRY
# the words that say a date is the end itself (the job's, the permit's), not only near it
_END_SURE = _rx(r"endet", r"enden", r"beendet", r"Beendigung", r"letzte[rn]?\s+Arbeitstag", r"Austritt",
                r"Arbeitsverh[äa]ltnis", r"Besch[äa]ftigungsverh[äa]ltnis", r"Arbeitsvertrag", r"Anstellungsvertrag",
                r"Ausbildungsverh[äa]ltnis", r"k[üu]ndig")
_EXPIRY_SURE = _rx(r"g[üu]ltig\s+bis", r"l[äa]uft\s+(?:\w+\s+){0,6}ab", r"abl[äa]uft", r"Ablauf", r"G[üu]ltigkeit")
# the validity of a passport, an ID card or a Fiktionsbescheinigung is not the title's own expiry
_NOT_PERMIT = _rx(r"Reisepass", r"Pass" + _END, r"Passes", r"Personalausweis", r"Ausweis", r"Fiktionsbescheinigung")
# a sentence about giving something back or about an appointment holds another date, never the end: "geben Sie den
# Laptop bis zum 05.01.2027 zurück", "Ihr Termin ist am ...". "zum nächstmöglichen Termin" is about the end and stays.
_NOT_END = _rx(r"zur[üu]ck", r"R[üu]ckgabe", r"Termin", r"vorsprechen", r"vorbeikommen")
_END_TERMIN = re.compile(r"(?:n[äa]chst(?:m[öo]glichen|\s+zul[äa]ssigen)|zul[äa]ssigen)\s+(?:Termin|Zeitpunkt)", _I)
_PERIOD_WORDS = _rx(r"Bewilligungszeitraum", r"bis\s+(?:zum|einschlie[ßs]lich)", r"endet")
_PERIOD_SURE = _rx(r"Bewilligungszeitraum", r"bewilligt", r"Leistungen?\s+(?:\w+\s+){0,3}bis")

_DATE_RES = (DATE_PATTERNS[0], DATE_PATTERNS[1], DATE_PATTERNS[3])
# a sentence ends at . ! ? before a capital letter, but not inside "31. März 2027": the day's dot is no sentence end
_MONTHS_DE = r"(?:Januar|J[äa]nner|Februar|M[äa]rz|Maerz|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)"
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ])(?!" + _MONTHS_DE + r"\b)|\n+")


def all_dates(text: str) -> List[Tuple[date, str]]:
    """(day, sentence) for every full date written in the text (15.12.2026, 2026-12-15, 15. Dezember 2026)."""
    out = []
    for sentence in _SENTENCE_END.split(text or ""):
        for rx in _DATE_RES:
            for m in rx.finditer(sentence):
                day = _parse(m, "dmy")
                if day and 1990 <= day.year <= 2100 and (day, sentence) not in out:
                    out.append((day, sentence))
    return out


def _date_near(text: str, words, after: Optional[date] = None, last: bool = False,
               earliest: bool = False) -> Optional[date]:
    """The first (or last, or earliest) date written in a sentence with one of the words; with after, only a later
    day."""
    found = [d for d, sentence in all_dates(text) if words.search(sentence) and (after is None or d > after)]
    if not found:
        return None
    return max(found) if last else min(found) if earliest else found[0]


def _sure_date(text: str, words, sure, after: Optional[date], skip=None) -> Optional[date]:
    """The end date, only when the letter leaves no doubt: sentences about giving back or about an appointment (and
    those of skip) are left out; of the rest, one date only in a sentence that names the end itself ("endet", "gültig
    bis", ...): a plain "bis zum" or "zum" is not enough. Otherwise None, and the card asks the user for the day
    instead of guessing."""
    days = {d for d, s in all_dates(text)
            if words.search(s) and sure.search(s) and not _NOT_END.search(_END_TERMIN.sub("", s))
            and not (skip and skip.search(s)) and (after is None or d > after)}
    return days.pop() if len(days) == 1 else None


def _job_ends_by_term(text: str) -> bool:
    """A sentence names the job and says it ends or is fixed-term, and does not extend it."""
    return any(_JOB.search(s) and _JOB_END_WEAK.search(s) and not _JOB_GOES_ON.search(s)
               for s in _SENTENCE_END.split(text))


def situations(text: str) -> List[str]:
    """The situations of the closed list the letter's words show, in the order of SITUATIONS."""
    t = text or ""
    found = []
    if _JOB.search(t) and (_JOB_END.search(t) or _job_ends_by_term(t)):
        found.append("job_end")
        if _EMPLOYER_NOTICE.search(t) and not _OWN_NOTICE.search(t):
            found.append("employer_dismissal")
    if _CONSUMER.search(t) and not _JOB.search(t) and not _TENANCY.search(t):
        found.append("consumer_contract")
    if (_DISTANCE.search(t) or says_no_withdrawal(t)) and _ORDER.search(t):
        found.append("distance_contract")
    if _BENEFIT.search(t) and _DECISION.search(t) and not _NO_GRANT.search(t):
        found.append("benefit_decision")
    if _PERIOD_END.search(t) and _JOBCENTER.search(t) and not _NO_GRANT.search(t):
        found.append("benefit_period_end")
    if _BIRTH.search(t):
        found.append("birth")
    if _MOVE_IN.search(t):
        found.append("move_in")
    if _PERMIT.search(t) and _PERMIT_EXPIRY.search(t):
        found.append("residence_permit")
    if _RAIL.search(t) and _RAIL_CONTEXT.search(t):
        found.append("rail_delay")
    if _TENANCY.search(t) and _LANDLORD_NOTICE.search(t) and not _JOB.search(t) and not _OWN_NOTICE.search(t):
        found.append("landlord_termination")
    if _DECISION_ANY.search(t) and not _AFTER_OBJECTION.search(t):
        if _SOCIAL_OFFICE.search(t) and _WIDERSPRUCH.search(t) and not _NOT_SGG.search(t):
            found.append("social_decision")
        if _TAX_OFFICE.search(t) and _EINSPRUCH.search(t):
            found.append("tax_decision")
    if _RENT_UP.search(t) and _CONSENT.search(t) and not _NO_CONSENT_RENT.search(t):
        found.append("rent_increase")
    return found


def says_no_withdrawal(text: str) -> bool:
    """A sentence of the letter plainly says there is no right of withdrawal (not only under a condition)."""
    return any(_NO_WITHDRAWAL.search(s) and not _NO_WITHDRAWAL_ONLY_IF.search(s)
               and (_THIS_CONTRACT.search(s) or len(s.split()) <= 6) for s in _SENTENCE_END.split(text or ""))


def card_ids(found: List[str], text: str = "") -> List[str]:
    """The cards of the situations, each once. A company training contract has no job-seeking duty (§ 38 Abs. 1
    Satz 4 SGB III), so that card is left out for it. When the letter says there is no right of withdrawal, the
    withdrawal card gives way to a neutral note (whether the letter is right is not for StarkLLM to judge)."""
    out = []
    for s in found:
        for card in SITUATIONS.get(s, ()):
            if card == "de.sgb3.job_seeking" and _COMPANY_TRAINING.search(text or ""):
                continue
            if card == "de.bgb.withdrawal" and says_no_withdrawal(text):
                card = NO_WITHDRAWAL_NOTE
            if card not in out:
                out.append(card)
    return out


def inputs(text: str, letter_date: Optional[date]) -> Dict[str, Optional[date]]:
    """The dates the rules need, as far as the letter says them. The letter date stands for the day the user learned
    of it ("known"), because it can only be earlier than the day the letter arrived."""
    return {
        "letter_date": letter_date,
        "known": letter_date,
        "end": _sure_date(text, _END_WORDS, _END_SURE, after=letter_date),
        "start": letter_date,
        # the earliest day near the words: a later one (the day a paper was issued) would give a late deadline
        "birth": _date_near(text, _BIRTH_WORDS, earliest=True),
        "moved_in": _date_near(text, _MOVE_WORDS, earliest=True),
        "expiry": _sure_date(text, _EXPIRY_WORDS, _EXPIRY_SURE, after=letter_date, skip=_NOT_PERMIT),
        "period_end": _sure_date(text, _PERIOD_WORDS, _PERIOD_SURE, after=letter_date),
    }
