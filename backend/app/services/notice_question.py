"""Does the question ask for nothing but the last day to cancel this contract? (notice_end.py)

Reviews of 20 Dec 2026: "Can I still cancel in mid-March?", "Can my gym still cancel my membership?", "Can I still undo the
cancellation?" and "Can I still cancel my flight?" got the day of the gym contract. So a question is read whole: every word of
it has to be on the list (_PLAIN), name the cancelling once (_CANCEL) or name the contract by a word of its own. A word that is
left over, a number or a month is another question. And writes(): a letter to write gets no day to name.

The patterns are compared with folded text (fold: the Russian "й" and "ё" become "и" and "е"). Arabic, Persian, Chinese
and Japanese as escapes.
"""
import re
import unicodedata
from typing import List

# each: the languages that write spaces, then Chinese and Japanese
_CANCEL = (
    r"розірвати|розриваю|розірванн[яюі]|відмовитися|відмовитись|скасувати|скасуванн[яюі]|"
    r"расторгнуть|расторгаю|расторжени[еяию]|отказаться|отменить|отмен[аыу]|"
    r"cancel(?:ling|led)?|cancellation|terminate|termination|(?:give|giving) notice|kuendigen|kuendigung|gekuendigt|resilier|resiliation|denoncer|"
    r"cancelar(?:lo|la)?|cancelacion|rescindir|dar(?:me)? de baja|(?:dare )?disdetta|disdire|recedere|iptal|fesh\w*|fesih(?: bildirimi)?|"
    r"(?:\u0644|\u0627\u0644)?(?:\u0625\u0644\u063a\u0627\u0621|\u0625\u0646\u0647\u0627\u0621|\u0641\u0633\u062e)|\u0644\u063a\u0648", r"\u53d6\u6d88|\u89e3\u7ea6|\u7ec8\u6b62|\u9000\u8ba2|\u89e3\u7d04|\u30ad\u30e3\u30f3\u30bb\u30eb|\u9000\u4f1a")
# the contract in general
_CONTRACT = (r"договір|договорі|угод(?:а|и|у|і|ою)|договор(?:а|у|е|ом)?|контракт(?:а|у|е|ом)?|соглашени[еяию]|contract|agreement|term|vertrag(?:e?s)?|vertragslaufzeit|laufzeit|contrat|contrato|contratto|soezlesme\w*|(?:\u0644\u0644|\u0627\u0644)?\u0639\u0642\u062f\u064a?|\u0642\u0631\u0627\u0631\u062f\u0627\u062f(?:\u0645|\u0645\u0627\u0646)?",
             r"\u5408\u540c|\u5408\u7ea6|\u5951\u7d04")
