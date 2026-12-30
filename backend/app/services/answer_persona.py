"""What StarkLLM always does for the user: the answer language and the form of address (Settings > Answers > About you
and how to answer), and the two free texts next to them.

Owner, 20 Dec 2026: "always answer me in Persian" and "my name is Hossein, always call me Hossein Agha". In a free text
the first did not work for questions in another language: the prompt said further down "the user's message is in
English, write your whole answer in English". Now:

* answer_language: "" (default) is the language of the question, as before; a code of the ten languages fixes it.
  The prompt's LANGUAGE rule (api/chat.py) and the language check (language_guard.for_turn) use it. A language the
  user names in a message ("write the letter in German") still comes first, for that message. Quotations from a
  document stay in the document's language. The reply-letter dialog (reply_letters.letter_language) is not touched:
  a reply is written in the language of the letter it answers, unless the user picks another one there.
* An explicit "always answer in <language>" in the free texts counts like the setting while the setting is on its
  default (users who wrote it before the setting existed).
* call_me: how the user wants to be called; one rule in the instructions and, with the answer language, one short
  reminder line at the end of the system prompt, so small models keep both in long chats.
* offers(): a chat message that sets one of these ("antworte immer auf Persisch", "call me Hossein Agha") gives a
  card under the answer, "Keep this for all chats?". Nothing is saved without the user's click.

Rules only, conservative: a miss is better than a wrong offer. "Call me back tomorrow" or "always answer the landlord
in German" (a letter, to someone else) are no settings.
"""
import re
from typing import List, Optional

from app.services import letter_lines
from app.services.language_wish import _NAMES

TEXT_LIMIT = 1500      # each free text (ChatGPT has the same)
CALL_ME_LIMIT = 60

# code: the name the prompts use
LANGUAGES = {"en": "English", "de": "German", "zh": "Chinese", "ar": "Arabic", "fa": "Persian", "es": "Spanish",
             "fr": "French", "it": "Italian", "pt": "Portuguese", "ru": "Russian", "tr": "Turkish", "ja": "Japanese",
             "hi": "Hindi", "id": "Indonesian", "uk": "Ukrainian"}
_CODE_OF = {name: code for code, name in LANGUAGES.items()}
# the column of _NAMES with the names in that language
_COLUMN = {"en": 0, "de": 1, "fr": 2, "es": 3, "it": 4, "tr": 5, "fa": 6, "ar": 7, "zh": 8, "ja": 9, "pt": 10, "ru": 11, "hi": 12,
           "id": 13, "uk": 14}


def _names(column: int) -> dict:
    """{a name of one of the app's languages, written in the language of `column`: its code}"""
    out = {}
    for language, names in _NAMES.items():
        if language in _CODE_OF:
            for one in names[column].split("|"):
                out[one.lower()] = _CODE_OF[language]
    return out


_NAME_OF = {code: _names(k) for code, k in _COLUMN.items()}


def _any_name(code: str) -> str:
    return "|".join(re.escape(n) for n in sorted(_NAME_OF[code], key=len, reverse=True))


