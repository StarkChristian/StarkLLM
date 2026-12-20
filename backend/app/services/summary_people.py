"""People of the user in a chat's summary: "I have the binoculars from my grandfather Anton".

A name that stands in one short sentence is the first thing a small model leaves out (qwen3:14b lost the grandfather's
name in every summary of a long chat, in both versions measured). Who is who stays true for the whole chat, so the
program keeps such a sentence itself: the user's own words, never a name it worked out. Ten languages; Arabic and Persian
escaped. No model call."""
import re

from app.services import chat_values as cv
from app.services import summary_sections as sec

MAX_LINES, MAX_CHARS = 8, 240
_QUESTION = re.compile("[?\uff1f\u061f]")
_SENTENCES = re.compile("(?<=[.!?\u061f\u06d4])\\s+|(?<=[\u3002\uff01\uff1f])|\\n+")
_MR = r"(?:Mrs?\.?|Ms\.?|Dr\.?|Herrn?|Frau|M\.|Mme|Sra?\.?|Sig\.?(?:ra)?)"
_NAME = rf"[,:]?\s+(?:{_MR}\s+)?(?-i:([^\W\d_a-z][^\W\d_]+))"
# the user's own people: "my ...", with the words for family, friends, neighbours and work
_EN = (r"grand(?:father|mother|pa|ma|dad|son|daughter)|mother|mum|mom|father|dad|sister|brother|niece|nephew|cousin|(?:girl|boy)?friend|"
       r"neighbou?r|boss|manager|colleague|coworker|wife|husband|partner|son|daughter|aunt|uncle|doctor|lawyer|landlord|landlady|fianc\u00e9e?")
_DE = (r"(?:ur)?gro\u00df(?:vater|mutter)s?|opas?|omas?|enkel(?:in|s)?|mutter|mama|vaters?|papas?|(?:schwieger|stief)\w+|schwester|bruders?|nichte|neffen?|"
       r"cousine?s?|freund(?:in|s|es)?|nachbar(?:in|n|s)?|chef(?:in|s)?|kolleg(?:e|en|in)|frau|mann(?:es)?|partner(?:in|s)?|sohn(?:es)?|"
       r"tochter|tante|onkels?|arzt|\u00e4rztin|anwalt|anw\u00e4ltin|vermieter(?:in|s)?|verlobten?")
_FR = (r"grand-?(?:p\u00e8re|m\u00e8re)|petite?-(?:fils|fille)|m\u00e8re|maman|p\u00e8re|papa|s\u0153ur|soeur|fr\u00e8re|ni\u00e8ce|neveu|cousine?|amie?|copine?|"
       r"voisine?|chef(?:fe)?|patronn?e?|coll\u00e8gue|femme|mari|\u00e9pou(?:x|se)|compagn(?:on|e)|fils|fille|tante|oncle|m\u00e9decin|avocate?|propri\u00e9taire")
_ES = (r"abuel[oa]|niet[oa]|madre|mam\u00e1|padre|pap\u00e1|herman[oa]|sobrin[oa]|prim[oa]|amig[oa]|novi[oa]|vecin[oa]|jef[ea]|compa\u00f1er[oa]|colega|"
       r"espos[oa]|mujer|marido|pareja|hij[oa]|t\u00edo|t\u00eda|m\u00e9dic[oa]|abogad[oa]|caser[oa]")
_IT = (r"nonn[oa]|nipote|madre|mamma|padre|pap\u00e0|sorella|fratello|cugin[oa]|amic[oa]|fidanzat[oa]|ragazz[oa]|vicin[oa]|capo|collega|moglie|marito|"
       r"compagn[oa]|figli[oa]|zi[oa]|medico|avvocat[oa]|padron[ea] di casa")
_TR = (r"(?:b\u00fcy\u00fck)?babam|dedem|b\u00fcy\u00fckannem|anneannem|babaannem|ninem|annem|karde\u015fim|ablam|a\u011fabeyim|abim|ye\u011fenim|kuzenim|arkada\u015f\u0131m|"
       r"kom\u015fum|patronum|m\u00fcd\u00fcr\u00fcm|e\u015fim|kar\u0131m|kocam|o\u011flum|k\u0131z\u0131m|torunum|teyzem|halam|amcam|day\u0131m|doktorum|avukat\u0131m|ni\u015fanl\u0131m")
