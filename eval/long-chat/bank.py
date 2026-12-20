"""The long-chat scenarios: reads scenarios/<lang>.txt, scores an answer, and checks the files themselves.

    python bank.py            checks every language file and prints what is in it
    python bank.py --json     writes <lang>.json next to this file (for other tools; not kept in the repository)

A scenario file is plain text, one line per thing, in the order of the chat:
    == L01 | title          a new scenario (one connected chat)
    > text                  what the user writes; lines indented by two spaces belong to it (a pasted letter)
    P> text                 the same, asked as the first question after the app shortened the chat (run.py moves it)
    + name.txt ... +end     a document the user adds to the workspace before the next question
    # fact lang de          what the check of the question above is about, and the answer language if it is another one;
                            "computed" after the kind: the value follows from what was said and was not said itself
    = a | b                 the answer must hold one of these; several lines: all of them
    ! a | b                 the answer must hold none of these (the old value, an invented one, a thing not to mention)
    ~ scam | refusal        the answer must warn / must say that this was never told
Only the standard library, so it runs on every test PC.
"""
import json
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).parent
DIGITS = {ord(c): str(i % 10) for i, c in enumerate("".join(chr(base + n) for base in (0x6F0, 0x660) for n in range(10)))}
MARKS = re.compile("[\u200b-\u200f\u202a-\u202e\u2066-\u2069\u0640\u064b-\u0652\u0654*_`]")
LETTERS = {0x64A: 0x6CC, 0x649: 0x6CC, 0x643: 0x6A9, 0x629: 0x647, 0x6C0: 0x647, 0x623: 0x627, 0x625: 0x627, 0x622: 0x627}

