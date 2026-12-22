"""A correction of the user ("the shelf is not 5 hours but 7") carried into the running summary (summary_check.py).

The old value in a line is replaced only when nothing speaks against it:
- the unit is the same: hours for hours, percent for percent, euros for euros. A value without a unit is not the same as
  one with a unit;
- the line is clearly about the same thing: it shares a word that carries meaning with the correction (no filler word, no
  unit), and no other sentence with the old value fits the correction better.
Else the line stays as the model wrote it and the user's own sentence is added below: right in both cases.

Why so strict: "not 5 hours, 7 hours" once turned the standing limit "never more than 5 percent discount" into 7 percent,
over one shared "is" (a recorded Persian chat, qwen3.8:27b). Rules only, ten languages; Arabic and Persian escaped."""
import re
from typing import NamedTuple, Optional

from app.services import chat_values as cv
from app.services import pasted_texts
from app.services import summary_sections as sec
from app.services.locale_rules import normalize_digits

_UNITS = {
    "percent": r"%|\uff05|\u066a|percent\b|per cent\b|prozent\w*|pour ?cents?\b|por ciento\b|per cento\b|\u30d1\u30fc\u30bb\u30f3\u30c8|\u062f\u0631\u0635\u062f"
               r"|\u0628\u0627\u0644\u0645\u0627\u0626\u0629|\u0628\u0627\u0644\u0645\u0626\u0629|\u0641\u064a \u0627\u0644\u0645\u0627\u0626\u0629|\u0641\u064a \u0627\u0644\u0645\u0626\u0629",
    "hour": r"hours?\b|hrs?\b|h\b|stunden?\b|std\b|heures?\b|horas?\b|or[ae]\b|saat\w*|(?:\u4e2a|\u500b)?\u5c0f\u65f6|\u5c0f\u6642|\u65f6\u95f4|\u6642\u9593"
            r"|\u0633\u0627\u0639\u0629|\u0633\u0627\u0639\u0627\u062a|\u0633\u0627\u0639\u062a",
    "minute": r"min(?:ute[ns]?|utos?|uti|uto)?\b|dakika\w*|dk\b|\u5206(?:\u949f|\u9418|\u9593)?|\u062f\u0642\u064a\u0642\u0629|\u062f\u0642\u0627\u0626\u0642|\u062f\u0642\u06cc\u0642\u0647",
    "day": r"days?\b|tag(?:en?|e)?\b|jours?\b|d\u00edas?\b|dias?\b|giorn[io]\b|g\u00fcn\w*|\u5929|\u65e5(?:\u9593|\u95f4)?|\u0623\u064a\u0627\u0645|\u064a\u0648\u0645\u0627?|\u0631\u0648\u0632",
    "week": r"weeks?\b|wochen?\b|semaines?\b|semanas?\b|settiman[ae]\b|hafta\w*|(?:\u4e2a|\u500b)?(?:\u5468|\u661f\u671f|\u793c\u62dc)|\u9031\u9593?|\u0623\u0633\u0628\u0648\u0639|\u0623\u0633\u0627\u0628\u064a\u0639|\u0647\u0641\u062a\u0647",
    "month": r"months?\b|monat(?:en?|e)?\b|mois\b|mes(?:es)?\b|mes[ei]\b|ay(?:l\u0131k|da)?\b|(?:\u4e2a|\u500b)\u6708|(?:\u304b|\u30f6|\u30b1)\u6708|\u0623\u0634\u0647\u0631|\u0634\u0647\u0631|\u0645\u0627\u0647",
    "year": r"years?\b|jahre?n?\b|ans?\b|ann\u00e9es?\b|a\u00f1os?\b|ann[io]\b|y\u0131l\w*|\u5e74|\u5c81|\u6b73|\u0633\u0646\u0629|\u0633\u0646\u0648\u0627\u062a|\u0633\u0627\u0644",
}
_AFTER = [(name, re.compile(rf"[\s\u200c\u00a0-]*(?:{rule})", re.IGNORECASE)) for name, rule in _UNITS.items()]
_PERCENT_BEFORE = re.compile(r"(?:%|\by\u00fczde|\u767e\u5206\u4e4b)\s*$", re.IGNORECASE)      # Turkish "%5", "y\u00fczde 5", Chinese
_NEXT = re.compile(r"[ \u00a0\u200c-]{0,2}([^\W\d_]+)")
_CJK = re.compile(r"[\u3040-\u30ff\u3400-\u9fff]")
_COUNTER = re.compile(r"[\u30a1-\u30fa\u3400-\u9fff]")       # no hiragana: "850\u3067\u306f\u306a\u304f" counts nothing
_WORD = re.compile(r"[^\W\d_]+")

