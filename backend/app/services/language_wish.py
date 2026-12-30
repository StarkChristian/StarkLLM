"""The language the user asks the answer to be written in ("Write one sentence in Persian", "Antworte auf Englisch").

MSI, 2.7.1-t1 (S06b): the interface and the question were English, so the prompt said "Write your whole answer in
English" under a question for a Persian and an Arabic sentence. The model discussed that contradiction, and its
discussion was the answer. A language the user names comes before the language of the question and of the interface.

Only a request to write counts (write, answer, translate, summarise ... in X), not a question about a text in that
language ("Which letters are in German?"). The ten languages of the app; rules only, no model call.
"""
import re
from typing import Dict, List

# language: its name in English, German, French, Spanish, Italian, Turkish, Persian, Arabic (no article), Chinese, Japanese,
# Portuguese, Russian, Hindi, Indonesian (Russian: the forms behind "на" and "по-": "на русском", "на русский", "по-русски";
# Indonesian: a name that is a country or a people in another language of the app only with "bahasa": "bahasa Italia";
# Ukrainian is added below from the stems)
_NAMES = {
    "English": ("english", "englisch", "anglais", "inglés", "inglese", "ingilizce", "\u0627\u0646\u06af\u0644\u06cc\u0633\u06cc", "\u0625\u0646\u062c\u0644\u064a\u0632\u064a\u0629|\u0627\u0646\u062c\u0644\u064a\u0632\u064a\u0629", "英语|英文", "英語", "inglês|ingles", "английском|английский|по-английски", "अंग्रेज़ी|अंग्रेजी|इंग्लिश", "inggris"),
    "German": ("german", "deutsch", "allemand", "alemán", "tedesco", "almanca", "\u0622\u0644\u0645\u0627\u0646\u06cc", "\u0623\u0644\u0645\u0627\u0646\u064a\u0629|\u0627\u0644\u0645\u0627\u0646\u064a\u0629", "德语|德文", "ドイツ語", "alemão|alemao", "немецком|немецкий|по-немецки", "जर्मन", "jerman"),
    "French": ("french", "französisch", "français", "francés", "francese", "fransızca", "\u0641\u0631\u0627\u0646\u0633\u0648\u06cc|\u0641\u0631\u0627\u0646\u0633\u0647", "\u0641\u0631\u0646\u0633\u064a\u0629", "法语|法文", "フランス語", "francês|frances", "французском|французский|по-французски", "फ़्रेंच|फ्रेंच|फ़्रांसीसी|फ्रांसीसी", "prancis|perancis"),
    "Spanish": ("spanish", "spanisch", "espagnol", "español", "spagnolo", "ispanyolca", "\u0627\u0633\u067e\u0627\u0646\u06cc\u0627\u06cc\u06cc", "\u0625\u0633\u0628\u0627\u0646\u064a\u0629|\u0627\u0633\u0628\u0627\u0646\u064a\u0629", "西班牙语|西班牙文", "スペイン語", "espanhol", "испанском|испанский|по-испански", "स्पेनिश|स्पैनिश", "spanyol"),
    "Italian": ("italian", "italienisch", "italien", "italiano", "italiano", "italyanca", "\u0627\u06cc\u062a\u0627\u0644\u06cc\u0627\u06cc\u06cc", "\u0625\u064a\u0637\u0627\u0644\u064a\u0629|\u0627\u064a\u0637\u0627\u0644\u064a\u0629", "意大利语|意大利文", "イタリア語", "italiano", "итальянском|итальянский|по-итальянски", "इतालवी|इटैलियन|इटालियन", "bahasa italia|bhs italia"),
    "Turkish": ("turkish", "türkisch", "turc", "turco", "turco", "türkçe", "\u062a\u0631\u06a9\u06cc", "\u062a\u0631\u0643\u064a\u0629", "土耳其语|土耳其文", "トルコ語", "turco", "турецком|турецкий|по-турецки", "तुर्की|टर्किश", "bahasa turki|bhs turki"),
    "Persian": ("persian|farsi", "persisch|farsi", "persan|farsi", "persa|farsi", "persiano|farsi", "farsça", "\u0641\u0627\u0631\u0633\u06cc", "\u0641\u0627\u0631\u0633\u064a\u0629", "波斯语|波斯文", "ペルシア語|ペルシャ語", "persa|farsi", "персидском|персидский|по-персидски|фарси", "फ़ारसी|फारसी", "bahasa persia|bhs persia|farsi"),
    "Arabic": ("arabic", "arabisch", "arabe", "árabe", "arabo", "arapça", "\u0639\u0631\u0628\u06cc", "\u0639\u0631\u0628\u064a\u0629", "阿拉伯语|阿拉伯文", "アラビア語", "árabe|arabe", "арабском|арабский|по-арабски", "अरबी", "bahasa arab|bhs arab"),
    "Chinese": ("chinese|mandarin", "chinesisch", "chinois", "chino", "cinese", "çince", "\u0686\u06cc\u0646\u06cc", "\u0635\u064a\u0646\u064a\u0629", "中文|汉语", "中国語", "chinês|chines|mandarim", "китайском|китайский|по-китайски", "चीनी", "mandarin|tionghoa|bahasa cina|bahasa china|bhs cina|bhs china"),
    "Japanese": ("japanese", "japanisch", "japonais", "japonés", "giapponese", "japonca", "\u0698\u0627\u067e\u0646\u06cc", "\u064a\u0627\u0628\u0627\u0646\u064a\u0629", "日语|日文", "日本語", "japonês|japones", "японском|японский|по-японски", "जापानी", "jepang"),
    "Russian": ("russian", "russisch", "russe", "ruso", "russo", "rusça", "\u0631\u0648\u0633\u06cc", "\u0631\u0648\u0633\u064a\u0629", "俄语|俄文", "ロシア語", "russo", "русском|русский|по-русски", "रूसी|रशियन", "bahasa rusia|bhs rusia"),
    "Portuguese": ("portuguese", "portugiesisch", "portugais", "portugués", "portoghese", "portekizce", "\u067e\u0631\u062a\u063a\u0627\u0644\u06cc", "\u0628\u0631\u062a\u063a\u0627\u0644\u064a\u0629", "葡萄牙语", "ポルトガル語", "português|portugues", "португальском|португальский|по-португальски", "पुर्तगाली", "portugis"),
    "Dutch": ("dutch", "niederländisch|holländisch", "néerlandais", "neerlandés|holandés", "olandese", "felemenkçe|hollandaca", "\u0647\u0644\u0646\u062f\u06cc", "\u0647\u0648\u0644\u0646\u062f\u064a\u0629", "荷兰语", "オランダ語", "holandês|holandes|neerlandês", "нидерландском|нидерландский|по-нидерландски|голландском|голландский|по-голландски", "डच", "bahasa belanda|bhs belanda"),
    "Polish": ("polish", "polnisch", "polonais", "polaco", "polacco", "lehçe|polonyaca", "\u0644\u0647\u0633\u062a\u0627\u0646\u06cc", "\u0628\u0648\u0644\u0646\u062f\u064a\u0629", "波兰语", "ポーランド語", "polonês|polones|polaco", "польском|польский|по-польски", "पोलिश", "bahasa polandia|bhs polandia"),
    "Korean": ("korean", "koreanisch", "coréen", "coreano", "coreano", "korece", "\u06a9\u0631\u0647\u200c\u0627\u06cc", "\u0643\u0648\u0631\u064a\u0629", "韩语|韩文", "韓国語", "coreano", "корейском|корейский|по-корейски", "कोरियाई|कोरियन", "bahasa korea|bhs korea"),
    "Ukrainian": ("ukrainian", "ukrainisch", "ukrainien", "ucraniano", "ucraino", "ukraynaca", "\u0627\u0648\u06a9\u0631\u0627\u06cc\u0646\u06cc", "\u0623\u0648\u0643\u0631\u0627\u0646\u064a\u0629", "乌克兰语", "ウクライナ語", "ucraniano", "украинском|украинский|по-украински", "यूक्रेनी", "bahasa ukraina|bhs ukraina"),
    "Hindi": ("hindi", "hindi", "hindi", "hindi", "hindi", "hintçe", "\u0647\u0646\u062f\u06cc", "\u0647\u0646\u062f\u064a\u0629", "印地语|印地文", "ヒンディー語", "hindi", "хинди", "हिन्दी|हिंदी", "hindi"),
    "Indonesian": ("indonesian", "indonesisch", "indonésien", "indonesio", "indonesiano", "endonezce", "\u0627\u0646\u062f\u0648\u0646\u0632\u06cc\u0627\u06cc\u06cc", "\u0625\u0646\u062f\u0648\u0646\u064a\u0633\u064a\u0629|\u0627\u0646\u062f\u0648\u0646\u064a\u0633\u064a\u0629", "印尼语|印尼文|印度尼西亚语", "インドネシア語", "indonésio|indonesio", "индонезийском|индонезийский|по-индонезийски", "इंडोनेशियाई|इन्डोनेशियाई", "bahasa indonesia|bhs indonesia"),
}