_LATIN = re.compile(rf"\b(?:(?:my|our)\s+(?:\w+\s+)?(?:{_EN})|(?:mein|unser)(?:e[mnrs]?)?\s+(?:\w+\s+)?(?:{_DE})|(?:mon|ma|mes|notre)\s+(?:{_FR})|"
                    rf"(?:mis?|nuestr[oa])\s+(?:{_ES})|(?:mi[oa]|nostr[oa])\s+(?:{_IT})|(?:{_TR})){_NAME}", re.IGNORECASE)
_FA_PEOPLE = (
    "\u067e\u062f\u0631\u0628\u0632\u0631\u06af|\u0645\u0627\u062f\u0631\u0628\u0632\u0631\u06af|"
    "\u067e\u062f\u0631|\u0645\u0627\u062f\u0631|"
    "\u0628\u0631\u0627\u062f\u0631\u0632\u0627\u062f\u0647|"
    "\u062e\u0648\u0627\u0647\u0631\u0632\u0627\u062f\u0647|\u0628\u0631\u0627\u062f\u0631|"
    "\u062e\u0648\u0627\u0647\u0631|\u0647\u0645\u0633\u0631|\u0634\u0648\u0647\u0631|"
    "\u062e\u0627\u0646\u0645|\u0632\u0646|\u067e\u0633\u0631\u0639\u0645\u0648|"
    "\u062f\u062e\u062a\u0631\u0639\u0645\u0648|\u067e\u0633\u0631\u062e\u0627\u0644\u0647|"
    "\u062f\u062e\u062a\u0631\u062e\u0627\u0644\u0647|\u067e\u0633\u0631\u062f\u0627\u06cc\u06cc|"
    "\u062f\u062e\u062a\u0631\u062f\u0627\u06cc\u06cc|\u067e\u0633\u0631|\u062f\u062e\u062a\u0631|"
    "\u0646\u0648\u0647|\u0639\u0645\u0648|\u062f\u0627\u06cc\u06cc|\u062e\u0627\u0644\u0647|"
    "\u0639\u0645\u0647|\u062f\u0648\u0633\u062a|\u0631\u0641\u06cc\u0642|"
    "\u0647\u0645\u0633\u0627\u06cc\u0647|\u0631\u0626\u06cc\u0633|\u0647\u0645\u06a9\u0627\u0631|"
    "\u0646\u0627\u0645\u0632\u062f|\u0648\u06a9\u06cc\u0644|\u062f\u06a9\u062a\u0631|"
    "\u067e\u0632\u0634\u06a9")
_FA_NOT = (
    "\u0645\u0627\u0647\u06cc|\u0647\u0631|\u06a9\u0647|\u0628\u0631\u0627\u06cc|\u0631\u0627|"
    "\u0686\u0647|\u0627\u0632|\u062f\u0631|\u0628\u0627|\u0628\u0647|\u0648|\u06cc\u0627|"
    "\u0628\u062f\u0648\u0646|\u0645\u06cc|\u0646\u0645\u06cc|\u0647\u0645|\u0627\u0633\u062a|"
    "\u0647\u0633\u062a|\u0646\u06cc\u0633\u062a|\u0628\u0648\u062f|\u062f\u0627\u0631\u062f|"
    "\u0646\u062f\u0627\u0631\u062f|\u0627\u0645\u0631\u0648\u0632|\u0641\u0631\u062f\u0627|"
    "\u062f\u06cc\u0631\u0648\u0632|\u062e\u06cc\u0644\u06cc|\u0647\u06cc\u0686|\u0686\u0646\u062f|"
    "\u0686\u0637\u0648\u0631|\u0648\u0642\u062a\u06cc|\u0627\u06af\u0631|\u0648\u0644\u06cc|"
    "\u0627\u0645\u0627|\u0627\u06cc\u0646|\u0622\u0646|\u0631\u0648\u0632|\u0647\u0641\u062a\u0647|"
    "\u0633\u0627\u0644|\u0645\u0631\u0627\u0642\u0628\u062a|\u0647\u0633\u062a\u0645|"
    "\u0647\u0633\u062a\u06cc\u0645|\u06af\u0641\u062a|\u06af\u0641\u062a\u0647|"
    "\u062d\u062f\u0648\u062f|\u0641\u0642\u0637|\u0644\u0637\u0641\u0627|"
    "\u0644\u0637\u0641\u0627\u064b|\u0628\u0639\u062f|\u0642\u0628\u0644|\u0647\u0646\u0648\u0632|"
    "\u0647\u0645\u06cc\u0634\u0647|\u062f\u06cc\u06af\u0631|\u062e\u0648\u062f\u0634|"
    "\u0628\u06cc\u0645\u0627\u0631|\u0645\u0631\u06cc\u0636")