_PLAIN = (
    r"до якого (?:числа|дня|строку|терміну|часу)|до якої дати|як довго|занадто пізно|не пізно|все ще|досі|у мене|в строк|вчасно|можна|можу|можемо|"
    r"мушу|маю|потрібно|треба|мені|нам|ми|чи|ще|вже|пізно|встигну|встигаю|встигнемо|встигнути|останній|останнього|кінцевий|строку|термін|терміну|"
    r"час|часу|залишилося|достатньо|вистачить|є|мій|моє|своє|зараз|будь ласка|який|яка|коли|це|пізніше|кінець|кінця|від|у|з|"
    r"до какого (?:числа|дня|срока|времени)|до какой даты|до каких пор|как долго|слишком поздно|не поздно|все еще|у меня|в срок|можно|могу|можем|должен|"
    r"должна|нужно|надо|мне|нам|я|мы|ли|еще|уже|поздно|успею|успеваю|успеем|успеть|вовремя|последний|последнего|крайний|срок|срока|день|дня|дата|"
    r"число|числа|время|времени|осталось|достаточно|хватит|есть|мой|мою|моя|мое|свой|свою|свое|наш|нашу|сейчас|пожалуйста|какой|какая|когда|это|"
    r"позднее|позже|конец|конца|для|от|в|на|по|с|к|до|не|"
    r"until when|till when|by when|by (?:what|which) date|until (?:what|which) (?:date|day)|when (?:do i have to|must i)|how long|(?:can|may|could|must) i|"
    r"am i able to|do i(?: still)? have(?: to)?|what(?: is|'s)|is it(?: still)?|too late|possible|in time|still|the|last|latest|day|date|deadline|time|left|enough|"
    r"for|to|at|of|my|now|im|beim|bei|please|end|already|"
    r"bis wann|bis zu welchem (?:datum|tag)|wann muss ich|wie lange|(?:kann|muss|darf|koennte|habe) ich|kann man|ist es|(?:was|welcher|welches) ist|der|die|das|"
    r"den|dem|des|letzte[rn]?|tag|termin|datum|stichtag|frist|spaetestens|noch|schon|bereits|jetzt|zeit|genug|zu spaet|rechtzeitig|fristgerecht|ordentlich|"
    r"moeglich|meine?[nmrs]?|unsere?[nmrs]?|zu|zum|um|ende|bitte|"
    r"jusqu'a (?:quand|quelle date)|avant quand|quand dois je|(?:puis|dois|ai|suis) je|(?:est ce que )?je (?:peux|dois)|peut on|encore|quel(?:le)? est|dernier|"
    r"jour|date limite|pour|de|du|la|le|l|d|mon|ma|notre|temps|a temps|au plus tard|est il|trop tard|fin|"
    r"hasta (?:cuando|que (?:dia|fecha))|cuando (?:debo|tengo que)|puedo|podemos|debo|todavia|aun|estoy|a tiempo|es|demasiado tarde|muy tarde|cual|el|ultimo|dia|"
    r"fecha|limite|para|mi|nuestro|tengo|tiempo|ya|a mas tardar|como maximo|final|del|"
    r"(?:entro|fino a) (?:quando|che (?:data|giorno)|quale (?:data|giorno))|posso|possiamo|devo|ancora|sono|in tempo|per|il|lo|mio|mia|dell|della|e|troppo tardi|"
    r"qual|giorno|al piu tardi|ho|tempo|di|fine|"
    r"en gec|ne zaman(?:a)?(?: kadar)?|hangi (?:tarihe|guene) kadar|son|guen|guenue|hala|halen|edebilir (?:miyim|miyiz)|edebilirim|etmek|etmem|etmeliyim|gerekir|"
    r"gerekiyor|icin|vaktim|zamanim|var(?: mi)?|cok(?: mu)?|gec(?: mi)?|artik|nedir|"
    r"(?:\u062d\u062a\u0649|\u0625\u0644\u0649) (?:\u0645\u062a\u0649|\u0623\u064a (?:\u064a\u0648\u0645|\u062a\u0627\u0631\u064a\u062e))|\u0645\u0627(?: \u0647\u0648)? \u0622\u062e\u0631|\u0622\u062e\u0631|\u064a\u0648\u0645|\u0645\u0648\u0639\u062f|\u0647\u0644|\u0645\u0627 ?\u0632\u0627\u0644|\u0644\u0627 \u064a\u0632\u0627\u0644|\u0644\u0627 \u0632\u0627\u0644|\u0644\u062f\u064a|\u0648\u0642\u062a|\u0627\u0644\u0648\u0642\u062a|\u064a\u0645\u0643\u0646\u0646\u064a|\u0623\u0633\u062a\u0637\u064a\u0639|\u0641\u0627\u062a|\u0627\u0644\u0623\u0648\u0627\u0646|\u0623\u0648\u0627\u0646|"
    r"\u062a\u0627 (?:\u06a9\u06cc|\u0686\u0647 (?:\u062a\u0627\u0631\u06cc\u062e\u06cc|\u0631\u0648\u0632\u06cc|\u0632\u0645\u0627\u0646\u06cc))|\u0622\u062e\u0631\u06cc\u0646|\u0631\u0648\u0632|\u0645\u0647\u0644\u062a|\u0632\u0645\u0627\u0646|\u0641\u0631\u0635\u062a|\u0645\u06cc ?\u062a\u0648\u0627\u0646\u0645|\u0628\u0627\u06cc\u062f|\u0647\u0646\u0648\u0632|\u062f\u0627\u0631\u0645|\u0622\u06cc\u0627|\u0631\u0627|\u06a9\u0646\u0645|\u06a9\u0631\u062f\u0646|\u0628\u0631\u0627\u06cc|\u062f\u06cc\u0631|\u0634\u062f\u0647|\u0627\u0633\u062a|\u0686\u0647|\u06a9\u06cc",
    r"\u6211|\u6700\u665a|\u6700\u8fdf|\u4ec0\u4e48\u65f6\u5019|\u4f55\u65f6|\u53ef\u4ee5|\u8fd8\u80fd|\u8fd8|\u80fd|\u6765\u5f97\u53ca|\u5417|\u5462|\u7684|\u622a\u6b62|\u65e5\u671f|\u5230|\u662f|\u54ea\u4e00?\u5929|\u4e4b\u524d|\u524d|\u592a\u665a|\u4e86|\u73b0\u5728|\u5df2\u7ecf|\u6709|\u65f6\u95f4|\u6700\u540e|\u4e00\u5929|\u5728|"
    r"\u3044\u3064\u307e\u3067\u306b|\u3044\u3064\u307e\u3067|\u3059\u308c\u3070|\u3044\u3044|\u3088\u3044|\u3067\u3059|\u307e\u3060|\u3067\u304d|\u307e\u3059|\u9593\u306b\u5408\u3044|\u3082\u3046|\u9045\u3044|\u6700\u7d42\u65e5|\u671f\u9650|\u3059\u308b|\u3057\u3066|\u79c1|\u304b|\u306b|\u306f|\u3092|\u304c|\u306e|\u3082|\u3057|\u3067")