# column 14, Ukrainian: the stem of "англійською", "на англійську", "по-англійськи"
_UK = {"English": "англійськ", "German": "німецьк", "French": "французьк", "Spanish": "іспанськ", "Italian": "італійськ",
       "Turkish": "турецьк", "Persian": "перськ", "Arabic": "арабськ", "Chinese": "китайськ", "Japanese": "японськ",
       "Russian": "російськ", "Portuguese": "португальськ", "Dutch": "нідерландськ|голландськ", "Polish": "польськ",
       "Korean": "корейськ", "Ukrainian": "українськ", "Hindi": "", "Indonesian": "індонезійськ"}
_UK_MORE = {"Persian": "|фарсі", "Hindi": "гінді|хінді"}
for _language, _stems in _UK.items():
    _NAMES[_language] += ("|".join(f"{s}ою|{s}у|{s}ій|по-{s}и|по-{s}ому" for s in _stems.split("|") if s)
                          + _UK_MORE.get(_language, ""),)


def _any(k: int) -> str:
    return "|".join(n[k] for n in _NAMES.values())


def _lookup() -> Dict[str, str]:
    out = {}
    for language, names in _NAMES.items():
        for n in names:
            for one in n.split("|"):
                out.setdefault(one, language)
    return out


_BY_NAME = _lookup()
# "italien" is the country in German and the language in French: the rules below only meet the words of their language