# ---- "always answer in <language>", per language of the sentence: (always, verb, fillers, rules with a group "name")
_ALWAYS = {
    "en": r"\b(?:always|from now on|in (?:the )?future|every time|all the time|by default)\b",
    "de": r"\b(?:immer|stets|ab jetzt|ab sofort|ab heute|künftig|zukünftig|in zukunft|von nun an|jedes mal|grundsätzlich)\b",
    "fr": r"\b(?:toujours|désormais|dorénavant|à partir de maintenant|à l'avenir|chaque fois)\b",
    "es": r"\b(?:siempre|a partir de ahora|de ahora en adelante|en adelante|cada vez)\b",
    "it": r"\b(?:sempre|d'ora in poi|da ora in poi|d'ora in avanti|d'ora innanzi|ogni volta)\b",
    "pt": r"\b(?:sempre|de agora em diante|a partir de agora|daqui para frente|daqui pra frente|toda vez|todas as vezes)\b",
    "ru": r"\b(?:всегда|отныне|впредь|с этого момента|с этой минуты|с сегодняшнего дня|каждый раз|по умолчанию)\b",
    "uk": r"\b(?:завжди|відтепер|віднині|надалі|з цього моменту|з цієї хвилини|з сьогоднішнього дня|щоразу|кожного разу|за замовчуванням)\b",
    "hi": r"(?<![\u0900-\u0963\u0971-\u097f])(?:हमेशा|अब से|आगे से|आज से|आइंदा|हर बार|हर समय|हर वक़्त|हर वक्त)(?![\u0900-\u0963\u0971-\u097f])",
    "id": r"\b(?:selalu|senantiasa|mulai (?:sekarang|saat ini|hari ini)|seterusnya|ke ?depannya|(?:se)?tiap kali|secara default)\b",
    "tr": r"\b(?:her zaman|hep|bundan sonra|artık|daima|her seferinde)\b",
    "fa": "\u0647\u0645\u06cc\u0634\u0647|\u0627\u0632 \u0627\u06cc\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u0627\u0644\u0627\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u062d\u0627\u0644\u0627 \u0628\u0647 \u0628\u0639\u062f|\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b|\u0647\u0631 \u0628\u0627\u0631",
    "ar": "\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b|\u062f\u0648\u0645\u0627|\u062f\u0648\u0645\u0627\u064b|\u0645\u0646 \u0627\u0644\u0622\u0646 \u0641\u0635\u0627\u0639\u062f\u0627|\u0645\u0646 \u0627\u0644\u0622\u0646 \u0641\u0635\u0627\u0639\u062f\u0627\u064b|\u0641\u064a \u0643\u0644 \u0645\u0631\u0629|\u0643\u0644 \u0645\u0631\u0629",
    "zh": "总是|一直|以后|今后|始终|永远|从现在起|从现在开始|每次",
    "ja": "いつも|常に|今後|これから|ずっと|毎回|必ず",
}
_VERB = {
    "en": r"answer|reply|respond|write|speak|talk|chat",
    "de": r"antworte|antwortet|antworten|beantworte|beantworten|schreib|schreibe|schreibt|schreiben|sprich|sprechen|rede|reden",
    "fr": r"réponds|répondez|répondre|écris|écrivez|écrire|parle|parlez|parler",
    "es": r"responde|respóndeme|respondeme|responda|respóndame|contesta|contéstame|contestame|escribe|escríbeme|escribeme|"
          r"habla|háblame|hablame|responder|contestar|escribir|hablar",
    "it": r"rispondi|rispondimi|risponda|rispondere|scrivi|scrivimi|scrivere|parla|parlami|parlare",
    "pt": r"responda|responde|responder|escreva|escreve|escrever|fale|fala|falar|converse|conversa|conversar",
    "ru": r"отвечай(?:те)?|ответь(?:те)?|отвечать|пиши(?:те)?|напиши(?:те)?|писать|говори(?:те)?|говорить|"
          r"разговаривай(?:те)?|разговаривать|общайся|общайтесь|общаться",
    "uk": r"відповідай(?:те)?|відповідати|відповісти|пиши|пишіть|напиши|напишіть|писати|говори|говоріть|говорити|"
          r"розмовляй(?:те)?|розмовляти|спілкуйся|спілкуйтеся|спілкуйтесь|спілкуватися",
    "hi": r"जवाब|उत्तर|लिख|बोल|बात|बता",
    "id": r"jawab(?:lah|an|annya)?|menjawab|balas(?:lah|an)?|membalas|tulis(?:lah)?|menulis|bicara(?:lah)?|berbicara|ngomong|ngobrol|gunakan|pakai|pake",
    "tr": r"cevap\w*|yanıt\w*|yaz\w*|konuş\w*",
    "fa": "\u062c\u0648\u0627\u0628|\u067e\u0627\u0633\u062e|\u0628\u0646\u0648\u06cc\u0633|\u0635\u062d\u0628\u062a|\u062d\u0631\u0641",
    "ar": "\u0623\u062c\u0628\u0646\u064a|\u0627\u062c\u0628\u0646\u064a|\u0623\u062c\u0628|\u0627\u062c\u0628|\u0623\u062c\u064a\u0628\u064a|\u0631\u062f\u0651|\u0631\u062f|\u062a\u0643\u0644\u0651\u0645|\u062a\u0643\u0644\u0645|\u062a\u062d\u062f\u062b|\u0627\u0643\u062a\u0628|\u0623\u0643\u062a\u0628|\u062e\u0627\u0637\u0628\u0646\u064a",
}
_FILL = {
    "en": r"me|to me|us|please|always|only|just|from now on|in (?:the )?future|every time|all the time|by default",
    "de": r"mir|uns|bitte|immer|nur|stets|ab jetzt|jetzt|ab sofort|ab heute|künftig|zukünftig|in zukunft|von nun an|"
          r"grundsätzlich|du|sie|mit mir|einfach|auch",
    "fr": r"moi|nous|toujours|désormais|dorénavant|uniquement|seulement|s'il te plaît|s'il vous plaît|stp|svp|"
          r"à partir de maintenant|maintenant",
    "es": r"me|siempre|solo|sólo|solamente|por favor|a partir de ahora|de ahora en adelante|ahora",
    "it": r"mi|sempre|solo|soltanto|per favore|d'ora in poi|da ora in poi|d'ora in avanti|ora|adesso",
    "pt": r"me|comigo|sempre|só|somente|apenas|por favor|a partir de agora|de agora em diante|agora",
    "ru": r"мне|со мной|с нами|всегда|только|лишь|пожалуйста|с этого момента|отныне|впредь|теперь|сейчас",
    "uk": r"мені|зі мною|з нами|завжди|тільки|лише|будь ласка|з цього моменту|відтепер|надалі|тепер|зараз",
    "hi": r"मुझे|मुझसे|हमें|हमसे|मेरे साथ|कृपया|प्लीज़|हमेशा|सिर्फ़|सिर्फ|केवल|ही|अब से|अब|आगे से",
    "id": r"saya|aku|kami|(?:ke|kepada|dengan|sama|untuk) (?:saya|aku|kami)|pertanyaan saya|tolong|mohon|harap|selalu|hanya|cuma|saja|aja|ya|dong|"
          r"mulai (?:sekarang|saat ini|hari ini)|seterusnya|ke ?depannya|sekarang",
    "tr": r"bana|bize|lütfen|hep|her zaman|sadece|yalnızca|artık|bundan sonra|daima",
    "fa": "\u0628\u0647 \u0645\u0646|\u0628\u0627 \u0645\u0646|\u0628\u0631\u0627\u06cc \u0645\u0646|\u0644\u0637\u0641\u0627|\u0644\u0637\u0641\u0627\u064b|\u0641\u0642\u0637|\u0647\u0645\u06cc\u0634\u0647|\u0627\u0632 \u0627\u06cc\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u0627\u0644\u0627\u0646 \u0628\u0647 \u0628\u0639\u062f|\u0627\u0632 \u062d\u0627\u0644\u0627 \u0628\u0647 \u0628\u0639\u062f",
    "ar": "\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b|\u062f\u0648\u0645\u0627|\u062f\u0648\u0645\u0627\u064b|\u0639\u0644\u064a|\u0639\u0644\u064a\u0651|\u0644\u064a|\u0641\u0642\u0637|\u0645\u0646 \u0641\u0636\u0644\u0643|\u0631\u062c\u0627\u0621|\u0631\u062c\u0627\u0621\u064b|\u0645\u0646 \u0627\u0644\u0622\u0646 \u0641\u0635\u0627\u0639\u062f\u0627|\u0645\u0646 \u0627\u0644\u0622\u0646 \u0641\u0635\u0627\u0639\u062f\u0627\u064b",
}
_IN = {"en": r"in", "de": r"auf|in", "fr": r"en", "es": r"en", "it": r"in", "pt": r"em"}