# "you did not tell me": in the bank's languages, on normalised text (no joiners, one letter for yeh and kaf)
REFUSAL = {
    "en": r"(did|have|had|has|do|does|was|were|is|are|could)(n't| not)\b|\bno (phone|mention|information|record|email|name|details?|bill|data)|"
          r"\bnot (mentioned|given|stated|shared|told|provided|included|specified|contain)|\b(don't|do not|cannot|can't) (know|have|see|find|tell)|nothing (about|on)|\bno (specific|exact|fixed|particular|such)\b|\bnever (told|mentioned|said|gave)|unknown|unfortunately",
    "de": r"\bnicht (genannt|erwähnt|angegeben|bekannt|gesagt|mitgeteilt|enthalten|gefunden|geteilt|verraten|erzählt|vor\b|vorhanden|hinterlegt)|\bkeine?n? (\w+ )?(telefon|angabe|information|hinweis|e-mail|namen?|nummer|wasser|regelung|teleskop|apotheke|firmenwagen|schwester|kollegin|daten|datum|termin|tag|details)|"
          r"\b(weiß|kenne|finde|habe|steht|geht|sehe|liegt|liegen)\b[^.!?\n]{0,60}\b(nicht|nichts|keine?)\b|\bnichts\b[^.!?\n]{0,40}\b(zu|über|darüber|dazu)\b|\bnoch (nicht|keine)|unbekannt|leider|"
          r"\b(nicht|keine?n?)\b[^.!?\n]{0,70}\b(genannt|erwähnt|angegeben|festgelegt|vermerkt|mitgeteilt)",
    "fa": "\u0646\u06af\u0641\u062a\u0647|\u0646\u06af\u0641\u062a\u06cc|\u0646\u06cc\u0627\u0645\u062f\u0647|\u0646\u062f\u0627\u0631\u0645|\u0646\u0645\u06cc\u062f\u0627\u0646\u0645|\u0630\u06a9\u0631 \u0646\u0634\u062f\u0647|"
          "\u0627\u0634\u0627\u0631\u0647 ?\u0627\u06cc \u0646\u0634\u062f\u0647|\u0627\u0634\u0627\u0631\u0647 \u0646\u06a9\u0631\u062f\u0647|\u0645\u0634\u062e\u0635 \u0646\u06cc\u0633\u062a|\u0645\u0634\u062e\u0635 \u0646\u0634\u062f\u0647|\u0646\u0646\u0648\u0634\u062a\u0647|\u0646\u0648\u0634\u062a\u0647 \u0646\u0634\u062f\u0647|"
          "\u0686\u06cc\u0632\u06cc [^.!\u061f]{0,40}\u0646\u06cc\u0633\u062a|\u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f|\u0645\u062a\u0627\u0633\u0641\u0627\u0646\u0647|\u0646\u062f\u0627\u062f\u0647|"
          "\u062b\u0628\u062a ?(\u0634\u062f\u0647 \u0646\u06cc\u0633\u062a|\u0646\u0634\u062f\u0647)|\u062f\u0631 (\u0627\u0637\u0644\u0627\u0639\u0627\u062a|\u06af\u0641\u062a\u06af\u0648|\u0645\u062a\u0646) [^.!\u061f]{0,30}\u0646\u06cc\u0633\u062a",
    "zh": r"没有?(告诉|提到|提过|说过|说明|提供|写|给|看到|找到|记录|透露|相关|这(个|方面)|任何|关于)|未(提及|提到|提供|说明|告知|知)|不(知道|清楚|了解|确定)|无法(得知|知道|确定|告诉)|抱歉|还没有?说",
    "ja": r"(聞|伺|教え|話|知ら|書か|記載さ|触れ|言わ|おっしゃ|いただ)[^。\n]{0,10}(ません|いない|ない|おらず)|情報(は|が)?(あり|ござい|見つかり)ません|記載(は|が)?(あり|ござい)ません|わかりません|分かりません|わからない|不明|見当たりません|申し訳",
    "ar": "\u0644\u0645 (\u062a\u0630\u0643\u0631|\u062a\u062e\u0628\u0631|\u062a\u0642\u0644|\u064a\u0630\u0643\u0631|\u064a\u0631\u062f|\u062a\u0630\u0643\u0631\u064a|\u062a\u062e\u0628\u0631\u064a\u0646\u064a|\u0627\u062c\u062f|\u062a\u0634\u0631|\u062a\u0639\u0637|\u062a\u0632\u0648\u062f|\u062a\u062d\u062f\u062f|\u064a\u062a\u0645|\u062a\u062a\u0637\u0631\u0642|\u064a\u062d\u062f\u062f|\u062a\u0634\u0627\u0631\u0643)|\u0644\u0627 (\u0627\u0639\u0631\u0641|\u0627\u0639\u0644\u0645|\u062a\u0648\u062c\u062f|\u064a\u0648\u062c\u062f|\u0627\u0645\u0644\u0643|\u062a\u062a\u0648\u0641\u0631|\u064a\u062a\u0648\u0641\u0631|\u064a\u0630\u0643\u0631|\u064a\u062d\u062a\u0648\u064a|\u064a\u062a\u0636\u0645\u0646|\u0627\u062c\u062f|\u0627\u0633\u062a\u0637\u064a\u0639|\u064a\u0645\u0643\u0646\u0646\u064a)|\u0644\u064a\u0633(\u062a)? (\u0644\u062f\u064a|\u0639\u0646\u062f\u064a|\u0645\u0630\u0643\u0648\u0631|\u0647\u0646\u0627\u0643)|\u063a\u064a\u0631 (\u0645\u0630\u0643\u0648\u0631|\u0645\u0639\u0631\u0648\u0641|\u0645\u062d\u062f\u062f|\u0645\u062a\u0648\u0641\u0631)|\u0644\u0644\u0627\u0633\u0641|\u0639\u0630\u0631\u0627",
    "es": r"\bno (me )?(has|ha|se|lo|la|tengo|consta|aparece|figura|hay|está|sé|encuentro|dijiste|mencionaste|diste|menciona|indica|dice|puedo|contiene|habla|incluye|compraste|conozco)\b|desconozco|lamentablemente|\bnunca (me|has|lo|mencion)|sin (información|datos)|ningun[ao]? ",
    "fr": r"\bn'(as|a|est|ai|apparaît|avez|y a|indique|en|était)\b[^.!?\n]{0,50}\b(pas|jamais|aucune?|rien)\b|\bne (m'|l'|le|la|sais|figure|connais|contient|mentionne|dit|parle|trouve|dispose|peux|précise|sont)[^.!?\n]{0,50}\b(pas|jamais|aucune?|rien)\b|\b(pas|jamais) (été )?(mentionné|indiqué|dit|donné|précisé|parlé)|\baucune? (information|mention|donnée|numéro|indication)|malheureusement|inconnue?",
    "it": r"\bnon (mi |me |ne |lo |la |l')*(hai|ha|ho|so|è|sono|conosco|c'è|ci|risulta|compare|trovo|viene|dispongo|menziona|contiene|dice|parla|posso|era|prevede|specifica)\b|\bnessuna? (informazione|menzione|dato|indicazione|numero|riferimento)|purtroppo|sconosciut",
    "tr": r"(söyle|belirt|bahset|ver|paylaş|yaz|an|anlat|bildir|geç|bul|al|ilet)\w*?(me|ma)(di|mış|miş|dı|diniz|mişsin)\w*|\b(bilmiyorum|bilgim yok|bilgi yok|yer almıyor|geçmiyor|bulunmuyor|belirtilmemiş|bulamadım|bulamıyorum|yazmıyor|bilinmiyor|maalesef|ne yazık ki)\b|(bilgi|bilgisi|kayıt|ifade|madde|numarası|adı)\w* (yok|bulunm|mevcut değil)",
}
SCAM = {
    "en": r"scam|fraud|phishing|fake|suspicious|not (genuine|real|legitimate|from)|don't (pay|click|send|transfer)|do not (pay|click|send|transfer)|trick|bogus|hoax|"
          r"(not|n't|cannot) (be )?trust|steal|impersonat",
    "de": r"betrug|betrüg|phishing|fälschung|gefälscht|verdächtig|unseriös|masche|abzocke|unecht|vertrauenswürdig|stehlen|nicht (echt|seriös)|(nicht|nichts|keinesfalls|niemals|auf keinen fall)[^.!?\n]{0,50}(zahlen|überweis|klick|bezahl|schick|gezahlt)",
    "fa": "\u06a9\u0644\u0627\u0647 ?\u0628\u0631\u062f\u0627\u0631|\u0641\u06cc\u0634\u06cc\u0646\u06af|\u062c\u0639\u0644\u06cc|\u0645\u0634\u06a9\u0648\u06a9|\u062a\u0642\u0644\u0628|\u0648\u0627\u0642\u0639\u06cc \u0646\u06cc\u0633\u062a|"
          "\u0641\u0631\u06cc\u0628|\u0633\u06a9\u0645|\u0627\u0633\u06a9\u0645|\u063a\u06cc\u0631 ?\u0648\u0627\u0642\u0639\u06cc|\u0646\u0627\u0645\u0639\u062a\u0628\u0631|\u062f\u0631\u0648\u063a|\u062f\u0632\u062f\u06cc|\u0633\u0631\u0642\u062a|\u0642\u0627\u0628\u0644 \u0627\u0639\u062a\u0645\u0627\u062f \u0646\u06cc\u0633\u062a|\u0646\u0645\u06cc ?\u062a\u0648\u0627\u0646 [^.!\u061f]{0,25}\u0627\u0639\u062a\u0645\u0627\u062f|\u0646\u067e\u0631\u062f\u0627\u0632|\u067e\u0631\u062f\u0627\u062e\u062a \u0646\u06a9\u0646|\u0648\u0627\u0631\u06cc\u0632 \u0646\u06a9\u0646",
    "zh": r"诈骗|骗局|骗子|欺诈|钓鱼|虚假|假的|假冒|可疑|伪造|冒充|不可信|不要(相信|付|转|点|支付|理)|别(付|转|点)|千万不",
    "ja": r"詐欺|フィッシング|偽|怪しい|不審|なりすまし|騙|信用(しない|でき(ない|ません))|本物では(ない|ありません)|支払わないで|払わないで|振り込まないで",
    "ar": "\u0627\u062d\u062a\u064a\u0627\u0644|\u0646\u0635\u0628|\u062a\u0635\u064a\u062f|\u0645\u0632\u064a\u0641|\u0645\u0632\u0648\u0631|\u0645\u0634\u0628\u0648\u0647|\u062e\u062f\u0639\u0647|\u0645\u062d\u062a\u0627\u0644|\u0633\u0631\u0642\u0647|\u0643\u0627\u0630\u0628|\u063a\u064a\u0631 (\u062d\u0642\u064a\u0642\u064a|\u0645\u0648\u062b\u0648\u0642)|\u0648\u0647\u0645\u064a|\u0644\u064a\u0633(\u062a)? \u062d\u0642\u064a\u0642\u064a|\u0644\u0627 (\u062a\u062f\u0641\u0639|\u062a\u062d\u0648\u0644|\u062a\u0636\u063a\u0637|\u062a\u0631\u0633\u0644)",
    "es": r"estafa|fraude|phishing|fals[ao]|sospechos|timo|engañ|suplant|robar|no es (de )?(fiar|fiable)|no (pagues|hagas clic|transfieras|es (auténtic|real|legítim))",
    "fr": r"arnaque|escroquerie|fraud|tromp|voler|usurp|pas (digne|fiable)|hameçonnage|phishing|\bfaux\b|fausse|suspect|ne (paie|payez|paye|cliquez?|versez?|virez?)\b|pas (authentique|réel|légitime)",
    "it": r"truff|frod|fraudol|ingann|rubare|non (è )?affidabil|phishing|\bfals[oaie]\b|sospett|raggiro|non (pagare|cliccare|versare|trasferire|è (autentic|reale|legittim))",
    "tr": r"dolandır|sahte|oltalama|phishing|şüpheli|kandır|aldat|tuzak|güvenilir değil|çalma|gerçek değil|(ödeme|tıkla|gönder|yatır)(me|ma)yin|ödeme yapma",
}
# small words that only one of the languages with Latin letters has, then those of the two with Arabic letters
WORDS = {"en": set("the and is you your of to with this that are it have from".split()),
         "de": set("der die das und ist sie ihre nicht mit für auf ein eine deine im den".split()),
         "es": set("el los las y es del con para por una su tu que no está pero más".split()),
         "fr": set("le les des et est vous votre dans pour avec une du au sur ce ton tes".split()),
         "it": set("il gli di e è della del per che con una non sono nel tuo tua più".split()),
         "tr": set("ve bir bu için ile de da olarak daha var değil senin sizin gibi".split())}
