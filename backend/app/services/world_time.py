"""What time it is in another place, worked out by the program and never by the model.

19 Dec 2026, 21:59 in Berlin: "what time is it in Tehran?" was answered "23:45, Iranian summer time, one hour before UTC".
It was 00:29 of the next day, UTC+3:30, and Iran has had no summer time since 2022. A clock and the time zone data know
that, so for a question about the time (asked(): now, "when it is 3 pm here", "how many hours ahead") section() puts the
time, the date with its weekday and the difference to this PC into the prompt. Any other question adds nothing: "what time
does the shop open in Paris" asks for no time zone. A short follow-up ("and in Tokyo?", "and here?") is the same question
about another place, but only when the question right before it, or the one before a row of such follow-ups, asked for the time.

"Here" is the zone of this PC (in Docker the one the app passes on, STARKLLM_TZ). The zones come from the time zone data of
the system, on Windows, which has none of this kind, from the tzdata package (requirements.txt); no network is needed. The places are in world_places.json: every
country and the capitals and large cities, in the ten languages. A country with several times at that moment is given with
its large cities, and a place that is not in the list is said to be unknown, never guessed. Arabic and Persian script as
escapes (docs/RULES.md, R2).
"""
import json
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone, tzinfo
from functools import lru_cache
from pathlib import Path
from typing import List, NamedTuple, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from app.core import this_computer
from app.services.locale_rules import normalize_digits

# the cities that stand for a country whose clocks differ; the others are given by the zone of their capital
SEVERAL = {
    "US": ("New York", "Chicago", "Denver", "Los Angeles"), "CA": ("Toronto", "Calgary", "Vancouver"), "RU": ("Moscow", "Yekaterinburg", "Novosibirsk", "Vladivostok"),
    "AU": ("Sydney", "Brisbane", "Adelaide", "Perth"), "BR": ("São Paulo", "Manaus"), "MX": ("Mexico City", "Cancun", "Tijuana"),
    "ID": ("Jakarta", "Bali", "Jayapura"), "CD": ("Kinshasa", "Lubumbashi"),
}
# one time for the whole country in daily life, or one for nearly everybody: the zone of the capital
CAPITAL = {"ES": "Europe/Madrid", "PT": "Europe/Lisbon", "CN": "Asia/Shanghai", "CL": "America/Santiago", "EC": "America/Guayaquil", "NZ": "Pacific/Auckland",
           "MN": "Asia/Ulaanbaatar", "GL": "America/Nuuk", "KI": "Pacific/Tarawa", "FM": "Pacific/Pohnpei", "PG": "Pacific/Port_Moresby", "PF": "Pacific/Tahiti"}
MAX_PLACES = 4
PLACE = "\x02"
HERE = "\x03"


class Place(NamedTuple):
    name: str          # "Tehran (Iran)"
    country: str
    zones: tuple       # ((label, zone), ...): more than one only for a country or a name with several times
    city: bool


def _plain(text: str) -> str:
    """Lower case, without accents, vowel marks and zero-width characters; Arabic and Persian letters alike. The marks of
    Japanese stay: Paris and Bali differ by one."""
    out = []
    for c in normalize_digits(text or "").replace("\u0130", "i").replace("\u0131", "i").replace("\u2019", "'"):
        if "\u3040" <= c <= "\u30ff" or "\uff66" <= c <= "\uff9f":
            out.append(c)
            continue
        out.extend(x for x in unicodedata.normalize("NFKD", c.lower()) if not unicodedata.combining(x) and x not in "\u200c\u200d\u200e\u200f\u0640")
    return "".join(out).translate(str.maketrans("\u064a\u0649\u0643\u0629\u0624\u0626", "\u06cc\u06cc\u06a9\u0647\u0648\u06cc"))


def _cjk(name: str) -> bool:
    return any("\u3040" <= c <= "\u9fff" for c in name)