def _language_rules(code: str) -> list:
    name, fill = _any_name(code), _FILL.get(code)
    if code in _IN:  # verb, fillers, "in" <language>; German also "... auf Persisch antworten"
        sep = r"[\s,'-]+" if code == "fr" else r"[\s,]+"
        rules = [rf"\b(?:{_VERB[code]})\b(?:{sep}(?:{fill})\b)*{sep}(?:{_IN[code]}){sep}(?:(?:simple|plain|einfachem|gutem){sep})?(?P<name>{name})\b"]
        if code == "de":
            rules.append(rf"\b(?:{_IN[code]})\s+(?P<name>{name})\b(?:[\s,]+(?:{fill})\b)*[\s,]+(?:{_VERB[code]})\b")
        return [re.compile(r, re.I) for r in rules]
    if code == "ru":  # "отвечай на русском", "пиши по-русски"; also "по-русски отвечай"
        return [re.compile(rf"\b(?:{_VERB[code]})\b(?:[\s,]+(?:{fill})\b)*[\s,]+(?:на\s+)?(?P<name>{name})\b", re.I),
                re.compile(rf"(?<!\w)(?:на\s+)?(?P<name>{name})\b(?:\s+языке)?(?:[\s,]+(?:{fill})\b)*[\s,]+(?:{_VERB[code]})\b", re.I)]
    if code == "uk":  # "відповідай українською", "пиши англійською мовою"; also "українською відповідай"
        return [re.compile(rf"\b(?:{_VERB[code]})\b(?:[\s,]+(?:{fill})\b)*[\s,]+(?:на\s+)?(?P<name>{name})(?!\w)", re.I),
                re.compile(rf"(?<!\w)(?:на\s+)?(?P<name>{name})(?!\w)(?:\s+мовою)?(?:[\s,]+(?:{fill})\b)*[\s,]+(?:{_VERB[code]})\b", re.I)]
    if code == "hi":  # the language, "में", then the verb: "हमेशा हिन्दी में जवाब दो"; also "जवाब हमेशा हिन्दी में दें"
        edge, last = r"(?<![\u0900-\u0963\u0971-\u097f])", r"(?![\u0900-\u0963\u0971-\u097f])"
        return [re.compile(rf"{edge}(?P<name>{name})\s+(?:भाषा\s+)?में{last}(?:[\s,]+(?:{fill}){last})*[\s,]+(?:{_VERB[code]})"),
                re.compile(rf"{edge}(?:जवाब|उत्तर)(?:[\s,]+(?:{fill}){last})*[\s,]+(?P<name>{name})\s+(?:भाषा\s+)?में{last}"
                           rf"(?:\s+ही)?\s+(?:दो|दें|दीजि|देना|दिया\s+कर)")]
    if code == "id":  # "selalu jawab dalam bahasa Inggris", "pakai bahasa Indonesia saja"; a bare name needs a word before it
        return [re.compile(rf"\b(?:{_VERB[code]})\b(?:[\s,]+(?:{fill})\b)*[\s,]+(?:(?:dalam|dlm|pakai|pake|dengan|dgn|memakai|menggunakan)\s+"
                           rf"(?:(?:bahasa|bhs)\s+)?|(?:bahasa|bhs)\s+|(?=bahasa|bhs))(?P<name>{name})\b", re.I)]
    if code == "tr":
        return [re.compile(rf"\b(?P<name>{name})(?:\s+olarak)?(?:\s+(?:{fill}))*\s+(?:{_VERB[code]})", re.I)]
    if code == "fa":
        return [re.compile(f"(?:\u0628\u0647\\s+(?:\u0632\u0628\u0627\u0646\\s+)?)?(?P<name>{name})(?:\\s+(?:{fill}))*\\s+(?:{_VERB[code]})")]
    if code == "ar":
        return [re.compile(f"(?:{_VERB[code]})(?:\\s+(?:{fill}))*\\s+(?:\u0628|\u0628\u0627\u0644\u0644\u063a\u0629\\s+)\u0627\u0644(?P<name>{name})")]
    if code == "zh":
        return [re.compile(f"用(?P<name>{name})来?(?:回答|回复|答复|回我|跟我说|和我说|对我说|说话|写|交流)")]
    return [re.compile(f"(?P<name>{name})で(?:話して|答え|返事|返信|回答|書い|書き|話し)")]