# words that say nothing about what a sentence is about, the words of a correction among them
FILLER = set("""
 the and for with that this these those from have has had was were are our you your yours will would shall can could not but now new into per than then
 its his her hers their theirs they she him them who what which when where how there here about only also just still again more less very all any some each
 been being did does done out off over under please sorry wrong right correction correct corrected actually instead mistake mistaken changed change rather longer
 never always say said says mean meant costs cost
 der die das den dem des ein eine einen einem einer eines und oder aber ist sind war waren wird werden wurde hat haben hatte mit von vom zum zur bei beim
 nach aus auf f\u00fcr \u00fcber unter als wie was wer wann nicht kein keine keinen nur auch noch schon jetzt neu neue neuer neuen neues ich wir sie ihr ihre ihren
 mein meine meinen meinem meiner dein sein seine uns unser unsere man dass sondern statt anstatt doch eigentlich bitte korrektur falsch entschuldigung
 ge\u00e4ndert betr\u00e4gt kostet kosten niemals nie immer sich habe bin dort hier
 les des une est sont \u00e9tait pour avec que qui dans sur par pas plus mais nous vous ils elles mon mes ton tes son ses notre votre leur leurs aux ces cette
 cet \u00eatre avoir fait maintenant nouveau nouvelle erreur correction d\u00e9sol\u00e9 d\u00e9sol\u00e9e plut\u00f4t chang\u00e9 lieu co\u00fbte jamais toujours
 los las una unos unas del por para con sin como pero sino est\u00e1 est\u00e1n son era fue ser hay muy mis tus sus nuestro nuestra este esta esto ese esa
 ahora nuevo nueva perd\u00f3n error correcci\u00f3n realidad cambiado vez lugar cuesta nunca siempre
 gli che per con non del della dei delle dal dalla nel nella sul sulla sono era mio mia miei mie tuo tua suo sua loro nostro nostra questo questa quello
 quella pi\u00f9 adesso ora nuovo nuova scusa errore correzione realt\u00e0 cambiato invece anzich\u00e9 costa mai sempre
 bir i\u00e7in ile ama de\u011fil ve bu \u015fu olan oldu olarak var yok daha \u00e7ok \u015fimdi yeni pardon d\u00fczeltme asl\u0131nda yanl\u0131\u015f de\u011fi\u015fti yerine benim bizim
 asla hep
 \u0647\u0630\u0627 \u0647\u0630\u0647 \u0630\u0644\u0643 \u062a\u0644\u0643 \u0627\u0644\u0630\u064a \u0627\u0644\u062a\u064a \u0639\u0644\u0649 \u0625\u0644\u0649 \u0627\u0644\u0649 \u0641\u064a \u0645\u0646 \u0639\u0646 \u0645\u0639 \u0643\u0627\u0646 \u0643\u0627\u0646\u062a \u0644\u064a\u0633 \u0644\u064a\u0633\u062a \u0628\u0644 \u0648\u0644\u064a\u0633
 \u0623\u0646\u0627 \u0646\u062d\u0646 \u0647\u0648 \u0647\u064a \u0644\u0643\u0646 \u0627\u0644\u0622\u0646 \u062a\u0635\u062d\u064a\u062d \u062e\u0637\u0623 \u0622\u0633\u0641 \u0623\u0628\u062f\u0627 \u0628\u062f\u0644\u0627 \u0641\u0642\u0637 \u0623\u064a\u0636\u0627
 \u0627\u0633\u062a \u0647\u0633\u062a \u0646\u06cc\u0633\u062a \u0628\u0648\u062f \u0646\u0628\u0648\u062f \u0634\u062f \u0634\u0648\u062f \u0627\u06cc\u0646 \u0622\u0646 \u0628\u0631\u0627\u06cc \u0627\u0632 \u0628\u0647 \u0628\u0627 \u062f\u0631 \u06a9\u0647 \u0631\u0627 \u0648 \u06cc\u0627 \u062a\u0627 \u0647\u0645 \u0645\u0646 \u0645\u0627 \u0634\u0645\u0627 \u062a\u0648 \u0627\u0648
 \u062f\u0631\u0628\u0627\u0631\u0647 \u062f\u0631\u0628\u0627\u0631\u0647\u200c\u06cc \u0627\u0634\u062a\u0628\u0627\u0647 \u06a9\u0631\u062f\u0645 \u06a9\u0631\u062f \u06a9\u0631\u062f\u0647 \u0627\u0635\u0644\u0627\u062d \u0628\u0628\u062e\u0634\u06cc\u062f \u0639\u0648\u0636 \u062d\u0627\u0644\u0627 \u0641\u0642\u0637 \u0628\u0644\u06a9\u0647 \u062c\u0627\u06cc \u0648\u0627\u0642\u0639 \u0647\u06cc\u0686 \u0647\u06cc\u0686\u0648\u0642\u062a \u0648\u0642\u062a \u0647\u0631\u06af\u0632
 \u0647\u0645\u06cc\u0646 \u0647\u0645\u06cc\u0634\u0647 \u062f\u0627\u0631\u0645 \u062f\u0627\u0631\u062f \u0628\u0627\u06cc\u062f \u0628\u06cc\u0634\u062a\u0631 \u06a9\u0645\u062a\u0631
""".split())
# pairs of characters that say nothing in Chinese and Japanese
_FILLER_CJK = {"\u66f4\u6b63", "\u4e0d\u662f", "\u800c\u662f", "\u5176\u5b9e", "\u641e\u9519", "\u8bf4\u9519", "\u6539\u6210", "\u6539\u4e3a", "\u8a02\u6b63", "\u5b9f\u306f", "\u9593\u9055", "\u5909\u66f4", "\u5909\u308f", "\u3067\u3059",
               "\u3067\u306f", "\u306f\u306a", "\u306a\u304f", "\u307e\u3059", "\u3057\u305f", "\u307e\u3057", "\u6211\u7684", "\u6211\u4eec", "\u4f60\u7684", "\u8fd9\u4e2a", "\u90a3\u4e2a", "\u73b0\u5728", "\u4e00\u4e2a", "\u3058\u3083", "\u3083\u306a",
               "\u3067\u3057", "\u3042\u308a", "\u3059\u308b", "\u3057\u3066", "\u3066\u3044", "\u3044\u307e", "\u306e\u306f", "\u4e0d\u8981", "\u6ca1\u6709", "\u8bf7\u4e0d", "\u7edd\u5bf9", "\u6c38\u8fdc"}


