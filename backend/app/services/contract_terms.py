"""What a contract says about its term: which date is an end and which a start, a minimum term without an end date, "no
minimum term" (used by contract_end.py and notice_end.py).

Review of 20 Dec 2026: "Start 1 May 2026. The minimum term is 24 months. Notice: six weeks before the end of a quarter" gave
the order "can next end on 31 March 2027", more than a year before the term is over; "no minimum term, start 1 January 2027"
gave "too late for an end on 1 January 2027". A day is only worked out when the text leaves no doubt; every doubt here ends in
"no date", and the model is told to say what the contract says.

Arabic, Persian, Chinese and Japanese as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date, timedelta
from typing import List, Union

from app.services import date_facts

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
_TO_BEHIND = re.compile(r"[^\d.;\n]{0,8}?(?:kadar|\u307e\u3067|\u8fc4|\u4e3a\u6b62|\u70ba\u6b62|\u6b62|sonunda|tarihinde (?:sona|biter|bitiyor))", re.IGNORECASE)
_START_BEHIND = re.compile(r"[^\d.;\n]{0,10}?(?:itibaren|tarihinde (?:ba[\u015fs]la|imza)|tarihli|ba[\u015fs]lar|\u8d77|\u5f00\u59cb|\u958b\u59cb|\u751f\u6548|\u7b7e\u8ba2|\u304b\u3089|\u3088\u308a|\u7de0\u7d50|\u306b\u5951\u7d04)", re.IGNORECASE)
# a label that says when the contract itself began: good enough to add the term to it
_BEGIN = re.compile(
    r"\b(?:start\w*|beg[iau]n\w*|commenc\w*|\w*beginn\w*|d[\u00e9e]but\w*|inicio|comienz\w*|inizio|decorrenza|ba[\u015fs]lang[\u0131i]\w*)\b|\u0628\u062f\u0627\u064a\u0629|\u0628\u062f\u0621|\u0634\u0631\u0648\u0639|\u0622\u063a\u0627\u0632|\u8d77\u59cb|\u5f00\u59cb|\u958b\u59cb|\u751f\u6548", re.IGNORECASE)

# "no minimum term", "ohne Mindestlaufzeit", "taahh\u00fct s\u00fcresi yok": up to two words between the two
_NO_BEFORE = re.compile(
    r"(?:\b(?:no|not (?:a|an|any|have|subject)|without|never|kein\w*|ohne|entf[\u00e4a]ll\w*|sans|aucune?|pas d[e'\u2019]|ni|sin|ning[\u00fau]n\w*|no (?:hay|tiene|existe)|senza|nessun\w*|non (?:c['\u2019][\u00e8e]|ha|prevede))"
    r"(?:[ '\u2019]+(?!\d)[^\s,;:.()]+){0,2}[ '\u2019]*|(?:\u0628\u062f\u0648\u0646|\u0628\u0644\u0627|\u062f\u0648\u0646|\u0644\u0627 \u064a\u0648\u062c\u062f|\u0644\u0627 \u062a\u0648\u062c\u062f|\u0644\u064a\u0633|\u0644\u064a\u0633\u062a|\u0644\u0627 \u064a\u0634\u0645\u0644|\u0641\u0627\u0642\u062f|\u0647\u06cc\u0686)(?: [^\s\d]+){0,2}\s*(?:\u0627\u0644)?|(?:\u65e0|\u7121|\u6ca1\u6709|\u6c92\u6709|\u4e0d\u8bbe|\u4e0d\u8a2d|\u4e0d\u542b|\u514d)[^\d\uff0c\u3002\u3001]{0,4})$", re.IGNORECASE)
_NO_BEHIND = re.compile(
    r"[^\d.;\n\u3002\uff1b]{0,25}?(?:\b(?:none|no|not (?:agreed|applicable|required)|n/a|does not apply|nil|kein\w*|entf[\u00e4a]llt|nicht vereinbart|aucune?|n[\u00e9e]ant|sans|non applicable|ningun[oa]?|sin|no (?:hay|aplica)|nessun\w*|non previst\w*|"
    r"yok\w*|bulunm\w*|de[\u011fg]il\w*|uygulanm\w*)(?!\w)|(?<!\w)(?:\u0644\u0627 \u064a\u0648\u062c\u062f|\u0644\u0627 \u062a\u0648\u062c\u062f|\u0644\u0627 \u064a\u0646\u0637\u0628\u0642|\u063a\u064a\u0631 \u0645\u062d\u062f\u062f\w*|\u0628\u062f\u0648\u0646|\u0646\u062f\u0627\u0631\u062f|\u0646\u06cc\u0633\u062a|\u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f|\u062a\u0639\u06cc\u06cc\u0646 \u0646\u0634\u062f\u0647|\u0646\u062f\u0627\u0631\u06cc\u0645|\u0647\u06cc\u0686)(?!\w)|\u65e0|\u7121|\u6ca1\u6709|\u6c92\u6709|\u4e0d\u9002\u7528|\u4e0d\u9069\u7528|\u306a\u3057|\u3042\u308a\u307e\u305b\u3093|\u306a\u3044|\u3054\u3056\u3044\u307e\u305b\u3093|\u4e0d\u8981)", re.IGNORECASE)

_N = (r"(?:\d{1,2}|one|two|three|four|five|six|ten|zwei|drei|vier|f[\u00fcu]nf|eine?[mnrs]?|deux|trois|quatre|cinq|une?|dos|tres|cuatro|cinco|un|due|tre|quattro|cinque|"
      r"bir|iki|[\u00fcu][\u00e7c]|d[\u00f6o]rt|be[\u015fs])")
_YEARS = re.compile(
    rf"(?<![\w.,/])(?P<n>{_N})(?:\s*\(\d\))?[\s\-]+(?:years?(?![\s-]*old)|jahre?n?|ans?|ann[\u00e9e]es?|a[\u00f1n]os?|ann[oi]|y[\u0131i]l\w*|sene\w*)(?!\w)(?!\s+(?:alt|d['\u2019][\u00e2a]ge|de edad|di et[\u00e0a]))|"
    r"\b(?:for|of|a full) a year\b|\b(?P<j>ein|zwei|drei|vier|f[\u00fcu]nf)j[\u00e4a]hrig\w*|\b(?P<t>\d{1,2})-?j[\u00e4a]hrig\w*|"
    r"(?<!\w)(?:(?P<a>\u0633\u0646\u062a\u0627\u0646|\u0633\u0646\u062a\u064a\u0646|\u0639\u0627\u0645\u0627\u0646|\u0639\u0627\u0645\u064a\u0646)|(?P<b>\u0633\u0646\u0629|\u0639\u0627\u0645)(?: \u0648\u0627\u062d\u062f[\u0629\u0647]?)(?!\w)|(?P<c>\d{1,2}|\u062b\u0644\u0627\u062b|\u0623\u0631\u0628\u0639|\u062e\u0645\u0633|\u06cc\u06a9|\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631|\u067e\u0646\u062c) ?(?:\u0633\u0646\u0648\u0627\u062a|\u0623\u0639\u0648\u0627\u0645|\u0633\u0646\u0629|\u0639\u0627\u0645\w*|\u0633\u0627\u0644)(?!\w))|"
    r"(?<![\d\u3007\u96f6\u5e74])(?P<z>\d{1,2}|[\u4e00\u4e8c\u4e24\u5169\u4e09\u56db\u4e94]) ?(?:\u5e74\u9593|\u5e74\u95f4|\u5e74\u4ee5\u4e0a|\u5e74(?![\d\u4e00\u4e8c\u4e09\u56db\u4e94\u516d\u4e03\u516b\u4e5d\u5341\u5ea6\u5e95\u672b]))", re.IGNORECASE)
_YEAR_NUMBERS = dict(zip("two three four five six ten zwei drei vier f\u00fcnf deux trois quatre cinq dos tres cuatro cinco due tre quattro cinque iki \u00fc\u00e7 d\u00f6rt be\u015f \u4e8c \u4e24 \u5169 \u4e09 \u56db \u4e94 \u062b\u0644\u0627\u062b \u0623\u0631\u0628\u0639 \u062e\u0645\u0633 \u062f\u0648 \u0633\u0647 \u0686\u0647\u0627\u0631 \u067e\u0646\u062c \u0633\u0646\u062a\u0627\u0646 \u0633\u0646\u062a\u064a\u0646 \u0639\u0627\u0645\u0627\u0646 \u0639\u0627\u0645\u064a\u0646".split(),
                         (2, 3, 4, 5, 6, 10, 2, 3, 4, 5, 2, 3, 4, 5, 2, 3, 4, 5, 2, 3, 4, 5, 2, 3, 4, 5, 2, 2, 2, 3, 4, 5, 3, 4, 5, 2, 3, 4, 5, 2, 2, 2, 2)))
# months in words the number lists of date_facts do not hold, "24-monatig", "24. Monat"
_MANY_MONTHS = re.compile(
    r"\beighteen[\s-]+months?|\b(?:achtzehn|\w+und(?:zwanzig|drei[\u00dfs]+ig))\s+monate?n?\b|\b\w+monatig\w*|\b\d{1,2}-?monatig\w*|\b\d{1,2}(?:\.|st|nd|rd|th|[\u00e8e]me|e|\u00ba|\u00b0)\s+(?:monat\w*|month|mois|mes|mese)\b|"
    r"\b(?:dieciocho|veinticuatro)\s+meses|\b(?:diciotto|ventiquattro|trentasei)\s+mesi|(?:\u0639\u0634\u0631|\u0639\u0634\u0631\u0648\u0646|\u0639\u0634\u0631\u064a\u0646|\u062b\u0644\u0627\u062b\u0648\u0646|\u062b\u0644\u0627\u062b\u064a\u0646) \u0634\u0647\u0631\w*|\u0647\u062c\u062f\u0647 \u0645\u0627\u0647", re.IGNORECASE)
_AT_LEAST = re.compile(
    r"\bat least|\bminimum|\bno less than|\bmindest\w*|\bwenigstens|\bau moins|\bminimum|\bminimale?|\bal menos|\bm[\u00edi]nim[oa]|\bcomo m[\u00edi]nimo|\balmeno|\bminim[oa]|\ben az|\basgari|"
    r"\u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644|\u0644\u0627 \u062a\u0642\u0644 \u0639\u0646|\u062d\u062f \u0623\u062f\u0646\u0649|\u0627\u0644\u062d\u062f \u0627\u0644\u0623\u062f\u0646\u0649|\u062d\u062f\u0627\u0642\u0644|\u062f\u0633\u062a ?\u06a9\u0645|\u81f3\u5c11|\u6700\u5c11|\u6700\u4f4e|\u6700\u77ed|\u4e0d\u5c11\u4e8e|\u5c11\u306a\u304f\u3068\u3082|\u4ee5\u4e0a", re.IGNORECASE)
# "for the first time", "not before", "in the first year": the term has a first end of its own
_FIRST = re.compile(
    r"\bfor the first time|\bat the earliest|\bno earlier|\bnot before|\bnot earlier|\bfirst (?:possible|end|year)|\berstmal\w*|\bfr[\u00fcu]hestens|\bersten (?:vertrags)?jahr\w*|\bpremi[\u00e8e]re (?:fois|ann[\u00e9e]e)|\bau plus t[\u00f4o]t|"
    r"\bprimer (?:a[\u00f1n]o|vencimiento)|\bprimera vez|\bcomo pronto|\bno antes|\bprim[ao] (?:volta|anno|scadenza)|\bnon prima|\bal pi[\u00f9u] presto|\bilk (?:kez|defa|y[\u0131i]l)\w*|\ben erken|"
    r"\u0644\u0623\u0648\u0644 \u0645\u0631\u0629|\u0627\u0644\u0633\u0646\u0629 \u0627\u0644\u0623\u0648\u0644\u0649|\u0627\u0644\u0639\u0627\u0645 \u0627\u0644\u0623\u0648\u0644|\u0627\u0648\u0644\u06cc\u0646 \u0628\u0627\u0631|\u0633\u0627\u0644 \u0627\u0648\u0644|\u0632\u0648\u062f\u062a\u0631 \u0627\u0632|\u9996\u6b21|\u6700\u65e9|\u7b2c\u4e00\u5e74|\u521d\u3081\u3066|\u521d\u5e74\u5ea6|1\u5e74\u76ee|\u6700\u77ed", re.IGNORECASE)
_RENEWS = re.compile(
    r"\brenew\w*|\bextend\w*|\bverl[\u00e4a]nger\w*|\breconduc\w*|\brenouvel\w*|\bprolong\w*|\bprorrog\w*|\brenov\w*|\brenuev\w*|\brinnov\w*|\bprorog\w*|\buza\w*|\byenile\w*|"
    r"\u062a\u062c\u062f\u064a\u062f|\u064a\u062a\u062c\u062f\u062f|\u062a\u0645\u062f\u064a\u062f|\u064a\u0645\u062f\u062f|\u062a\u0645\u062f\u06cc\u062f|\u7eed|\u7e8c|\u66f4\u65b0|\u5ef6\u957f|\u5ef6\u9577", re.IGNORECASE)
TRIAL = re.compile(r"\btrial|\bprobation|\bprobe\w*|\bessai|\bprueba|\bprova\b|\bdeneme|\u062a\u062c\u0631\u0628|\u0627\u062e\u062a\u0628\u0627\u0631|\u0622\u0632\u0645\u0627\u06cc\u0634|\u8bd5\u7528|\u8a66\u7528|\u304a\u8a66\u3057|\u4f53\u9a13", re.IGNORECASE)


def has_term(line: str) -> bool:
    """The line names a minimum term and does not say that there is none."""
    from app.services import contract_end
    return any(not _NO_BEFORE.search(line[max(0, m.start() - 45):m.start()]) and not _NO_BEHIND.match(line, m.end())
               for m in contract_end.MIN_TERM.finditer(line))


def _marked(line: str) -> List:
    """(date, "start", "end" or "") of every date of the line."""
    from app.services import date_check
    out, before = [], 0
    for start, stop, day, _ in date_check._dated(line):
        front = line[max(0, start - 40, before if before <= start else 0):start]
        to = max((m.start() for m in _TO.finditer(front)), default=-1)
        begin = max((m.start() for m in _START.finditer(front)), default=-1)
        kind = "end" if _TO_BEHIND.match(line, stop) else "start" if _START_BEHIND.match(line, stop) or begin > to else "end" if to >= 0 else ""
        out.append((day, kind))
        before = max(before, stop)
    return out


def ends_in(line: str) -> List[date]:
    """The dates of the line that can be an end: no start, and beside the length of a minimum term only a date with an end word."""
    marked = _marked(line)
    starts = {d for d, kind in marked if kind == "start"}
    if has_term(line) and (date_facts.periods(line) or _YEARS.search(line) or _MANY_MONTHS.search(line)):
        ends = {d for d, kind in marked if kind == "end"}
        if len({d for d, _ in marked}) == 1:
            return sorted(ends - starts)
    return sorted({d for d, _ in marked} - starts)


def _years(text: str) -> List[int]:
    """The lengths in months of the periods in years."""
    out = []
    for m in _YEARS.finditer(text):
        word = next((v for k, v in m.groupdict().items() if v), "1").lower()
        n = int(word) if word.isdigit() else _YEAR_NUMBERS.get(word, 1)
        out.append(12 * n)
    return out


def _bound(sentence: str) -> bool:
    """A minimum term, in the words of MIN_TERM or as "at least two years"."""
    if has_term(sentence):
        return True
    if not _AT_LEAST.search(sentence):
        return False
    if any(n <= 120 for n in _years(sentence)):
        return True
    return not date_facts.NOTICE.search(sentence) and any(unit == "months" and n > 1 for _, n, unit in date_facts._periods_at(sentence))


def minimum(sentences: List[str]) -> Union[None, bool, date]:
    """None: no minimum term. The day it ends when the text gives it, or one start of the contract and one length. True: there is
    one and its end is not certain."""
    bound = [s for s in sentences if _bound(s)]
    if not bound:
        return None
    written = {max(ends_in(s)) for s in bound if has_term(s) and ends_in(s)}
    if len(written) == 1:
        return written.pop()
    lengths = {n for s in bound for n in _years(s) + [n for _, n, unit in date_facts._periods_at(s) if unit == "months" and n > 1]}
    starts = {d for s in sentences if _BEGIN.search(s) for d, kind in _marked(s) if kind == "start"}
    if written or len(lengths) != 1 or len(starts) != 1 or any(_RENEWS.search(s) for s in sentences):
        return True
    return date_facts._add_months(starts.pop(), lengths.pop(), "gregorian") - timedelta(days=1)


def longer(sentences: List[str], n: int, unit: str) -> bool:
    """Another period stands in the text that can be the term of the contract, or words for a first possible end."""
    text = "\n".join(sentences)
    if _years(text) or _MANY_MONTHS.search(text) or _FIRST.search(text):
        return True
    days = n * {"days": 1, "weeks": 7, "months": 30}[unit]
    return any(k > 1 if u == "months" else k * (7 if u == "weeks" else 1) > max(days, 59) for _, k, u in date_facts._periods_at(text))