_RULES = {code: _language_rules(code) for code in _COLUMN}
_ALWAYS_RULES = {code: re.compile(rule, re.I) for code, rule in _ALWAYS.items()}
# someone else, a letter, or a condition: then it is a request for one text, not a setting
_NOT_FOR_ME = re.compile(
    r"\b(?:landlord|letter|e-?mail|mail|message to|when|whenever|if|office|authority|boss|customer|client|"
    r"vermieter\w*|brief\w*|behörde\w*|amt|wenn|falls|chef\w*|kunde\w*|"
    r"propriétaire|lettre|courriel|quand|si|patron|"
    r"casero|arrendador|carta|correo|cuando|jefe|cliente\w*|"
    r"padrone|proprietario|lettera|quando|se|capo|"
    r"senhorio|locador|propriet[aá]rio|mensagem para|chefe|"
    r"арендодател\w*|хозяин\w*|хозяйк\w*|письм[оае]|начальник\w*|клиент\w*|если|когда|"
    r"орендодав\w*|власни(?:к|ц)\w*|господар\w*|лист(?:а|і|ом|ів|и|у)?|клієнт\w*|якщо|коли|"
    r"ev sahib\w*|mektup\w*|e-?posta\w*|eğer|patron\w*|müşteri\w*|"
    r"pemilik (?:rumah|kontrakan|kos)|induk semang|(?:ibu|bapak) kos|(?:surat|email|surel|pesan) (?:untuk|kepada|ke)|(?:dalam|di) surat|"
    r"instansi|atasan|pelanggan|klien|kalau|jika|apabila|ketika|kepada (?:dia|beliau|mereka))\b|"
    "\u0635\u0627\u062d\u0628\u062e\u0627\u0646\u0647|\u0635\u0627\u062d\u0628\u200c\u062e\u0627\u0646\u0647|\u0635\u0627\u062d\u0628 \u062e\u0627\u0646\u0647|\u0646\u0627\u0645\u0647|\u0627\u06cc\u0645\u06cc\u0644|\u0627\u062f\u0627\u0631\u0647|\u0648\u0642\u062a\u06cc|\u0627\u06af\u0631|\u0628\u0647 \u0627\u0648|\u0628\u0647\u0634|"
    "\u0627\u0644\u0645\u0627\u0644\u0643|\u0635\u0627\u062d\u0628|\u0631\u0633\u0627\u0644\u0629|\u062e\u0637\u0627\u0628|\u0628\u0631\u064a\u062f|\u0639\u0646\u062f\u0645\u0627|\u0625\u0630\u0627|\u0627\u0630\u0627|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:मकान\s?मालिक|पत्र|चिट्ठी|ईमेल|मेल|दफ़्तर|दफ्तर|बॉस|ग्राहक|अगर|यदि|जब)(?![\u0900-\u0963\u0971-\u097f])|"
    "房东|信|邮件|给他|给她|如果|的时候|大家|手紙|メール|とき|場合|なら", re.I)