@lru_cache(maxsize=1)
def _places() -> Tuple[re.Pattern, dict]:
    """(a rule that finds every name, longest first; name -> the places it may mean)"""
    data = json.loads((Path(__file__).parent / "world_places.json").read_text(encoding="utf-8"))
    cities = {c["en"]: c["zone"] for c in data["cities"]}
    by_name = {}
    for code, c in data["countries"].items():
        if code in SEVERAL:
            zones = tuple((n, cities[n]) for n in SEVERAL[code])
        else:
            zone = CAPITAL.get(code, c["zones"][0])
            zones = ((next((x["en"] for x in data["cities"] if x["country"] == code and x["zone"] == zone), ""), zone),)
        for n in c["names"]:
            by_name.setdefault(_plain(n), {})[code] = Place(c["en"], code, zones, False)
    for c in data["cities"]:
        country = data["countries"][c["country"]]["en"]
        for n in c["names"]:
            known = by_name.setdefault(_plain(n), {})
            if c["country"] not in known or not known[c["country"]].city and c["country"] not in SEVERAL:  # Singapore; but Mexico is the country
                known[c["country"]] = Place(f"{c['en']} ({country})", c["country"], ((c["en"], c["zone"]),), True)
    by_name = {n: list(p.values()) for n, p in by_name.items() if len(n) > 1}
    names = sorted(by_name, key=len, reverse=True)
    latin = "|".join(re.escape(n) for n in names if not _cjk(n) and not "\u0600" <= n[0] <= "\u06ff")
    arabic = "|".join(re.escape(n) for n in names if "\u0600" <= n[0] <= "\u06ff")
    cjk = "|".join(re.escape(n) for n in names if _cjk(n))
    return re.compile(rf"(?<!\w)(?:{latin})(?!\w)|(?<!\w)(?:[\u0648\u0628\u0644\u0641]{{1,2}})?(?P<ar>{arabic})(?!\w)|{cjk}|(?P<us>\x04)"), by_name


_HERE = re.compile(r"(?<!\w)(?:here|my time|our time|local time here|hier|bei mir|bei uns|ici|chez (?:moi|nous)|aqui|qui|da (?:me|noi)|burada|bizde|bende|"
                   r"\u0647\u0646\u0627|\u0644\u062f\u06cc\u0646\u0627|\u0639\u0646\u062f\u0646\u0627|\u0639\u0646\u062f\u06cc|\u0627\u06cc\u0646\u062c\u0627|\u067e\u06cc\u0634 \u0645\u0627)(?!\w)|这里|这儿|这边|我这|我们这|こちら|ここ|日本時間|当地ここ")

