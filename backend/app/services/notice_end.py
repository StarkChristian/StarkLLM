"""The last day to cancel a contract: counted only when the documents leave no doubt, otherwise nothing is counted.

MSI, 20 Dec 2026: "End of the membership: 31 March 2027 ... at least one month before the end" was counted from today. Two
reviews of the rules that followed found 26 wrong statements in 73 invented contracts: the length of a renewal taken for the
notice period, the end of a discount for the end of the contract, an amendment or a cancellation already given not seen. So
this is a list of what is allowed, not of what is forbidden; what is not on it gets no day.

last_day() gives a day only for
* one contract among the passages: no other document gives a notice, an end of a contract, an amendment or a confirmation;
* one clause of the customer's own notice (_CLAUSE): a period, "before", the end of the contract, in one sentence about
  cancelling, with no other number, month or party in it. The length of a renewal may stand beside it, nothing else;
* one end (_ENDS): the sentence begins with the contract and its end, and the document names no other day ahead;
* a question that only asks for this (notice_question.only_the_last_day).
running() gives the period that can be counted from today, for "if I cancel today, when does the notice period end?", under
the same conditions. The model gets the end, the period and the day as one fact that the person can check, no sentence to say.

The patterns are compared with folded text (notice_question.fold), \\ue000 in the place of a date, \\ue001 in the place of a period.
Arabic, Persian, Chinese and Japanese as escapes (docs/RULES.md, R2).
"""
import re
from dataclasses import dataclass
from datetime import date
from typing import Dict, List, Optional, Tuple

from app.services import contract_terms, date_facts, notice_question
from app.services.locale_rules import normalize_digits


# the contract itself or its term
_C = {
    "en": r"(?:contract|agreement|membership|subscription|lease|tenancy|policy|insurance|term)",
    "de": r"(?:\w*vertrag(?:e?s)?|\w*laufzeit|mitgliedschaft|abonnements?|\w*abos?|\w*verhaeltnis(?:ses)?|\w*versicherung|\w*police|"
          r"(?:vertrags|versicherungs)jahr(?:e?s)?|(?:vertrags|miet)dauer)",
    "fr": r"(?:contrat|abonnement|bail|adhesion|engagement|police|assurance)",
    "es": r"(?:contrato|suscripcion|membresia|abono|poliza|seguro|arrendamiento|alquiler|plazo|permanencia)",
    "it": r"(?:contratto|abbonamento|iscrizione|polizza|assicurazione|locazione|affitto|vincolo)",
    "pt": r"(?:contrato|assinatura|plano|adesao|apolice|seguro|locacao|aluguel|vigencia|fidelidade)",
    "ru": r"(?:\u0434\u043e\u0433\u043e\u0432\u043e\u0440\w*|\u043a\u043e\u043d\u0442\u0440\u0430\u043a\u0442\w*|\u0441\u043e\u0433\u043b\u0430\u0448\u0435\u043d\u0438\w+|\u043f\u043e\u0434\u043f\u0438\u0441\u043a\w+|\u0430\u0431\u043e\u043d\u0435\u043c\u0435\u043d\u0442\w*|\u0447\u043b\u0435\u043d\u0441\u0442\u0432\w+|\u0430\u0440\u0435\u043d\u0434\w+|\u043d\u0430\u0439\u043c\w+|\u043f\u043e\u043b\u0438\u0441\w*|\u0441\u0442\u0440\u0430\u0445\u043e\u0432\u043a\w+|\u0441\u0442\u0440\u0430\u0445\u043e\u0432\u0430\u043d\u0438\w+)",
    "uk": r"(?:договір\w*|договор\w+|контракт\w*|угод\w+|підписк\w+|передплат\w+|абонемент\w*|членств\w+|оренд\w+|найм\w+|поліс\w*|страховк\w+|страхуванн\w+)",
    "hi": r"(?:अनुबंध(?: की)? अवधि|किराया अनुबंध|अनुबंध|एग्रीमेंट|कॉन्ट्रैक्ट|करार|सदस्यता|मेंबरशिप|सब्सक्रिप्शन|किरायानामा|लीज़|पॉलिसी|बीमा)",
    "id": r"(?:masa (?:kontrak|sewa|langganan|keanggotaan|berlaku)|kontrak|perjanjian|keanggotaan|langganan|sewa|kontrakan|polis asuransi|asuransi)",
    "tr": r"(?:(?:soezlesme|ueyeli[kg]|aboneli[kg]|kira|police|sigorta|doenem)\w*)",
    "ar": r"(?:(?:\u0627\u0644)?(?:\u0639\u0642\u062f|\u0627\u0634\u062a\u0631\u0627\u0643|\u0639\u0636\u0648\u064a\u0629|\u0625\u064a\u062c\u0627\u0631|\u062a\u0623\u0645\u064a\u0646|\u0645\u062f\u0629)(?:\u0643|\u0643\u0645)?)",
    "fa": r"(?:\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0627\u0634\u062a\u0631\u0627\u06a9|\u0639\u0636\u0648\u06cc\u062a|\u0627\u062c\u0627\u0631\u0647|\u0628\u06cc\u0645\u0647|\u062f\u0648\u0631\u0647|\u0645\u062f\u062a)",
    "zh": r"(?:\u5408\u540c|\u5408\u7ea6|\u4f1a\u5458|\u4f1a\u7c4d|\u79df\u7ea6|\u4fdd\u9669|\u4fdd\u5355|\u8ba2\u9605)",
    "ja": r"(?:\u5951\u7d04|\u4f1a\u54e1|\u8cc3\u8cb8\u501f|\u4fdd\u967a|\u8cfc\u8aad)",
}
_END = {
    "en": r"(?:end|expiry|expiration|renewal)(?: date)?",
    "de": r"(?:ende|ablauf|ablaufdatum|vertragsende|vertragsablauf|laufzeitende|mietende|auslaufen|verlaengerung)",
    "fr": r"(?:fin|echeance|expiration|terme|renouvellement|reconduction)",
    "es": r"(?:fin|final|finalizacion|vencimiento|termino|terminacion|renovacion|expiracion)",
    "it": r"(?:fine|scadenza|termine|rinnovo|conclusione)",
    "pt": r"(?:fim|final|termino|vencimento|encerramento|renovacao|expiracao)",
    "id": r"(?:berakhirnya|akhir|habisnya|perpanjangan)",
    "ru": r"(?:\u043e\u043a\u043e\u043d\u0447\u0430\u043d\u0438\w+|\u043a\u043e\u043d\u0446[\u0430\u0435\u0443]|\u0438\u0441\u0442\u0435\u0447\u0435\u043d\u0438\w+|\u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0438\w+|\u043f\u0440\u0435\u043a\u0440\u0430\u0449\u0435\u043d\u0438\w+|\u043f\u0440\u043e\u0434\u043b\u0435\u043d\u0438\w+)(?: \u0441\u0440\u043e\u043a\u0430)?(?: \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u044f)?",
    "uk": r"(?:закінченн\w+|кінц[яюі]|спливу|завершенн\w+|припиненн\w+|продовженн\w+)(?: строку)?(?: дії)?",
    "hi": r"(?:समाप्ति|समाप्त होने|ख़त्म होने|अंत|नवीनीकरण)(?: (?:की |के )?(?:तिथि|तारीख़|दिनांक))?",
    "ar": r"(?:\u0627\u0644)?(?:\u0646\u0647\u0627\u064a\u0629|\u0627\u0646\u062a\u0647\u0627\u0621|\u0627\u0646\u0642\u0636\u0627\u0621|\u062a\u062c\u062f\u064a\u062f)",
    "fa": r"(?:\u067e\u0627\u06cc\u0627\u0646|\u0627\u062a\u0645\u0627\u0645|\u0627\u0646\u0642\u0636\u0627\u06cc?|\u0633\u0631\u0631\u0633\u06cc\u062f|\u062a\u0645\u062f\u06cc\u062f)",
}
_THE = {"en": r"(?:(?:the|this|your|our|its) )?", "fr": r"(?:(?:le|la|les|votre|ce|cet|son|sa) |l')?", "es": r"(?:(?:el|la|su|este|esta) )?",
        "de": r"(?:(?:der|die|das|dem|des|dieser|dieses|ihr|ihre[mrs]?|seine[mrs]?|unser(?:er|es)?) )?", "it": r"(?:(?:il|la|lo|sua|suo) |l')?",
        "pt": r"(?:(?:o|a|seu|sua|este|esta) )?"}