_FA = re.compile("(?<!\\w)(?:" + _FA_PEOPLE + ")(?:\u200c?\u06cc)?\u200c?\u0645(?:\u200c?\u0627\u0646)?[\u060c,]?\\s+(?!(?:" + _FA_NOT + ")(?!\\w))([^\\W\\d_]{2,})(?=\\s+\\S)")   # a verb stands last
_AR_PEOPLE = (
    "\u062c\u062f\u064a|\u062c\u062f\u062a\u064a|\u0648\u0627\u0644\u062f\u064a|"
    "\u0648\u0627\u0644\u062f\u062a\u064a|\u0623\u0628\u064a|\u0623\u0645\u064a|\u0623\u062e\u064a|"
    "\u0623\u062e\u062a\u064a|\u0632\u0648\u062c\u064a|\u0632\u0648\u062c\u062a\u064a|"
    "\u0627\u0628\u0646\u064a|\u0627\u0628\u0646\u062a\u064a|\u0639\u0645\u064a|"
    "\u0639\u0645\u062a\u064a|\u062e\u0627\u0644\u064a|\u062e\u0627\u0644\u062a\u064a|"
    "\u0635\u062f\u064a\u0642\u064a|\u0635\u062f\u064a\u0642\u062a\u064a|\u062c\u0627\u0631\u064a|"
    "\u062c\u0627\u0631\u062a\u064a|\u0632\u0645\u064a\u0644\u064a|"
    "\u0632\u0645\u064a\u0644\u062a\u064a|\u0645\u062f\u064a\u0631\u064a|"
    "\u0645\u062f\u064a\u0631\u062a\u064a|\u062e\u0637\u064a\u0628\u064a|"
    "\u062e\u0637\u064a\u0628\u062a\u064a|\u062d\u0641\u064a\u062f\u064a|"
    "\u062d\u0641\u064a\u062f\u062a\u064a")
_AR_NOT = (
    "\u0641\u064a|\u0645\u0646|\u0639\u0644\u0649|\u0625\u0644\u0649|\u0627\u0644\u0649|\u0639\u0646|"
    "\u0645\u0639|\u0623\u0646|\u0627\u0646|\u0643\u0644|\u0647\u0648|\u0647\u064a|\u0644\u0627|"
    "\u0644\u0645|\u0644\u0646|\u0642\u062f|\u0643\u0627\u0646|\u0643\u0627\u0646\u062a|"
    "\u064a\u0648\u0645|\u0645\u0646\u0630|\u0628\u0639\u062f|\u0642\u0628\u0644|"
    "\u0627\u0644\u0630\u064a|\u0627\u0644\u062a\u064a|\u0647\u0630\u0627|\u0647\u0630\u0647|"
    "\u0644\u064a\u0633|\u064a\u0639\u0645\u0644|\u062a\u0639\u0645\u0644|\u064a\u0631\u064a\u062f|"
    "\u062a\u0631\u064a\u062f|\u0634\u0647\u0631\u064a\u0627|\u0634\u0647\u0631\u064a\u0627\u064b|"
    "\u0627\u0644\u064a\u0648\u0645|\u063a\u062f\u0627|\u063a\u062f\u0627\u064b|\u0623\u0645\u0633|"
    "\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b|\u0623\u064a\u0636\u0627|"
    "\u0623\u064a\u0636\u0627\u064b|\u0642\u0627\u0644|\u0642\u0627\u0644\u062a")
