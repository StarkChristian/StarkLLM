"""The lasting rules of the user in a chat's running summary (summary_check.py calls keep()): "always answer in German",
"never mention her divorce", "no question at the end of your answers".

A model that writes the summary anew leaves such a line out at times, or writes another one in its place, and then the
rule is gone for the rest of the chat. Two rules against it, for the ten languages of the app:

- a rule the user gives in the messages folded now stands among the standing instructions, in the user's own words;
- a lasting rule of the summary before stays until the user takes it back: "you may ask questions again", "forget the rule
  about the discount", or a newer rule about the same thing. A wish for a language ends by summary_tidy.py.

What only holds for one text ("shorten it to 300 words") is no lasting rule. Arabic and Persian escaped."""
import re
from typing import List

from app.services import summary_sections as sec

MAX_RULES = 12
SAME = 0.6                 # the share of the words two lines about the same wish have in common

_ALWAYS = re.compile(
    r"\b(?:always|every time|each time|immer|jedes ?mal|toujours|\u00e0 chaque fois|siempre|cada vez|sempre|ogni volta|her zaman|daima|her seferinde)\b"
    r"|\u603b\u662f|\u59cb\u7ec8|\u4e00\u76f4\u7528|\u6bcf\u6b21|\u3044\u3064\u3082|\u5e38\u306b|\u6bce\u56de"
    r"|\u062f\u0627\u0626\u0645\u0627|\u0641\u064a \u0643\u0644 \u0645\u0631\u0629|\u0647\u0645\u06cc\u0634\u0647|\u0647\u0631 \u0628\u0627\u0631", re.IGNORECASE)
_FROM_NOW = re.compile(
    r"\b(?:from now on|from here on|in future|going forward|ab jetzt|ab sofort|k\u00fcnftig|in zukunft|von nun an|d\u00e9sormais|dor\u00e9navant|\u00e0 partir de maintenant|\u00e0 l'avenir"
    r"|a partir de ahora|de ahora en adelante|d'ora in poi|da ora in poi|da adesso in poi|in futuro|bundan sonra|art\u0131k|bundan b\u00f6yle)\b"
    r"|\u4ece\u73b0\u5728|\u4ece\u4eca\u4ee5\u540e|\u4ee5\u540e|\u4eca\u540e|\u3053\u308c\u304b\u3089|\u4eca\u5f8c|\u4ee5\u964d"
    r"|\u0645\u0646 \u0627\u0644\u0622\u0646|\u0628\u0639\u062f \u0627\u0644\u0622\u0646|\u0627\u0632 \u0627\u06cc\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u062d\u0627\u0644\u0627 \u0628\u0647 \u0628\u0639\u062f", re.IGNORECASE)
# "at the end of every answer", "in your answers": how the assistant is to answer
_ANSWERS = re.compile(
    r"\b(?:(?:every|each|all|your)(?: of your)? (?:answers?|repl(?:y|ies)|responses?|messages?)|(?:jede[rnms]?|alle[rn]?|deine[rn]?|ihre[rn]?) (?:antwort(?:en)?|nachricht(?:en)?)"
    r"|(?:chaque|toutes (?:tes|vos)|tes|vos) (?:r\u00e9ponses?|messages?)|(?:cada|todas (?:tus|sus)|tus|sus) (?:respuestas?|mensajes?)"
    r"|(?:ogni|tutte le (?:tue|sue)|tue|sue) (?:rispost[ae]|messagg\w+)|her (?:cevab|yan\u0131t|mesaj)\w*|(?:cevaplar|yan\u0131tlar)\u0131n\w*)\b"
    r"|\u6bcf(?:\u4e2a|\u6b21|\u6761)(?:\u7684)?(?:\u56de\u7b54|\u56de\u590d|\u7b54\u6848)|\u4f60\u7684\u56de\u7b54|(?:\u6bce\u56de|\u3059\u3079\u3066|\u5168\u3066)\u306e(?:\u56de\u7b54|\u8fd4\u4e8b|\u7b54\u3048)|\u56de\u7b54\u306e(?:\u6700\u5f8c|\u305f\u3073)"
    r"|(?:\u0643\u0644|\u062c\u0645\u064a\u0639) (?:\u0627\u0644)?(?:\u0625\u062c\u0627\u0628|\u0631\u062f)\w*|\u0625\u062c\u0627\u0628\u0627\u062a\u0643|\u0631\u062f\u0648\u062f\u0643"
    r"|\u0647\u0631 (?:\u062c\u0648\u0627\u0628|\u067e\u0627\u0633\u062e)|\u062c\u0648\u0627\u0628\u200c?\u0647\u0627\u06cc\u062a|\u067e\u0627\u0633\u062e\u200c?\u0647\u0627\u06cc\u062a", re.IGNORECASE)