_WORD = r"(?:[\w-]+ )?"  # one word before the contract: "the minimum term", "the gym membership"
_ON = r"(?:\w+, )?\ue000"  # the date, its weekday in front of it
# Hindi: \w does not know the vowel signs, so a word and the date have their own patterns; the words stand behind the date
_HI_WORD, _HI_ON = r"(?:[\u0900-\u0963\u0971-\u097f]+ )?", r"(?:[\u0900-\u0963\u0971-\u097f]+, )?\ue000"
_ID_THIS = r"(?: (?:ini|tersebut|anda))?"  # "kontrak ini", "langganan Anda"

_CONTRACT = notice_question.rule(*(rf"(?<!\w){_C[c]}(?!\w)" if c not in ("zh", "ja") else _C[c] for c in _C))

# the period, "before" and the end of the contract, directly one after the other
_CLAUSE = notice_question.rule(
    rf"\ue001(?:'s?)?(?: (?:written |prior |advance )?notice)?(?: in writing)? (?:before|prior to|ahead of|to) {_THE['en']}"
    rf"(?:(?:{_WORD}{_C['en']}|it) (?:ends|expires|renews)\b|(?:{_C['en']} )?{_END['en']}\b(?: of {_THE['en']}{_WORD}{_C['en']}\b)?(?! of\b))",
    rf"\ue001(?: schriftlich| im voraus)? (?:vor|zum|bis zum) {_THE['de']}{_END['de']}\b"
    rf"(?: (?:der|des|dieses|dieser|ihres|ihrer) {_WORD}{_C['de']}\b)?(?! (?:des|der|eines|einer|jede[rs]|von)\b)",
    rf"\ue001(?: au moins)? avant {_THE['fr']}(?:date (?:de |d'))?{_END['fr']}\b"
    rf"(?: (?:du |de la |de l'|de votre |de ce |de cet |de )(?:\w+ d')?{_WORD}{_C['fr']}\b)?(?! (?:du|de|des)\b| d')",
    rf"\ue001(?: de antelacion al?|(?: de antelacion)? (?:antes|previos?) (?:del?|al?)) {_THE['es']}(?:fecha de )?{_END['es']}\b"
    rf"(?: (?:del |de la |de su |de )(?:\w+ de )?{_WORD}{_C['es']}\b)?(?! del?\b)",
    rf"\ue001 prima (?:della |del |dell'|di ){_THE['it']}(?:data di )?{_END['it']}\b(?: (?:del |della |dell'|di ){_WORD}{_C['it']}\b)?"
    r"(?! (?:del|della|di)\b| dell')",
    rf"\ue001(?: de antecedencia (?:d[oa]|ao|a)|(?: de antecedencia)? antes d[oa]) {_THE['pt']}(?:data de )?{_END['pt']}\b"
    rf"(?: (?:do |da |de seu |de sua |de )(?:\w+ de )?{_WORD}{_C['pt']}\b)?(?! d[oa]s?\b| de\b)",
    # Indonesian, "\ue001 sebelum berakhirnya kontrak", "\ue001 sebelum masa kontrak berakhir"
    rf"\ue001 sebelum (?:tanggal )?(?:{_END['id']} {_WORD}{_C['id']}\b{_ID_THIS}|{_WORD}{_C['id']}\b{_ID_THIS} (?:berakhir|habis|diperpanjang)\b)",
    # Russian, "not later than \ue001 before the end of the term of the contract": the contract, or the end of the clause
    rf"(?<!\w)\u0437\u0430 \ue001 \u0434\u043e (?:\u0434\u0430\u0442\u044b |\u0434\u043d\u044f )?{_END['ru']}(?: (?:\u044d\u0442\u043e\u0433\u043e |\u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0435\u0433\u043e |\u0434\u0430\u043d\u043d\u043e\u0433\u043e |\u0432\u0430\u0448\u0435\u0433\u043e )?{_WORD}{_C['ru']}(?!\w)|(?= ?(?:[.,;]|$)))",
    rf"(?<!\w)за \ue001 до (?:дати |дня )?{_END['uk']}(?: (?:цього |даного |вашого )?{_WORD}{_C['uk']}(?!\w)|(?= ?(?:[.,;]|$)))",
    # Hindi, "the contract's end से (at least) \ue001 before": "अनुबंध की समाप्ति से कम से कम \ue001 पहले"
    rf"(?<![\u0900-\u0963\u0971-\u097f])(?:{_HI_WORD}{_C['hi']} (?:की |के )?)?{_END['hi']} से (?:कम से कम |न्यूनतम )?\ue001(?: की)?(?: लिखित)?(?: सूचना| नोटिस)? पहले(?![\u0900-\u0963\u0971-\u097f])",
    rf"(?:^|[,:(] ?|\b{_C['tr']} )(?:bitisten|bitisinden|bitiminden|bitmeden|bitis tarihinden|sonundan|sona ermeden|sona ermesinden|dolmadan|"
    r"yenilenmeden|yenilenmesinden),? (?:en az )?\ue001 oence\b",
    rf"\u0642\u0628\u0644 (?:\u0645\u062f\u0629 )?\ue001(?: \u0648\u0627\u062d\u062f)?(?: \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644)? (?:\u0645\u0646|\u0639\u0644\u0649) (?:\u062a\u0627\u0631\u064a\u062e )?{_END['ar']}(?: {_C['ar']}(?!\w)|(?= ?(?:[.,\u060c]|$)))|\u0642\u0628\u0644 (?:\u0645\u062f\u0629 )?\ue001(?: \u0648\u0627\u062d\u062f)?(?: \u0639\u0644\u0649 \u0627\u0644\u0623\u0642\u0644)? \u0645\u0646 (?:\u0646\u0647\u0627\u064a\u062a|\u0627\u0646\u062a\u0647\u0627\u0626|\u0627\u0646\u0642\u0636\u0627\u0626)(?:\u0647|\u0647\u0627)(?!\w)",
    rf"\ue001 (?:\u067e\u06cc\u0634|\u0642\u0628\u0644) \u0627\u0632 (?:\u062a\u0627\u0631\u06cc\u062e )?{_END['fa']} {_WORD}{_C['fa']}(?!\w)",
    r"(?:\u5c4a\u6ee1|\u5230\u671f|\u671f\u6ee1|\u7ed3\u675f|\u7ec8\u6b62)\u65e5?\u4e4b?\u524d(?:\u81f3\u5c11)?\ue001",
    r"(?:\u6e80\u4e86|\u7d42\u4e86|\u66f4\u65b0)\u65e5?\u306e?(?:\u5c11\u306a\u304f\u3068\u3082)?\ue001\u524d")