_QUESTION = re.compile(r"^\W*(?:which|what|who|whose|when|where|why|did|does|do|is|are|was|were|has|have|how many|how much|"
                       r"welche\w*|was|wer|wann|wo|warum|hat|haben|ist|sind|quel\w*|qui|quand|où|pourquoi|"
                       r"qu[ée]|cu[aá]l\w*|qui[eé]n|d[oó]nde|quale|quali|chi|dove|perch[eé]|"
                       r"o que|qual|quais|quem|onde|quando|por que|"
                       r"как\w*|что|кто|чь?[еяёи]й?|когда|где|почему|зачем|сколько|есть ли|"
                       r"як(?:ий|а|е|і|ого|ій|им|ими|их)?|що|хто|чий|чия|чиє|чиї|коли|де|чому|навіщо|скільки|чи є)\b", re.I)

_VERBS = {
    "en": r"(?:^|[.!?;:,\n]\s*|\b(?:please|you|and|then|to|just|also|now|me)\s+)(?:write|answer|reply|respond|translate|give|"
          r"summari[sz]e|explain|tell|describe|list|make|draft|compose|formulate|continue|create|put)\b",
    "de": r"\b(?:schreib\w*|antworte\w*|beantworte\w*|übersetz\w*|formulier\w*|gib|geben sie|erklär\w*|fass\w*|nenn\w*|"
          r"beschreib\w*|erstell\w*|verfass\w*)\b",
    "fr": r"\b(?:écri\w*|répond\w*|tradui\w*|rédig\w*|résum\w*|expliqu\w*|donne\w*|formul\w*)\b",
    "es": r"\b(?:escrib\w*|respond\w*|contest\w*|traduc\w*|traduzca\w*|redact\w*|resum\w*|expli\w*|haga|haz)\b",
    "it": r"\b(?:scriv\w*|rispond\w*|traduc\w*|traduca|riassum\w*|spieg\w*|formul\w*|dammi)\b",
    "pt": r"\b(?:escrev\w*|respond\w*|traduz\w*|traduza|resum\w*|expliqu\w*|explic\w*|redij\w*|redig\w*|formul\w*|"
          r"d[êe]-me|me d[êe])(?!\w)",
    "ru": r"(?<!\w)(?:напиш\w*|написа\w*|пиши(?:те)?|ответь(?:те)?|отвечай(?:те)?|ответит[ье]|перевед\w*|перевести|объясни\w*|"
          r"поясни\w*|расскажи\w*|опиши\w*|изложи\w*|перескажи\w*|сформулируй\w*|составь\w*|сделай\w*|дай(?:те)?|"
          r"продолж\w*|перечисли\w*|резюмируй\w*)(?!\w)",
    "uk": r"(?<!\w)(?:напиш\w*|написати|пиши|пишіть|відповідай(?:те)?|відповісти|дай(?:те)? відповідь|переклад\w*|переклас\w*|"
          r"поясни\w*|розкажи|розкажіть|опиши|опишіть|виклади|викладіть|перекажи\w*|сформулюй\w*|склади|складіть|"
          r"зроби|зробіть|дай(?:те)?|продовж\w*|перелічи\w*|перерахуй\w*|підсумуй\w*)(?!\w)",
}
_IN = {"en": r"(?:in|into|to)", "de": r"(?:auf|ins|in)", "fr": r"en", "es": r"(?:en|al)", "it": r"(?:in|al)", "pt": r"(?:em|para(?:\s+o)?|pro)"}
_AND = {"en": r"and|&|or", "de": r"und|&|oder", "fr": r"et|&", "es": r"y|e|&", "it": r"e|ed|&", "pt": r"e(?:\s+o)?|ou(?:\s+o)?|&"}
_PLACE = {"en": 0, "de": 1, "fr": 2, "es": 3, "it": 4, "pt": 10}