# a kind of contract: it has to stand in the document, wherever it stands there; any other word in its title, its name or its end
_KIND = (r"абонемент\w*|підписк\w+|членств\w+|оренд\w+|страхуванн\w+|поліс\w*|подписк\w+|членств\w+|аренд\w+|страховк\w+|страховани\w+|полис\w*|memberships?|subscriptions?|lease|tenancy|policy|insurance|mitgliedschaft|\w*abo|abonnement|versicherung|adhesion|bail|assurance|suscripcion|"
         r"membresia|poliza|seguro|abbonamento|iscrizione|polizza|ueyeli[kg]\w*|aboneli[kg]\w*|(?:\u0644\u0627|\u0644|\u0627\u0644|\u0644\u0644)?\u0627\u0634\u062a\u0631\u0627\u0643\w*|(?:\u0627\u0644)?\u0639\u0636\u0648\u064a\w*|\u0639\u0636\u0648\u06cc\u062a\w*|\u0627\u0634\u062a\u0631\u0627\u06a9\w*")
# a month, a year, a week: never the name of a contract, though its sentences hold them
_TIME = (r"рок\w*|рік|місяц\w*|тиж\w*|(?:січ|лют|берез|квіт|трав|черв|лип|серп|верес|жовт|листопад|груд)\w*|год\w*|лет|месяц\w*|недел\w*|(?:янв|фев|мар|апр|ма[ия]|июн|июл|авг|сен|окт|ноя|дек)\w*|years?|jahr\w*|an|annee|ano|anno|yil\w*|months?|monat\w*|mois|mes|mese|weeks?|wochen?|semaine|semana|settimana|hafta\w*|"
         r"(?:jan|feb|fev|mar[sz]|maer|apr|avr|abr|mai|may|mag|jun|jui|jul|giu|lug|aug|aou|ago|sep|set|okt|oct|ott|nov|dez|dec|dic|ene|gen|ocak|subat|nisan|haz|"
         r"tem|agu|eyl|eki|kas|aral)\w*")


def fold(text: str) -> str:
    """Lower case, no accents, "ae" for the umlaut, i for the Turkish letter without a dot, one kind of space and apostrophe."""
    text = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("ı", "i"), ("\u2019", "'")):
        text = text.replace(a, b)
    text = "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))
    return re.sub("[\\s\u200c]+", " ", text)


def folded(pattern: str) -> str:
    """The letters of a pattern folded as the text is, its escapes read first."""
    pattern = re.sub(r"\\u([0-9a-f]{4})", lambda m: chr(int(m.group(1), 16)), pattern)
    return re.sub(r"[^\x00-\x7f]+", lambda m: fold(m.group(0)), pattern)


def rule(*parts: str) -> re.Pattern:
    return re.compile("|".join(map(folded, parts)))


def _longest_first(words: str) -> str:
    """The alternatives of the outermost level, the longest in front."""
    out, depth = [""], 0
    for c in folded(words):
        depth += (c == "(") - (c == ")")
        if c == "|" and not depth:
            out.append("")
        else:
            out[-1] += c
    return "|".join(sorted(out, key=len, reverse=True))


def _without(parts: tuple, text: str) -> str:
    """The text without these words: whole words in the languages that write spaces, anywhere in Chinese and Japanese."""
    return re.sub(rf"(?<!\w)(?:{_longest_first(parts[0])})(?!\w)|(?:{_longest_first(parts[1])})", " \ue002 ", text)


def cancels(question: str) -> bool:
    """The question is about cancelling a contract or the notice for it."""
    return "\ue002" in _without(_CANCEL, fold(question or ""))