# spoken to the assistant: "please", or an order at the beginning; "I always pay by card" is none
_TO_YOU = re.compile(
    r"\b(?:please|bitte|s'il te pla\u00eet|s'il vous pla\u00eet|stp|svp|por favor|per favore|l\u00fctfen)\b|\u8bf7|\u304f\u3060\u3055\u3044|\u3066\u307b\u3057\u3044|\u3066\u306d|\u0644\u0637\u0641\u0627|\u0645\u0646 \u0641\u0636\u0644\u0643"
    r"|(?:^|[:\uff1a,] ?)(?:(?:always|from now on,?|in future,?|immer|ab jetzt|ab sofort|toujours|d\u00e9sormais,?|siempre|sempre|her zaman|bundan sonra)\s+)*"
    r"(?:answer|reply|respond|write|use|call|address|explain|keep|give|speak|end|start|don't|do not"
    r"|antworte\w*|schreib\w*|verwende\w*|nenn\w*|erkl\u00e4r\w*|gib|halte|sprich|sprechen sie|duz\w*|siez\w*"
    r"|r\u00e9pond\w*|\u00e9cri[st]\w*|utilise\w*|explique\w*|appelle\w*|parle\w*|donne\w*"
    r"|responde\w*|contesta\w*|escrib\w+|usa|utiliza|explica\w*|ll\u00e1mame|habla\w*|rispond\w+|scriv\w+|spiega\w*|chiamami|parla\w*"
    r"|(?:\w+ ){0,5}\w*(?:yan\u0131tla|cevapla|cevap ver|yan\u0131t ver|yaz|kullan|a\u00e7\u0131kla))\b"
    r"|(?:\u56de\u7b54|\u56de\u590d|\u7528|\u5199|\u53eb)(?=.{1,20})|\u0623\u062c\u0628|\u0627\u062c\u0628|\u0627\u0643\u062a\u0628|\u0627\u0633\u062a\u062e\u062f\u0645|\u0627\u0634\u0631\u062d"
    r"|(?:\u062c\u0648\u0627\u0628|\u067e\u0627\u0633\u062e) (?:\u0628\u062f\u0647|\u0628\u062f\u0647\u06cc\u062f)|\u0628\u0646\u0648\u06cc\u0633|\u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u06a9\u0646|\u062a\u0648\u0636\u06cc\u062d \u0628\u062f\u0647|\u0646\u06a9\u0646(?!\w)", re.IGNORECASE)
_DISLIKES = re.compile(
    r"\b(?:don't|do not|not|no|without|stop|nicht|kein\w*|ohne|pas|sans|arr\u00eate|sin|non|senza|basta|istem\w*|sevm\w*|\w+ma(?:y\u0131n)?|\w+me(?:yin)?)\b"
    r"|\u4e0d\u8981|\u522b|\u4e0d\u559c\u6b22|\u3057\u306a\u3044\u3067|\u3084\u3081\u3066|\u5acc\u3044|\u0644\u0627 |\u0628\u062f\u0648\u0646|\u0646\u06a9\u0646|\u0646\u067e\u0631\u0633|\u0646\u0645\u06cc\u200c?\u0622\u06cc\u062f|\u0646\u062f\u0627\u0631\u0645", re.IGNORECASE)