_LATIN = {}
for _code, _k in _PLACE.items():
    _one = rf"(?:{_any(_k)})(?:e[rnms]?)?"
    _LATIN[_code] = (re.compile(_VERBS[_code] + r"(?P<rest>[^.?!\n]{0,160})", re.I),
                     re.compile(rf"\b{_IN[_code]}\s+(?:(?:simple|plain|einfachem|gutem)\s+)?({_one}(?:\s*(?:,|{_AND[_code]})\s*(?:{_IN[_code]}\s+)?{_one})*)\b(?!\s+(?:law|literature|history|food|culture))", re.I),
                     re.compile(_any(_k), re.I))

# Russian: "на русском", "на простом немецком", "по-русски"; "на английский" only for a translation (asked_languages)
_RU_ADJ = "|".join(n for n in _any(11).split("|") if not n.startswith("по-"))
_RU_ADV = "|".join(n for n in _any(11).split("|") if n.startswith("по-"))
_LATIN["ru"] = (re.compile(_VERBS["ru"] + r"(?P<rest>[^.?!\n]{0,160})", re.I),
                re.compile(rf"(?<!\w)((?:на\s+(?:(?:простом|понятном|хорошем|чистом)\s+)?(?:{_RU_ADJ})|{_RU_ADV})"
                           rf"(?:\s*(?:,|и|или|&)\s*(?:на\s+)?(?:{_any(11)}))*)(?!\w)"
                           r"(?!\s+(?:сч[её]т|рын\w+|сайт\w*|канал\w*|завод\w*|адрес\w*|номер\w*|банк\w*|форум\w*))", re.I),
                re.compile(_any(11), re.I))

# Ukrainian: "українською", "простою німецькою мовою", "по-англійськи"; "на англійську" only for a translation
_UK_NAMES = _any(14)
_LATIN["uk"] = (re.compile(_VERBS["uk"] + r"(?P<rest>[^.?!\n]{0,160})", re.I),
                re.compile(rf"(?<!\w)((?:(?:на|простою|зрозумілою|доброю|чистою)\s+)?(?:{_UK_NAMES})"
                           rf"(?:\s*(?:,|і|й|та|або|&)\s*(?:на\s+)?(?:{_UK_NAMES}))*)(?!\w)"
                           r"(?!\s+(?:рахун\w+|рин\w+|сайт\w*|канал\w*|завод\w*|адрес\w*|номер\w*|банк\w*|форум\w*))", re.I),
                re.compile(_UK_NAMES, re.I))