# the sentence that gives the end of the contract, from its beginning to the date
_ENDS = notice_question.rule(
    rf"{_THE['en']}{_WORD}{_C['en']} (?:ends|expires|will end|will expire|runs until|is valid until|until|end|end date|expiry|expiry date)(?: on| is)? ?:? ?{_ON}",
    rf"{_THE['en']}(?:end|end date|expiry|expiry date) of {_THE['en']}{_WORD}{_C['en']}(?: is)?(?: on)? ?:? ?{_ON}",
    rf"{_THE['de']}{_WORD}{_C['de']} (?:endet am|endet|laeuft bis(?: zum)?|bis(?: zum)?) {_ON}",
    rf"(?:das )?(?:vertragsende|laufzeitende|mietende|vertragsablauf|(?:ende|ablauf) (?:der|des|dieses|ihres|ihrer) {_WORD}{_C['de']}) ?:? ?(?:ist )?(?:am )?{_ON}",
    rf"{_THE['fr']}{_C['fr']} (?:prend fin|se termine|expire|arrive a echeance|finit) le {_ON}",
    rf"{_THE['fr']}(?:date (?:de |d'))?(?:fin|echeance|expiration) (?:du |de la |de l'|de votre |d')(?:\w+ d')?{_C['fr']}(?: est)? ?:? ?(?:le )?{_ON}",
    rf"{_THE['es']}{_C['es']} (?:termina|finaliza|vence|expira|acaba) el {_ON}",
    rf"{_THE['es']}(?:fecha de )?(?:fin|final|finalizacion|vencimiento|terminacion) (?:del |de la |de su |de ){_C['es']}(?: es)? ?:? ?(?:el )?{_ON}",
    rf"{_THE['it']}{_C['it']} (?:termina|scade|finisce) (?:il |l'){_ON}",
    rf"{_THE['it']}(?:data di )?(?:fine|scadenza|termine) (?:del |della |dell'|di ){_C['it']}(?: e)? ?:? ?(?:il |l')?{_ON}",
    rf"{_THE['pt']}{_C['pt']} (?:termina|vence|expira|acaba|se encerra|encerra) (?:em )?{_ON}",
    rf"{_THE['pt']}(?:data de )?(?:fim|final|termino|vencimento|encerramento) (?:do |da |de seu |de sua |de ){_C['pt']}(?: e)? ?:? ?(?:em )?{_ON}",
    rf"(?:(?:\u044d\u0442\u043e\u0442|\u044d\u0442\u0430|\u044d\u0442\u043e|\u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0438\u0439|\u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0430\u044f|\u0434\u0430\u043d\u043d\u044b\u0439|\u0434\u0430\u043d\u043d\u0430\u044f|\u0432\u0430\u0448|\u0432\u0430\u0448\u0430|\u0432\u0430\u0448\u0435) )?{_WORD}{_C['ru']} (?:\u0434\u0435\u0439\u0441\u0442\u0432\u0443\u0435\u0442 \u0434\u043e|\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u0442\u0435\u043b(?:\u0435\u043d|\u044c\u043d\u0430|\u044c\u043d\u043e) \u0434\u043e|\u0437\u0430\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f|"
    rf"\u043e\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f|\u0438\u0441\u0442\u0435\u043a\u0430\u0435\u0442|\u043f\u0440\u0435\u043a\u0440\u0430\u0449\u0430\u0435\u0442\u0441\u044f|\u0437\u0430\u0432\u0435\u0440\u0448\u0430\u0435\u0442\u0441\u044f|\u0434\u043e) {_ON}",
    rf"(?:\u0434\u0430\u0442\u0430 |\u0434\u0435\u043d\u044c )?(?:\u043e\u043a\u043e\u043d\u0447\u0430\u043d\u0438\w+|\u0438\u0441\u0442\u0435\u0447\u0435\u043d\u0438\w+|\u0437\u0430\u0432\u0435\u0440\u0448\u0435\u043d\u0438\w+|\u043a\u043e\u043d\u0435\u0446) (?:\u0441\u0440\u043e\u043a\u0430 )?(?:\u0434\u0435\u0439\u0441\u0442\u0432\u0438\u044f )?(?:\u044d\u0442\u043e\u0433\u043e |\u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0435\u0433\u043e |\u0434\u0430\u043d\u043d\u043e\u0433\u043e |\u0432\u0430\u0448\u0435\u0433\u043e )?{_WORD}{_C['ru']} ?:? ?(?:[\u2014\u2013-] )?{_ON}",
    rf"\u0441\u0440\u043e\u043a\w* \u0434\u0435\u0439\u0441\u0442\u0432\u0438\u044f (?:\u044d\u0442\u043e\u0433\u043e |\u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0435\u0433\u043e |\u0434\u0430\u043d\u043d\u043e\u0433\u043e |\u0432\u0430\u0448\u0435\u0433\u043e )?{_WORD}{_C['ru']} (?:\u0437\u0430\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f|\u043e\u043a\u0430\u043d\u0447\u0438\u0432\u0430\u0435\u0442\u0441\u044f|\u0438\u0441\u0442\u0435\u043a\u0430\u0435\u0442) {_ON}",
    rf"(?:(?:цей|ця|це|даний|дана|ваш|ваша|ваше) )?{_WORD}{_C['uk']} (?:діє до|дійсн(?:ий|а|е) до|чинн(?:ий|а|е) до|закінчується|спливає|припиняється|завершується|до) {_ON}",
    rf"(?:дата |день )?(?:закінчення|спливу|завершення|припинення|кінець) (?:строку )?(?:дії )?(?:цього |даного |вашого )?{_WORD}{_C['uk']} ?:? ?(?:[\u2014\u2013-] )?{_ON}",
    rf"строк\w* дії (?:цього |даного |вашого )?{_WORD}{_C['uk']} (?:закінчується|спливає) {_ON}",
    rf"(?:(?:यह|आपका|आपकी|इस) )?{_HI_WORD}{_C['hi']} {_HI_ON} (?:को|तक) (?:समाप्त|ख़त्म|पूरा|पूरी|वैध|मान्य)",
    rf"{_HI_WORD}{_C['hi']} (?:की |के )?(?:समाप्ति|अंत)(?: (?:की )?(?:तिथि|तारीख़|दिनांक))? ?:? ?{_HI_ON}",
    rf"{_WORD}{_C['id']}{_ID_THIS} (?:berakhir|habis|berlaku (?:sampai|hingga)(?: dengan)?)(?: pada)?(?: tanggal| tgl\.?)? ?:? ?{_ON}",
    rf"(?:tanggal )?(?:berakhirnya|berakhir|akhir) {_WORD}{_C['id']}{_ID_THIS}(?: adalah)?(?: pada)?(?: tanggal)? ?:? ?{_ON}",
    rf"{_WORD}{_WORD}{_C['tr']}(?: {_C['tr']})? (?:bitis tarihi|bitisi|bitimi|sonu|sona erme tarihi) ?:? ?{_ON}",
    rf"{_WORD}{_C['tr']},? {_ON}(?:'\w+)? (?:tarihinde |guenue )?(?:sona er\w*|biter|bitiyor|bitecek\w*)",
    rf"(?:\u064a\u0646\u062a\u0647\u064a|\u062a\u0646\u062a\u0647\u064a) (?:\u0647\u0630\u0627 |\u0647\u0630\u0647 )?{_C['ar']}(?: \u0641\u064a| \u0628\u062a\u0627\u0631\u064a\u062e| \u064a\u0648\u0645)* ?:? ?{_ON}",
    rf"(?:\u062a\u0627\u0631\u064a\u062e )?(?:\u0646\u0647\u0627\u064a\u0629|\u0627\u0646\u062a\u0647\u0627\u0621|\u0627\u0646\u0642\u0636\u0627\u0621) (?:\u0645\u062f\u0629 )?{_C['ar']} ?:? ?(?:\u0647\u0648 |\u0641\u064a )?{_ON}",
    rf"(?:\u062a\u0627\u0631\u06cc\u062e )?(?:\u067e\u0627\u06cc\u0627\u0646|\u0627\u062a\u0645\u0627\u0645|\u0627\u0646\u0642\u0636\u0627\u06cc?|\u0633\u0631\u0631\u0633\u06cc\u062f) {_C['fa']}(?: {_C['fa']})? ?:? ?{_ON}",
    rf"(?:\u0627\u06cc\u0646 )?{_C['fa']} (?:\u062f\u0631 |\u062a\u0627 )?(?:\u062a\u0627\u0631\u06cc\u062e )?{_ON} (?:\u0628\u0647 )?(?:\u067e\u0627\u06cc\u0627\u0646|\u062a\u0645\u0627\u0645|\u0645\u0646\u0642\u0636\u06cc)",
    rf"\w{{0,4}}{_C['zh']}\w{{0,2}}(?:\u5c4a\u6ee1|\u5230\u671f|\u7ed3\u675f|\u7ec8\u6b62|\u671f\u6ee1)\u65e5?\u671f?(?:\u4e3a|\u662f|:)? ?{_ON}",
    rf"\w{{0,4}}{_C['zh']}(?:\u4e8e|\u5728|\u81f3) ?{_ON}(?:\u5c4a\u6ee1|\u5230\u671f|\u7ed3\u675f|\u7ec8\u6b62|\u671f\u6ee1)",
    rf"\w{{0,4}}{_C['ja']}(?:\u671f\u9593)?\u306e?(?:\u6e80\u4e86|\u7d42\u4e86)\u65e5?(?:\u306f|:)? ?{_ON}", rf"\w{{0,4}}{_C['ja']}(?:\u671f\u9593)?\u306f ?{_ON}(?:\u306b|\u3067)(?:\u6e80\u4e86|\u7d42\u4e86)")