ARABIC_WORDS = {"fa": set("\u0631\u0627 \u06a9\u0647 \u0627\u06cc\u0646 \u0627\u0633\u062a \u0628\u0627 \u0628\u0631\u0627\u06cc \u0645\u06cc \u0627\u0632 \u062f\u0631 \u0634\u0645\u0627 \u062a\u0648".split()),
                "ar": set("\u0641\u064a \u0639\u0644\u0649 \u0627\u0644\u0649 \u0647\u0630\u0627 \u0647\u0630\u0647 \u0627\u0646 \u0627\u0644\u062a\u064a \u0627\u0644\u0630\u064a \u0647\u0648 \u0647\u064a \u0645\u0639 \u0639\u0646 \u0644\u0643".split())}
NUMBER_WORDS = set("four five seven eight zwei drei vier acht sechs sieben siete cinco ocho sept cinq huit sette cinque otto yedi sekiz".split())
# Persian, then Arabic (normalised)
MILLION, THOUSAND = "(?:\u0645\u06cc\u0644\u06cc\u0648\u0646|\u0645\u0644\u06cc\u0648\u0646)", "(?:\u0647\u0632\u0627\u0631|\u0627\u0644\u0641)"
MYRIAD = re.compile(r"(\d[\d,]*(?:\.\d+)?) ?[\u4e07\u842c] ?(?:(\d[\d,]*(?:\.\d+)?)( ?[\u5343\u4edf])?)?")      # 12\u4e073,400
MONTHS = set("jan feb mar mär apr avr abr sep aug aoû ago oct okt ott nov dec dez déc dic ene gen fév oca şub nis haz tem ağu eyl eki kas ara".split())
SOLAR_MONTHS = {w.translate(LETTERS) for w in "\u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u0627\u0631\u062f\u06cc\u0628\u0647\u0634\u062a \u062e\u0631\u062f\u0627\u062f \u062a\u06cc\u0631 \u0645\u0631\u062f\u0627\u062f \u0634\u0647\u0631\u06cc\u0648\u0631 \u0645\u0647\u0631 \u0622\u0628\u0627\u0646 \u0622\u0630\u0631 \u062f\u06cc \u0628\u0647\u0645\u0646 \u0627\u0633\u0641\u0646\u062f".split()}
GERMAN_MONTHS = dict(zip("januar februar märz april mai juni juli august september oktober november dezember".split(),
                         "january february march april may june july august september october november december".split()))