# what takes a rule back
_LIFTS = re.compile(
    r"\b(?:no longer (?:needed|necessary|applies|valid|matters|secret)|again|you (?:may|can)|forget|drop|cancel|never mind|doesn't apply|is over"
    r"|nicht mehr (?:n\u00f6tig|g\u00fcltig|wichtig|geheim)|gilt nicht|wieder|du darfst|sie d\u00fcrfen|vergiss|vergessen sie|hebe?n? \w+ auf"
    r"|n'est plus|de nouveau|\u00e0 nouveau|tu peux|vous pouvez|oublie\w*|annule\w*|ya no (?:es|hace|vale|importa)|de nuevo|otra vez|puedes|olvida\w*|anula\w*"
    r"|non (?:\u00e8|serve|vale) pi\u00f9|di nuovo|puoi|dimentica\w*|annulla\w*|art\u0131k gerek\w*|ge\u00e7erli de\u011fil|gerek yok|tekrar|yeniden|yapabilirsin|unut|unutun|iptal)\b"
    r"|\u4e0d\u518d(?:\u9700\u8981|\u6709\u6548|\u91cd\u8981)|\u4f60\u53ef\u4ee5|\u53ef\u4ee5\u518d|\u5fd8\u6389|\u4e0d\u7528\u518d|\u53d6\u6d88|\u3082\u3046(?:\u3044\u3044|\u4e0d\u8981|\u5fc5\u8981)|\u3066\u3082\u3044\u3044|\u5fd8\u308c\u3066|\u53d6\u308a\u6d88"
    r"|(?<!\w)(?:\u0644\u0645 \u064a\u0639\u062f|\u0644\u0645 \u062a\u0639\u062f|\u0645\u0646 \u062c\u062f\u064a\u062f|\u064a\u0645\u0643\u0646\u0643|\u0627\u0646\u0633|\u0623\u0644\u063a"
    r"|\u062f\u06cc\u06af\u0631 (?:\u0644\u0627\u0632\u0645|\u0645\u0647\u0645)|\u0644\u0627\u0632\u0645 \u0646\u06cc\u0633\u062a|\u062f\u0648\u0628\u0627\u0631\u0647|\u0645\u06cc\u200c?\u062a\u0648\u0627\u0646\u06cc|\u0641\u0631\u0627\u0645\u0648\u0634 \u06a9\u0646|\u0644\u063a\u0648)", re.IGNORECASE)
# "please always think of that": the sentence before says of what
_POINTS_BACK = re.compile(
    r"\b(?:that|this|it|so|these|those|das|dies\w*|daran|darauf|davon|es|so|cela|\u00e7a|ceci|ainsi|y|en|eso|esto|ello|as\u00ed|ci\u00f2|questo|quello|cos\u00ec|ne|bunu|\u015funu|onu|buna|b\u00f6yle)\b"
    r"|\u8fd9|\u90a3|\u3053\u308c|\u305d\u308c|\u305d\u306e|\u0630\u0644\u0643|\u0647\u0630\u0627|(?<!\w)(?:\u0627\u06cc\u0646|\u0622\u0646|\u0647\u0645\u06cc\u0646)(?!\w)", re.IGNORECASE)

# a letter, a mail or another person says it, or the user asks what it means: no rule of the user
_PAPER = (
    r"(?:\b(?:letter|e-?mails?|mail|sms|text message|message|note|notice|contract|lease|form|website|web page|brief|nachricht"
    r"|schreiben|vertrag|zettel|webseite|formular|lettre|courrier|message|contrat|carta|correo|mensaje|contrato|lettera|messaggio"
    r"|contratto|mektup\w*|e-?posta\w*|mesaj\w*|s\u00f6zle\u015fme\w*)\b"
    r"|\u4fe1|\u90ae\u4ef6|\u77ed\u4fe1|\u6d88\u606f|\u5408\u540c|\u901a\u77e5|\u624b\u7d19|\u30e1\u30fc\u30eb"
    r"|\u30e1\u30c3\u30bb\u30fc\u30b8|\u5951\u7d04\u66f8|\u0627\u0644\u0631\u0633\u0627\u0644\u0629|\u0631\u0633\u0627\u0644\u0629"
    r"|\u0627\u0644\u062e\u0637\u0627\u0628|\u0627\u0644\u0628\u0631\u064a\u062f|\u0627\u0644\u0625\u064a\u0645\u064a\u0644"
    r"|\u0627\u0644\u0639\u0642\u062f|\u0646\u0627\u0645\u0647|\u0627\u06cc\u0645\u06cc\u0644|\u067e\u06cc\u0627\u0645\u06a9"
    r"|\u067e\u06cc\u0627\u0645|\u0642\u0631\u0627\u0631\u062f\u0627\u062f)")