# about ending the contract without the words of _CANCEL: every form of "to cancel", no renewal wanted, leaving
_ENDING = rule(
    r"розірв|\bвідмов\w* від (?:договору|підписки|продовження)|\bне (?:\w+ ){0,3}продовж|\bскасу\w+ підписк",
    r"расторг|расторжен|\bотказ\w* от (?:договора|подписки|продления)|\bне (?:\w+ ){0,3}продл|\bотмен\w+ подписк",
    r"\bcancel|\bterminat|(?<!you )\bnotice\b(?! (?:the|that|any|an?)\b)|\b(?:not?|avoid|stop|prevent)\b[^.?!]{0,30}\b(?:renew|extend|extension)|\bi(?:'m| am| want to) leav(?:e|ing)\b|\bout of (?:the|my|this) contract",
    r"kuendig|\bnicht (?:\w+ ){0,3}verlaenger|verlaengerung (?:\w+ )?(?:verhinder|vermeid|stopp)|\baus (?:dem|meinem) vertrag",
    r"\bresili|\bpreavis|\b(?:eviter|empecher|non|pas)\b[^.?!]{0,25}(?:reconduction|reconduit|renouvel)|\bpartir du contrat",
    r"\bcancel|\brescin|\brescis|\bpreaviso|\b(?:no|evitar)\b[^.?!]{0,25}(?:renov|renuev|prorrog)|\bdar(?:me)? de baja",
    r"\bdisd(?:ett|ir|ic)|\bpreavviso|\brecesso|\brecedere|\b(?:non|evitare)\b[^.?!]{0,25}(?:rinnov|prorog)",
    r"\bfes(?:ih|h)|\biptal|\bihbar|\b(?:yenilenme(?:sin|mesi|den)|uzamasin|uzamamasi)\w*",
    r"\u0625\u0644\u063a\u0627\u0621|\u0641\u0633\u062e|\u0625\u0646\u0647\u0627\u0621 \u0627\u0644\u0639\u0642\u062f|(?:\u0639\u062f\u0645|\u0645\u0646\u0639|\u062a\u062c\u0646\u0628) (?:\u0627\u0644)?\u062a\u062c\u062f\u064a\u062f",
    r"\u0644\u063a\u0648|\u0641\u0633\u062e|\u0639\u062f\u0645 \u062a\u0645\u062f\u06cc\u062f|\u062a\u0645\u062f\u06cc\u062f \u0646|\u0627\u0632 \u0642\u0631\u0627\u0631\u062f\u0627\u062f (?:\u062e\u0627\u0631\u062c|\u0628\u06cc\u0631\u0648\u0646)",
    r"\u53d6\u6d88|\u89e3\u7ea6|\u89e3\u7d04|\u7ec8\u6b62\u5408\u540c|\u9000\u8ba2|\u9000\u79df|\u9000\u4f1a|\u30ad\u30e3\u30f3\u30bb\u30eb|(?:\u4e0d|\u907f\u514d|\u9632\u6b62|\u505c\u6b62)(?:\u518d|\u81ea\u52a8)*\u7eed|\u66f4\u65b0\u3057(?:\u306a\u3044|\u305f\u304f\u306a\u3044)|\u66f4\u65b0\u3092(?:\u6b62|\u9632)")