_SENTENCE = re.compile(r"[^.?!\n\u3002\uff01\uff1f\u061f\u0964]+")
_TURKISH = (re.compile(rf"\b({_any(5)})(?:'?y[ae]|\s+olarak)?\b(?=[^.?!\n]*\b(?:yaz|yanıtla|cevapla|cevap ver|yanıt ver|çevir|özetle|açıkla|anlat)\w*)", re.I),)
_FA_VERB = re.compile("(?:\u0628\u0646\u0648\u06cc\u0633|\u067e\u0627\u0633\u062e|\u062c\u0648\u0627\u0628|\u062a\u0631\u062c\u0645\u0647|\u062e\u0644\u0627\u0635\u0647|\u062a\u0648\u0636\u06cc\u062d|\u0628\u06af\u0648|\u0634\u0631\u062d)")
_FA = re.compile("\u0628\u0647\\s+(?:\u0632\u0628\u0627\u0646\\s+)?" + f"({_any(6)})(?:\\s*(?:\u0648|\u060c)\\s*(?:\u0628\u0647\\s+)?({_any(6)}))?")
_AR_VERB = re.compile("(?:\u0627\u0643\u062a\u0628|\u0623\u0643\u062a\u0628|\u0623\u062c\u0628|\u0627\u062c\u0628|\u062a\u0631\u062c\u0645|\u0644\u062e\u0635|\u0644\u062e\u0651\u0635|\u0627\u0634\u0631\u062d|\u0631\u062f|\u0635\u063a)")
_AR = re.compile("(?:\u0628|\u0625\u0644\u0649\\s+|\u0627\u0644\u0649\\s+)(?:\u0627\u0644\u0644\u063a\u0629\\s+)?(?:\u0627\u0644|\u0644\u0644)" + f"({_any(7)})(?:\\s*\u0648(?:\u0628)?(?:\u0627\u0644)?({_any(7)}))?")
_ZH = re.compile(rf"(?:用|以)({_any(8)})(?:(?:和|、|及)({_any(8)}))?(?:来|请)?[^。！？\n]{{0,6}}?(?:写|回答|回复|说明|解释|总结|概括|列出)|(?:翻译|译)(?:成|为)({_any(8)})")
_JA = re.compile(rf"({_any(9)})(?:(?:と|、)({_any(9)}))?で[^。！？\n]{{0,12}}?(?:書|答|回答|返信|説明|要約|まとめ|教え)|({_any(9)})に(?:翻訳|訳)")
# Hindi: the language, "में", then the order: "फ़ारसी में एक वाक्य लिखो", "अंग्रेज़ी और अरबी में अनुवाद करें", "सारांश हिन्दी में दें"
_HI_END = r"(?![\u0900-\u0963\u0971-\u097f])"
# "क्या आप हिंदी में जवाब दे सकते हैं?" and "मुझे जर्मन में जवाब चाहिए" ask too; "जर्मन में कौन से पत्र हैं, बताइए" asks about
# the letters (a question word between the language and the verb), like the questions of _QUESTION
_HI_ASKS = r"(?:कौन|कितन|कहा[ँं]|किन|किस|क्यों)"
_HI = re.compile(rf"(?<![\u0900-\u0963\u0971-\u097f])({_any(12)})(?:\s*(?:और|या|व|तथा|,)\s*({_any(12)}))?\s+(?:भाषा\s+)?में{_HI_END}"
                 rf"(?:(?!{_HI_ASKS})[^\u0964?!\n]){{0,40}}?"
                 rf"(?<![\u0900-\u0963\u0971-\u097f])(?:(?:लिख|बोल|कह)(?:ो|ें|िए|िये){_HI_END}|(?:लिख|बता|समझा|कह)\s+द(?:ो|ें|ीजि)|"
                 rf"(?:जवाब|उत्तर)\s+(?:दो|दें|दीजि|दे\s+द)|(?:अनुवाद|ट्रांसलेट)\s+(?:कर(?:ो|ें|िए|िये|\s+द)|कीजि)|"
                 rf"(?:बता|समझा)(?:ओ|एँ|एं|इए|इये){_HI_END}|बात\s+(?:करो|करें|करिए|कीजि)|(?:दो|दें|दीजिए|दीजिये){_HI_END}|"
                 rf"(?:लिख|बता|समझा|कह|बोल|दे|(?:अनुवाद|ट्रांसलेट|बात)\s+कर)\s+सक(?:ते|ती|ेंगे|ेंगी){_HI_END}|"
                 rf"(?:जवाब|उत्तर|अनुवाद|सारांश)\s+चाहिए{_HI_END})")

# Indonesian: "dalam bahasa Inggris", "pakai bahasa Indonesia", "ke bahasa Inggris dan Arab"; a bare name only where it
# is no country ("pakai Inggris"), and "ke Jerman" only for a translation ("Tulis surat ke Jerman" is the country)
_ID_OF = {one.split(" ")[-1]: language for language, names in _NAMES.items() for one in names[13].split("|")}
_ID_BARE = "|".join(sorted(_ID_OF, key=len, reverse=True))
_ID_ALONE = "|".join(sorted((one for names in _NAMES.values() for one in names[13].split("|") if " " not in one), key=len, reverse=True))
_ID_VERB = re.compile(r"\b(?:tulis(?:kan|lah)?|menulis(?:kan)?|jawab(?:lah|an|annya|nya)?|menjawab|balas(?:lah|an|annya)?|membalas|"
                      r"terjemah(?:kan|an|annya)|menerjemahkan|alih ?bahasakan|ringkas(?:kan|an|annya)?|meringkas|rangkum(?:kan|an)?|merangkum|"
                      r"jelaskan|menjelaskan|terangkan|buat(?:kan|lah)?|membuat(?:kan)?|beri(?:kan)?|sebutkan|ceritakan|lanjutkan|"
                      r"susun(?:lah|kan)?|uraikan|ubah|ganti|bicara(?:lah)?|berbicara|ngomong|katakan)\b", re.I)