_N = r"\x02(?:'?\w{1,4})?"  # a place, in Turkish with its ending
# "what time is it ..." (accents are gone, see _plain)
_NOW = re.compile("|".join((
    r"what(?:'?s| is) the (?:current |local |exact )?time(?! (?:limit|difference|zone|of|for|when|frame|to|table|span|the|we|it|you))|what time (?:is|was|will|would) (?:it|that|this)(?: be)?(?! (?:open|clos|start|end|due|best|going|possible|leaving|on ))|"
    r"what time (?:do (?:they|you) have|is it)|what time it (?:is|was|will be)(?= (?:in|now|right|here|there|at|for|\x03)| ?[?.!,]|$)|(?:current|local) time (?:is it )?(?:in|for|at) [\x02\x03]|(?<!what )\btime (?:is it )?(?:right )?(?:now )?in \x02(?: (?:right )?now)?\s*(?:[?.!]|$)|(?:tell|give) me the (?:current |local )?time(?: in|\s*[?.!]|$)|what time in [\x02\x03]",
    r"wie ?spat (?:ist|war|ware|haben|wird)(?= (?:es|das|wir|sie|jetzt|gerade|dann|in|\x03|\x02)| ?[?.!,]|$)|(?<!um )wie ?viel uhr(?! (?:offnet|schliesst|beginnt|fahrt|geht|macht|kommt|fangt|muss|soll|kann|findet))|welche (?:uhr|orts)zeit|wie (?:spat|viel uhr) es (?:(?:jetzt|gerade|dann|dort|da|in \x02|\x03) ){0,3}ist|(?:aktuelle|genaue) uhrzeit|uhrzeit in \x02|ortszeit (?:in|von) \x02|wie spat ?\?",
    r"quelle heure (?:est|sera|serait|fait|etait)[ -]t?-?il|il est quelle heure|quelle heure (?:il est|est)\s*(?:[?.!]|$|a \x02|en \x02|au \x02|aux \x02)|heure (?:actuelle|locale|exacte) (?:a|en|au|aux|de) \x02|quelle est l'heure|l'heure qu'il est",
    r"(?<!\ba )que hora (?:es|sera|seria|son|tienen|tienes)(?! (?:la|el|los|las|mi|tu|su|nuestr\w+|buena|mejor)\b(?! \x02))|que horas son|hora (?:actual|local|exacta) (?:en|de) \x02|dime la hora",
    r"(?<!\ba )che or[ae] (?:e|sono|sara|saranno|sarebbero|fa|fanno)(?! (?:il|la|lo|l'|i|gli|le|previst\w+)\b)|ora (?:attuale|locale|esatta) (?:a|in|di) \x02|dimmi l'ora",
    rf"(?:^|{_N}|\x03|simdi|su an(?:da)?|orada|burada|iken|ise|olunca|oldugunda|o zaman)[\s,]*saat kac(?:\s*(?:oldu|olur|olacak|simdi|su an(?:da)?|acaba|orada|burada|\x02\S*))*\s*(?:[?.!,]|$)|(?:yerel|guncel) saat",
    r"\u06a9\u0645 (?:\u062a\u06a9\u0648\u0646 )?\u0627\u0644\u0633\u0627\u0639\u0647|\u0627\u0644\u0633\u0627\u0639\u0647 \u06a9\u0645|\u0645\u0627(?: \u0647\u0648| \u0647\u06cc)? \u0627\u0644\u0648\u0642\u062a|\u06a9\u0645 \u0627\u0644\u0648\u0642\u062a|(?:\u0627\u0644\u0648\u0642\u062a|\u0627\u0644\u0633\u0627\u0639\u0647) (?:\u0627\u0644\u0627\u0646|\u0627\u0644\u062d\u0627\u0644\u06cc|\u0627\u0644\u0645\u062d\u0644\u06cc)|\u0627\u0644\u062a\u0648\u0642\u06cc\u062a \u0627\u0644\u0645\u062d\u0644\u06cc",
    r"(?:(?:^|[\u060c,.\u061f?] ?|\u062f\u0631 |(?:\u0628\u0647 )?\u0648\u0642\u062a |\u0627\u0646 \u0648\u0642\u062a |\u0627\u0646\u0648\u0642\u062a )\x02(?: \u0627\u0644\u0627\u0646| \u0627\u06a9\u0646\u0648\u0646| \u0647\u0645)?|^|\x03|\u0627\u0644\u0627\u0646|\u0627\u06a9\u0646\u0648\u0646|\u0627\u0646\u062c\u0627|\u062d\u0627\u0636\u0631)[ \u060c,]*\u0633\u0627\u0639\u062a (?:\u062f\u0642\u06cc\u0642 )?\u0686\u0646\u062f(?:\u0647|\u0647\b| \u0627\u0633\u062a| \u0647\u0633\u062a| \u0645\u06cc\u0634\u0648\u062f| \u0645\u06cc \u0634\u0648\u062f| \u0645\u06cc\u0634\u0647| \u062e\u0648\u0627\u0647\u062f \u0628\u0648\u062f)?(?! (?:\u0628\u0627\u0632|\u0634\u0631\u0648\u0639|\u0628\u0633\u062a\u0647|\u062d\u0631\u06a9\u062a|\u0645\u06cc|\u0631\u0627\u0647|\u062a\u0639\u0637\u06cc\u0644|\u067e\u0631\u0648\u0627\u0632))|\u0633\u0627\u0639\u062a (?:\u062f\u0631 )?\x02 (?:\u0627\u0644\u0627\u0646 )?\u0686\u0646\u062f|\u0633\u0627\u0639\u062a \u0686\u0646\u062f(?:\u0647| \u0627\u0633\u062a| \u0645\u06cc\u0634\u0648\u062f| \u0645\u06cc\u0634\u0647| \u0645\u06cc \u0634\u0648\u062f)? (?:\u062f\u0631 )?\x02|(?:\u0648\u0642\u062a|\u0633\u0627\u0639\u062a) \u0645\u062d\u0644\u06cc",
    r"(?:现在|目前|此刻|那边|那里|当地|这时|那时|这时候|那时候)\s*(?:是)?\s*几点|几点了|[\x02\x03](?:现在|那边|那里|时间|当地|是|的|呢)*几点(?:了|呢|钟|啊)*\s*(?:[?。,!]|$)|(?:现在|当前|当地)(?:是|的)*(?:什么)?时间",
    r"(?:今|現在|いま|そちら|向こう|現地)(?:は|では|の時刻は|の|、|,|\s)*\S{0,10}?何時(?!に|から|まで|間|頃に|開)|[\x02\x03](?:は|では|だと|で|の時間は|の時刻は|は今|では今|、|,)*何時(?!に|から|まで|間|頃に|開)|現地時間|現在時刻",
)))
_DIFFERENCE = re.compile("|".join((
    r"time (?:difference|zone)|hours? (?:ahead|behind|apart)|how many hours (?:ahead|behind|later|earlier|difference|of difference|apart|is|are)",
    r"zeit(?:unterschied|verschiebung|differenz|zone)|(?:wie ?viele?|um wie ?viele?) stunden (?:voraus|zuruck|spater|fruher|unterschied|hinter|vor|ist|sind|liegt|liegen)|stunden (?:voraus|unterschied)",
    r"decalage|fuseau|combien d'heures (?:de|d'|entre|en)",
    r"diferencia (?:de hora|horaria|de horas)|(?:zona|huso) horari[ao]|cuantas horas (?:de|mas|menos|hay|por|va)",
    r"fuso|differenza (?:di ora|oraria|di fuso|di ore)|quante ore (?:di|avanti|indietro|piu|meno|ci sono)",
    r"saat (?:fark|dilim)\w*|kac saat (?:ileri|geri|fark|once|sonra)\w*",
    r"\u0641\u0631\u0642 (?:\u0627\u0644\u062a\u0648\u0642\u06cc\u062a|\u0627\u0644\u0633\u0627\u0639\u0627\u062a|\u0627\u0644\u0648\u0642\u062a|\u0627\u0644\u0633\u0627\u0639\u0647)|\u0641\u0627\u0631\u0642 (?:\u0627\u0644\u062a\u0648\u0642\u06cc\u062a|\u0627\u0644\u0648\u0642\u062a|\u0627\u0644\u0633\u0627\u0639\u0627\u062a)|\u0627\u0644\u0645\u0646\u0637\u0642\u0647 \u0627\u0644\u0632\u0645\u0646\u06cc\u0647|\u06a9\u0645 \u0633\u0627\u0639\u0647 (?:\u0627\u0644\u0641\u0631\u0642|\u062a\u062a\u0642\u062f\u0645|\u06cc\u062a\u0642\u062f\u0645|\u062a\u0633\u0628\u0642|\u062a\u062a\u0627\u062e\u0631|\u062a\u0641\u0631\u0642|\u0628\u06cc\u0646|\u0645\u062a\u0642\u062f\u0645)",
    r"\u0627\u062e\u062a\u0644\u0627\u0641 (?:\u0633\u0627\u0639\u062a|\u0632\u0645\u0627\u0646|\u0632\u0645\u0627\u0646\u06cc|\u0648\u0642\u062a)|\u0645\u0646\u0637\u0642\u0647 \u0632\u0645\u0627\u0646\u06cc|\u0686\u0646\u062f \u0633\u0627\u0639\u062a (?:\u062c\u0644\u0648|\u0639\u0642\u0628|\u0627\u062e\u062a\u0644\u0627\u0641|\u0641\u0631\u0642|\u062a\u0641\u0627\u0648\u062a|\u0632\u0648\u062f\u062a\u0631|\u062f\u06cc\u0631\u062a\u0631)|\u062a\u0641\u0627\u0648\u062a (?:\u0633\u0627\u0639\u062a|\u0632\u0645\u0627\u0646\u06cc)",
    r"时差|時差|时区|タイムゾーン|[快慢早晚]几个?小时|相差几|差几个?小时|何時間(?:進|遅|違|差|早|先|後)",
)))