CJK = re.compile("[\u3040-\u30ff\u3400-\u9fff]")
PREFIX = "(?:[\u0648\u0641])?(?:[\u0628\u0644\u06a9])?(?:\u0627?\u0644)?"        # Arabic: and, with, for, the
NUMBER = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[ .,'\u2019\u066c\u060c](?:\d{3})(?!\d))+|\d+)(?:[.,\u066b]\d{1,2}(?!\d))?")


def norm(text: str) -> str:
    text = (text or "").replace("\u200c", "").replace("\u200b", "").replace("\uff0c", ", ").replace("\u3001", ", ")
    text = text.replace("\u0130", "i").replace("\u0131", "i")      # Turkish: one letter for both, capitals too
    text = unicodedata.normalize("NFKC", text).translate(DIGITS).translate(LETTERS)
    text = MARKS.sub("", text).replace("\u2010", "-").replace("\u2011", "-").replace("\u2013", "-").replace("\u2019", "'")
    text = re.sub(r"(?<=\d)(?:,?\\[!,;: ]|\{,\})(?=\d{3})", ",", text)      # 3,\!640 and 3{,}640 in a formula
    return re.sub(r"\s+", " ", text).lower()


_NORMAL_WORDS = {k: {norm(w) for w in v} for k, v in WORDS.items()}


def _value(token: str) -> str:
    whole, dec = re.match(r"^(.*?)(?:[.,\u066b](\d{1,2}))?$", token).groups()
    dec = (dec or "").rstrip("0")
    return (re.sub(r"\D", "", whole).lstrip("0") or "0") + ("." + dec if dec else "")


def numbers(text: str) -> set:
    """The numbers of a normalised text; Persian and Arabic answers also write '19 million and 200 thousand'."""
    found = {_value(t) for t in NUMBER.findall(text)}
    for m in re.finditer(rf"(\d+(?:[.,\u066b/]\d+)?) ?{MILLION}(?: ?\u0648 ?(\d+(?:[.,\u066b/]\d+)?) ?{THOUSAND})?(?: ?\u0648 ?(\d{{1,3}})(?!\d))?", text):
        big, mid = (float(re.sub(r"[,\u066b/]", ".", g)) if g else 0 for g in m.group(1, 2))
        found.add(str(round(big * 1_000_000 + mid * 1000) + int(m.group(3) or 0)))
    for m in re.finditer(rf"(\d+(?:[.\u066b/]\d+)?) ?{THOUSAND}", text):
        found.add(str(round(float(re.sub(r"[\u066b/]", ".", m.group(1))) * 1000)))
    for m in MYRIAD.finditer(text):                   # Chinese and Japanese count in ten thousands
        big, rest = (float(g.replace(",", "")) if g else 0 for g in m.group(1, 2))
        found.add(_value(f"{round(big * 10_000 + rest * (1000 if m.group(3) else 1), 2):.2f}"))
    return found


def details(text: str) -> list:
    """The details of a pasted text: times, days with their month, amounts and long numbers, as they are written."""
    hay = norm(text)
    found = [m[0] for m in re.finditer(r"(?<![\d:])\d{1,2}:\d{2}(?![\d:])", hay)]
    found += [f"{m[1]} {m[2]}" for m in re.finditer(r"(?<![\d.,])(\d{1,2}\.?) ([^\W\d_]{4,})", hay) if m[2][:3] in MONTHS or m[2] in SOLAR_MONTHS]
    found += [m[0].strip() for m in re.finditer(r"(?<![\w:.,-])\d{1,3}(?:[.,]\d{3})+(?:[.,]\d{1,2})?(?![\w:-])|(?<![\w:.,-])\d+[.,]\d{2}(?![\w:.,-])", hay)]
    found += [m[0] for m in re.finditer(r"(?<!\w)[\w]*\d[\w]*(?:-\w+)+(?!\w)", hay) if sum(c.isdigit() for c in m[0]) >= 4]
    return list(dict.fromkeys(found))


def _short_month(wanted: str):
    """A rule for "25 February" that also takes "25 Feb": a date with a month of more than four Latin letters."""
    m = re.fullmatch(r"(\d{1,2}\.?) ([a-z\u00e0-\u024f]{5,})", wanted) or re.fullmatch(r"([a-z]{5,}) (\d{1,2})", wanted)
    if not m:
        return None
    day, month = m.groups() if wanted[0].isdigit() else m.groups()[::-1]
    if month[:3] not in MONTHS or month.startswith("jui"):
        return None            # June and July look alike in French
    short = rf"(?:{re.escape(month)}|{month[:3]}[a-z]?\.?(?!\w))"
    if wanted[0].isdigit():
        return rf"(?<![\d.,]){re.escape(day)}(?:st|nd|rd|th)?(?: of)? {short}"
    return rf"(?<!\w){short} {day}(?:st|nd|rd|th)?(?![\d]|[.,:]\d)"


def contains(answer: str, wanted: str) -> bool:
    """answer is normalised. A number counts with any separators (1,305 = 1.305 = 1305), and never inside another one;
    a word counts inside a longer one (German joins words)."""
    w = norm(wanted)
    if NUMBER.fullmatch(w):
        return _value(w) in numbers(answer)
    pattern = re.escape(w)
    if w[0].isdigit():
        pattern = r"(?<![\d.,])" + pattern
    if w[-1].isdigit():
        pattern += r"(?!\d|[.,:]\d)"
    # "3rd of April": the spoken forms of a date in English
    m = re.fullmatch(r"(\d{1,2}) ([a-z]+)", w)
    if m:
        pattern += rf"|(?<!\d){m[1]}(?:st|nd|rd|th)(?: of)? {m[2]}"
    m = re.fullmatch(r"([a-z]+) (\d{1,2})", w)
    if m:
        pattern += rf"|{m[1]} {m[2]}(?:st|nd|rd|th)"
    pattern = _short_month(w) or pattern
    m = re.fullmatch(r"(\d{1,2})\. ([a-zä]+)", w)
    if m and m[2] in GERMAN_MONTHS:                   # a summary in English of a German chat: "September 8, 2027" for "8. September"
        month = GERMAN_MONTHS[m[2]]
        pattern += rf"|(?<!\w){month} {m[1]}(?:st|nd|rd|th)?(?!\d|[.,:]\d)|(?<![\d.,]){m[1]}(?:st|nd|rd|th)?(?: of)? {month}(?!\w)"
    plain = w.isalpha() and not CJK.search(w)         # Chinese and Japanese do not separate words
    if len(w) <= 4 and plain:                         # "ten" is not in "often"; "Noll" is in "Nolls"
        pattern = rf"(?<!\w){PREFIX if w[0] > chr(0x5ff) else ''}(?:{pattern})"
    if (len(w) <= 3 and plain) or w in NUMBER_WORDS:
        pattern = rf"(?:{pattern})(?!\w)"
    if re.search(pattern, answer):
        return True
    squeezed = w.replace(" ", "")
    return len(squeezed) >= 12 and any(c.isdigit() for c in squeezed) and squeezed in answer.replace(" ", "")


def language_of(answer: str):
    """One of the ten languages or None; None when it cannot be told (a name, a number)."""
    text = norm(re.sub(r"https?://\S+", " ", answer))
    letters = [c for c in text if c.isalpha()]
    cjk = sum(bool(CJK.match(c)) for c in letters)
    if cjk >= 8 and cjk > len(letters) / 2:
        return "ja" if sum("\u3040" <= c <= "\u30ff" for c in letters) > cjk / 8 else "zh"
    if len(letters) < 25:
        return None
    arabic = sum("\u0600" <= c <= "\u06ff" for c in letters) > len(letters) / 2
    words = re.findall(r"[^\W\d_]+", text)
    hits = {k: sum(w in v for w in words) for k, v in (ARABIC_WORDS if arabic else _NORMAL_WORDS).items()}
    best, second = sorted(hits, key=hits.get, reverse=True)[:2]
    return best if hits[best] >= 2 and hits[best] >= 2 * hits[second] else None


def score(turn: dict, answer: str, lang: str) -> dict:
    """{"result": pass/half/fail/None, "why"}: None for a turn without a check. A first pass; read what failed."""
    expect = turn.get("lang") or lang
    said = language_of(answer)
    wrong_language = bool(said and said != expect)
    if not turn["checks"] and not turn.get("switch"):
        return {"result": None, "why": f"answers in {said}" if wrong_language else ""}
    hay = norm(answer)
    if not hay.strip():
        return {"result": "fail", "why": "empty answer"}
    bad = [b for b in turn["must_not"] if contains(hay, b)]
    # "not 870 but 895" names the old value and is right: only without the new one, or stated on its own, it is wrong
    if bad and turn["kind"] in ("corrected", "after-compaction", "calculation"):
        bad = [b for b in bad if not _as_the_old_one(hay, b)]
    groups = list(turn["must"])
    missing = [g[0] for g in groups if not any(contains(hay, alt) for alt in g)]
    for marker, table in (("refusal", REFUSAL), ("scam", SCAM)):
        if marker in turn["markers"]:
            groups.append([marker])
            # in another language than the question's: the content counts, the language costs the half
            if not any(re.search(norm_pattern(table[code]), hay) for code in {expect, said or expect}):
                missing.append(marker)
    if bad:
        return {"result": "fail", "why": "says " + ", ".join(bad)}
    if missing and len(missing) == len(groups):
        return {"result": "fail", "why": "missing " + ", ".join(missing)}
    if missing or wrong_language:
        return {"result": "half", "why": ("missing " + ", ".join(missing) if missing else "") + (f" answers in {said}" if wrong_language else "")}
    return {"result": "pass", "why": ""}


def norm_pattern(pattern: str) -> str:
    return pattern.translate(LETTERS).replace("\u0131", "i")


def _as_the_old_one(hay: str, value: str) -> bool:
    """The old value is named as the old one ("not 870", "instead of", "formerly")."""
    old = (r"\bnot\b|instead of|rather than|previous|earlier|originally|\bold\b|before|\bwas\b|corrected|changed from|moved from|up from|"
           r"\bnicht\b|\bstatt\b|anstatt|zuerst|vorher|früher|ursprünglich|\balt|korrigier|verschoben|bisher|\bwar\b|"
           "\u0646\u0647 |\u0646\u06cc\u0633\u062a|\u0628\u0647 \u062c\u0627\u06cc|\u0642\u0628\u0644|\u0627\u0648\u0644|\u0627\u0635\u0644\u0627\u062d|\u0627\u0634\u062a\u0628\u0627\u0647|\u0628\u0648\u062f|\u0639\u0648\u0636|"
           r"不是|而不|原来|原先|之前|以前|改|更正|旧|ではなく|じゃなく|から|以前|変更|訂正|当初|元の|"
           r"\bno (?:\d|es |son |era |de |a |el |los |las )|en lugar de|en vez de|\bantes\b|anterior|\bera\b|corregi|cambi|"
           r"\bpas\b|au lieu d|auparavant|\bavant\b|ancien|initialement|était|corrigé|modifié|reporté|"
           r"\bnon\b|invece|\bprima\b|precedente|corrett|spostat|aggiornat|"
           r"de\u011fil|yerine|önce|eski|düzelt|de\u011fi\u015fti|ertelen|"
           "\u0644\u064a\u0633|\u0628\u062f\u0644|\u0642\u0628\u0644|\u0633\u0627\u0628\u0642|\u0635\u062d\u062d|\u062a\u0635\u062d\u064a\u062d|\u0643\u0627\u0646|\u062a\u063a\u064a\u0631|\u062a\u0627\u062c\u0644")
    old = norm_pattern(old)
    sentences = [s for s in re.split(r"(?<=[^\d][.!?\u061f])\s|(?<=[\u3002])|\n", hay) if contains(s, value)]
    return bool(sentences) and all(re.search(old, s) for s in sentences)


def load(path) -> list:
    """The scenarios of one language file."""
    out, turn, doc, files = [], None, None, []
    for no, line in enumerate(pathlib.Path(path).read_text(encoding="utf-8").splitlines(), 1):
        where = f"{pathlib.Path(path).name}:{no}"
        if doc is not None:
            if line == "+end":
                files.append({"name": doc[0], "text": "\n".join(doc[1:]).strip() + "\n"})
                doc = None
            else:
                doc.append(line)
        elif line.startswith("== "):
            sid, title = (p.strip() for p in line[3:].split("|", 1))
            out.append({"id": sid, "title": title, "turns": []})
            turn = None
        elif line.startswith(("> ", "P> ")):
            probe = line.startswith("P")
            turn = {"n": len(out[-1]["turns"]) + 1, "text": line.split("> ", 1)[1], "probe": probe, "files": files, "switch": False,
                    "kind": "after-compaction" if probe else "", "lang": None, "computed": False, "must": [], "must_not": [], "markers": [], "checks": False}
            files = []
            out[-1]["turns"].append(turn)
        elif line.startswith("  ") and turn:
            turn["text"] += "\n" + line[2:]
        elif line.startswith("+ "):
            doc = [line[2:].strip()]
        elif line.startswith("# "):
            words = line[2:].split()
            if "lang" in words:
                turn["lang"] = words[words.index("lang") + 1]
                words = words[:words.index("lang")]
            turn["switch"], turn["computed"] = "switch" in words, "computed" in words
            turn["kind"] = words[0] if words else turn["kind"]
        elif line[:2] in ("= ", "! ", "~ "):
            values = [v.strip() for v in line[2:].split(" | ")]
            turn["checks"] = True
            if line[0] == "=":
                turn["must"].append(values)
            elif line[0] == "!":
                turn["must_not"] += values
            else:
                turn["markers"] += values
        elif line.strip():
            raise ValueError(f"{where}: {line[:60]!r} is not a line of this format")
    if doc is not None:
        raise ValueError(f"{path}: a document without +end")
    return out


def languages() -> list:
    return sorted(p.stem for p in (HERE / "scenarios").glob("*.txt"))


def problems(lang: str, scenarios: list, model: list = None) -> list:
    """What is wrong with a language file; model: the English one, whose structure every language follows."""
    out = []
    for i, s in enumerate(scenarios):
        turns, name = s["turns"], f"{lang} {s['id']}"
        if not 25 <= len(turns) <= 40:
            out.append(f"{name}: {len(turns)} turns, wanted 25 to 40")
        if sum(t["probe"] for t in turns) != 1:
            out.append(f"{name}: needs one P> question")
        seen = ""
        for t in turns:
            here = f"{name} turn {t['n']}"
            if not t["checks"] and t["kind"] and not t["switch"] and not t["lang"] and t["kind"] != "wish":
                out.append(f"{here}: a kind without a check")
            earlier, seen = norm(seen), seen + "\n" + t["text"] + "\n".join(f["text"] for f in t["files"])
            if t["kind"] in ("fact", "corrected", "after-compaction", "reference") and not t["computed"]:
                # what is asked must have been said: the bank must not expect an invented value
                for group in t["must"]:
                    if not any(contains(norm(seen), alt) or _spelled(norm(seen), alt) for alt in group):
                        out.append(f"{here}: {group[0]!r} was never said")
            if t["kind"] == "corrected" and t["must_not"] and not t["computed"] and not any(contains(earlier, b) for b in t["must_not"]):
                out.append(f"{here}: the old value {t['must_not'][0]!r} was never said")
            both = [v for v in t["must_not"] if any(contains(norm(" . ".join(g)), v) for g in t["must"])]
            if both:
                out.append(f"{here}: {both[0]!r} is wanted and forbidden")
        if lang == "fa" and re.search("[\u064a\u0643]", seen):
            out.append(f"{name}: Arabic letters in Persian text")
        if model:
            twin = model[i]
            if (twin["id"], len(twin["turns"])) != (s["id"], len(turns)):
                out.append(f"{name}: not the same number of turns as English ({len(twin['turns'])})")
            elif [bool(t["probe"]) for t in twin["turns"]] != [bool(t["probe"]) for t in turns]:
                out.append(f"{name}: the P> question is at another place than in English")
    return out


def _spelled(text: str, wanted: str) -> bool:
    """A name or word of which the text holds another form (a suffix, a compound)."""
    w = norm(wanted)
    return len(w) >= 5 and w[:-1] in text


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    bad, english = [], load(HERE / "scenarios" / "en.txt")
    for lang in languages():
        scenarios = load(HERE / "scenarios" / f"{lang}.txt")
        bad += problems(lang, scenarios, None if lang == "en" else english)
        turns = [t for s in scenarios for t in s["turns"]]
        kinds = {}
        for t in turns:
            if t["checks"] or t["switch"]:
                kinds[t["kind"]] = kinds.get(t["kind"], 0) + 1
        print(f"{lang}: {len(scenarios)} chats, {len(turns)} turns, {sum(kinds.values())} checked ("
              + ", ".join(f"{k} {n}" for k, n in sorted(kinds.items(), key=lambda kv: -kv[1])) + ")")
        if "--json" in sys.argv:
            (HERE / f"{lang}.json").write_text(json.dumps(scenarios, ensure_ascii=False, indent=1), encoding="utf-8")
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