# "Laufzeit: 01.04.2026 bis 31.03.2027"
_SPAN = notice_question.rule(
    rf"(?:{'|'.join(_C.values())}) ?:? ?(?:vom |von |from |du |del |dal |de |dari |mulai |\u0441 |з |із |\u0645\u0646 |\u0627\u0632 )?\ue000 ?(?:bis zum|bis|to|until|-|–|au|al|hasta el|ate|a|sampai dengan|sampai|hingga|s\.d\.|s/d|से|\u043f\u043e|\u0434\u043e|\u062d\u062a\u0649|\u0625\u0644\u0649|\u062a\u0627|\u81f3|\u304b\u3089) ?\ue000")

# the sentence of the clause or of the end is about something else, or about the other side's right, or names no exact day
_OTHER = notice_question.rule(
    r"\bless than|\bif you cancel|\bdo not\b|\bfees?\b|weniger als|\bgebuehr|\bkosten|moins d|\bfrais\b|menos de|penaliza|\bmeno di|\bpenale|\bmenos de|\bmulta|\btaxas?\b|\b\u0448\u0442\u0440\u0430\u0444|\b\u043a\u043e\u043c\u0438\u0441\u0441\u0438|\b\u043d\u0435\u0443\u0441\u0442\u043e\u0439\u043a|daha az|\bceza|\bbedel|(?<!\u0627\u0644)\u0623\u0642\u0644 \u0645\u0646|\u0631\u0633\u0648\u0645|\u06a9\u0645\u062a\u0631 \u0627\u0632|\u062c\u0631\u06cc\u0645\u0647|\u4e0d\u8db3|\u5c11\u4e8e|\u8d39|\u672a\u6e80|\u6599\u91d1",
    r"\b(?:discount|offer|promo\w*|price|bonus|trial|probation\w*|package|option|warranty|landlord|lessor|provider|insurer|employer|earliest|earlier|latest)\b|"
    r"\bnot before\b|\bby the\b|\b(?:we|gym|club|studio|company|operator) (?:may|can|will)\b",
    r"rabatt|angebot|aktion|\bpreis|\bprobe|paket|\boption\b|garantie|vermieter|anbieter|versicherer|arbeitgeber|betreiber|\bwir (?:koennen|duerfen)|"
    r"\b(?:durch|von) uns\b|\b(?:studio|club) (?:kann|darf)|fruehestens|eher als",
    r"remise|\boffre|\bprix\b|\bessai|\bforfait|bailleur|proprietaire|fournisseur|assureur|employeur|nous pouvons|au plus tot|pas avant",
    r"descuento|\boferta|\bprecio|\bprueba|\bpaquete|garantia|arrendador|propietario|proveedor|asegurador|empleador|\bpodemos|como pronto|no antes",
    r"\bsconto|\bofferta|\bprezzo|\bprova\b|pacchetto|garanzia|locatore|proprietario|fornitore|assicuratore|datore|\bpossiamo|al piu presto|non prima",
    r"\bdesconto|\boferta|\bpreco|\bteste\b|\bpacote|garantia|locador|proprietario|fornecedor|operadora|seguradora|empregador|\bpodemos|"
    r"o mais cedo|nao antes",
    r"\u0441\u043a\u0438\u0434\u043a|\u0430\u043a\u0446\u0438[\u044f\u0438\u044e]|\b\u0446\u0435\u043d[\u0430\u044b\u0443]|\u043f\u0440\u043e\u0431\u043d|\b\u043f\u0430\u043a\u0435\u0442|\u0433\u0430\u0440\u0430\u043d\u0442\u0438|\u0430\u0440\u0435\u043d\u0434\u043e\u0434\u0430\u0442\u0435\u043b|\u043d\u0430\u0439\u043c\u043e\u0434\u0430\u0442\u0435\u043b|\u043f\u043e\u0441\u0442\u0430\u0432\u0449\u0438\u043a|\u0441\u0442\u0440\u0430\u0445\u043e\u0432\u0449\u0438\u043a|\u0440\u0430\u0431\u043e\u0442\u043e\u0434\u0430\u0442\u0435\u043b|\u043e\u043f\u0435\u0440\u0430\u0442\u043e\u0440|\b\u043c\u044b (?:\u043c\u043e\u0436\u0435\u043c|\u0432\u043f\u0440\u0430\u0432\u0435)|"
    r"\u043d\u0435 \u0440\u0430\u043d\u0435\u0435|\u0441\u0430\u043c\u043e\u0435 \u0440\u0430\u043d\u043d\u0435\u0435",
    r"знижк|акці[яюї]|\bцін[аиу]|пробн|\bпакет|гаранті|орендодав|наймодав|постачальник|страховик|роботодав|оператор|\bми (?:можемо|маємо право)|не раніше|найраніше|\bштраф|\bкомісі|\bнеустойк",
    r"diskon|potongan harga|penawaran|\bharga\b|uji coba|percobaan|garansi|pemilik|penyedia|perusahaan|penanggung|pemberi kerja|"
    r"\bkami (?:dapat|berhak|bisa|boleh)|paling cepat|tidak sebelum",
    r"indirim|kampanya|\bfiyat|deneme|\bpaket|garanti|ev sahib|kiraya veren|saglayici|isveren|sigortaci|en erken",
    r"(?<!कम )से कम(?! से)|शुल्क|जुर्माना|पेनल्टी|छूट|ऑफ़र|क़ीमत|ट्रायल|पैकेज|वारंटी|गारंटी|मकान ?मालिक|कंपनी|प्रदाता|बीमाकर्ता|नियोक्ता|जल्द से जल्द|से पहले नहीं",
    r"\u062e\u0635\u0645|\u0639\u0631\u0636|\u0633\u0639\u0631|\u062a\u062c\u0631\u0628|\u0628\u0627\u0642\u0629|\u0636\u0645\u0627\u0646|\u0627\u0644\u0645\u0624\u062c\u0631|\u0627\u0644\u0645\u0627\u0644\u0643|\u0645\u0642\u062f\u0645 \u0627\u0644\u062e\u062f\u0645\u0629|\u0627\u0644\u0634\u0631\u0643\u0629|\u0635\u0627\u062d\u0628 \u0627\u0644\u0639\u0645\u0644|\u0623\u0642\u0631\u0628",
    r"\u062a\u062e\u0641\u06cc\u0641|\u067e\u06cc\u0634\u0646\u0647\u0627\u062f|\u0642\u06cc\u0645\u062a|\u0622\u0632\u0645\u0627\u06cc\u0634|\u0628\u0633\u062a\u0647|\u06af\u0627\u0631\u0627\u0646\u062a\u06cc|\u0645\u0648\u062c\u0631|\u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647|\u0645\u0627\u0644\u06a9|\u0634\u0631\u06a9\u062a|\u06a9\u0627\u0631\u0641\u0631\u0645\u0627|\u0632\u0648\u062f\u062a\u0631",
    r"\u4f18\u60e0|\u6298\u6263|\u4ef7\u683c|\u8bd5\u7528|\u5957\u9910|\u623f\u4e1c|\u51fa\u79df|\u516c\u53f8|\u6700\u65e9", r"\u5272\u5f15|\u4fa1\u683c|\u8a66\u7528|\u304a\u8a66\u3057|\u8cb8\u4e3b|\u5927\u5bb6|\u5f53\u793e|\u4e8b\u696d\u8005|\u6700\u77ed")