# "3 pm", "15:00", "15 Uhr", "15h30"
_PM = r"p\.?m\.?|nachmittags?|abends?|de l'apres-midi|de l'aprem|du soir|de la tarde|de la noche|del pomeriggio|di sera|ogleden sonra|aksam\w*|\u0645\u0633\u0627\u0621|\u0639\u0635\u0631\u0627|\u0628\u0639\u062f \u0627\u0644\u0638\u0647\u0631|\u0638\u0647\u0631\u0627|\u0628\u0639\u062f\u0627\u0632\u0638\u0647\u0631|\u0628\u0639\u062f \u0627\u0632 \u0638\u0647\u0631|\u0639\u0635\u0631|\u0634\u0628|下午|晚上|傍晚|午後|夕方|夜"
_AM = r"a\.?m\.?|morgens?|vormittags?|nachts?|fruh|du matin|de la manana|de la madrugada|di mattina|del mattino|di notte|sabah\w*|\u0635\u0628\u0627\u062d\u0627|\u0641\u062c\u0631\u0627|\u0635\u0628\u062d|\u0628\u0627\u0645\u062f\u0627\u062f|上午|早上|凌晨|午前|朝"
_CLOCK = re.compile(
    rf"(?:(?P<before>{_PM}|{_AM})\s*)?(?:(?P<word>(?<!\w)(?:saat|sono le|les?|las?|alle|all'|l'|\u0627\u0644\u0633\u0627\u0639\u0647|\u0633\u0627\u0639\u062a|um)\s*))?(?<![\d.,:/\-])(?P<h>\d{{1,2}})"
    rf"(?:\s*(?P<unit>uhr|heures?|h|o'?clock|[点點時时])\s*(?P<m1>[0-5]\d(?!\d)|半)?分?|[:.](?P<m2>[0-5]\d)(?!\d|[.]\d)(?:\s*(?:uhr|h)(?!\w))?)?"
    rf"(?:\s*(?P<after>{_PM}|{_AM})(?!\w))?(?![\d/]|\s*(?:小时|小時|時間|stunden|hours|heures de|horas de|ore di))")