_STATES = (
    r"(?:\b(?:says|said|reads|states|stated|asks|tells|writes|wrote|demands|written|sagt|steht|schreibt|schrieb|hei\u00dft|verlangt"
    r"|fordert|bittet|dit|\u00e9crit|demande|indique|dice|pone|pide|escribe|scrive|chiede|scritto|diyor|yaz\u0131yor|istiyor|diyorlar)\b"
    r"|\u8bf4|\u5199|\u8981\u6c42|\u79f0|\u66f8|\u8a00\u3063\u3066|\u3068\u3042\u308a|\u6c42\u3081|\u062a\u0642\u0648\u0644"
    r"|\u064a\u0642\u0648\u0644|\u0645\u0643\u062a\u0648\u0628|\u062a\u0637\u0644\u0628|\u064a\u0637\u0644\u0628"
    r"|\u0645\u06cc\u200c\u06af\u0648\u06cc\u062f|\u0645\u06cc \u06af\u0648\u06cc\u062f|\u0646\u0648\u0634\u062a\u0647"
    r"|\u06af\u0641\u062a\u0647|\u062e\u0648\u0627\u0633\u062a\u0647|\u0645\u06cc\u200c\u0646\u0648\u06cc\u0633\u062f)")
_QUOTED = re.compile(
    rf"{_PAPER}[^.!?\n]{{0,40}}{_STATES}|{_STATES}[^.!?\n]{{0,25}}{_PAPER}"
    r"|\b(?!(?:I|ich|je|yo|io)\b)\w+ (?:says|said|writes|wrote|told me|sagt|sagte|schreibt|schrieb|a dit|dit|\u00e9crit|dice|dijo|escribe|scrive|diyor|dedi)\b[^.!?\n]{0,25}[:\uff1a\"\u201c\u201e\u00ab]"
    r"|(?<!\u6211)(?:\u8bf4|\u5199\u9053)[:\uff1a]|(?:\u06af\u0641\u062a|\u0646\u0648\u0634\u062a|\u0642\u0627\u0644|\u0643\u062a\u0628)[^.\n]{0,10}[:\uff1a]", re.IGNORECASE)
_MEANS = re.compile(
    r"(?:\b(?:what does (?:that|this|it) mean|what do they mean|is (?:that|this|it) (?:a )?(?:scam|fraud|legit|normal|allowed|legal)"
    r"|do i have to|was (?:bedeutet|hei\u00dft|meint|soll) das|ist das (?:betrug|normal|erlaubt|echt)|muss ich das"
    r"|qu'est-ce que (?:\u00e7a|cela) veut dire|que (?:veut dire|signifie)|arnaque|qu\u00e9 (?:significa|quiere decir)|estafa|(?:cosa"
    r"|che) (?:significa|vuol dire)|truffa|ne demek|ne anlama|doland\u0131r\u0131c\u0131l\u0131k)\b"
    r"|\u4ec0\u4e48\u610f\u601d|\u9a97|\u3069\u3046\u3044\u3046\u610f\u5473|\u8a50\u6b3a"
    r"|\u0645\u0627\u0630\u0627 \u064a\u0639\u0646\u064a|\u0645\u0627 \u0645\u0639\u0646\u0649|\u0627\u062d\u062a\u064a\u0627\u0644"
    r"|\u06cc\u0639\u0646\u06cc \u0686\u0647|\u06cc\u0639\u0646\u06cc \u0686\u06cc"
    r"|\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc)", re.IGNORECASE)
# "answer in German again" repeats a rule; "you may ask questions again" ends one
_AGAIN = re.compile(r"again|wieder|de nouveau|\u00e0 nouveau|de nuevo|otra vez|di nuovo|tekrar|yeniden|\u0645\u0646 \u062c\u062f\u064a\u062f|\u062f\u0648\u0628\u0627\u0631\u0647", re.IGNORECASE)


def _check():
    from app.services import summary_check
    return summary_check


def lasting(piece: str) -> bool:
    """The sentence of the user is a rule for all answers to come."""
    sc = _check()
    if sc._QUESTION.search(piece):
        return False
    if sc._NEVER.search(piece) and sc._ORDER.search(piece):
        return True
    if _ANSWERS.search(piece) and (_DISLIKES.search(piece) or _TO_YOU.search(piece)):
        return True
    return bool((_ALWAYS.search(piece) or _FROM_NOW.search(piece)) and _TO_YOU.search(piece))