# the letter is sent, the other side is told; what it is about, when that is said, is another question
_SENT = rule(
    r"\b(?:надісл\w*|наді?шл\w*|відправ\w*)\b[^.?!]{0,20}\bлист\b(?! (?:про|щодо|з)\b)|\bповідомити (?:їх|орендодавця|компанію|зал)\b",
    r"\b(?:отправ\w*|посла\w*|пошл\w*)\b[^.?!]{0,20}\bписьмо\b(?! (?:о|об|с|про)\b)|\bуведомить (?:их|арендодателя|компанию|зал)\b",
    r"\b(?:send|post|mail)(?:ing)?\b[^.?!]{0,20}\bletter\b(?! (?:with|about|of|for|on the)\b)|\b(?:tell|notify|inform) (?:them|the (?:gym|landlord|provider|company))\b(?! (?:the|my|about|of)\b)",
    r"\b(?:brief|schreiben)\b(?! (?:mit|wegen|ueber|zu[mr]?)\b)[^.?!]{0,20}(?:schick|send|einwerf)|\bbescheid (?:geben|sagen)\b",
    r"\b(?:envo[iy]\w*|poste\w*)\b[^.?!]{0,15}\b(?:lettre|courrier)\b(?! (?:de|du|des|avec|sur|pour)\b)|\bprevenir\b(?! (?:de|du|des)\b)",
    r"\b(?:envi\w*|mand\w*)\b[^.?!]{0,15}\bcarta\b(?! (?:de|del|con|sobre)\b)|\bavisar\b(?! (?:de|del|sobre)\b)",
    r"\b(?:invi\w*|spedi\w*|mand\w*)\b[^.?!]{0,15}\blettera\b(?! (?:di|del|della|con|su|per)\b)|\bavvisare\b(?! (?:di|del|della)\b)",
    r"\bmektubu?\b[^.?!]{0,20}(?:gonder|goender|yolla|postala)|\bson bildirim|\bhaber vermeli",
    r"(?:\u0623\u0631\u0633\u0644|\u0625\u0631\u0633\u0627\u0644|\u0623\u0631\u0633\u0644\u062a) (?:\u0627\u0644)?(?:\u0631\u0633\u0627\u0644\u0629|\u062e\u0637\u0627\u0628)(?! (?:\u0639\u0646|\u0628\u0634\u0623\u0646|\u062d\u0648\u0644))|(?:\u0623\u0628\u0644\u063a\u0647\u0645|\u0625\u0628\u0644\u0627\u063a\u0647\u0645)",
    r"\u0646\u0627\u0645\u0647(?: \u0631\u0627)? [^.?!\u061f]{0,25}(?:\u0628\u0641\u0631\u0633\u062a|\u0627\u0631\u0633\u0627\u0644|\u067e\u0633\u062a)|(?:\u0627\u0637\u0644\u0627\u0639|\u062e\u0628\u0631) (?:\u0628\u062f\u0647\u0645|\u062f\u0647\u0645)",
    r"(?<!\u7684)\u4fe1[^\u3002\uff1f]{0,6}(?:\u5bc4|\u53d1)|(?:\u5bc4|\u53d1)[^\u3002\uff1f]{0,4}\u4fe1|(?<!\u306e)(?:\u624b\u7d19|\u66f8\u9762)\u3092?[^\u3002\uff1f]{0,8}(?:\u51fa|\u9001)")
_IN_TIME = rule(
    r"\bпізно\b|\bвчасно\b|\bвстиг\w+|\bдостатньо\b|\bвистачить\b|\bдо якого (?:числа|дня|строку|терміну)\b|\bостанній день\b|\bкінцевий строк\b|\bне пізніше\b",
    r"\bпоздно\b|\bвовремя\b|\bуспе\w+|\bдостаточно\b|\bхватит\b|\bдо какого (?:числа|дня|срока)\b|\bпоследний день\b|\bкрайний срок\b|\bне позднее\b",
    r"\btoo late\b|\bin time\b|\benough\b|\b(?:until|by) when\b|\blast (?:day|date)\b|\blatest\b|\bwhen (?:must|should|do) i\b|\bdeadline\b",
    r"\bzu spaet\b|\brechtzeitig|\breicht\b|\bgenuegt\b|\bbis wann\b|\bletzte[rn]? tag\b|\bspaetestens\b|\bwann muss ich\b",
    r"\btrop tard\b|\ba temps\b|\bsuffi|\bjusqu'a quand\b|\bavant quand\b|\bdernier jour\b|\bau plus tard\b",
    r"\btarde\b|\ba tiempo\b|\bbasta\b|\bsuficiente\b|\bhasta cuando\b|\bultimo dia\b|\btardar\b",
    r"\btroppo tardi\b|\bin tempo\b|\bbasta\b|\bsufficiente\b|\bentro quando\b|\bultimo giorno\b",
    r"\bgec\b|\byeter\w*|\bson (?:guen|bildirim)|\bne zamana kadar\b|\bzamaninda\b",
    r"\u0641\u0627\u062a \u0627\u0644\u0623\u0648\u0627\u0646|\u0645\u062a\u0623\u062e\u0631|\u064a\u0643\u0641\u064a|\u062d\u062a\u0649 \u0645\u062a\u0649|\u0622\u062e\u0631 (?:\u064a\u0648\u0645|\u0645\u0648\u0639\u062f)|\u0641\u064a \u0627\u0644\u0648\u0642\u062a",
    r"\u062f\u06cc\u0631|\u06a9\u0627\u0641\u06cc|\u0628\u0647 \u0645\u0648\u0642\u0639|\u062a\u0627 \u06a9\u06cc|\u062a\u0627 \u0686\u0647|\u0622\u062e\u0631\u06cc\u0646 (?:\u0631\u0648\u0632|\u0645\u0647\u0644\u062a)",
    r"\u6765\u5f97\u53ca|\u592a\u665a|\u592a\u8fdf|\u591f|\u53ef\u4ee5\u5417|\u6700\u665a|\u6700\u8fdf|\u4ec0\u4e48\u65f6\u5019\u4e4b\u524d|\u9593\u306b\u5408|\u9045|\u5341\u5206|\u3044\u3064\u307e\u3067|\u671f\u9650")