_NOON = re.compile(r"(?<!\w)(?:(?P<noon>noon|midi|mediodia|mezzogiorno)|(?P<night>midnight|mitternacht|minuit|medianoche|mezzanotte))(?!\w)")
_NUMBERS = {w: n for words in (
    "one two three four five six seven eight nine ten eleven twelve", "eins zwei drei vier funf sechs sieben acht neun zehn elf zwolf",
    "une deux trois quatre cinq six sept huit neuf dix onze douze", "una dos tres cuatro cinco seis siete ocho nueve diez once doce",
    "una due tre quattro cinque sei sette otto nove dieci undici dodici", "bir iki uc dort bes alti yedi sekiz dokuz on onbir oniki") for n, w in enumerate(words.split(), 1)}
_NUMBERS["ein"] = 1
_SPOKEN = re.compile(rf"(?<!\w)(?:(?P<lead>(?:saat|alle|las?|at)\s+)(?P<a>{'|'.join(_NUMBERS)})|(?P<b>{'|'.join(_NUMBERS)})(?=\s*(?:uhr|heures?|o'?clock|[ap]\.?m)(?!\w)))(?!\w)")
_HAN = {c: n for n, c in enumerate("一二三四五六七八九十", 1)}
_HAN["两"] = 2
_HAN_HOUR = re.compile(r"(十[一二]|[一二两三四五六七八九十])(?=[点點時时](?!间|間))")


# "and in Tokyo?": the whole message is a place or "here" with nothing but these words around it (_plain)
_LEAD = (r"and|but|so|then|ok(?:ay)?|also|now|what about|how about|what is it|"
         r"und|aber|dann|jetzt|was ist mit|wie ist (?:es|das)|wie sieht es|et|mais|alors|maintenant|qu'en est-il|"
         r"y|pero|entonces|ahora|que tal|e|ed|ma|allora|adesso|invece|peki|ya|ve|simdi|"
         r"\u0648|\u0641|\u0637\u06cc\u0628|\u0648?\u0645\u0627\u0630\u0627 \u0639\u0646|\u0648?\u0627\u0644\u0627\u0646|\u067e\u0633|\u062e\u0628|\u062e\u0648\u0628|\u0627\u06a9\u0646\u0648\u0646")
_PREPOSITION = (r"in|at|for|im|fur|auf|bei|a|en|au|aux|pour|de|du|des|para|ad|al|alla|ai|agli|negli|nel|nella|nei|per|di|"
                r"[\u0648\u0641]?\u0641\u06cc|\u0648?\u062f\u0631|\u062a\u0648|\u062a\u0648\u06cc|\u0628\u0631\u0627\u06cc|\u0648?\u0628|\u0639\u0646")
_ARTICLE = r"the|der|die|das|den|dem|le|la|les|el|los|las|il|lo|gli|i"
_TAIL = (r"(?:right )?now|then|there|jetzt|gerade|dann|dort|aus|maintenant|alors|la-bas|ahora|entonces|alli|ora|adesso|invece|simdi|"
         r"su an(?:da)?|orada|peki|ne|nasil|ise|icin|\u0627\u0644\u0627\u0646|\u0627\u06a9\u0646\u0648\u0646|\u0647\u0646\u0627\u06a9|\u0686\u06cc|\u0686\u0647|\u0686\u0637\u0648\u0631|\u0686\u0637\u0648\u0631\u0647|\u0647\u0645|\u0627\u0648\u0646\u062c\u0627|\u0627\u0646\u062c\u0627")
_WHERE = rf"(?:(?:{_PREPOSITION}) )?(?:(?:{_ARTICLE}) |[ld]')?[\x02\x03](?:'?n?[dt][ae]\b)?"
_FOLLOW_UP = re.compile(
    rf"[^\w\x02\x03]*(?:(?:{_LEAD})[ ,]+)*{_WHERE}(?:(?:,? (?:and|or|und|oder|et|ou|y|o|e|ve|\u0648|\u06cc\u0627|\u0627\u0648) |, ?){_WHERE})*(?:[ ,]+(?:{_TAIL}))*[^\w\x02\x03]*|"
    r"(?:那么|那|然后|可是|それでは|それじゃあ?|では|じゃあ?|でも|あと)*[、, ]*(?:在|现在|今)*[\x02\x03](?:(?:[、, ]|和|跟|と)+[\x02\x03])*"
    r"(?:现在|那边|那里|呢|怎么样|的话|の場合|は|では|だと|なら|今|どうですか|どう|ですか|でしょうか|[、, ])*[?.!。 ]*")


def _with_figures(text: str) -> str:
    text = _SPOKEN.sub(lambda m: (m.group("lead") or "") + str(_NUMBERS[m.group("a") or m.group("b")]), text)
    return _HAN_HOUR.sub(lambda m: str(10 + _HAN[m.group(1)[1]] if len(m.group(1)) == 2 else _HAN[m.group(1)]), text)