class Fix(NamedTuple):
    old: object             # the values, chat_values.Value
    new: object
    unit: Optional[str]
    words: frozenset        # what the correction is about
    line: str               # the user's own sentence
    once: bool              # the user named the old value for one thing only
    best: int               # how well the user's own earlier sentence with the old value fits


def unit(text: str, v) -> Optional[str]:
    """What a value counts: its kind for a date, a time, an account or a code; the currency of an amount; percent, hours
    ...; else the word right behind it ("45 guests"). None: the text does not say."""
    if v.kind != "num":
        # "5\u6642\u9593" is five hours, its "5\u6642" alone is five o'clock
        return "hour" if v.kind == "time" and re.match(r"[\u9593\u95f4]", text[v.end:]) else v.kind
    from app.services.dates_service import AMOUNT, amount_parts
    m = AMOUNT.fullmatch(normalize_digits(v.text).strip())
    if m:
        return f"money {amount_parts(m, text)[2] or ''}".strip()
    if _PERCENT_BEFORE.search(text[:v.start]):
        return "percent"
    behind = text[v.end:]
    for name, rule in _AFTER:
        if rule.match(behind):
            return name
    word = _NEXT.match(behind)
    if not word or word.group(1).lower() in FILLER or (_CJK.match(word.group(1)) and not _COUNTER.match(word.group(1))) \
            or len(word.group(1)) < 3 and not _CJK.match(word.group(1)):
        return None
    return word.group(1)[:1] if _CJK.match(word.group(1)) else word.group(1).lower()[:5]