_ID_QUESTION = re.compile(r"^\W*(?:apa|siapa|kapan|di ?mana|mengapa|kenapa|bagaimana|gimana|berapa|yang mana|adakah|"
                          r"apakah(?!\s+(?:(?:anda|kamu|kau)\s+)?(?:bisa|dapat|boleh)\b)|\w+\s+(?:mana|apa)\s+yang)\b", re.I)
_ID = re.compile(rf"\b(?:(?P<to>ke(?:\s+dalam)?)|dalam|dlm|pakai|pake|memakai|menggunakan|dengan|dgn|versi)\s+"
                 rf"(?:(?:bahasa|bhs)\s+(?P<a>{_ID_BARE})|(?P<b>{_ID_ALONE}))\b"
                 rf"(?:\s*(?:,|dan|atau|&)\s*(?:ke\s+)?(?:(?:bahasa|bhs)\s+)?(?P<c>{_ID_BARE})\b)?", re.I)


def _add(out: List[str], name: str) -> None:
    language = _BY_NAME.get(name) or _BY_NAME.get(name.lower())
    if language and language not in out:
        out.append(language)


def asked_languages(message: str) -> List[str]:
    """The languages the user asks for, in their order ("Persian", "Arabic"); [] when none is named."""
    out: List[str] = []
    for m in _SENTENCE.finditer(message or ""):
        sentence = m.group(0).strip()
        if not sentence:
            continue
        # a question about letters in a language is no wish; "Which ...? Answer in German." has its own sentence
        if not _QUESTION.match(sentence):
            for verb, where, name in _LATIN.values():
                v = verb.search(sentence)
                if not v:
                    continue
                for w in where.finditer(v.group("rest")):
                    # "write to the Chinese embassy", "write to German clients": only a translation goes "to" a language
                    if w.group(0).lower().startswith("to ") and "translat" not in sentence.lower():
                        continue
                    # the same in Portuguese: "escreva para o alemão" is a person, "traduza para o alemão" a language
                    if re.match(r"(?:para|pro)\s", w.group(0), re.I) and "traduz" not in sentence.lower():
                        continue
                    # the same in Russian: "ответь на немецкий запрос" is no wish, "переведи на немецкий" is one
                    if re.match(r"на\s+[а-яё]+ий(?!\w)", w.group(0), re.I) and "перев" not in sentence.lower():
                        continue
                    # the same in Ukrainian: "на німецьку фірму" is no wish, "переклади на німецьку" is one
                    if re.match(r"на\s+[а-яіїєґ]+[уі]й?(?!\w)", w.group(0), re.I) and not re.search(r"перев|переклад|переклас", sentence, re.I):
                        continue
                    for n in name.finditer(w.group(1)):
                        _add(out, n.group(0).lower())
            for rule in _TURKISH:
                for n in rule.finditer(sentence):
                    _add(out, n.group(1).lower().replace("i\u0307", "i"))
        if _FA_VERB.search(sentence):
            for n in _FA.finditer(sentence):
                for g in n.groups():
                    _add(out, g or "")
        if _AR_VERB.search(sentence):
            for n in _AR.finditer(sentence):
                for g in n.groups():
                    _add(out, g or "")
        if _ID_VERB.search(sentence) and not _ID_QUESTION.match(sentence):
            for n in _ID.finditer(sentence):
                if n.group("to") and not n.group("a") and "terjemah" not in sentence.lower():
                    continue
                for g in (n.group("a") or n.group("b"), n.group("c")):
                    if g and _ID_OF[g.lower()] not in out:
                        out.append(_ID_OF[g.lower()])
        for rule in (_ZH, _JA, _HI):
            for n in rule.finditer(sentence):
                for g in n.groups():
                    _add(out, g or "")
    return out