_SENTENCES = re.compile(r"[^.?!\n\u3002\uff01\uff1f\u061f\u0964]+")
# a Latin name as the start of a word ("persa" not in "aspersa"); the others anywhere
_ANY_NAME = {code: re.compile("|".join((r"(?<![^\W\d_])" if n < "\u0250" else "") + re.escape(n)
                                       for names in _NAMES[name] for n in names.split("|")), re.I)
             for name, code in _CODE_OF.items()}


def _named(sentence: str) -> int:
    """How many of the ten languages the sentence names, in any language."""
    return sum(1 for rule in _ANY_NAME.values() if rule.search(sentence))


def standing_language(text: str) -> Optional[str]:
    """The code of the language an explicit "always answer in <language>" in the text asks for; None when there is
    none, it is for someone else or under a condition, or two different ones are asked for."""
    found = set()
    for m in _SENTENCES.finditer(text or ""):
        sentence = m.group(0)
        if not any(rule.search(sentence) for rule in _ALWAYS_RULES.values()) or _NOT_FOR_ME.search(sentence) or _named(sentence) > 1:
            continue
        for code, rules in _RULES.items():
            for rule in rules:
                for hit in rule.finditer(sentence):
                    found.add(_NAME_OF[code].get(hit.group("name").lower().replace("i\u0307", "i")))
    found.discard(None)
    return found.pop() if len(found) == 1 else None