# a letter about a bill, an objection, a meter reading, a claim
_OTHER_LETTER = rule(
    r"рахун|заперечен|скарг|лічильник|претензі|счет|оплат|возражени|жалоб|счетчик|претензи|\bbill\b|invoice|\bpay|objection|\bappeal|\bmeter\b|\bclaim|rechnung|zahl|widerspruch|einspruch|zaehler|antrag|factur|\bpai|\bpay|opposition|\bcompteur|\bpag|reclam|recurso|"
    r"contador|fattur|bolletta|ricorso|contatore|fatura|oedeme|itiraz|sayac|\u0641\u0627\u062a\u0648\u0631\u0629|\u062f\u0641\u0639|\u0627\u0639\u062a\u0631\u0627\u0636|\u0639\u062f\u0627\u062f|\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628|\u067e\u0631\u062f\u0627\u062e\u062a|\u0627\u0639\u062a\u0631\u0627\u0636|\u06a9\u0646\u062a\u0648\u0631|\u0641\u0627\u06a9\u062a\u0648\u0631|\u8d26\u5355|\u4ed8\u6b3e|\u53d1\u7968|\u5f02\u8bae|\u7535\u8868|\u8acb\u6c42|\u652f\u6255|\u7570\u8b70|\u30e1\u30fc\u30bf\u30fc")


def about_the_end(question: str) -> bool:
    """The question can be about ending a contract, also without the word: "Is it enough if I post the letter on 28 January?"."""
    text = fold(question or "")
    return cancels(question) or bool(_ENDING.search(text)) or bool(_SENT.search(text) and _IN_TIME.search(text) and not _OTHER_LETTER.search(text))


def only_the_last_day(question: str, title: str, document: str) -> bool:
    """question, title (the file name, the first sentence and the sentence of the end) and document: folded."""
    question = " ".join(s for s in re.split(r"(?<=[.!?]) ", question) if not _states_today(s))
    question = re.sub(r"[^\w']+", " ", re.sub(r"(?<=\b[ld])'|(?<=dell)'", " ", question)).strip()
    if re.search(r"\d", question):
        return False
    rest = _without(_CANCEL, question)
    if rest.count("\ue002") != 1:
        return False
    rest = _without(_PLAIN, _without(_CONTRACT, rest))
    return all(_named(w, document if re.fullmatch(folded(_KIND), w) else title) for w in re.findall(r"\w+", rest))


def _named(word: str, text: str) -> bool:
    """The word, or one that begins as it does, stands in the text."""
    if re.search("[\u3040-\u9fff]", word):
        return word in text
    if re.fullmatch(_TIME, word):
        return False
    if word.startswith("\u0639\u0636\u0648\u06cc\u062a") and re.search(r"(?<!\w)\u0639\u0636\u0648(?!\w)", text):
        return True  # Persian "member" in the clause, "membership" in the question
    bare = lambda w: re.sub(folded(r"^(?:\u0644\u0644|\u0644\u0627(?=\u0634)|\u0627\u0644)(?=\w{3})"), "", w)
    return any(w == bare(word) or (len(w) > 3 and w[:5] == bare(word)[:5]) for w in map(bare, re.findall(r"[^\W_]+", text)))


def _states_today(sentence: str) -> bool:
    from app.services import date_facts
    return date_facts.stated_today(sentence) is not None


_EARLIEST = re.compile(r"найближч\w+|найраніш\w+|ближайш\w+|сам\w+ ранн\w+|раньше всего|earliest|fr[üu]e?hest|au plus t[ôo]t|m[áa]s temprana|primera fecha|al pi[ùu] presto|prima data|en erken|\u0623\u0642\u0631\u0628|\u0623\u0628\u0643\u0631|\u0632\u0648\u062f\u062a\u0631\u06cc\u0646|\u6700\u65e9|\u6700\u77ed",
                       re.IGNORECASE)


def from_today(question: str) -> bool:
    """"If I cancel today, when is the earliest date it can end?": not the last day to give notice."""
    from app.services import date_facts
    return bool(_EARLIEST.search(question) or (date_facts._TODAY.search(question) and not date_facts.stated_today(question)))


# a full stop behind a figure of one or two digits belongs to a date ("31. Dezember")
_SENTENCE = re.compile(r"[^\n\u3002\uff1b\uff01\uff1f\u061f\u061b]*?(?:(?<!\b\d)(?<!\b\d\d)[.;!?](?=\s)|[\n\u3002\uff1b\uff01\uff1f\u061f\u061b]|\Z)")