# a month, a quarter: "three months to the end of a quarter", "by the 1st of the month"
_MONTH = notice_question.rule(r"місяц|month|quarter|\bbulan\b|kuartal|triwulan|महीन|माह|तिमाही|monat|quartal|\u043c\u0435\u0441\u044f\u0446|\u043a\u0432\u0430\u0440\u0442\u0430\u043b|\bmois\b|trimestre|\bmes(?:e|es|i)?\b|\bay(?:in|lik)?\b|ceyrek|\u0634\u0647\u0631|\u0631\u0628\u0639|\u0645\u0627\u0647|\u0641\u0635\u0644|\u6708|\u5b63\u5ea6|\u56db\u534a\u671f")
_WORKDAYS = notice_question.rule(r"робоч\w+ дн|(?:working|business) day|hari kerja|कार्य ?दिवस|कामकाजी दिन|werktag|arbeitstag|jours? ouvr|dias? (?:habil|laborab)|giorni? (?:lavorativ|feriali)|dias? uteis|\u0440\u0430\u0431\u043e\u0447\w+ \u0434\u043d|is guenue|\u0623\u064a\u0627\u0645 \u0639\u0645\u0644|\u064a\u0648\u0645 \u0639\u0645\u0644|\u0631\u0648\u0632 \u06a9\u0627\u0631\u06cc|\u5de5\u4f5c\u65e5|\u55b6\u696d\u65e5")
_RENEWS = notice_question.rule(r"продовж|поновл|renew|extend|perpanjang|diperbarui|pembaruan|नवीनीकरण|नवीकरण|नवीनीकृत|रिन्यू|आगे बढ़|बढ़ जा|बढ़ा द|लिए बढ़|लिए नवी|\u043f\u0440\u043e\u0434\u043b|\u043f\u0440\u043e\u043b\u043e\u043d\u0433|\u0432\u043e\u0437\u043e\u0431\u043d\u043e\u0432\u043b|verlaenger|reconduc|reconduit|renouvel|prolong|prorrog|renov|renuev|rinnov|prorog|\buza|yenile|\u062a\u062c\u062f\u062f|\u062a\u062c\u062f\u064a\u062f|\u062a\u0645\u062f\u064a\u062f|\u064a\u0645\u062f\u062f|\u062a\u0645\u062f\u06cc\u062f|\u7eed|\u5ef6\u957f|\u66f4\u65b0|\u5ef6\u9577")
_YEARS = notice_question.rule(r"\d ?(?:рік|рок(?:и|ів|у)|years?|jahre?|ans?|anos?|tahun|साल|वर्ष|\u0433\u043e\u0434\w*|\u043b\u0435\u0442|ann[oi]|yil|\u0633\u0646\u0629|\u0633\u0646\u0648\u0627\u062a|\u0633\u0627\u0644|\u5e74)")  # "extended by 1 year"
# two periods as one: "two to three months", "one or two months"
_RANGE = notice_question.rule(r"(?:\d|\b(?:one|two|three|four|six|eine?n?|zwei|drei|vier|sechs|une?|deux|trois|uno?|dos|tres|due|tre|uma?|dois|duas|\u043e\u0434\u0438\u043d|\u043e\u0434\u043d\u043e\u0433\u043e|\u0434\u0432\u0430|\u0434\u0432\u0443\u0445|\u0442\u0440\u0438|\u0442\u0440\u0435\u0445|\u0448\u0435\u0441\u0442\u044c|\u0448\u0435\u0441\u0442\u0438|двох|трьох|шість|шести|bir|iki|uec|satu|dua|tiga|empat|enam|एक|दो|तीन|छह))"
               r"\s*(?:-|–|to|or|and|bis|oder|und|a|ou|et|o|y|e|\u0434\u043e|\u0438\u043b\u0438|\u0438|або|чи|та|і|ila|veya|ve|sampai|hingga|atau|dan|से|या|और)\s*$")