# ---- "call me <name>"
_LATIN_NAME = r"(?P<name>[A-ZÀ-ÖØ-ÞİŞĞ][\w'’.-]*(?: [A-ZÀ-ÖØ-ÞİŞĞ][\w'’.-]*){0,3})"
_RU_NAME = r"(?P<name>[A-ZА-ЯЁ][\w'’.-]*(?: [A-ZА-ЯЁ][\w'’.-]*){0,3})"
_UK_NAME = r"(?P<name>[A-ZА-ЯІЇЄҐ][\w'’.-]*(?: [A-ZА-ЯІЇЄҐ][\w'’.-]*){0,3})"
_WORD = "[^\\s\u060c.!\u061f?,:;«»\"]+"
_CALL_ME = [re.compile(r, re.I if i >= 9 else 0) for i, r in enumerate([
    rf"\b(?:[Cc]all|[Aa]ddress) me(?: as)?\s+(?:(?:just|simply|always|please)\s+)*{_LATIN_NAME}",
    rf"\b[Nn]enn(?:e|t|en Sie)? mich\s+(?:(?:bitte|immer|einfach|ab jetzt|künftig)\s+)*{_LATIN_NAME}",
    rf"\b(?:[Ss]prich|[Ss]prechen Sie|[Rr]ede|[Rr]eden Sie) mich (?:(?:bitte|immer)\s+)*(?:mit|als)\s+{_LATIN_NAME}\s+an\b",
    rf"\b[Aa]ppel(?:le|lez)[- ]moi\s+(?:(?:toujours|simplement|juste)\s+)*{_LATIN_NAME}",
    rf"\b[Ll]l[aá]m(?:ame|eme)\s+(?:(?:siempre|simplemente|solo)\s+)*{_LATIN_NAME}",
    rf"\b[Cc]hiamami\s+(?:(?:sempre|semplicemente|solo)\s+)*{_LATIN_NAME}",
    rf"\b(?:[Mm]e chame|[Mm]e chama|[Cc]hame-me|[Pp]ode me chamar)\s+(?:(?:sempre|s[óo]|apenas)\s+)*de\s+{_LATIN_NAME}",
    rf"\b(?:(?:[Нн]азывай(?:те)?|[Зз]ови(?:те)?)\s+меня|[Оо]бращай(?:ся|тесь)\s+ко\s+мне)\s+"
    rf"(?:(?:всегда|просто|пожалуйста|как|по\s+имени)\s+)*{_RU_NAME}",
    rf"\b[Bb]ana\s+(?:(?:her zaman|hep|lütfen)\s+)*{_LATIN_NAME}\s+(?:diye\s+(?:hitap\s+et|seslen)\w*|de|deyin)\b",
    f"(?:\u0645\u0646\\s*(?:\u0631\u0627|\u0631\u0648)|\u0645\u0631\u0627|\u0645\u0646\u0648)\\s+(?:(?:\u0647\u0645\u06cc\u0634\u0647|\u0644\u0637\u0641\u0627|\u0644\u0637\u0641\u0627\u064b)\\s+)*(?P<name>{_WORD}(?:\\s+{_WORD}){{0,2}}?)\\s+\u0635\u062f\u0627\\s+(?:\u06a9\u0646|\u0628\u0632\u0646|\u06a9\u0646\u06cc\u062f|\u0628\u0632\u0646\u06cc\u062f)",
    f"(?:\u0646\u0627\u062f\u064a\u0646\u064a|\u0646\u0627\u062f\u0646\u064a|\u0627\u062f\u0639\u0646\u064a|\u0633\u0645\u0651\u0646\u064a|\u0633\u0645\u0646\u064a)\\s+(?:(?:\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b)\\s+)?\u0628?(?P<name>{_WORD}(?:\\s+{_WORD}){{0,2}})(?=\\s*(?:[\u060c.!\u061f]|$))",
    "(?:称呼我为?|叫我)(?P<name>[^\\s，。！？,.!?、]{1,8}?)(?:就好|就行|就可以|吧|好吗)?(?=[，。！？,.!?]|$)",
    "(?P<name>[^\\s、。！？をは]{1,12})と呼んで",
    rf"(?<![\u0900-\u0963\u0971-\u097f])(?:मुझे|मुझको)\s+(?:(?:हमेशा|सिर्फ़|सिर्फ|बस|कृपया|प्लीज़|अब\s+से)\s+)*(?P<name>{_WORD}(?:\s+{_WORD}){{0,2}}?)\s+"
    r"(?:(?:कहकर|कह\s+कर|कह\s+के|नाम\s+से)\s+)?(?:कहो|कहें|कहिए|कहिये|कहा\s+कर|बुलाओ|बुलाएँ|बुलाएं|बुलाइए|बुलाइये|बुला\s+सकते|कह\s+सकते|पुकार)",
    # Indonesian (read without regard to case, like the rules from the tenth on: the name itself keeps its capital letter)
    rf"(?<!jangan )(?<!usah )(?<!perlu )\b(?:panggil(?:lah)?(?:\s+saja)?|memanggil|sapa(?:lah)?|menyapa)\s+(?:saya|aku|gue|gw)\s+"
    rf"(?:(?:dengan(?:\s+(?:nama|sebutan|panggilan))?|selalu|saja|aja|cukup|hanya)\s+)*(?-i:{_LATIN_NAME})",
    # Ukrainian (the name keeps its capital letter, as above)
    rf"(?<!не )\b(?:(?:називай(?:те)?|зви|звіть|клич(?:те)?)\s+мене|звертай(?:ся|тесь|теся)\s+до\s+мене)\s+"
    rf"(?:(?:завжди|просто|будь ласка|як|на\s+ім[’']я)\s+)*(?-i:{_UK_NAME})",
])]
# words that follow "call me" without being a name: "call me Monday", "nenne mich Morgen", "叫我起床"
_NO_NAME = re.compile(
    r"^(?:back|later|tomorrow|today|tonight|now|again|anytime|soon|maybe|when|if|at|on|in|after|before|please|"
    r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|morgen|heute|später|bitte|nicht|nie|wenn|"
    r"montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag|demain|ce|plus|mañana|luego|más|domani|dopo|più|yarın|"
    r"amanhã|amanha|depois|hoje|mais|завтра|сегодня|потом|позже|когда|если|пожалуйста|пізніше|потім|сьогодні|коли|якщо|будь|"
    r"senin|selasa|rabu|kamis|jumat|jum'at|sabtu|minggu|ahad|besok|nanti|kalau|jika|setelah|sebelum|pukul|kembali|lagi)\b|"
    "^(?:\u0641\u0631\u062f\u0627|\u0635\u0628\u062d|\u0628\u0639\u062f\u0627|\u0628\u0639\u062f\u0627\u064b|\u0633\u0627\u0639\u062a|\u063a\u062f\u0627|\u0644\u0627\u062d\u0642\u0627|\u0644\u0627\u062d\u0642\u0627\u064b|\u0628\u0639\u062f|\u0639\u0646\u062f\u0645\u0627)(?:\\s|$)|"
    "^(?:कल|आज|परसों|बाद|अभी|फिर|सुबह|शाम|रात|जब|अगर|वापस|ऐसा|ऐसे|वैसा|यह|ये|वह|वो|क्या|कुछ|सब|सच|झूठ)(?:\\s|$)|(?:^|\\s)(?:मत|नहीं|ना|न)(?:\\s|$)|"
    "起床|一声|去|来|回|吃饭|起来|什么|^何$|電話", re.I)