def _clock(text: str) -> Optional[Tuple[List[Tuple[int, int]], int, int]]:
    """(the times that may be meant, start, end) of the first time of day of the text; "3 o'clock" may be 03:00 or 15:00."""
    m = _NOON.search(text)
    if m:
        return [(12, 0) if m.group("noon") else (0, 0)], m.start(), m.end()
    for m in _CLOCK.finditer(text):
        part = m.group("before") or m.group("after")
        if not (m.group("unit") or m.group("m2") or part or m.group("word") and m.group("word").strip() not in ("l'", "le", "um")):
            continue  # a bare number
        h, minute = int(m.group("h")), {"半": 30, None: 0}.get(m.group("m1") or m.group("m2"), None)
        minute = int(m.group("m1") or m.group("m2")) if minute is None else minute
        if h > 24:
            continue
        h %= 24
        if part and h <= 12:
            late = re.fullmatch(_PM, part)
            h = (h % 12) + 12 if late and not (h == 12 and part in ("晚上", "夜", "\u0634\u0628", "abends", "abend")) else h % 12 if not late or h == 12 else h
            return [(h, minute)], m.start(), m.end()
        if 1 <= h <= 11 and not m.group("m2"):
            return [(h, minute), (h + 12, minute)], m.start(), m.end()
        return [(h, minute)], m.start(), m.end()
    return None


class Asked(NamedTuple):
    now: bool                                # what time it is
    difference: bool                         # how many hours lie between
    places: List[Tuple[Place, int]]          # (place, where it stands), without the country of a named city
    here: List[int]
    text: str                                # the question, places and "here" as one character each
    clock: Optional[tuple]
    message: str = ""                        # as it was written; for a follow-up the question it goes back to


def _marked(message: str) -> Tuple[str, List[Tuple[Place, int]]]:
    """The message in plain letters with one character for each place and "here", and the places with their position."""
    rule, by_name = _places()
    text = _with_figures(_plain(re.sub(r"(?<![\w.])US(?![\w.])", "\x04", re.sub(r"\b([Ii]n) (?:LA|L\.A\.)(?!\w)", r"\1 Los Angeles", message))))
    found = []

    def place(m):
        name = "usa" if m.group("us") else m.group("ar") or m.group(0)
        found.append(by_name[name])
        return PLACE
    text = re.sub(r"\s+", " ", _HERE.sub(HERE, rule.sub(place, text))).strip()
    at = [m.start() for m in re.finditer(PLACE, text)]
    places = [(p, i) for several, i in zip(found, at) for p in several]
    in_cities = {p.country for p, _ in places if p.city}
    return text, [(p, i) for p, i in places if p.city or p.country not in in_cities]


def is_short(message: str) -> bool:
    """Nothing but a place or "here": a question about the time only when one stands right before it."""
    return bool(message) and len(message) <= 80 and bool(_FOLLOW_UP.fullmatch(_marked(message)[0]))


def read(message: str, before: Sequence[str] = ()) -> Optional[Asked]:
    """What a question about the time in the world asks, None for every other message. before: what the user wrote before
    it in this chat, the oldest first; only a short follow-up looks at it."""
    if not message or len(message) > 600:
        return None
    text, places = _marked(message)
    now, difference = bool(_NOW.search(text)), bool(_DIFFERENCE.search(text)) and bool(places)
    here = [m.start() for m in re.finditer(HERE, text)]
    if now or difference:
        return Asked(now, difference, places[:MAX_PLACES], here, text, _clock(text), message)
    if not before or not is_short(message):
        return None
    earlier = next((m for m in reversed(before) if not is_short(m)), "")
    question = read(earlier)
    if not question:
        return None
    # the same question with the new places; the place whose clock shows the named time, or the first of two compared, stays
    source = _source(question) if question.clock else question.places[0][0] if question.difference and len(question.places) > 1 else None
    kept = [(p, i) for p, i in question.places if p == source][:1]
    start = len(question.text) + 200  # far from the named time, so that it stays the time of its own place
    places = kept + [(p, i + start) for p, i in places if p != source]
    return question._replace(places=places[:MAX_PLACES], here=question.here + [i + start for i in here], text=question.text + " " * 200 + text)


def asked(message: str, before: Sequence[str] = ()) -> bool:
    """The message asks for nothing but the time somewhere: no document is searched for it."""
    question = read(message, before)
    return bool(question) and len(re.findall(r"\w+", question.text)) <= 25 and not re.search(
        r"document|dokument|letter|brief|\bmail|lettre|carta|lettera|belge|mektup|termin|appointment|meeting|\u0646\u0627\u0645\u0647|\u0633\u0646\u062f|\u0631\u0633\u0627\u0644|\u0648\u062b\u06cc\u0642|文件|信件|書類|手紙|\.(?:pdf|txt|docx?)", question.text)