_AR = re.compile("(?<!\\w)[\u0648\u0644\u0628]?(?:" + _AR_PEOPLE + ")[\u060c,]?\\s+(?!(?:" + _AR_NOT + ")(?!\\w))([^\\W\\d_]{2,})")
_ZH = re.compile("\u6211\u7684?(?:\u7237\u7237|\u5976\u5976|\u5916\u516c|\u5916\u5a46|\u59e5\u7237|\u59e5\u59e5|\u7238\u7238|\u5988\u5988|\u7236\u4eb2|\u6bcd\u4eb2|\u54e5\u54e5|\u5f1f\u5f1f|\u59d0\u59d0|\u59b9\u59b9|\u4e08\u592b|\u59bb\u5b50|\u8001\u516c|\u8001\u5a46|"
                 "\u513f\u5b50|\u5973\u513f|\u4f84\u5b50|\u4f84\u5973|\u5916\u7525|\u5916\u7525\u5973|\u53d4\u53d4|\u963f\u59e8|\u59d1\u59d1|\u670b\u53cb|\u90bb\u5c45|\u8001\u677f|\u540c\u4e8b)(?:\u53eb|\uff0c|,)([\u4e00-\u9fff]{2,3})")
_JA = re.compile("(?:\u7956\u7236|\u7956\u6bcd|\u7236|\u6bcd|\u5144|\u5f1f|\u59c9|\u59b9|\u592b|\u59bb|\u606f\u5b50|\u5a18|\u7525|\u59ea|\u53d4\u7236|\u53d4\u6bcd|\u4f2f\u7236|\u4f2f\u6bcd|\u53cb\u4eba|\u53cb\u9054|\u96a3\u4eba|\u4e0a\u53f8|\u540c\u50da|\u3044\u3068\u3053)\u306e"
                 "([\u4e00-\u9fff]{1,3}|[\u3040-\u309f]{2,4}|[\u30a0-\u30ff]{2,8})(?=[\u306f\u304c\u3068\u3092\u306b\u3082\u306e\u304b\u3001\uff08])")


def _found(sentence: str) -> list:
    return [m for rx in (_LATIN, _FA, _AR, _ZH, _JA) for m in rx.finditer(sentence)]


def names(sentence: str) -> list:
    """The names of the user's own people in a sentence, as the user wrote them."""
    return [m.group(1) for m in _found(sentence)]


def _told(turns: list) -> list:
    """What the user wrote, without pasted letters: their "my brother" is somebody else's."""
    out = []
    for t in turns:
        if t.user and not t.scam:
            pasted = {" ".join(p.split()) for p in t.pasted}
            out += [ln for ln in t.text.splitlines() if " ".join(ln.split()) not in pasted]
    return out


def keep(sections: dict, old: dict, turns: list, replaced: list = ()) -> int:
    """The user's sentence about a person of theirs comes back when the summary no longer has the name; only "my husband
    Elias" when the user replaced a figure of the sentence since (replaced: those figures)."""
    from app.services.memory_service import addresses_ai
    text, added = "\n".join(ln for lines in sections.values() for ln in lines), 0
    for source in (old.get(sec.FACTS) or []) + _told(turns):
        for sentence in _SENTENCES.split(source):
            sentence = " ".join(sentence.split())
            if added >= MAX_LINES or len(sentence) > MAX_CHARS or _QUESTION.search(sentence) or addresses_ai(sentence):
                continue
            new = [m for m in _found(sentence) if m.group(1).lower() not in text.lower()]
            if not new:
                continue
            whole = not any(cv.find(v, list(replaced)) for v in cv.values(sentence))
            for line in [sentence] if whole else [m.group(0).strip(" ,") for m in new]:
                sections.setdefault(sec.FACTS, []).append(line)
                text, added = f"{text}\n{line}", added + 1
    return added