_TRAILING = re.compile("\\s+(?:\u0645\u0646 \u0641\u0636\u0644\u0643|\u0631\u062c\u0627\u0621|\u0631\u062c\u0627\u0621\u064b|\u062f\u0627\u0626\u0645\u0627|\u062f\u0627\u0626\u0645\u0627\u064b|\u0641\u0642\u0637)$")


def clean_call_me(text: Optional[str]) -> Optional[str]:
    """One line without quotes and marks that could end the rule in the prompt; None when nothing is left."""
    one = re.sub(r"[\x00-\x1f\x7f\"«»“”„`<>{}\[\]\\]", " ", text or "")
    one = " ".join(one.split()).strip(" .,;:!?'’-")[:CALL_ME_LIMIT].strip()
    return one or None


def asked_call_me(message: str) -> Optional[str]:
    """The form of address a message asks for ("call me Hossein Agha"), or None."""
    for m in _SENTENCES.finditer(message or ""):
        for rule in _CALL_ME:
            hit = rule.search(m.group(0).strip())
            if not hit:
                continue
            name = _TRAILING.sub("", hit.group("name").strip())
            if not _NO_NAME.search(name.lower()) and not re.search(r"\d|@|://", name):
                return clean_call_me(name)
    return None


# ---- the stored values
def clean_language(code: Optional[str]) -> Optional[str]:
    """A code of the ten languages, or None for "the language of my question"; ValueError for anything else."""
    code = (code or "").strip().lower()
    if code and code not in LANGUAGES:
        raise ValueError(code)
    return code or None


def language_code(user) -> Optional[str]:
    """The fixed answer language of the user: the setting, else an explicit one in the free texts, else None."""
    chosen = getattr(user, "answer_language", None)
    if chosen in LANGUAGES:
        return chosen
    return standing_language(getattr(user, "custom_instructions", None)) or standing_language(getattr(user, "profile_context", None))


def fixed_language(user) -> Optional[str]:
    """The name of the fixed answer language ("Persian"), or None: the language of the question."""
    return LANGUAGES.get(language_code(user) or "")


