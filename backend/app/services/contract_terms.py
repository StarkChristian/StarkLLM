"""What a contract says about its minimum term: is there one, and which date of the line is its end (used by contract_end.py
and notice_end.py).

Review of 20 Dec 2026: "no minimum term, start 1 January 2027" gave "too late for an end on 1 January 2027". Only a date that
the words call an end is one; a start, or a date without such a word, is none.

Arabic, Persian, Chinese and Japanese as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import List

from app.services import notice_question

# in front of a date, with no end word between: this is the day something starts, or was signed
_START = re.compile(
    r"\b(?:start\w*|beg[iau]n\w*|commenc\w*|from|since|as of|effective|signed|dated|concluded|entered|after|contract of)\b|"
    r"\b(?:ab|seit|vom|nach|start\w*|\w*beginn\w*|begonnen|unterzeichnet|unterschrieben|geschlossen|abgeschlossen|\w*schluss|datum)\b|"
    r"\b(?:[\u00e0a] (?:partir|compter) d[ue]|depuis|du(?=\s*$)|d[\u00e9e]but\w*|d[\u00e8e]s le|prend effet|commence\w*|sign[\u00e9e]\w*|conclu\w*)\b|"
    r"\b(?:desde|a partir de|del(?=\s*$)|inicio|inicia\w*|comienz\w*|empieza|firmad\w*)\b|\b(?:dal|dall['\u2019]|a partire da\w*|decorr\w*|inizi\w*|firmat\w*|stipulat\w*)(?!\w)|"
    r"\b(?:ba[\u015fs]lang[\u0131i]\w*|ba[\u015fs]la\w*|imza\w*|y[\u00fcu]r[\u00fcu]rl[\u00fcu]\w*)|"
    r"(?<!\u0642\u0628\u0644 )(?<!\w)(?:\u0645\u0646|\u0645\u0646\u0630|\u0627\u0628\u062a\u062f\u0627\u0621\w*|\u0627\u0639\u062a\u0628\u0627\u0631\u0627?\u064b?|\u0628\u062f\u0627\u064a\u0629|\u0628\u062f\u0621|\u064a\u0628\u062f\u0623|\u062a\u0628\u062f\u0623|\u062a\u0648\u0642\u064a\u0639)(?!\w)|(?<!\u067e\u06cc\u0634 )(?<!\u0642\u0628\u0644 )(?<!\w)(?:\u0627\u0632|\u0634\u0631\u0648\u0639|\u0622\u063a\u0627\u0632|\u0627\u0645\u0636\u0627\w*)(?!\w)|"
    r"\u81ea|\u4ece|\u5f9e|\u8d77\u59cb|\u5f00\u59cb|\u958b\u59cb|\u751f\u6548|\u7b7e\u8ba2|\u7c3d\u8a02|\u7b7e\u7ea6|\u5951\u7d04\u65e5|\u7de0\u7d50|\u767a\u52b9", re.IGNORECASE)
_TO = re.compile(
    r"\b(?:until|till|to|through|end\w*|expir\w*|bis|\w*ende|endet|ablauf\w*|jusqu\w*|au|fin|[\u00e9e]ch[\u00e9e]ance|expire\w*|hasta|al|vencimiento|finaliza\w*|fino|fine|scad\w*|"
    r"sonu?|biti[\u015fs]\w*|sona)\b|\u062d\u062a\u0649|\u0625\u0644\u0649|\u0646\u0647\u0627\u064a\u0629|\u0627\u0646\u062a\u0647\u0627\u0621|\u064a\u0646\u062a\u0647\u064a|\u062a\u0646\u062a\u0647\u064a|(?<!\w)\u062a\u0627(?!\w)|\u067e\u0627\u06cc\u0627\u0646|\u0627\u062a\u0645\u0627\u0645|\u0627\u0646\u0642\u0636\u0627|\u0633\u0631\u0631\u0633\u06cc\u062f|\u81f3|\u5230|\u6b62|\u5c4a\u6ee1|\u5c46\u6eff|\u7d50\u675f|\u7ed3\u675f|\u7d42\u4e86|\u6e80\u4e86", re.IGNORECASE)
# "kadar", "\u307e\u3067": the end word behind the date
_TO_BEHIND = re.compile(r"[^\d.;\n]{0,8}?(?:kadar|tarihine kadar|\u307e\u3067|\u8fc4|\u4e3a\u6b62|\u70ba\u6b62|\u6b62|sonunda|tarihinde (?:sona|biter|bitiyor))", re.IGNORECASE)
_START_BEHIND = re.compile(r"[^\d.;\n]{0,10}?(?:itibaren|tarihinde (?:ba[\u015fs]la|imza)|tarihli|ba[\u015fs]lar|\u8d77|\u5f00\u59cb|\u958b\u59cb|\u751f\u6548|\u7b7e\u8ba2|\u304b\u3089|\u3088\u308a|\u7de0\u7d50|\u306b\u5951\u7d04)", re.IGNORECASE)
# "no minimum term", "ohne Mindestlaufzeit", "taahh\u00fct s\u00fcresi yok": up to two words between the two
_NO_BEFORE = re.compile(
    r"(?:\b(?:no|not (?:a|an|any|have|subject)|without|never|kein\w*|ohne|entf[\u00e4a]ll\w*|sans|aucune?|pas d[e'\u2019]|ni|sin|ning[\u00fau]n\w*|no (?:hay|tiene|existe)|senza|nessun\w*|non (?:c['\u2019][\u00e8e]|ha|prevede))"
    r"(?:[ '\u2019]+(?!\d)[^\s,;:.()]+){0,2}[ '\u2019]*|(?:\u0628\u062f\u0648\u0646|\u0628\u0644\u0627|\u062f\u0648\u0646|\u0644\u0627 \u064a\u0648\u062c\u062f|\u0644\u0627 \u062a\u0648\u062c\u062f|\u0644\u064a\u0633|\u0644\u064a\u0633\u062a|\u0644\u0627 \u064a\u0634\u0645\u0644|\u0641\u0627\u0642\u062f|\u0647\u06cc\u0686)(?: [^\s\d]+){0,2}\s*(?:\u0627\u0644)?|(?:\u65e0|\u7121|\u6ca1\u6709|\u6c92\u6709|\u4e0d\u8bbe|\u4e0d\u8a2d|\u4e0d\u542b|\u514d)[^\d\uff0c\u3002\u3001]{0,4})$", re.IGNORECASE)
_NO_BEHIND = re.compile(
    r"[^\d.;\n\u3002\uff1b]{0,25}?(?:\b(?:none|no|not (?:agreed|applicable|required)|n/a|does not apply|nil|kein\w*|entf[\u00e4a]llt|nicht vereinbart|aucune?|n[\u00e9e]ant|sans|non applicable|ningun[oa]?|sin|no (?:hay|aplica)|nessun\w*|non previst\w*|"
    r"yok\w*|bulunm\w*|de[\u011fg]il\w*|uygulanm\w*)(?!\w)|(?<!\w)(?:\u0644\u0627 \u064a\u0648\u062c\u062f|\u0644\u0627 \u062a\u0648\u062c\u062f|\u0644\u0627 \u064a\u0646\u0637\u0628\u0642|\u063a\u064a\u0631 \u0645\u062d\u062f\u062f\w*|\u0628\u062f\u0648\u0646|\u0646\u062f\u0627\u0631\u062f|\u0646\u06cc\u0633\u062a|\u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f|\u062a\u0639\u06cc\u06cc\u0646 \u0646\u0634\u062f\u0647|\u0646\u062f\u0627\u0631\u06cc\u0645|\u0647\u06cc\u0686)(?!\w)|\u65e0|\u7121|\u6ca1\u6709|\u6c92\u6709|\u4e0d\u9002\u7528|\u4e0d\u9069\u7528|\u306a\u3057|\u3042\u308a\u307e\u305b\u3093|\u306a\u3044|\u3054\u3056\u3044\u307e\u305b\u3093|\u4e0d\u8981)", re.IGNORECASE)

_AT_LEAST = re.compile(
    r"\bat least|\bminimum|\bno less than|\bmindest\w*|\bwenigstens|\bau moins|\bminimum|\bminimale?|\bal menos|\bm[\u00edi]nim[oa]|\bcomo m[\u00edi]nimo|\balmeno|\bminim[oa]|\ben az|\basgari|"
    r"\u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644|\u0644\u0627 \u062a\u0642\u0644 \u0639\u0646|\u062d\u062f \u0623\u062f\u0646\u0649|\u0627\u0644\u062d\u062f \u0627\u0644\u0623\u062f\u0646\u0649|\u062d\u062f\u0627\u0642\u0644|\u062f\u0633\u062a ?\u06a9\u0645|\u81f3\u5c11|\u6700\u5c11|\u6700\u4f4e|\u6700\u77ed|\u4e0d\u5c11\u4e8e|\u5c11\u306a\u304f\u3068\u3082|\u4ee5\u4e0a", re.IGNORECASE)

def has_term(line: str) -> bool:
    """The line names a minimum term and does not say that there is none."""
    from app.services import contract_end
    return any(not _NO_BEFORE.search(line[max(0, m.start() - 45):m.start()]) and not _NO_BEHIND.match(line, m.end())
               for m in contract_end.MIN_TERM.finditer(line))


# a discount, an offer price, a trial, a bonus: its end is not the end of the contract (roadmap: "a discount's end is not
# the contract's end"). "Minimum term: 12 months. The discount ends on 31.03.2027." gave "the minimum term ends on
# 31 March 2027". Compared with folded text (notice_question.fold).
_BENEFIT = notice_question.rule(
    r"\b(?:discount\w*|rebate\w*|promo\w*|offer|price|pricing|bonus\w*|trial|voucher\w*|free (?:months?|period))\b",
    r"rabatt\w*|nachlass\w*|ermaessigung\w*|\baktion\w*|angebot\w*|\w*preis\w*|gutschein\w*|\bprobe\w*|\bgratis\b",
    r"\b(?:remise|reduction|offre|prix|essai|gratuit\w*)\b",
    r"\b(?:descuento|oferta|precio|prueba|bonificacion|gratis)\b",
    r"\b(?:sconto|offerta|prezzo|prova|gratuit\w*)\b",
    r"\b(?:desconto|preco|teste|gratuit\w*)\b",
    r"\b(?:indirim\w*|kampanya\w*|fiyat\w*|deneme\w*|promosyon\w*|ucretsiz)\b",
    "\u062e\u0635\u0645|\u062a\u062e\u0641\u064a\u0636|(?<![\u0621-\u064a])(?:\u0627\u0644)?\u0639\u0631\u0636(?![\u0621-\u064a])|\u0627\u0644\u0633\u0639\u0631|\u062a\u062c\u0631\u064a\u0628|\u0645\u062c\u0627\u0646",
    "\u062a\u062e\u0641\u06cc\u0641|\u067e\u06cc\u0634\u0646\u0647\u0627\u062f|\u0642\u06cc\u0645\u062a|\u0622\u0632\u0645\u0627\u06cc\u0634|\u0631\u0627\u06cc\u06af\u0627\u0646|\u062c\u0634\u0646\u0648\u0627\u0631\u0647",
    "\u4f18\u60e0|\u6298\u6263|\u4ef7\u683c|\u8bd5\u7528|\u4fc3\u9500|\u514d\u8d39",
    "\u5272\u5f15|\u4fa1\u683c|\u8a66\u7528|\u304a\u8a66\u3057|\u30ad\u30e3\u30f3\u30da\u30fc\u30f3|\u7121\u6599")
_SENTENCE_END = re.compile(r"[.!?;]\s|[\n\u3002\uff1b\uff01\uff1f\u061b]")


def _of_benefit(line: str, before: int, start: int) -> bool:
    """The date at start ends a discount or an offer: in its sentence, after the date before it, such a word is named
    after the last word of the minimum term ("Minimum term: 12 months, discount until ...")."""
    from app.services import contract_end
    front = line[before:start]
    front = front[max((m.end() for m in _SENTENCE_END.finditer(front)), default=0):]
    term = max((m.end() for m in contract_end.MIN_TERM.finditer(front)), default=0)
    return bool(_BENEFIT.search(notice_question.fold(front[term:])))


def _marked(line: str) -> List:
    """(date, "start", "end", "benefit" or "") of every date of the line."""
    from app.services import date_check
    out, before = [], 0
    for start, stop, day, _ in date_check._dated(line):
        front = line[max(0, start - 40, before if before <= start else 0):start]
        to = max((m.start() for m in _TO.finditer(front)), default=-1)
        begin = max((m.start() for m in _START.finditer(front)), default=-1)
        kind = "end" if _TO_BEHIND.match(line, stop) else "start" if _START_BEHIND.match(line, stop) or begin > to else "end" if to >= 0 else ""
        if kind == "end" and _of_benefit(line, before if before <= start else 0, start):
            kind = "benefit"
        out.append((day, kind))
        before = max(before, stop)
    return out


def ends_in(line: str) -> List[date]:
    """The dates of the line that its words call an end (of the contract or its term, not of a discount or an offer)."""
    return sorted({d for d, kind in _marked(line) if kind == "end"})


def binds(sentence: str) -> bool:
    """A minimum term, in the words of MIN_TERM or as "at least two years"."""
    return has_term(sentence) or bool(_AT_LEAST.search(sentence))