# what else may be said about cancelling: its form, that it has to arrive, that the contract is renewed without it
_FORM = notice_question.rule(
    r"writing|written|by (?:letter|post|e-?mail)|arrive|reach|receiv|tertulis|melalui (?:surat|pos|e-?mail)|diterima|लिखित|पत्र द्वारा|डाक|ईमेल|प्राप्त हो|पहुँच|schriftlich|textform|brief|eingeh|eingegangen|eingang|zugeh|ecrit|lettre|courrier|parven|recept|escrito|carta|correo|recib|"
    r"scritt|lettera|raccomandata|perven|receb|correspondencia|\u043f\u0438\u0441\u044c\u043c\u0435\u043d\u043d|\u043f\u0438\u0441\u044c\u043c\u043e\u043c|\u043f\u043e\u0447\u0442|\u043f\u043e\u043b\u0443\u0447\u0435\u043d|\u043f\u043e\u0441\u0442\u0443\u043f|письмов|листом|пошт|отриман|надійш|yazili|mektup|posta|ulas|\u062e\u0637\u064a|\u0643\u062a\u0627\u0628|\u0631\u0633\u0627\u0644\u0629|\u06a9\u062a\u0628\u06cc|\u0646\u0627\u0645\u0647|\u4e66\u9762|\u4e66\u4fe1|\u9001\u8fbe|\u66f8\u9762|\u5230\u9054")
# anywhere in the passages: the contract was changed or is cancelled already
_DOUBT = notice_question.rule(
    r"\bamendment\b|\baddendum|supersed|\breplace[ds]\b|\bnow (?:ends|runs|expires)|\bnew contract|\byour (?:cancellation|notice|termination) (?:of|dated|has|is|was)\b|"
    r"\bwe (?:hereby )?confirm|\b(?:is|been) confirmed|been (?:cancel|terminat)|\bstatutory",
    r"nachtrag|\baenderung(?: vom| zum| des| der|:)|aenderungsvereinbarung|vertragsaenderung|geaendert|\bersetzt|neuer vertrag|\bihre kuendigung (?:vom|zum|haben|ist|wurde)|"
    r"\bbestaetigen wir|\bwir bestaetigen|wir erhalten|gesetzliche",
    r"\bavenant|\bremplac|\bmodificatif|nouveau contrat|\bvotre resiliation (?:du|est|a)\b|\bnous confirmons|avons (?:bien )?recu",
    r"\badenda|\bmodificacion|sustitu|nuevo contrato|\bsu (?:cancelacion|baja) (?:del?|ha|fue)\b|\bconfirmamos|hemos recibido",
    r"\bmodifica\b|\bintegrazione|sostitu|nuovo contratto|\bsua disdetta (?:del|e)\b|\bconfermiamo|abbiamo ricevuto",
    r"\baditivo|\baditamento|\balteracao contratual|substitu|novo contrato|\bseu cancelamento (?:d[oa]|foi|e)\b|\bconfirmamos|recebemos",
    r"\u0434\u043e\u043f\u043e\u043b\u043d\u0438\u0442\u0435\u043b\u044c\u043d\w+ \u0441\u043e\u0433\u043b\u0430\u0448\u0435\u043d\u0438|\u0434\u043e\u043f\u0441\u043e\u0433\u043b\u0430\u0448\u0435\u043d\u0438|\u0438\u0437\u043c\u0435\u043d\u0435\u043d\u0438\w+ (?:\u043a \u0434\u043e\u0433\u043e\u0432\u043e\u0440\u0443|\u0434\u043e\u0433\u043e\u0432\u043e\u0440\u0430|\u0443\u0441\u043b\u043e\u0432\u0438\u0439)|\u0437\u0430\u043c\u0435\u043d\u044f\u0435\u0442|\u0437\u0430\u043c\u0435\u043d\u0435\u043d|\u043d\u043e\u0432\w+ \u0434\u043e\u0433\u043e\u0432\u043e\u0440|"
    r"\b\u0432\u0430\u0448\u0435 (?:\u0437\u0430\u044f\u0432\u043b\u0435\u043d\u0438\u0435|\u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\u0435) \u043e \u0440\u0430\u0441\u0442\u043e\u0440\u0436\u0435\u043d\u0438\u0438|\b\u043f\u043e\u0434\u0442\u0432\u0435\u0440\u0436\u0434\u0430\u0435\u043c|\u043c\u044b \u043f\u043e\u043b\u0443\u0447\u0438\u043b\u0438",
    r"додатков\w+ угод|змін\w+ (?:до договору|договору|умов)|замінює|замінен|нов\w+ догов[іо]р|\bваш[ауе] (?:заяв\w+|повідомленн\w+) про розірванн|\bпідтверджуємо|ми отримали",
    r"संशोधन|परिशिष्ट|नया अनुबंध|नए अनुबंध|की जगह ले|आपक[ाेी] (?:रद्दीकरण|नोटिस|सूचना)|पुष्टि करते हैं|हमें (?:आपका|आपकी) [^.]{0,30}(?:मिला|मिली|प्राप्त)",
    r"\badendum|amandemen|perubahan (?:kontrak|perjanjian)|menggantikan|digantikan|(?:kontrak|perjanjian) baru|(?:pengakhiran|pembatalan|pemberitahuan) anda\b|"
    r"\bkami (?:meng)?konfirmasi|telah kami terima|kami telah menerima",
    r"ek protokol|zeyil|tadil|soezlesme\w* degisikli|degisiklik (?:protokol|soezlesme|tarihli)|yerine gec|yeni soezlesme|fesih bildiriminiz|iptal talebiniz|onayl|teyit ed",
    r"\u0645\u0644\u062d\u0642 (?:\u0639\u0642\u062f|\u0627\u0644\u0639\u0642\u062f|\u0644\u0644\u0639\u0642\u062f|\u0631\u0642\u0645|\u0628\u062a\u0627\u0631\u064a\u062e)|\u062a\u0639\u062f\u064a\u0644|\u064a\u062d\u0644 \u0645\u062d\u0644|\u0639\u0642\u062f \u062c\u062f\u064a\u062f|\u0625\u0644\u063a\u0627\u0624\u0643|\u0646\u0624\u0643\u062f|\u0627\u0633\u062a\u0644\u0645\u0646\u0627|(?<!\u064a)\u062a\u0645 \u0625\u0644\u063a\u0627\u0621",
    r"\u0645\u062a\u0645\u0645|\u0627\u0644\u062d\u0627\u0642\u06cc\u0647|\u0627\u0635\u0644\u0627\u062d\u06cc\u0647|\u062c\u0627\u06cc\u06af\u0632\u06cc\u0646|\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u062c\u062f\u06cc\u062f|\u062a\u0623\u06cc\u06cc\u062f \u0645\u06cc|\u062f\u0631\u06cc\u0627\u0641\u062a \u0634\u062f|\u0644\u063a\u0648 \u0634\u062f|\u0641\u0633\u062e \u0634\u062f",
    r"\u8865\u5145\u534f\u8bae|\u5408\u540c\u53d8\u66f4|\u53d8\u66f4(?:\u534f\u8bae|\u4e3a)|\u4fee\u8ba2|\u65b0\u5408\u540c|\u786e\u8ba4(?:\u60a8|\u8d35\u65b9|\u6536\u5230)|\u5df2\u786e\u8ba4|\u5df2\u6536\u5230", r"\u899a\u66f8|\u5951\u7d04\u5909\u66f4|\u5909\u66f4(?:\u5951\u7d04|\u5408\u610f)|\u65b0\u5951\u7d04|\u78ba\u8a8d(?:\u3044\u305f|\u3057)|\u53d7\u9818")