def sentences(text: str) -> List[str]:
    return [m.group(0) for m in _SENTENCE.finditer(text) if m.group(0).strip()]


# a letter or a text to write: no day is asked for, and a day ordered by the program ends up in the letter
_WRITE = re.compile(
    r"\b(?:напиши(?:те)?|напишіть|складіть|склади|підготуйте|підготуй)\b|"
    r"\b(?:напиши(?:те)?|составь(?:те)?|подготовь(?:те)?|сформулируй(?:те)?)\b|"
    r"(?<!\bto )(?<!\bi )(?<!\bwe )\b(?:write|draft|compose|prepare)\b|\b(?:schreibe?|verfasse?|formuliere?|entwirf|erstelle?)\b|\b(?:[\u00e9e]cris|[\u00e9e]crivez|r[\u00e9e]dige[zr]?|pr[\u00e9e]pare[zr]?)\b|"
    r"\b(?:escribe|escriba|esc[r]?[i\u00ed]beme|redacta|redacte|prepara)\b|\b(?:scrivi|scriva|scrivimi|redigi|prepara)\b|\b(?:yaz|yaz[\u0131i]n|yazar m[\u0131i]s[\u0131i]n\w*|haz[\u0131i]rla)\b|"
    r"(?:\u0627\u0643\u062a\u0628|\u0623\u0643\u062a\u0628|\u0635\u063a|\u062d\u0631\u0631|\u062c\u0647\u0632)\w*|\u0628\u0646\u0648\u06cc\u0633|\u062a\u0646\u0638\u06cc\u0645 \u06a9\u0646|\u0622\u0645\u0627\u062f\u0647 \u06a9\u0646|(?:\u5199|\u5beb|\u8d77\u8349|\u64b0\u5199)(?![\u7740\u8457\u660e\u5728])|\u66f8\u3044\u3066|\u66f8\u3044\u3066\u304f\u3060\u3055\u3044|\u4f5c\u6210\u3057\u3066", re.IGNORECASE)
# the same as a question ("K\u00f6nnen Sie einen Brief schreiben?"); "until when must I write the notice?" asks for a day
_WRITE_ASKED = re.compile(
    r"\b(?:написати|скласти|підготувати)\s+(?:лист|заяву|повідомлення|мені|нам)\b|"
    r"\b(?:написать|составить|подготовить)\s+(?:письмо|заявление|уведомление|мне|нам)\b|"
    r"\b(?:write|draft|compose)\s+(?:an?|my|the|me|us)\b|\b(?:\w*brief|\w*schreiben|e-?mail|mail|\w*k[\u00fcu]ndigung)\b[^.?!]{0,80}\b(?:schreiben|verfassen|formulieren|entwerfen|aufsetzen)\b|"
    r"\b(?:[\u00e9e]crire|r[\u00e9e]diger)\s+(?:une?|ma|la|le)\b|\b(?:escribir|redactar)(?:me)?\s+(?:una?|mi|la)\b|\b(?:scriver(?:e|mi)|rediger(?:e|mi))\s+(?:una?|la|il)\b", re.IGNORECASE)