def known(message: str, before: Sequence[str] = ()) -> bool:
    """asked(), and every answer is in section(): the place is one of the list, so no web search is needed."""
    return asked(message, before) and bool(read(message, before).places)


# ---- the clock

def _at(moment: datetime, zone: Optional[tzinfo]) -> datetime:
    """A moment on the clocks of a zone; zone None: this PC."""
    return moment.astimezone(zone) if zone else moment.astimezone()


def _moments(day: date, hour: int, minute: int, zone: Optional[tzinfo]) -> List[datetime]:
    """The moments a clock there shows this time: one; none when the clocks jump over it, two when they are put back."""
    out = []
    for fold in (0, 1):
        wall = datetime(day.year, day.month, day.day, hour, minute, fold=fold)
        moment = (wall.replace(tzinfo=zone) if zone else wall.astimezone()).astimezone(timezone.utc)
        if _at(moment, zone).replace(tzinfo=None, fold=0) == wall.replace(fold=0) and moment not in out:
            out.append(moment)
    return out


def _next_change(moment: datetime, zone: Optional[tzinfo]) -> Optional[datetime]:
    """When the clocks there are changed next, within a year; None when they are not."""
    offset = _at(moment, zone).utcoffset()
    for days in range(1, 367):
        if _at(moment + timedelta(days=days), zone).utcoffset() != offset:
            low, high = moment + timedelta(days=days - 1), moment + timedelta(days=days)
            while high - low > timedelta(minutes=1):
                middle = low + (high - low) / 2
                low, high = (middle, high) if _at(middle, zone).utcoffset() == offset else (low, middle)
            return high
    return None


def _offset(d: datetime) -> str:
    minutes = round(d.utcoffset().total_seconds() / 60)
    hours, rest = divmod(abs(minutes), 60)
    return "UTC" + (f"{'+' if minutes > 0 else '-'}{hours}" + (f":{rest:02d}" if rest else "") if minutes else "+0")


def _apart(there: datetime, here: datetime, where: str = "here") -> str:
    minutes = round((there.utcoffset() - here.utcoffset()).total_seconds() / 60)
    if not minutes:
        return f"the same time as {where}"
    hours, rest = divmod(abs(minutes), 60)
    words = ([f"{hours} hour{'s' if hours != 1 else ''}"] if hours else []) + ([f"{rest} minutes"] if rest else [])
    return f"{' '.join(words)} {'ahead of' if minutes > 0 else 'behind'} {where}"


def _say(d: datetime, language: Optional[str]) -> str:
    from app.services import date_check
    return f"{d:%H:%M} on {date_check.say(d.date(), language)}"


def _day_word(there: datetime, here: datetime) -> str:
    days = (there.date() - here.date()).days
    return {0: "", 1: ", already the next day", -1: ", still the day before"}.get(days, "")


def _spread(places: List[Place], moment: datetime) -> List[Tuple[str, ZoneInfo]]:
    """(label, zone) for every place; a country with one time at this moment only once."""
    out = []
    for p in places:
        zones = [(label, ZoneInfo(z)) for label, z in p.zones]
        if len({_at(moment, z).utcoffset() for _, z in zones}) == 1:
            zones = zones[:1]
        for label, zone in zones:
            name = p.name if p.city or not label or label == p.name else f"{label} ({p.name})" if len(zones) > 1 else f"{p.name} ({label})"
            if (name, zone) not in out:
                out.append((name, zone))
    return out


def _source(question: Asked) -> Optional[Place]:
    """The place whose clock shows the time the question names; None: this PC. It stands nearest to it, in its clause."""
    _, start, end = question.clock
    best = (10 ** 6, None)
    for p, i in [(None, i) for i in question.here] + question.places:
        between = question.text[end:i] if i >= end else question.text[i + 1:start]
        distance = len(between) + 60 * len(re.findall("[,\u060c、;?\u061f]", between)) + 60 * bool(_NOW.search(between))
        if distance < best[0]:
            best = (distance, p)
    return best[1] if best[0] < 60 else None


HEAD = ("WORLD TIME (worked out by StarkLLM from the clock of this PC and the time zone data; \"here\" is this PC). Give these times, "
        "dates and differences exactly as they stand and never work one out yourself; you do have the time for this question:\n")
UNKNOWN = ("- The question names no place StarkLLM knows. If it asks about another place than here, say that you do not know the time there "
           "and ask for the country or a large city nearby; never guess.\n")


def section(message: str, language: Optional[str] = None, now: Optional[datetime] = None, here: Optional[tzinfo] = None,
            before: Sequence[str] = ()) -> str:
    """The lines for the prompt, "" when the message asks for no time. now: an aware datetime; here: the zone of the PC
    (both only for tests). Never raises."""
    try:
        question = read(message, before)
        return _lines(question, question.message, language, now or datetime.now(timezone.utc), here) if question else ""
    except Exception:  # a fact of its own may never cost the answer
        return ""