# it goes on from month to month or can be ended at any time: no one last day
_ANY_TIME = notice_question.rule(
    r"\bat any time|month[- ]to[- ]month|kapan saja|kapan pun|kapanpun|sewaktu-waktu|setiap saat|tanpa batas waktu|waktu tidak tertentu|bulan ke bulan|किसी भी समय|कभी भी|अनिश्चित ?काल|अनिश्चित अवधि|महीने-दर-महीने|\bmonthly (?:rolling|basis|contract)|\bruns? (?:on )?monthly|cancel\w* monthly|indefinite|jederzeit|monatlich (?:kuendbar|zu kuendigen)|unbestimmte|"
    r"a tout moment|indeterminee|sans engagement|mois par mois|en cualquier momento|indefinid|mes a mes|in (?:qualsiasi|ogni) momento|indeterminat|mese per mese|"
    r"a qualquer momento|indeterminad|\u0432 \u043b\u044e\u0431\u043e\u0435 \u0432\u0440\u0435\u043c\u044f|\u0432 \u043b\u044e\u0431\u043e\u0439 \u043c\u043e\u043c\u0435\u043d\u0442|\u043d\u0435\u043e\u043f\u0440\u0435\u0434\u0435\u043b\u0435\u043d\u043d|\u0431\u0435\u0441\u0441\u0440\u043e\u0447\u043d|"
    r"[ув] будь-який (?:час|момент)|безстроков|невизначен|"
    r"(?:dilediginiz|istediginiz|her) zaman|belirsiz suere|aylik olarak|aydan aya|\u0641\u064a \u0623\u064a \u0648\u0642\u062a|\u0627\u0644\u0639\u0642\u062f \u0634\u0647\u0631\u064a|\u063a\u064a\u0631 \u0645\u062d\u062f\u062f|\u0647\u0631 (?:\u0632\u0645\u0627\u0646|\u0648\u0642\u062a|\u0645\u0648\u0642\u0639)|\u0645\u0627\u0647 \u0628\u0647 \u0645\u0627\u0647|\u0646\u0627\u0645\u062d\u062f\u0648\u062f|\u968f\u65f6|\u6309\u6708|\u65e0\u56fa\u5b9a\u671f\u9650|"
    r"\u3044\u3064\u3067\u3082|1\u304b\u6708\u5358\u4f4d|\u671f\u9593\u306e\u5b9a\u3081\u306e\u306a\u3044")
# words about cancelling that date_facts.NOTICE does not hold
_CANCEL = re.compile(date_facts.NOTICE.pattern + r"|withdraw|mengakhiri|diakhiri|pengakhiran|membatalkan|dibatalkan|pembatalan|berhenti berlangganan|pemutusan (?:kontrak|perjanjian)|k[üu]e?ndbar|\bcong[ée]\b|d[ée]nonc|\bavis\w*|\bbaja\b|disdi[rc]|rescis|रद्द|समाप्त\s+कर|समाप्ति\s+(?:की\s+)?(?:सूचना|नोटिस)|नोटिस|कैंसिल|\u0440\u0430\u0441\u0442\u043e\u0440\u0433|\u0440\u0430\u0441\u0442\u043e\u0440\u0436|\u043e\u0442\u043a\u0430\u0437\w* \u043e\u0442 \u0434\u043e\u0433\u043e\u0432\u043e\u0440\u0430|розірв|відмов\w* від договору|\u0625\u0644\u063a\u0627\u0621|\u0627\u0644\u063a\u0627\u0621|\u0644\u063a\u0648", re.IGNORECASE)
# Arabic "one month before" has no number
_ONE = re.compile(r"\u0642\u0628\u0644\s+(?P<unit>\u0634\u0647\u0631|\u0623\u0633\u0628\u0648\u0639)(?!\w)")


@dataclass
class Sentence:
    written: str
    marked: str  # folded, \ue000 for a date, \ue001 for a period
    dates: List[date]
    periods: List[Tuple[int, str]]

    @property
    def cancels(self) -> bool:
        return bool(_CANCEL.search(self.written))

    @property
    def may_change(self) -> bool:
        """Says more about cancelling than its form or that the contract is renewed without it (a heading says nothing)."""
        return self.cancels and len(self.marked.split()) > 3 and not _FORM.search(self.marked) and not _RENEWS.search(self.marked)

    @property
    def is_notice(self) -> bool:
        """About cancelling, with a number, a date or a period; or a period before the end of the contract."""
        return bool(_CLAUSE.search(self.marked) or (self.cancels and (re.search(r"[\d\ue000\ue001]", self.marked) or _WORKDAYS.search(self.marked))))


@dataclass
class Notice:
    file: str
    n: int
    unit: str    # "days", "weeks" or "months"
    end: date    # the end of the contract as written
    last: date   # the end minus the period


def _read(sentence: str) -> Sentence:
    from app.services import date_check
    spans = []
    for start, stop, day, _ in date_check._dated(sentence):
        spans.append((start, stop, day))
    found = date_facts.period_spans(sentence) + [(m.start("unit"), m.end("unit"), 1, "months" if m.group("unit") == "\u0634\u0647\u0631" else "weeks")
                                                 for m in _ONE.finditer(sentence)]
    out, at, dates, periods = "", 0, [], []
    for start, stop, what in sorted(spans + [(a, b, (n, unit)) for a, b, n, unit in found], key=lambda x: (x[0], -x[1])):
        if start < at:
            continue
        out, at = out + sentence[at:start] + ("\ue001" if isinstance(what, tuple) else "\ue000"), stop
        (periods if isinstance(what, tuple) else dates).append(what)
    marked = re.sub(r"^(?:[^\w\ue000\ue001]|\d+[.)])+", "", notice_question.fold(out + sentence[at:])).strip()
    return Sentence(sentence.strip(), marked, dates, periods)


def _documents(passages: str) -> Dict[str, List[Sentence]]:
    """The sentences of every document, each once (passages can overlap). As written: what StarkLLM adds for the model
    behind a number or a date ("\u06f2\u06f9 (29)", "(= Saturday, 20 March 2027)") would read as a second one."""
    from app.services import contract_end, digit_notes, solar_hijri
    out: Dict[str, List[Sentence]] = {}
    for name, text in contract_end._blocks(digit_notes.strip(solar_hijri.strip(passages))):
        held = out.setdefault(name, [])
        for s in notice_question.sentences(normalize_digits(text)):
            if s.strip() not in [x.written for x in held]:
                held.append(_read(s))
    return out


