"""Is the question about this contract, and about the ordinary notice? (notice_answer.py)

Review of 20 Dec 2026: "Can I still cancel my flight?" beside a gym contract was ordered to begin with "Yes, you still have
time", and "Kann ich wegen der Preiserh\u00f6hung noch k\u00fcndigen?" with "Nein, daf\u00fcr ist es zu sp\u00e4t", though the contract gave a
right of its own for that case.

Arabic, Persian, Chinese and Japanese as escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable

# things with a cancellation of their own that are no contract with a term
_OTHER = re.compile(
    r"\b(?:flights?|airline|dentist|doctor|appointments?|hotels?|bookings?|reservations?|tickets?|trips?|meetings?|restaurant|concert|my order|the order|parcel|delivery)\b|"
    r"\b(?:\w*fl[\u00fcu]ge?|zahn\w*|\w*arzt\w*|friseur\w*|\w*hotel\w*|\w*buchung|reservierung|\w*ticket|\w*reise|\w*bestellung|\w*lieferung|treffen|besprechung)\b|"
    r"\b(?:vols?|avion|dentiste|m[\u00e9e]decin|rendez-vous|h[\u00f4o]tel|r[\u00e9e]servation|billets?|voyage|commande|livraison|r[\u00e9e]union)\b|"
    r"\b(?:vuelo|avi[\u00f3o]n|dentista|m[\u00e9e]dico|cita|reserva|billetes?|viaje|pedido|entrega|reuni[\u00f3o]n)\b|"
    r"\b(?:volo|aereo|appuntamento|albergo|prenotazione|bigliett[oi]|viaggio|ordine|consegna|riunione)\b|"
    r"\b(?:u[\u00e7c]u[\u015fs]\w*|u[\u00e7c]a[\u011fgk]\w*|di[\u015fs][\u00e7c]i\w*|di[\u015fs] hekim\w*|doktor\w*|randevu\w*|otel\w*|rezervasyon\w*|bilet\w*|seyahat\w*|sipari[\u015fs]\w*|toplant[\u0131i]\w*)|"
    r"\u0631\u062d\u0644\u062a|\u0631\u062d\u0644\u0629|\u0637\u064a\u0631\u0627\u0646|\u0637\u0627\u0626\u0631\u0629|\u0637\u0628\u064a\u0628|\u0623\u0633\u0646\u0627\u0646|\u0641\u0646\u062f\u0642|\u062d\u062c\u0632|\u062a\u0630\u0643\u0631|\u0637\u0644\u0628\u064a|\u0627\u062c\u062a\u0645\u0627\u0639|\u067e\u0631\u0648\u0627\u0632|\u0647\u0648\u0627\u067e\u06cc\u0645\u0627|\u062f\u0646\u062f\u0627\u0646|\u062f\u06a9\u062a\u0631|\u067e\u0632\u0634\u06a9|\u0647\u062a\u0644|\u0631\u0632\u0631\u0648|\u0628\u0644\u06cc\u062a|\u0628\u0644\u06cc\u0637|\u0633\u0641\u0627\u0631\u0634|\u0633\u0641\u0631|\u062c\u0644\u0633\u0647|"
    r"\u822a\u73ed|\u673a\u7968|\u6a5f\u7968|\u98de\u673a|\u98db\u6a5f|\u7259\u533b|\u7259\u91ab|\u533b\u751f|\u91ab\u751f|\u9884\u7ea6|\u9810\u7d04|\u9152\u5e97|\u5bbe\u9986|\u65c5\u9986|\u98ef\u5e97|\u9884\u8ba2|\u9810\u8a02|\u8ba2\u5355|\u8a02\u55ae|\u8f66\u7968|\u8eca\u7968|\u65c5\u884c|\u4f1a\u8bae|\u6703\u8b70|\u30d5\u30e9\u30a4\u30c8|\u822a\u7a7a\u5238|\u98db\u884c\u6a5f|\u6b6f\u533b\u8005|\u6b6f\u79d1|\u75c5\u9662|\u4e88\u7d04|\u30db\u30c6\u30eb|\u6ce8\u6587|\u5207\u7b26|\u30c1\u30b1\u30c3\u30c8|\u4f1a\u8b70", re.IGNORECASE)
# a contract with a term
_CONTRACT = re.compile(
    r"\b(?:contracts?|agreements?|memberships?|subscriptions?|polic(?:y|ies))\b|vertr[a\u00e4]g|mitgliedschaft|\babo(?:s|nnements?)?\b|\bcontrats?\b|\badh[\u00e9e]sion|\bcontratos?\b|\bsuscripci|\bmembres[\u00edi]a|\bp[\u00f3o]liza|"
    r"\bcontratt|\babbonament|\biscrizion|\bpolizz|\bs[\u00f6o]zle[\u015fs]me|\b[\u00fcu]yeli|\babonel|\u0639\u0642\u062f|\u0627\u0634\u062a\u0631\u0627\u0643|\u0639\u0636\u0648\u064a\u0629|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0639\u0636\u0648\u06cc\u062a|\u0627\u0634\u062a\u0631\u0627\u06a9|\u0622\u0628\u0648\u0646\u0645\u0627\u0646|\u5408\u540c|\u5408\u7ea6|\u5408\u7d04|\u4f1a\u5458|\u6703\u54e1|\u4f1a\u7c4d|\u8ba2\u9605|\u8a02\u95b1|\u89e3\u7ea6|\u89e3\u7d04|\u5951\u7d04|\u4f1a\u54e1|\u30b5\u30d6\u30b9\u30af", re.IGNORECASE)
# kinds of contracts: a question about one of them needs a document about the same kind
_KINDS = [re.compile(p, re.IGNORECASE) for p in (
    r"\bgym\b|\bmembership|mitglied|\bmembres|\b[\u00fcu]yeli|\u0639\u0636\u0648\u064a\u0629|\u0639\u0636\u0648\u06cc\u062a|\u4f1a\u5458|\u6703\u54e1|\u4f1a\u54e1|\bfitness|\bstudio|\bsports?\b|\bsalle de|\bgimnasio|\bpalestra|\bspor\b|\u0627\u0644\u0646\u0627\u062f\u064a|\u0646\u0627\u062f\u064a|\u0628\u0627\u0634\u06af\u0627\u0647|\u5065\u8eab|\u4f53\u80b2|\u30b8\u30e0|\u30b9\u30dd\u30fc\u30c4|\u30d5\u30a3\u30c3\u30c8\u30cd\u30b9",
    r"\blease|\brent\w*\b|\btenan\w*|\bflat\b|\bapartment|\w*miet(?!glied)|\bwohnung|\bbail\b|\bloyer|\blocation\b|\bappartement|\balquiler|\barrend|\bpiso\b|\baffitto|\blocazione|\bappartamento|\bkira|\bdaire|\u0625\u064a\u062c\u0627\u0631|\u0634\u0642\u0629|\u0627\u062c\u0627\u0631\u0647|\u0622\u067e\u0627\u0631\u062a\u0645\u0627\u0646|\u79df|\u623f|\u8cc3\u8cb8|\u5bb6\u8cc3|\u30a2\u30d1\u30fc\u30c8",
    r"\bphone|\bmobile\b|\binternet|\bbroadband|\btelefon|\bhandy|\bmobilfunk|\bdsl\b|\bt[\u00e9e]l[\u00e9e]phon|\bbox\b|\btel[\u00e9e]fon|\bm[\u00f3o]vil|\bcellulare|\bcep\b|\bhatt|\u0647\u0627\u062a\u0641|\u0625\u0646\u062a\u0631\u0646\u062a|\u0627\u0644\u0625\u0646\u062a\u0631\u0646\u062a|\u0645\u0648\u0628\u0627\u06cc\u0644|\u062a\u0644\u0641\u0646|\u0627\u06cc\u0646\u062a\u0631\u0646\u062a|\u624b\u673a|\u624b\u6a5f|\u5bbd\u5e26|\u5bec\u983b|\u7535\u8bdd|\u30b9\u30de\u30db|\u643a\u5e2f|\u30cd\u30c3\u30c8|\u96fb\u8a71|\u5149\u56de\u7dda",
    r"\binsur|versicher|\bassuranc|\bseguro|\bassicuraz|\bsigorta|\u062a\u0623\u0645\u064a\u0646|\u0628\u06cc\u0645\u0647|\u4fdd\u9669|\u4fdd\u96aa|\u4fdd\u967a",
    r"\bemploy|\bjob\b|\barbeits|\bemploi|\bcontrat de travail|\bempleo|\bcontrato de trabajo|\bcontratto di lavoro|\bi[\u015fs] s[\u00f6o]zle|\u0639\u0642\u062f \u0627\u0644\u0639\u0645\u0644|\u0648\u0638\u064a\u0641|\u0634\u063a\u0644|\u0642\u0631\u0627\u0631\u062f\u0627\u062f \u06a9\u0627\u0631|\u52b3\u52a8|\u52de\u52d5|\u5de5\u4f5c|\u96c7\u4f63|\u96c7\u7528|\u52b4\u50cd|\u4ed5\u4e8b",
    r"\belectric|\benergy|\bgas\b|\bstrom|\benergie|\b[\u00e9e]lectricit|\belectricidad|\bluz\b|\belettric|\bluce\b|\belektrik|\bdo[\u011fg]al ?gaz|\u0643\u0647\u0631\u0628\u0627\u0621|\u0627\u0644\u063a\u0627\u0632|\u0628\u0631\u0642|\u06af\u0627\u0632|\u7535\u529b|\u4f9b\u7535|\u71c3\u6c14|\u96fb\u6c17|\u30ac\u30b9",
    r"\bleasing|\bcar\b|\bparking|\bgarage|\bstellplatz|\bparkplatz|\bauto\b|\bvoiture|\bcoche\b|\bmacchina\b|\bara[\u00e7c]\b|\u0633\u064a\u0627\u0631\u0629|\u0645\u0648\u0642\u0641|\u062e\u0648\u062f\u0631\u0648|\u0645\u0627\u0634\u06cc\u0646|\u067e\u0627\u0631\u06a9\u06cc\u0646\u06af|\u6c7d\u8f66|\u8f66\u4f4d|\u505c\u8f66|\u99d0\u8eca|\u81ea\u52d5\u8eca",
    r"\bnewspaper|\bmagazine|\bstreaming|\bnetflix|\bspotify|\bsoftware|\bcloud\b|\bzeitung|\bzeitschrift|\bjournal\b|\bperi[\u00f3o]dico|\brevista|\bgiornale|\brivista|\bgazete|\bdergi|\u0635\u062d\u064a\u0641\u0629|\u0645\u062c\u0644\u0629|\u0631\u0648\u0632\u0646\u0627\u0645\u0647|\u0645\u062c\u0644\u0647|\u62a5\u7eb8|\u6742\u5fd7|\u65b0\u805e|\u96d1\u8a8c")]
# words that name nothing: with these alone "can I still cancel?" means the contract
_PLAIN = re.compile(
    r"can|could|may|am|is|it|do|to|or|in|be|for|of|my|the|have|got|left|already|missed|enough|possible|please|now|today|time|late|able|allowed|get|out|deadline|thing|"
    r"kann|darf|ich|ist|es|zu|um|oder|habe|mich|schon|heute|jetzt|bitte|rechtzeitig|fristgerecht|moeglich|verpasst|versaeumt|genug|genuegend|ueberhaupt|eigentlich|frist|beenden|"
    r"puis|peux|est|il|je|ou|ai|a|puedo|es|para|o|e|per|trop|deja|delai|maintenant|aujourd|hui|possible|demasiado|muy|hoy|ahora|tarde|plazo|baja|rescindir|estoy|"
    r"troppo|sono|oggi|adesso|disdetta|dare|posso|cok|mu|mi|gec|su|simdi|bugun|fesh\w*|edebil\w*|eder\w*|icin|var|mi\w*|kal\w*|yet\w*", re.IGNORECASE)
# a special right can stand behind the question: a price increase, a move, illness, a defect, a death, the withdrawal within 14 days
REASON = re.compile(
    r"\bbecause\b|\bdue to\b|\bon account of\b|\bpric\w+|\brent (?:increase|rise)|\bincreas\w*|\brais(?:e|ed|ing)\b|\bmore expensive|\bmov(?:e|ed|ing)\b|\brelocat\w*|\bill(?:ness)?\b|\bsick\w*|\binjur\w*|\bdisease|\bpregnan\w*|\bdefect\w*|\bbroken\b|\bfault\w*|"
    r"\bd(?:eath|ied|ead|eceased)\b|\bpassed away|\bwithdraw\w*|\bcooling[- ]off|\brevoke\w*|\bspecial\b|\bextraordinary|\bexceptional|\bimmediate\w*|\blost my job|"
    r"\bwegen\b|\baufgrund\b|\bweil\b|\w*erh[\u00f6o]hung\w*|\berh[\u00f6o]h\w*|\bteurer|\bumzug\w*|\bum(?:ziehe\w*|gezogen)|\bzieh\w*|\bwegz[iu]\w*|\w*krank\w*|\bverletz\w*|\bschwanger\w*|\bm[\u00e4a]ng\w*|\bmangel\w*|\bdefekt\w*|\bkaputt\w*|\bfunktioniert|"
    r"\btod(?:es\w*)?\b|\bgestorben|\bverstorben\w*|\bverstarb|\bwiderruf\w*|\bwiderrufen|\bsonder\w*|\bau[\u00dfs]+erordentlich\w*|\bfristlos\w*|\barbeitslos\w*|"
    r"\bparce qu|\b[\u00e0a] cause|\ben raison|\bsuite [\u00e0a]|\bhausse|\baugment\w*|\bd[\u00e9e]m[\u00e9e]nag\w*|\bmalad\w*|\bbless[\u00e9e]|\bd[\u00e9e]fau\w*|\bd[\u00e9e]fect\w*|\ben panne|\bd[\u00e9e]c[\u00e8\u00e9e]\w*|\bmort\b|\br[\u00e9e]tract\w*|\bexceptionnel\w*|"
    r"\bporque\b|\bdebido|\ba causa|\bsubid\w*|\bsubi[\u00f3o]|\baument\w*|\bincremento|\bmud(?:o|ar\w*|anza)\b|\benferm\w*|\bdefect\w*|\baver[\u00edi]\w*|\bfalleci\w*|\bmuert\w*|\bmuri[\u00f3o]|\bdesist\w*|\bextraordinari\w*|"
    r"\bperch[\u00e9e]|\bper via|\bper motivi|\brincar\w*|\btrasloc\w*|\btrasferi\w*|\bmalat\w*|\bdifett\w*|\bguast\w*|\bdecess\w*|\bdecedut\w*|\bmort[eo]\b|\bripensament\w*|\brecesso entro|"
    r"\bnedeniyle|\by[\u00fcu]z[\u00fcu]nden|\bdolay[\u0131i]|\bsebebiyle|\bzam(?:m\w*|lar\w*|dan)?\b|\bfiyat\w*|\bart[\u0131i][\u015fsr]\w*|\bta[\u015fs][\u0131i]n\w*|\bhasta(?:l\w*|y\w*|(?= ol))|\bar[\u0131i]za\w*|\bbozu\w*|\bkusur\w*|\bay[\u0131i]pl[\u0131i]|\b[\u00f6o]l[\u00fcu]m\w*|\b[\u00f6o]ld[\u00fcu]\w*|\bvefat\w*|\bcayma\w*|\bola[\u011fg]an[\u00fcu]st[\u00fcu]|"
    r"\u0628\u0633\u0628\u0628|\u0644\u0623\u0646|(?:\u0632\u064a\u0627\u062f\u0629|\u0627\u0631\u062a\u0641\u0627\u0639|\u0631\u0641\u0639) |\u0627\u0644\u0633\u0639\u0631|\u0627\u0644\u0623\u0633\u0639\u0627\u0631|\u0627\u0646\u062a\u0642\u0627\u0644|\u0627\u0644\u0627\u0646\u062a\u0642\u0627\u0644|\u0633\u0623\u0646\u062a\u0642\u0644|\u0645\u0631\u0636|\u0645\u0631\u064a\u0636|\u0639\u064a\u0628|\u0639\u0637\u0644|\u0645\u0639\u0637\u0644|\u0648\u0641\u0627\u0629|\u062a\u0648\u0641\u064a|(?<!\w)\u0645\u0648\u062a|\u0639\u062f\u0648\u0644|\u0627\u0644\u062a\u0631\u0627\u062c\u0639|\u0627\u0633\u062a\u062b\u0646\u0627\u0626\u064a|"
    r"\u0628\u0647 \u062e\u0627\u0637\u0631|\u0628\u0647\u200c\u062e\u0627\u0637\u0631|\u0628\u0647 \u062f\u0644\u06cc\u0644|\u0628\u0647 \u0639\u0644\u062a|(?<!\w)\u0686\u0648\u0646(?!\w)|\u0627\u0641\u0632\u0627\u06cc\u0634|\u06af\u0631\u0627\u0646|\u0642\u06cc\u0645\u062a|\u0627\u0633\u0628\u0627\u0628|\u0646\u0642\u0644 \u0645\u06a9\u0627\u0646|\u062c\u0627\u0628\u0647|\u0628\u06cc\u0645\u0627\u0631|\u0645\u0631\u06cc\u0636|\u062e\u0631\u0627\u0628|\u0646\u0642\u0635|\u0645\u0639\u06cc\u0648\u0628|(?<!\w)\u0639\u06cc\u0628|\u0641\u0648\u062a|\u062f\u0631\u06af\u0630\u0634|\u0645\u0631\u06af|\u0627\u0646\u0635\u0631\u0627\u0641|\u0641\u0648\u0642 ?\u0627\u0644\u0639\u0627\u062f\u0647|"
    r"\u56e0\u4e3a|\u56e0\u70ba|\u7531\u4e8e|\u7531\u65bc|\u6da8\u4ef7|\u6f32\u50f9|\u6da8\u79df|\u52a0\u4ef7|\u63d0\u4ef7|\u642c\u5bb6|\u642c\u5230|\u642c\u8d70|\u8fc1|\u751f\u75c5|\u75be\u75c5|\u60a3\u75c5|\u6545\u969c|\u7f3a\u9677|\u7455\u75b5|\u574f\u4e86|\u58de\u4e86|\u53bb\u4e16|\u6b7b\u4ea1|\u8fc7\u4e16|\u64a4\u56de|\u64a4\u9500|\u51b7\u9759\u671f|\u53cd\u6094|\u7279\u522b\u89e3\u9664|"
    r"\u306e\u305f\u3081(?!\u306b)|\u306e\u3067|\u5024\u4e0a|\u5f15\u3063\u8d8a|\u5f15\u8d8a|\u8ee2\u5c45|\u8ee2\u52e4|\u75c5\u6c17|\u5165\u9662|\u602a\u6211|\u6545\u969c|\u4e0d\u5177\u5408|\u6b20\u9665|\u58ca\u308c|\u4ea1\u304f\u306a|\u6b7b\u4ea1|\u30af\u30fc\u30ea\u30f3\u30b0|\u64a4\u56de|\u7279\u5225|"
    r"\b(?:14|fourteen|vierzehn|quatorze|catorce|quattordici|on ?d[\u00f6o]rt)[\s-]*(?:days?|tage?n?|jours|d[\u00edi]as|giorni|g[\u00fcu]n)|(?:14|\u0661\u0664|\u06f1\u06f4) ?(?:\u064a\u0648\u0645|\u0631\u0648\u0632|\u5929|\u65e5\u4ee5\u5185|\u65e5\u9593)", re.IGNORECASE)


def about_something_else(question: str, texts: Iterable[str]) -> bool:
    """The question names a flight, an appointment, an order ... and none of the contracts does."""
    held = "\n".join(texts).lower()
    found = [m.group(0).lower() for m in _OTHER.finditer(question or "")]
    return bool(found) and not any(w in held for w in found)


def means_the_contract(question: str, texts: Iterable[str]) -> bool:
    """For a yes or no: the question has a contract word of the kind the documents are about, names a document by its words, or
    is nothing but "can I still cancel?"."""
    from app.services import notice_answer, rag_service, search_words
    texts = list(texts)
    held = "\n".join(texts)
    if about_something_else(question, texts):
        return False
    kinds = [k for k in _KINDS if k.search(question or "")]
    if kinds:
        return any(k.search(held) for k in kinds)
    if _CONTRACT.search(question or ""):
        return True
    words = [w for w in search_words.tokens(rag_service._fold(REASON.sub(" ", question or "")))
             if len(w) > 1 and not w.isdigit() and w not in rag_service.KEYWORD_STOP_WORDS
             and not notice_answer._ANY_CONTRACT.fullmatch(w) and not _PLAIN.fullmatch(w)]
    if not words:
        return True
    folded = " " + " ".join(search_words.tokens(rag_service._fold(held)))
    return any(len(w) > 3 and f" {w[:6]}" in folded for w in words)