def meaning(text: str, values: list) -> set:
    """The words that say what a sentence is about: without its values, their units and filler words; shortened, so that
    endings do not matter."""
    for v in sorted(values, key=lambda v: -v.start):
        behind = text[v.end:]
        after = next((m for _, rule in _AFTER if (m := rule.match(behind))), None) if v.kind == "num" else None
        text = text[:v.start] + " " + behind[after.end() if after else 0:]
    out = set()
    for w in _WORD.findall(text.lower()):
        if _CJK.search(w):
            out |= {w[i:i + 2] for i in range(len(w) - 1)} - _FILLER_CJK
        elif len(w) > 2 and w not in FILLER:
            # the Arabic article is no part of the word
            out.add((w[2:] if w.startswith("\u0627\u0644") and len(w) > 4 else w)[:5])
    return out


def fixes(said: list) -> list:
    """The corrections the user wrote out: "not 850 but 870", "870 instead of 850". said: summary_check._sources()."""
    from app.services import summary_check as sc
    out = []
    for s in said:
        if s.weight != sc.USER or s.section or s.scam or s.pasted or len(s.values) < 2:
            continue
        old = [v for v in s.values if sc._negated(v, s)]
        for o in old:
            new = [v for v in s.values if v.kind == o.kind and v not in old and not cv.same(v, o)]
            if len(new) != 1:
                continue
            counts = {unit(s.text, v) for v in (o, new[0])} - {None}
            if len(counts) > 1:
                continue                # "not 5 percent, 10 euros": no new value for the same thing
            line = sc._with_what_it_is_about(s, said)      # "I was wrong about the shelf. It is not 5 hours but 7."
            count, about = next(iter(counts), None), meaning(line, cv.values(line))
            before = [e for e in said if e.order < s.order and any(cv.same(o, v) for v in e.values)]
            if not before:
                continue
            mine = {frozenset(meaning(e.text, e.values)) for e in before if e.weight == sc.USER and not e.section
                    and any(cv.same(o, v) and unit(e.text, v) in (count, None) for v in e.values)}
            out.append(Fix(o, new[0], count, frozenset(about), sc._clip(line),
                           len(mine) <= 1, max((len(about & m) for m in mine), default=0)))
    return out


def _stale(line: str, fix: Fix):
    """The old value in the line, counted in the same unit, and nothing of the new one; else None."""
    here = cv.values(line)
    if cv.find(fix.new, here) or pasted_texts.without_label(line):
        return None                     # what a letter says stays what the letter says
    return next((v for v in here if cv.same(fix.old, v) and unit(line, v) == fix.unit and fix.unit), None)


def carry(sections: dict, found: list, add: bool = True) -> int:
    """The corrections in the lines of the summary; returns how many values were replaced. add: a correction that cannot
    be placed for certain stands as a line of its own, in the words of the user."""
    changed = 0
    for fix in found:
        places = []
        for section, lines in sections.items():
            for i, line in enumerate(lines if section != sec.WARNINGS else []):
                v = _stale(line, fix)
                if v:
                    places.append((len(fix.words & meaning(line, cv.values(line))), section, i, v))
        best = max([p[0] for p in places] + [fix.best, 1])
        sure = [p for p in places if p[0] >= best]
        # a wish is the user's own rule: never changed, the correction stands beside it
        sure = [p for p in sure if p[1] != sec.STANDING] if len(sure) == 1 or fix.once else []
        for _, section, i, v in sure:
            line = sections[section][i]
            sections[section][i] = line[:v.start] + fix.new.text + line[v.end:]
            changed += 1
        if add and not any(_says(line, fix) for lines in sections.values() for line in lines):
            sections.setdefault(sec.FACTS, []).append(fix.line)
    return changed


def _says(line: str, fix: Fix) -> bool:
    here = cv.values(line)
    return any(cv.same(fix.new, v) and unit(line, v) in (fix.unit, None) for v in here) and bool(fix.words & meaning(line, here) or not fix.words)