def _lines(question: Asked, message: str, language: Optional[str], now: datetime, here: Optional[tzinfo]) -> str:
    local = _at(now, here)
    places = [p for p, _ in question.places]
    spread = _spread(places, now)
    lines = [f"- here, now: {_say(local, language)} ({_offset(local)})."]
    changes = []
    for name, zone in spread:
        there = _at(now, zone)
        change = _next_change(now, zone)
        fixed = "" if change else "; no summer time, the clocks there are not changed"
        lines.append(f"- {name}, now: {_say(there, language)}{_day_word(there, local)} ({_offset(there)}{fixed}); {_apart(there, local)}.")
        if question.difference:
            changes += [c for c in (change, _next_change(now, here)) if c]
    if question.difference:
        if len(spread) > 1:
            (first, a), (second, b) = spread[:2]
            lines.append(f"- {second} is {_apart(_at(now, b), _at(now, a), first)}.")
        else:
            later = [(c, _apart(_at(c, spread[0][1]), _at(c, here))) for c in sorted(set(changes))]
            other = next(((c, d) for c, d in later if d != _apart(_at(now, spread[0][1]), local)), None)
            if other:
                from app.services import date_check
                lines.append(f"- After the clocks are changed on {date_check.say(_at(other[0], here).date(), language)}, {spread[0][0]} is {other[1]}.")
    if any(len(p.zones) > 1 and sum(p.name in n for n, _ in spread) > 1 for p in places):
        lines.append("- This country has several time zones: name the city with every time you give, or ask which city is meant.")
    if question.clock and (places or question.here):
        lines += _converted(question, message, language, now, here)
    if not places:
        lines.append(UNKNOWN.rstrip("\n"))
    return this_computer.named(HEAD) + "\n".join(lines) + "\n"


def _converted(question: Asked, message: str, language: Optional[str], now: datetime, here: Optional[tzinfo]) -> List[str]:
    """"When it is 3 pm here, what time is it in Tokyo": the time named in the question on the clocks of the other places."""
    from app.services import date_check
    source = _source(question)
    sources = _spread([source], now) if source else [("here", here)]
    rest = [p for p, _ in question.places if p != source]
    targets = _spread(rest, now) if rest else [("here", here)]
    if source and rest and question.here:
        targets.append(("here", here))
    lines = []
    for from_name, zone in sources:
        today = _at(now, zone).date()
        named = date_check._all_dates(normalize_digits(message), today)
        day = named[0][2][0] if named else today
        for hour, minute in question.clock[0]:
            moments = _moments(day, hour, minute, zone)
            if not moments:
                lines.append(f"- {hour:02d}:{minute:02d} does not exist {'' if from_name == 'here' else 'in '}{from_name} on {date_check.say(day, language)}: the clocks are put forward over it.")
            for moment in moments:
                said = _at(moment, zone)
                twice = f", {_offset(said)} (this time comes twice that night)" if len(moments) > 1 else ""
                lines.append(f"- When it is {_say(said, language)} {'' if from_name == 'here' else 'in '}{from_name}{twice}: " + "; ".join(
                    f"{name} {_say(_at(moment, z), language)}{_day_word(_at(moment, z), said)}" for name, z in targets) + ".")
    return lines


REMINDER = "The times for this question stand under WORLD TIME: copy the one that answers it, with its weekday and date, and work none out yourself."


def asked_in_chat(ct) -> bool:
    """asked() for a chat turn. Keeps in ct.world_before what the user wrote before a short follow-up."""
    ct.world_before = []
    if is_short(ct.req.message) and ct.req.chat_id:
        from app.db import models
        rows = [m for (m,) in ct.db.query(models.Message.content).filter(models.Message.chat_id == ct.chat_obj.id, models.Message.role == "user")
                .order_by(models.Message.created_at.desc(), models.Message.id.desc()).limit(12).all()][::-1]
        # the message being answered is the last one of its wording
        ct.world_before = rows[:next((i for i in range(len(rows) - 1, -1, -1) if rows[i] == ct.req.message), len(rows))]
    return asked(ct.req.message, ct.world_before)


def known_in_chat(ct) -> bool:
    """known() for a chat turn, a short follow-up too."""
    return asked_in_chat(ct) and known(ct.req.message, ct.world_before)


def for_chat(ct) -> str:
    """The part for the prompt of a chat turn (api/chat.py); kept in ct.world_time, since an answer may quote it."""
    from app.services.chat_pipeline.answer_text import answer_language_code
    ct.world_time = "" if ct.tool_result_turn else section(ct.req.message, answer_language_code(ct.req.message, ct.req.language),
                                                           before=getattr(ct, "world_before", ()))
    return ct.world_time