def _about(line: str) -> set:
    """The words of a rule without its "never" and "always": every such rule has them."""
    sc = _check()
    return sc._words(_FROM_NOW.sub(" ", _ALWAYS.sub(" ", sc._NEVER.sub(" ", line))))


def rules(text: str) -> List[str]:
    """The lasting rules in a message the user typed; never in a pasted letter."""
    from app.services.memory_service import addresses_ai
    sc, text = _check(), text.strip()
    if "\n" in text or len(text) > sc.MAX_WISH_MESSAGE or _QUOTED.search(text) or _MEANS.search(text):
        return []
    out, pieces = [], sc._pieces(text)
    for i, piece in enumerate(pieces):
        if not lasting(piece):
            continue
        # "She hates talk about her divorce. Never mention it": the sentence before says what
        never = sc._NEVER.search(piece) and sc._ORDER.search(piece)
        short = len(sc._words(sc._NEVER.sub(" ", piece))) <= 4 if never else _POINTS_BACK.search(piece)
        line = f"{pieces[i - 1]} {piece}" if i and short and not sc._QUESTION.search(pieces[i - 1]) else piece
        # "Never answer in German. Actually you may answer in German again."
        if not addresses_ai(line) and not _taken_back(line, pieces[i + 1:]):
            out.append(line)
    return out


def _there(line: str, lines: List[str], share: float = SAME) -> bool:
    words = _about(line)
    return any(len(words & _about(n)) >= share * len(words) for n in lines)


def _lifts(line: str, piece: str) -> bool:
    """The sentence ends the rule. "Again" alone does so only for a "never", and not with another "without" or "not"."""
    found = [m[0] for m in _LIFTS.finditer(piece)]
    if any(not _AGAIN.fullmatch(m) for m in found):
        return True
    return bool(found and (_check()._NEVER.search(line) or _DISLIKES.search(line)) and not _DISLIKES.search(piece) and not _check()._NEVER.search(piece))


def _taken_back(line: str, since: List[str]) -> bool:
    """A later message of the user ends the rule, or gives a newer one about the same thing."""
    sc, words = _check(), _about(line)
    for text in since:
        for piece in sc._pieces(text) if len(text) <= sc.MAX_WISH_MESSAGE and "\n" not in text.strip() else ():
            shared = len(words & _about(piece))
            # "explain the last one again, please" shares two small words with a rule and takes none back
            if shared >= max(min(2, len(words)), 0.4 * len(words)) and not sc._QUESTION.search(piece) and piece not in line and (_lifts(line, piece) or (lasting(piece) and shared >= 0.5 * len(words))):
                return True
    return False


def _since(line: str, told: List[str]) -> List[str]:
    """What the user wrote after the message this rule comes from; nothing when that message is not found."""
    words = _about(line)
    best = max(((len(words & _about(p)), i) for i, t in enumerate(told) for p in rules(t)), default=(0, 0))
    return told[best[1] + 1:] if best[0] >= 0.5 * max(1, len(words)) else told[len(told):]


def keep(sections: dict, old: dict, said_in: list, told: List[str]) -> int:
    """The user's lasting rules stand in the standing instructions. said_in: the messages folded now; told: all the user
    wrote in this chat, the oldest first. The number of lines that came back."""
    now, before = sections.setdefault(sec.STANDING, []), len(sections.get(sec.STANDING) or [])
    told, new = [str(t or "") for t in told], [t.text for t in said_in if t.user and not t.scam]
    was = old.get(sec.STANDING) or []
    now[:] = [ln for ln in now if ln not in was or not _taken_back(ln, _since(ln, told) or new)]
    for line in (r for t in said_in if t.user and not t.scam for r in rules(t.text)):
        if not _there(line, now) and not _taken_back(line, _since(line, told)):
            now.append(line)
    # the model wrote as many rules as before: it said one in other words, or in another language
    sc = _check()
    for line in was if before < len(was) else []:
        holds = sc._NEVER.search(line) or _ALWAYS.search(line) or _ANSWERS.search(line) or _FROM_NOW.search(line) or any(_there(line, rules(t)) for t in told)
        if holds and len(now) < MAX_RULES and not _there(line, now, 0.5) and not _taken_back(line, _since(line, told) or new):
            now.append(line)
    return len(now) - before