# ---- the prompt
def section(user) -> str:
    """The user's block at the top of the system prompt ("" when nothing is set)."""
    parts = []
    if user.profile_context:
        parts.append(f"User Profile / Context:\n{user.profile_context}")
    if user.custom_instructions:
        parts.append(f"Custom Instructions:\n{user.custom_instructions}")
    fixed, call_me = fixed_language(user), clean_call_me(getattr(user, "call_me", None))
    if fixed:
        parts.append(f"Answer language: the user wants every answer in {fixed}, whatever language they write in, "
                     f"unless a message asks for another language.")
    if call_me:
        parts.append(f'Form of address: the user wants to be called "{call_me}". Use it when you greet the user or speak '
                     f"to them directly, and in the salutation of a letter or message written to the user. A letter or "
                     f"message the user sends to someone else is from the user: never put this name in its salutation, and never "
                     f"sign with it: it is how you speak to the user, not how the user signs. "
                     f"Keep the polite form of the language (Sie, vous, usted, Lei, siz): the name does not replace it.")
    if not parts:
        return ""
    body = "\n\n".join(parts)
    return f"""
═══════════════════════════════════════
USER CUSTOM INSTRUCTIONS & PERSONA
═══════════════════════════════════════
{body}
"""


def language_rule(fixed: str) -> str:
    """The LANGUAGE rule of the prompt for a fixed answer language (api/chat.py), in place of "the message is in X"."""
    return (f"\nLANGUAGE: The user chose {fixed} as the language of every answer. Write your whole answer in {fixed}, "
            f"also when the message or the documents are in another language. Quotations from a document stay in the "
            f"document's own language. Names, amounts, dates and reference numbers from a document stay exactly as "
            f"written in it.\n")


def reminder(user, fixed: Optional[str]) -> str:
    """One line at the very end of the system prompt, every turn: the fixed language and the form of address."""
    parts = [f"Write every answer in {fixed}, as the user chose."] if fixed else []
    call_me = clean_call_me(getattr(user, "call_me", None))
    if call_me:
        parts.append(f'Call the user "{call_me}" when you greet them or speak to them directly.')
    return f"REMINDER: {' '.join(parts)}\n" if parts else ""


# ---- the signature of a letter written for the user
def known_name(db, user_id: int) -> str:
    """The user's real name from the letter profile in Settings ("" when not filled in)."""
    try:
        from app.db import models
        row = db.query(models.LetterProfile).filter(models.LetterProfile.user_id == user_id).first()
        return " ".join((getattr(row, "full_name", None) or "").split())[:CALL_ME_LIMIT]
    except Exception:
        return ""


def signature_rule(language: Optional[str], name: str = "") -> str:
    """One line for a letter or message written for the user: who signs it. A tester set a form of address
    with an honorific ("call me <name> Agha"), and both models signed letters with it; gemma signed a letter to the energy company with the
    sender of an uploaded test letter. language: the letter's language ("German"), for the gap; name: the real name."""
    gap = letter_lines.placeholder(language)
    sign = (f'Sign with the user\'s real name "{name}".' if name else
            f"Sign only with the user's real name if the user's own text gives it (\"my name is ...\"; leave out any title or "
            f"honorific in any language, e.g. Mr, Mrs, Herr, Frau, Dr., Bey, Hanim, Agha, Khanum, Sayyid, Señor, Signora, "
            f"Monsieur, -san, xiansheng); if it is not known, write the gap {gap} and no name.")
    return (f"SIGNATURE: in a letter or message you write for the user, the user is the sender. {sign} The form of address "
            f'("call me ...") is never the signature. A name found in a document belongs to another person (sender, '
            f"recipient, signer): never use it as the user's name or signature.")


def signature_reminder(ct) -> str:
    """The signature rule as a line at the end of the prompt, for a request for a letter or when a form of address is set."""
    user = ct.current_user
    if not (clean_call_me(getattr(user, "call_me", None)) or letter_lines.asks_for_letter(ct.req.message)):
        return ""
    language = (ct._wished[0] if ct._wished else None) or ct._fixed_lang or ct._lang
    return signature_rule(language, known_name(ct.db, getattr(user, "id", None))) + "\n"


# ---- the card under the answer
def offers(message: str, user) -> List[dict]:
    """What the message sets for all chats and the user has not set yet: [{"kind": "answer_language", "value": "fa"},
    {"kind": "call_me", "value": "Hossein Agha"}]. Only offered: saving needs the user's click."""
    out = []
    code = standing_language(message)
    if code and code != getattr(user, "answer_language", None):
        out.append({"kind": "answer_language", "value": code})
    name = asked_call_me(message)
    if name and name != clean_call_me(getattr(user, "call_me", None)):
        out.append({"kind": "call_me", "value": name})
    return out