def _end(s: Sentence) -> Optional[date]:
    """The end of the contract when the sentence gives it, also as the end of a minimum term."""
    if _OTHER.search(s.marked):
        return None
    if contract_terms.has_term(s.written):
        ends = contract_terms.ends_in(s.written)
        return ends[0] if len(ends) == 1 else None
    if len(s.dates) == 2 and s.dates[0] < s.dates[1] and _SPAN.match(s.marked):
        return s.dates[1]
    return s.dates[0] if len(s.dates) == 1 and _ENDS.match(s.marked) else None


def _clause(s: Sentence) -> Optional[Tuple[int, str]]:
    """The period of the customer's own notice before the end of the contract, when the sentence says nothing else."""
    found = list(_CLAUSE.finditer(s.marked))
    numbers = re.search(r"\d", _YEARS.sub("", s.marked) if _RENEWS.search(s.marked) else s.marked)
    if len(found) != 1 or not s.cancels or s.dates or numbers or _OTHER.search(s.marked) or _MONTH.search(s.marked):
        return None
    at = s.marked.index("\ue001", found[0].start())
    marks = [m.start() for m in re.finditer("\ue001", s.marked)]
    if _RANGE.search(s.marked[:at]) or any(p != at and not _RENEWS.search(s.marked[max(0, p - 30):p + 12]) for p in marks):
        return None
    return s.periods[marks.index(at)]


def _one_contract(documents: Dict[str, List[Sentence]]) -> Optional[str]:
    """The one document with a notice or an end of a contract, None with two or with a doubt."""
    for held in documents.values():  # a parcel message that can be "changed" is no contract
        if any(_DOUBT.search(s.marked) for s in held) and any(s.cancels or _CONTRACT.search(s.marked) for s in held):
            return None
    contracts = [name for name, held in documents.items()
                 if any(s.is_notice or _ENDS.match(s.marked) or _SPAN.match(s.marked) or contract_terms.has_term(s.written) for s in held)]
    return contracts[0] if len(contracts) == 1 else None


def last_day(question: str, passages: str, today: date) -> Optional[Notice]:
    """The last day to give notice, None when the contract or the question leaves a doubt or the contract is over."""
    from app.services import notice_periods
    documents = _documents(passages)
    file = _one_contract(documents)
    if file is None:
        return None
    held = documents[file]
    ends = [s for s in held if _end(s)]
    clauses = [s for s in held if s.is_notice and s not in ends]
    if len(ends) != 1 or len(clauses) != 1 or not _clause(clauses[0]):
        return None
    end, (n, unit) = _end(ends[0]), _clause(clauses[0])
    if end < today or {d for s in held for d in s.dates if d >= today} != {end} \
            or any(contract_terms.has_term(s.written) or s.may_change for s in held if s not in (ends[0], clauses[0])) \
            or any(_ANY_TIME.search(s.marked) for s in held):
        return None
    if not notice_question.only_the_last_day(notice_question.fold(question), notice_question.fold(f"{file} {held[0].written} {ends[0].written}"),
                                             notice_question.fold(" ".join(s.written for s in held))):
        return None
    return Notice(file, n, unit, end, notice_periods._back(end, n, unit, ends[0].written))


def running(question: str, passages: str, today: date) -> Optional[Tuple[int, str]]:
    """The one notice period that runs from the day of the notice, for a question that names that day."""
    if not _CANCEL.search(normalize_digits(question)) or not (date_facts._TODAY.search(question) or date_facts.dates_in(question)):
        return None
    documents = _documents(passages)
    file = _one_contract(documents)
    if file is None:
        return None
    notices = [s for s in documents[file] if s.is_notice]
    others = [s for s in documents[file] if not s.is_notice]
    periods = {p for s in notices for p in s.periods}
    if len(periods) != 1 or any(s.dates or _CLAUSE.search(s.marked) or _WORKDAYS.search(s.marked) for s in notices) \
            or any(_OTHER.search(s.marked) or _MONTH.search(s.marked) for s in notices if s.periods):
        return None
    if any(d > today for s in others if _CONTRACT.search(s.marked) for d in s.dates) or any(contract_terms.binds(s.written) for s in others):
        return None
    return periods.pop()


def periods(passages: str) -> List[Tuple[int, str]]:
    """The periods in the sentences about cancelling or a renewal: never plainly counted from today."""
    return [p for held in _documents(passages).values() for s in held if s.is_notice or _RENEWS.search(s.marked) for p in s.periods]


def renewals(passages: str, question: str) -> List[Tuple[int, str]]:
    """The lengths of a renewal, in the documents or in the question ("so that it is not extended by 3 months")."""
    sentences = [s for held in _documents(passages).values() for s in held] + [_read(normalize_digits(question))]
    return [p for s in sentences if _RENEWS.search(s.marked) for p in s.periods]


FACT = "- last day to give notice"


def _three(p: Notice, cal: str, today: date) -> Tuple[str, str, str, str]:
    """The end, the period, the day and where today stands."""
    state = ("this day has passed, too late for this end; what follows is said by the contract" if p.last < today else
             "this is today" if p.last == today else "still ahead")
    return date_facts.say(p.end, cal), f"{p.n} {p.unit[:-1] if p.n == 1 else p.unit}", date_facts.say(p.last, cal), state


def fact(p: Notice, cal: str, today: date) -> str:
    """The line of the DATE FACTS."""
    end, period, last, state = _three(p, cal, today)
    return (f"{FACT}{f' ([{p.file}])' if p.file else ''}: {last}, that is {end} (the end of the contract as written) minus {period} "
            f"(the notice period as written); {state}.")


def reminder(question: str, passages: str, today: date, cal: str, prompt: str) -> Optional[str]:
    """What stands behind the question: the three dates to check, or how to answer without a day. None: another question."""
    from app.services import contract_end
    if notice_question.writes(question) or not notice_question.about_the_end(question):
        return None
    today = date_facts.stated_today(question) or today
    p = last_day(question, passages, today) if FACT in prompt else None
    if p:
        end, period, last, state = _three(p, cal, today)
        return (f"Worked out by StarkLLM from the contract{f' [{p.file}]' if p.file else ''}: end of the contract as written: {end}; notice "
                f"period as written: {period} before the end; last day to give notice: {last} ({state}). Show these three in the answer, the "
                "dates with day, month and year, so that the person can check them against the contract. Name no other day as the last one.")
    if (notice_question.from_today(question) and contract_end.RULE in prompt) or "\n- notice period of the documents: " in prompt \
            or not any(s.cancels or s.is_notice for held in _documents(passages).values() for s in held):
        return None
    # 20 Dec 2026, 112 answers of real models: with these words 2 to 4 were wrong, with the ones before 38
    return ("If the question is about ending a contract: StarkLLM could not work out the last day to cancel with certainty. Name no last "
            "day, do not calculate one, and do not say whether it is still in time or too late. Quote the notice clause and the end date "
            "as written, say what is unclear, and recommend checking with the provider.")