# a question for a day or a time
_WHEN = re.compile(
    r"\bколи\b|\bдо як(?:ого|ої|их)\b|\bяк(?:ий|а|е|ого)\b[^?.]{0,20}\b(?:день|дата|число|строк|термін|числа|дня)\b|\bостанній день\b|\bкінцевий строк\b|"
    r"\bне пізніше\b|\bяк довго\b|\bскільки часу\b|\bнайближч\w+ дат\w+|"
    r"\bкогда\b|\bдо как(?:ого|ой|их)\b|\bкак(?:ой|ая|ое|ого)\b[^?.]{0,20}\b(?:день|дата|число|срок|числа|дня)\b|\bпоследний день\b|\bкрайний срок\b|"
    r"\bне позднее\b|\bкак долго\b|\bсколько времени\b|\bближайш\w+ дат\w+|"
    r"\bwhen\b|\b(?:what|which) (?:is the |would be the )?(?:\w+ )?(?:date|day)\b|\blast (?:possible )?day\b|\blatest\b|\bdeadline\b|\bhow long\b|\bby what\b|\bearliest\b|"
    r"\bwann\b|\bwelche[mnrs]?\b[^?.]{0,20}\b(?:tag|datum)|\bletzte[rn]? tag\b|\bsp[\u00e4a]testens\b|\bfr[\u00fcu]hestens\b|\bwie lange\b|\bstichtag\b|"
    r"\bquand\b|\bquel(?:le)?\b[^?.]{0,20}\b(?:date|jour)\b|\bdernier (?:jour|d[\u00e9e]lai)\b|\bau plus t(?:ard|[\u00f4o]t)\b|\bcombien de temps\b|"
    r"\bcu[\u00e1a]ndo\b|\bqu[\u00e9e] (?:d[\u00edi]a|fecha)\b|\bcu[\u00e1a]l\b[^?.]{0,30}\b(?:d[\u00edi]a|fecha|plazo)\b|\b[\u00fau]ltimo d[\u00edi]a\b|\ba m[\u00e1a]s tardar\b|\bcu[\u00e1a]nto tiempo\b|"
    r"\bquando\b|\b(?:che|quale|qual) [^?.]{0,20}(?:giorno|data)\b|\bultimo giorno\b|\bal pi[\u00f9u] (?:tardi|presto)\b|\bquanto tempo\b|\b(?:entro|fino a) quando\b|"
    r"\bne zaman\w*|\bhangi (?:g[\u00fcu]n|tarih)\w*|\bson g[\u00fcu]n\w*|\ben (?:ge[\u00e7c]|erken)\b|\bne kadar s[\u00fcu]re\w*|\bka[\u00e7c][\u0131i]na kadar|"
    r"\u0645\u062a\u0649|\u0623\u064a (?:\u064a\u0648\u0645|\u062a\u0627\u0631\u064a\u062e)|\u0645\u0627 (?:\u0647\u0648 )?(?:\u0622\u062e\u0631|\u062a\u0627\u0631\u064a\u062e|\u0627\u0644\u064a\u0648\u0645)|\u0622\u062e\u0631 (?:\u064a\u0648\u0645|\u0645\u0648\u0639\u062f)|\u0645\u0648\u0639\u062f|\u0623\u0642\u0631\u0628 \u062a\u0627\u0631\u064a\u062e|\u0643\u0645 \u0645\u0646 \u0627\u0644\u0648\u0642\u062a|(?<!\w)\u06a9\u06cc(?!\w)|\u0686\u0647 (?:\u0632\u0645\u0627\u0646|\u0631\u0648\u0632|\u062a\u0627\u0631\u06cc\u062e|\u0645\u0648\u0642\u0639|\u0648\u0642\u062a)|\u06a9\u062f\u0627\u0645 (?:\u0631\u0648\u0632|\u062a\u0627\u0631\u06cc\u062e)|\u0622\u062e\u0631\u06cc\u0646 (?:\u0631\u0648\u0632|\u0645\u0647\u0644\u062a|\u0632\u0645\u0627\u0646)|\u0632\u0648\u062f\u062a\u0631\u06cc\u0646|\u062f\u06cc\u0631\u062a\u0631\u06cc\u0646|\u062d\u062f\u0627\u06a9\u062b\u0631 \u062a\u0627|\u0645\u0647\u0644\u062a|\u0686\u0642\u062f\u0631 (?:\u0648\u0642\u062a|\u0632\u0645\u0627\u0646|\u0641\u0631\u0635\u062a)|\u062a\u0627 \u06a9\u06cc|\u4ec0\u4e48\u65f6\u5019|\u4ec0\u9ebc\u6642\u5019|\u4f55\u65f6|\u54ea[\u4e00]?\u5929|\u54ea\u4e2a\u65e5\u671f|\u51e0\u53f7|\u51e0\u6708|\u6700[\u665a\u8fdf\u65e9\u540e]|\u591a\u4e45|\u622a\u6b62|"
    r"\u3044\u3064|\u4f55\u65e5|\u4f55\u6708|\u671f\u9650|\u6700\u7d42\u65e5|\u6700\u77ed", re.IGNORECASE)


def _asking(question: str) -> str:
    """The question without its sentences that ask for a text to be written."""
    return " ".join(s for s in sentences(question or "") if not _wants_text(s))


def _wants_text(sentence: str) -> bool:
    return bool(_WRITE.search(sentence) or (_WRITE_ASKED.search(sentence) and not _WHEN.search(sentence)))


def writes(question: str) -> bool:
    """Something is to be written, and no sentence beside that asks for a day."""
    if not any(_wants_text(s) for s in sentences(question or "")):
        return False
    return not _WHEN.search(_asking(question))


def asks_for_a_day(question: str) -> bool:
    return not writes(question) and bool(_WHEN.search(question or ""))
