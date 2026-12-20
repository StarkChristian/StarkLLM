"""Whether a letter itself names a date as the last day to cancel (dates_service.find_dates, FoundDate.cancel and notice).

Review of 20 Dec 2026: "Laufzeit bis 15.10.2027, K\u00fcndigungsfrist 6 Wochen" stood in the list of deadlines, in its reminders and in the
calendar file as "Last day to give notice: 15 October 2027", six weeks too late, only because the sentence also speaks of
cancelling. The end of a contract, a first payment and the end of a period that is not counted keep the plain label.
The patterns are compared with folded text (notice_question.fold), \\ue000 in the place of the date. Arabic script as escapes.
"""
import re
from functools import lru_cache

from app.services import notice_question  # date_facts and notice_end read dates_service: imported where they are used

_PART = re.compile(r"[,;()\u060c\u061b\uff0c\uff1b\u3001\uff08\uff09]")
# "the last day", "at the latest", "Kuendigungsfrist: 30.11.2026"
_LAST = notice_question.rule(
    r"\blast (?:day|date|chance)|\blatest\b|deadline|no later than|spaetest|\bletzte[rn]?\b|frist ?:|date limite|\bdernier|au plus tard|fecha limite|\bultim[oa]\b|"
    r"a mas tardar|termine (?:ultimo|per)|non oltre|\bson (?:guen|tarih)|\ben gec\b|\u0623\u0642\u0635\u0627\u0647|\u0622\u062e\u0631 (?:\u0645\u0648\u0639\u062f|\u064a\u0648\u0645)|\u062d\u062f\u0627\u06a9\u062b\u0631|\u0622\u062e\u0631\u06cc\u0646|\u0645\u0647\u0644\u062a|最后|最晚|截止|最迟|最終|期限")
# the end of the contract right before the date: "endet am", "Laufzeit bis zum", "term ends", "Vertragsende:"
_END = notice_question.rule(
    r"(?:\b(?:ends?|ended|expir\w+|expiry|renews|runs|lasts|valid|end date|term|period)|\b(?:endet|endete|laeuft|lief|ablauf|abgelaufen|gueltig|befristet)|\w*(?:laufzeit|dauer|zeitraum|ende)|"
    r"\b(?:fin|echeance|expire|termine|court|valable|duree|reconduit)|\b(?:fin|vence|vencimiento|termina|finaliza|acaba|expira|vigente|vigencia|duracion|plazo)|"
    r"\b(?:fine|scade|scadenza|termina|finisce|durata|valido|valida)|\b(?:bitis|bitis tarihi|bitisi|sonu|sueresi|gecerli)|"
    r"(?:\u064a\u0646\u062a\u0647\u064a|\u062a\u0646\u062a\u0647\u064a|\u0646\u0647\u0627\u064a\u0629|\u0627\u0646\u062a\u0647\u0627\u0621|\u0627\u0646\u0642\u0636\u0627\u0621|\u0633\u0627\u0631\u064a|\u0645\u062f\u0629)(?: \w+)?|(?:\u067e\u0627\u06cc\u0627\u0646|\u0627\u0646\u0642\u0636\u0627|\u0627\u0646\u0642\u0636\u0627\u06cc|\u0627\u062a\u0645\u0627\u0645|\u0633\u0631\u0631\u0633\u06cc\u062f|\u0627\u0639\u062a\u0628\u0627\u0631|\u0645\u062f\u062a)(?: \w+)?|(?:届满|到期|期满|终止|结束|有效期|期限)日?|(?:満了|終了|期間)日?) ?:? ?"
    r"(?:(?:sonst|jeweils|contract|is|ist|also|then|on|am|bis|zum|den|dem|until|till|to|by|at|from|le|au|a|est|jusqu'au|jusqu'a|el|hasta|es|il|al|fino|e|\u0641\u064a|\u0647\u0648|\u0628\u062a\u0627\u0631\u064a\u062e|\u062d\u062a\u0649|\u064a\u0648\u0645|\u062f\u0631|\u062a\u0627|\u062a\u0627\u0631\u06cc\u062e|为|是|至|は)\b ?)*[:=.-]? ?$")
# behind the date: "31 Mart 2027 tarihinde sona erer", "\u2026\u306b\u6e80\u4e86"
_ENDS_BEHIND = notice_question.rule(
    r"^ ?(?:tarihinde |guenue |'\w+ )*(?:sona er|biter|bitecek|doluyor|abgelaufen|endet|(?:\u0628\u0647 )?(?:\u067e\u0627\u06cc\u0627\u0646|\u0627\u062a\u0645\u0627\u0645)|届满|到期|期满|终止|结束|(?:に|で|を)?(?:満了|終了))")
# the period to cancel ends then: that is the last day
_NOTICE_ENDS = notice_question.rule(
    r"(?:kuendigungsfrist|widerrufsfrist|(?:cancellation|notice|opt-out) (?:period|window|deadline)|delai de (?:resiliation|preavis)|plazo de (?:preaviso|cancelacion|baja)|"
    r"termine (?:di|per la) disdetta|fesih sueresi|iptal sueresi|\u0645\u0647\u0644\u0629 \u0627\u0644\u0625\u0644\u063a\u0627\u0621|\u0645\u0647\u0644\u062a \u0641\u0633\u062e|\u0645\u0647\u0644\u062a \u0644\u063a\u0648)[\w ]*$")


@lru_cache(maxsize=1)
def _noun_by():
    """"Contract until", "Fitnessvertrag bis"."""
    from app.services import notice_end
    return notice_question.rule(rf"(?:{'|'.join(notice_end._C.values())})\w* ?(?:bis|bis zum|until|to|jusqu'au|hasta el|fino al|\u062d\u062a\u0649|\u062a\u0627|至) ?$")


def stated(before: str, after: str, by: bool, opt_out) -> bool:
    """Is the date between before and after given as the last day to cancel; by: a word like "by" stands at the date,
    opt_out: the rule for the words about cancelling (dates_service.OPT_OUT)."""
    from app.services import date_facts
    front = _PART.split(before)[-1]
    part, behind = notice_question.fold(front), notice_question.fold(_PART.split(after)[0])
    if _NOTICE_ENDS.search(re.sub(r" (?:endet|ends|ends on|endet am|prend fin le|termina el|scade il|on|am|le|el|il)+ ?$", "", part.rstrip())):
        return not date_facts.periods(front)
    if _END.search(part) or _ENDS_BEHIND.search(behind) or date_facts.periods(f"{front} {_PART.split(after)[0]}"):
        return False
    cancels = bool(opt_out.search(front) or opt_out.search(_PART.split(after)[0]))
    if not cancels and _noun_by().search(part):
        return False
    return bool(by or _LAST.search(part))


def counted(sentence: str) -> bool:
    """May a period before a date in this sentence be taken for the notice of the reader: not the end of a discount or of a
    trial, not the other side's right to cancel."""
    from app.services import notice_end
    return not notice_end._OTHER.search(notice_question.fold(sentence))
