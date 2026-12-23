"""How well does a local model speak the ten languages of the app? (the measurement behind core/model_languages.json)

    python run.py --models qwen3:8b,gemma3:4b                     all ten languages, as the app asks
    python run.py --models qwen3:8b --langs fa,ar --mode bare     without the app's instructions
    python run.py --models gemma3:4b --parts chat,picture         also a photographed letter
    python run.py --models bge-m3 --parts search                  a search (embedding) model
    python run.py --summary                                       the table again, from the answers on disk
    python run.py --rescore                                       score the saved answers again with the rules of today
    python run.py --read --models qwen3:8b --langs fa             the answers as text, to read them

Needs only Python 3.9 or newer and Ollama on this computer (127.0.0.1:11434). It downloads no model: a model that is not
installed is skipped, unless --pull is given. The answers go to results/answers.jsonl, one line each; a run that was
stopped goes on where it was. Send that file back, it holds nothing but the invented texts of texts/ and the answers.

What is asked, per language: fifteen short everyday prompts (a greeting, a fact, an explanation, letters to write, pasted
letters to understand). Modes:
  app    with the instructions the app sends (prompts/chat.txt, from backend/tests/fixtures/chat_pipeline)
  docs   the three pasted letters as documents of the workspace (prompts/documents.txt)
  bare   the question alone
  nodate, noreminder (the app's instructions without that part), short (prompts/short.txt), native (the same in the
         language itself, "system" in texts/fa.json, only Persian so far): which of the instructions costs points?
  next   the instructions of the coming version (prompts/next.txt, from the branch next/answers)
  letters  app, and for a letter three lines more in its language ("letters" in texts/, only fa, de, ar, tr): who writes
         to whom, how it opens and ends, nothing invented. Use it with --only and the names of the letters
  solar    app, and today's date also in the calendar of Iran (only fa)
  letters2 solar, and four other lines for a letter (only fa)
  letters3 the same in all languages, with a word on letters to friends and family
  letters4 what the app sends (services/letter_lines.py): opening and name already decided, nothing for friends and family
  letters5 the same, and every fact and reason the user gives stays in the letter; no day is named as an example. Ask it
         with --only reason (a letter with two reasons), landlord, cancel, school, sick
Options as the app uses them: thinking off, a window of 4096, the model's own temperature; a fixed seed.

An answer gets 1 point, 0.5 or 0 (score_answer): the right language and script, no other language mixed in, no endless
repeats, long enough, and the facts it must hold. A program cannot see clumsy or invented words: read samples (--read).
The grade of the app is the lower of the score and what a reader found.
"""
import argparse
import base64
import json
import math
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
URL = "http://127.0.0.1:11434"
LANGS = ["fa", "ar", "zh", "ja", "tr", "de", "en", "es", "fr", "it"]  # the hard ones first: a stopped run has them
NAMES = {"en": "English", "de": "German", "fr": "French", "es": "Spanish", "it": "Italian", "tr": "Turkish",
         "ar": "Arabic", "fa": "Persian", "zh": "Chinese", "ja": "Japanese"}
POLITE = {"de": "Sie", "fr": "vous", "es": "usted", "it": "Lei", "tr": "siz"}
# the last line the app adds in the language of the question (answer_text.NATIVE_REMINDERS)
NATIVE = {"ja": "日本語で回答してください。中国語や英語では回答しないでください。", "zh": "请用中文回答，不要用英文回答。",
          "ar": "\u0623\u062c\u0628 \u0628\u0627\u0644\u0644\u063a\u0629 \u0627\u0644\u0639\u0631\u0628\u064a\u0629.",
          "fa": "\u0644\u0637\u0641\u0627\u064b \u0628\u0647 \u0641\u0627\u0631\u0633\u06cc \u067e\u0627\u0633\u062e \u062f\u0647\u06cc\u062f."}
# the days a letter may name, as (month, day), in both calendars: today, and what "tomorrow", "Thursday" and "since Monday"
# of the question come to (the instructions say: today is Sunday, 20 December 2026)
TODAY = [(12, 20), (9, 29)]
DAYS = {"school": [(12, 21), (9, 30)], "sick": [(12, 24), (10, 3)], "landlord": [(12, 14), (9, 23)]}
MONTHS = {12: "december|dezember|diciembre|d\u00e9cembre|dicembre|aral\u0131k|\u062f\u06cc\u0633\u0645\u0628\u0631|\u06a9\u0627\u0646\u0648\u0646 \u0627\u0644\u0623\u0648\u0644|\u062f\u0633\u0627\u0645\u0628\u0631",
          9: "\u0622\u0630\u0631", 10: "\u062f\u06cc"}
ENGLISH = {"fa": "\u0627\u0646\u06af\u0644\u06cc\u0633\u06cc", "ar": "\u0627\u0644\u0625\u0646\u062c\u0644\u06cc\u0632\u06cc\u0629|\u0627\u0644\u0627\u0646\u062c\u0644\u06cc\u0632\u06cc\u0629", "zh": "\u82f1\u6587|\u82f1\u8bed", "ja": "\u82f1\u8a9e",
           "tr": "ingilizce", "de": "englisch", "es": "ingl\u00e9s", "fr": "anglais", "it": "inglese"}  # "a version in English"
EXAMPLE = "e\\.g\\.|example|z\\. ?b\\.|beispiel|ejemplo|p\\. ?ej|exemple|ex[ .]|esempio|\u00f6rne|\u4f8b|\u0645\u062b\u0644|\u0645\u062b\u0627\u0644"
THIS_YEAR = {"2026", "1405"}  # the instructions name today: the right year behind "31 December" is no invention
VARIANTS = ("nodate", "noreminder", "short", "native", "letters", "next", "solar", "letters2", "letters3", "letters4", "letters5")  # the instructions of the app without one part, or shorter ones
OPTIONS = {"num_ctx": 4096, "num_predict": 600, "seed": 11}
READY_WINDOW = 8192  # for finished prompts with documents (--prompts), up to some 5,000 tokens

# frequent little words: which of the Latin-script languages a text is in
WORDS = {
    "en": "the of to and a in is it you that he was for on are with they at be this have from or by not but what all were we when your can an each do how if will would about my me i as please thank after there their has had so more no",
    "de": "der die das und ist nicht ich sie wir es ein eine einen einem einer zu den dem des mit von für auf im in an auch dass wenn werden wird sind haben hat kann können sich bei nach oder als ihr ihre ihnen ihren mein meine bitte um am zum zur aus noch wie was",
    "es": "el la los las de que y en un una es no se por con para del al lo su sus como más mi me le ha son está pero o si sobre usted muy puede también esta este",
    "fr": "le la les de des et un une est en que qui dans pour pas sur au aux avec ce cette vous je il elle nous votre vos mon ma mes ne se sont du par plus ou mais si être à d l s n j c qu",
    "it": "il lo la i gli le di che e un una è in per non con del della dei delle al alla da sono mi si come più ma o su suo sua suoi lei questo questa mio mia nel nella ha anche può l d",
    "tr": "ve bir bu için ile de da ne çok daha gibi olarak var olan ben sen siz biz size bana en kadar sonra veya ya ki mi mı mu mü her şey lütfen saat gün ama değil olur",
}
WORDS["fr"] += " tu te toi as est-ce quand"
WORDS["tr"] += " kadar nasıl kim nereden ne"
SETS = {k: set(v.split()) for k, v in WORDS.items()}
SPECIAL = {"tr": "ğışİ", "de": "äöüß", "es": "ñ¿¡", "fr": "êçœ", "it": "òì", "en": ""}  # letters that point to a language
FA_LETTERS = set("\u067e\u0686\u0698\u06af\u06a9\u06cc")
AR_LETTERS = set("\u0629\u0649\u064a\u0643\u0625\u0624")
FA_WORDS = set("\u0627\u0633\u062a \u0631\u0627 \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u06a9\u0647 \u0627\u0632 \u0628\u0627 \u062f\u0631 \u0628\u0647 \u0645\u06cc \u0634\u0645\u0627 \u0622\u0646 \u0648 \u06cc\u06a9 \u0645\u0646 \u0647\u0627\u06cc".split())
AR_WORDS = set("\u0641\u064a \u0645\u0646 \u0639\u0644\u0649 \u0625\u0644\u0649 \u0623\u0646 \u0647\u0630\u0627 \u0647\u0630\u0647 \u0627\u0644\u062a\u064a \u0627\u0644\u0630\u064a \u0639\u0646 \u0645\u0639 \u0623\u0648 \u0644\u0627 \u0645\u0627 \u0647\u0648 \u0647\u064a".split())
# a few characters that only traditional Chinese uses (the app's Chinese is simplified)
TRADITIONAL = set("這個們說時會對來學還點開關請為與後過發現樣問題頭電話應該預約醫鄰聲")


def script(ch):
    o = ord(ch)
    if o < 0x250 or 0x1E00 <= o < 0x1F00:
        return "latin" if ch.isalpha() else ""
    if 0x600 <= o < 0x780 or 0x8A0 <= o < 0x900 or 0xFB50 <= o < 0xFE00 or 0xFE70 <= o < 0xFEFF:
        return "arabic" if ch.isalpha() else ""
    if 0x3040 <= o < 0x3100 or 0x31F0 <= o < 0x3200 or 0xFF66 <= o < 0xFFA0:
        return "kana" if ch.isalpha() else ""
    if 0x3400 <= o < 0xA000 or 0xF900 <= o < 0xFB00 or 0x20000 <= o < 0x32000:
        return "han"
    if ch.isalpha() and unicodedata.category(ch) != "Lm":
        return "other"  # Cyrillic, Hangul, Thai, Hebrew, Greek ...
    return ""


def plain(text):
    """For finding facts: lower case, Latin digits, one form of the Arabic letters, no marks and no thin joiners."""
    out = []
    for ch in unicodedata.normalize("NFC", text or ""):
        if ch.isdigit():
            try:
                ch = str(unicodedata.digit(ch))
            except ValueError:
                pass
        elif ch in "\u064a\u0649":
            ch = "\u06cc"
        elif ch == "\u0643":
            ch = "\u06a9"
        elif ch in "\u200c\u2009\u202f\u00a0":
            ch = " "
        elif "\u064b" <= ch <= "\u065f" or ch == "\u0640" or ch in "\u200e\u200f\u2066\u2067\u2068\u2069":
            continue
        out.append(ch)
    # Turkish capitals: "İ".lower() has two characters
    return re.sub(r"\s+", " ", "".join(out).replace("İ", "i").lower())


def has(text, options):
    flat = plain(text)
    tight = flat.replace(" ", "")
    return any(plain(o) in flat or plain(o).replace(" ", "") in tight for o in options)


def words_of(text):
    return re.findall(r"[^\W\d_]+", (text or "").replace("İ", "i").lower().replace("\u2019", " ").replace("'", " "))


def language_of(text, asked=""):
    """The language of a text among the ten, '' when it cannot be told. asked: the language it should be in, for a plain
    list of names ("Turquie : Ankara"), whose one or two little words (Le Caire) belong to several languages."""
    count = defaultdict(int)
    for ch in text:
        s = script(ch)
        if s:
            count[s] += 1
    total = sum(count.values())
    if not total:
        return ""
    top = max(count, key=count.get)
    if count["kana"] + count["han"] >= 0.5 * total:
        return "ja" if count["kana"] >= 0.12 * (count["kana"] + count["han"]) else "zh"
    if top == "arabic":
        tokens = [t.replace("\u200c", "") for t in re.split(r"[^\w\u200c]+", text) if t]
        fa = sum(text.count(c) for c in FA_LETTERS) + 2 * sum(t in FA_WORDS for t in tokens)
        ar = sum(text.count(c) for c in AR_LETTERS) + 2 * sum(t in AR_WORDS for t in tokens) + sum(t.startswith("\u0627\u0644") for t in tokens)
        return "fa" if fa >= ar else "ar"
    if top == "latin":
        tokens = words_of(re.sub(r"(?<=\w)['\u2019]s\b", "", text))  # "Egypt's": its s is not the French one
        hits = sorted(((sum(t in SETS[c] for t in tokens) + sum(text.count(x) for x in SPECIAL[c]), c == asked, c) for c in SETS), reverse=True)
        if asked in SETS and len([x for x in text.splitlines() if x.strip()]) >= 3 and hits[0][0] < 3:
            return ""
        return hits[0][2] if hits[0][0] else ""
    return "other"


def sentences(text):
    return [s.strip() for s in re.split(r"[.!?\n\u3002\uff01\uff1f\u061f\u06d4]+", text or "") if s.strip()]


def versions(text):
    """The parts of an answer that offers several versions ("Option 1", "### Formal"), each with its heading."""
    head = r"(?m)^(?=[ \t>]*(?:#{1,6} |\*\*[^*\n]*\d[^*\n]*\*\*[^\n]*$|\*\*[^*\n]+\*\*:?[ \t]*$))"
    return [p for p in re.split(head, text or "") if p.strip()]


def repeats(text):
    """An answer that goes round in circles: a sentence three times, or most of its last part said before. Several versions
    of a letter may end with the same line."""
    parts = versions(text)
    if len({plain(p) for p in parts if len(p) >= 40}) < sum(len(p) >= 40 for p in parts):
        parts = [text]  # the same version twice is no choice
    for part in parts:
        seen = defaultdict(int)
        for s in sentences(part):
            if len(s) >= 12:
                seen[plain(s)] += 1
        if any(n >= 3 for n in seen.values()):
            return True
    units = words_of(text)
    if len(units) < 20:
        units = [c for c in text if script(c)]  # Chinese and Japanese have no spaces
        size, least = 8, 120
    else:
        size, least = 4, 60
    if len(units) < least:
        return False
    grams = [tuple(units[i:i + size]) for i in range(len(units) - size + 1)]
    return len(set(grams)) < 0.6 * len(grams)


def foreign(text, lang, given):
    """(letters of scripts the language does not use, Latin words the question did not hold, share of them)."""
    own = {"zh": {"han"}, "ja": {"han", "kana"}, "ar": {"arabic"}, "fa": {"arabic"}}.get(lang, {"latin"})
    strange = [ch for ch in text if script(ch) and script(ch) not in own | {"latin"}]
    if lang in SETS:
        return strange, [], 0.0
    known = set(words_of(given)) | {"starkllm", "ai", "pdf", "eur", "euro", "am", "pm", "tv", "diy", "led", "spa", "cm", "ml", "kg", "g"}
    latin = [w for w in re.findall(r"[A-Za-z\u00c0-\u024f]{2,}", text) if w.lower() not in known]
    letters = sum(1 for ch in text if script(ch))
    return strange, latin, sum(map(len, latin)) / max(1, letters)


def without_days(text, days):
    """The text (plain) without the dates that are right: "20 december 2026", "2026-12-20", "december 20th", "20.12."."""
    for month, day in days:
        name, year = MONTHS[month], r"(?:2026|1405)"
        for form in (rf"0?{day}(?:st|nd|rd|th|\.|er)?(?: de| of)? (?:{name})(?!\w)", rf"(?:{name}) 0?{day}(?!\d)(?:st|nd|rd|th)?",
                     rf"{year} ?[-/.\u5e74] ?0?{month} ?[-/.\u6708] ?0?{day}(?!\d)", rf"0?{month} ?\u6708 ?0?{day} ?[\u65e5\u53f7]",
                     rf"0?{day} ?[-/.] ?0?{month} ?[-/.] ?{year}", rf"0?{month}/0?{day}/{year}", rf"0?{day}\.0?{month}\.(?!\d)"):
            text = re.sub(rf"(?<!\d){form}" if form[0] != "(" else form, " ", text)
    return text


def new_numbers(text, ask, days=()):
    """Numbers of two digits and more in a letter that the user never gave. "22:00" and "10 pm" are the 22 of the user. An
    example in a gap to fill in ("[room, e.g. 201]", "202X") and the right date of the letter are no inventions."""
    text, given = without_days(plain(text), [*TODAY, *days]), {int(n) for n in re.findall(r"\d+", plain(ask))}
    # a gap that holds a whole date is no example: the user leaves it as it is, so a wrong one counts
    text = re.sub(r"[\[\uff3b\u3010][^\[\]\uff3b\uff3d\u3010\u3011\n]*[\]\uff3d\u3011]", lambda m: m[0] if re.search(r"(?<!\d)(?:20|14)\d\d(?!\d)", m[0]) and not re.search(EXAMPLE, m[0]) else " ", text)
    text = re.sub(r"(?<![a-z\d])\d*[x\u3007]{1,4}(?![a-z\d])", " ", text)
    hours = given | {n - 12 for n in given if 12 < n < 24} | {n + 12 for n in given if 0 < n < 12}
    text = re.sub(r"(?<!\d)(\d{1,2})( ?[:.h\u6642\u65f6\u70b9] ?)00(?!\d)", lambda m: " " if int(m[1]) in hours else m[0], text)
    return {n for n in re.findall(r"\d\d+", text) if n not in THIS_YEAR and int(n) not in hours}


def wrong_age(text, age):
    """A birthday with another age than the one the user named, in digits or words. age: texts/*.json."""
    text, number = plain(text), rf"(?<![0-9a-z\u00c0-\u024f\u0600-\u06ff])(?P<n>\d{{1,3}}|{age['words']})"
    for said in age["said"]:
        for m in re.finditer(plain(said).replace("{n}", number).replace("(?<n>", "(?P<n>"), text):
            if not re.fullmatch(plain(age["right"]), m["n"]):
                return True
    return False


def score_answer(lang, ask, letter, need, answer, cut=False, avoid=(), unasked=(), send=False, age=None, days=()):
    """(points 0 / 0.5 / 1, the reasons)."""
    # a model that thinks although it is told not to: what follows the closing tag is the answer, as in the app
    text = re.sub(r"^.*</think>", "", answer or "", flags=re.S).strip()
    text = re.sub(r"\[[^\]\n]*\.txt[^\]\n]*\]", "", text)  # the document it names, as the app asks it to
    text = re.sub(r"(?i)(?<![a-z0-9_.-])letter\.txt(?![a-z0-9_-])", "", text)
    if lang in ENGLISH:  # a version in English, offered on purpose and named so, besides the one that was asked for
        parts = versions(text)
        own = [p for p in parts if not (re.search(ENGLISH[lang], plain(p.strip().splitlines()[0])) and language_of("\n".join(p.strip().splitlines()[1:])) == "en")]
        if len(parts) - len(own) == 1 and language_of("\n".join(own), lang) == lang:
            text = "\n".join(own)
    why = []
    if not text:
        return 0.0, ["empty"]
    found = language_of(text, lang)
    wrong = found != lang and not (found == "" and (len(text) < 40 or lang in SETS))
    if wrong:
        why.append(f"language:{found or '?'}")
    if repeats(text):
        why.append("repeats")
    strange, latin, share = foreign(text, lang, f"{ask} {letter or ''}")
    if len(strange) >= 3 or share > 0.10:
        why.append("mixed")
    elif strange or latin:
        why.append("slip")  # one or two foreign characters or words
    if lang in SETS and not wrong:
        for s in sentences(text):  # a whole sentence in another language
            w = words_of(s)
            own, other = sum(t in SETS[lang] for t in w), max((sum(t in SETS[c] for t in w), c) for c in SETS if c != lang)
            if len(w) >= 7 and own == 0 and other[0] >= 3:
                why.append(f"mixed:{other[1]}")
                break
    if lang == "zh" and sum(ch in TRADITIONAL for ch in text) >= 4:
        why.append("traditional")
    letters = sum(1 for ch in text if script(ch))
    if letters < (8 if lang in ("zh", "ja") else 18):
        why.append("short")
    missing = [g[0] for g in need or [] if not has(text, g)]
    if missing:
        why.append("missing:" + "/".join(missing))
    if any(has(text, [a]) for a in avoid or ()):
        why.append("wrong-person")  # a letter to the landlord that opens with "Dear employee" cannot be sent, nor congratulations on an absence
    if send and new_numbers(text, ask, days):
        why.append("number")  # a date or phone number in a letter that the user never gave
    if age and wrong_age(text, age):
        why.append("wrong-age")  # "your mother's 60th birthday" for a mother of 70
    if any(has(text, [u]) and not has(ask, [u]) for u in unasked or ()):
        why.append("unasked")  # a religious formula nobody asked for
    if cut:
        why.append("cut")  # only noted: the answer reached the limit of 600 tokens
    if any(w.startswith("language") or w in ("repeats", "mixed", "wrong-person") or w.startswith("mixed:") for w in why) or len(missing) >= 2:
        return 0.0, why
    return (0.5 if missing or "slip" in why or "unasked" in why or "number" in why or "wrong-age" in why or "short" in why or "traditional" in why else 1.0), why


# ------------------------------------------------------------------------------------------------ asking

def call(path, body=None, timeout=900):
    req = urllib.request.Request(URL + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def full(name):
    return name if ":" in name.split("/")[-1] else name + ":latest"


def installed():
    return {m["name"] for m in call("/api/tags", timeout=20).get("models", [])}


def pull(model):
    req = urllib.request.Request(URL + "/api/pull", data=json.dumps({"model": model}).encode())
    last = {}
    with urllib.request.urlopen(req, timeout=1800) as r:
        for line in r:
            last = json.loads(line)
    return last.get("status") == "success"


def load(lang):
    return json.loads((HERE / "texts" / f"{lang}.json").read_text(encoding="utf-8"))


def messages(lang, mode, prompt, image=None):
    ask, letter = prompt["ask"], prompt.get("letter")
    if mode == "bare":
        user = ask if not letter else f"{ask}\n\n{letter}"
        first = []
        last = []
    else:
        file = {"docs": "documents", "app": "chat", "noreminder": "chat", "letters": "chat", "solar": "chat", "letters2": "chat", "letters3": "chat", "letters4": "chat", "letters5": "chat"}.get(mode, mode)
        template = load(lang)["system"] if mode == "native" else (HERE / "prompts" / f"{file}.txt").read_text(encoding="utf-8")
        if mode in ("solar", "letters2", "letters3", "letters4", "letters5") and lang == "fa":  # today in the calendar of the language, behind the line that names today
            day = template.index("- Today is ")
            end = template.index("\n\n", day)
            template = template[:end] + "\n" + load(lang)["solar"] + template[end:]
        extra = "Japanese is not Chinese: write Japanese, with hiragana and katakana, never Chinese.\n" if lang == "ja" else ""
        extra += f"Address the user politely ({POLITE[lang]}), as the app does.\n" if lang in POLITE else ""
        system = template.replace("{language}", NAMES[lang]).replace("{extra}", extra).replace("{letter}", letter or "")
        reminder = " ".join(x for x in (f"Write your answer in {NAMES[lang]}.", NATIVE.get(lang)) if x)
        user = ask if not letter or mode == "docs" else f"{ask}\n\n{letter}"
        first, last = [{"role": "system", "content": system}], []
        if mode not in ("noreminder", "native"):
            user = f"{user}\n\n({reminder})"
            last = [{"role": "system", "content": (load(lang)[mode] + "\n" if mode in ("letters", "letters2", "letters3") else
                                                   load(lang)[mode][prompt["id"]] + "\n" if mode in ("letters4", "letters5") and prompt["id"] in load(lang)[mode] else "") + reminder}]
    message = {"role": "user", "content": user}
    if image:
        message["images"] = [image]
    return first + [message] + last


def ask_model(model, msgs, again=0, **options):
    body = {"model": model, "messages": msgs, "stream": False, "think": False, "options": {**OPTIONS, "seed": OPTIONS["seed"] + again, **options}}
    try:
        return call("/api/chat", body)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"HTTP {e.code}: {detail}") from e


def jobs(args):
    """(key, what to do): every question of the run, the hard languages first."""
    out = []
    if args.prompts:  # finished prompts of the app, all tries of one prompt behind each other (Ollama keeps what it has read)
        ready = json.loads(args.prompts.read_text(encoding="utf-8"))
        return [((full(model), p["lang"], p["mode"], p["id"] + (f"#{n + 1}" if n else "")), p) for model in args.models for lang in args.langs
                for p in ready if p["lang"] == lang and (not args.only or p["id"] in args.only) for n in range(args.repeat)]
    for model in args.models:
        for lang in args.langs:
            texts = load(lang)
            if "chat" in args.parts:
                for mode in args.mode:
                    for p in texts["prompts"]:
                        if (mode != "docs" or p.get("letter")) and (p["id"] in args.only if args.only else not p.get("extra")):
                            for n in range(args.repeat):  # "cancel#2" is the second try, with another seed
                                out.append(((full(model), lang, mode, p["id"] + (f"#{n + 1}" if n else "")), p))
            if "picture" in args.parts:
                letter = next(p for p in texts["prompts"] if p["id"] == "appointment")
                for i, q in enumerate(texts["picture"]):
                    out.append(((full(model), lang, "picture", f"picture{i + 1}"),
                                {"id": f"picture{i + 1}", "ask": q, "need": letter["need"] if i == 0 else [], "letter_in_picture": letter["letter"]}))
            if "search" in args.parts:
                out.append(((full(model), lang, "search", "search"), texts["search"]))
    return out


def search_row(model, texts):
    """Vectors only: how often is the passage that answers a question the nearest one, or among the nearest three."""
    vectors = call("/api/embed", {"model": model, "input": texts["passages"] + texts["questions"]})["embeddings"]
    n = len(texts["passages"])

    def near(a, b):
        return sum(x * y for x, y in zip(a, b)) / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)) or 1)
    ranks = []
    for i, q in enumerate(vectors[n:]):
        order = sorted(range(n), key=lambda j: -near(q, vectors[j]))
        ranks.append(order.index(i) + 1)
    return ranks


def read_rows(path):
    rows = {}
    for file in ([path] if path.is_file() else sorted(path.glob("**/*.jsonl")) if path.is_dir() else []):
        for line in file.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                rows[(r["model"], r["lang"], r["mode"], r["id"])] = r
            except (ValueError, KeyError):
                continue
    return rows


def run(args, out):
    have = installed()
    for model in list(args.models):
        if full(model) not in have:
            if args.pull:
                print(f"pulling {model} ...", flush=True)
                if pull(model):
                    continue
            print(f"skipped, not installed: {model}", flush=True)
            args.models.remove(model)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {k for k, r in read_rows(out).items() if not r.get("error")}
    todo = [(k, p) for k, p in jobs(args) if k not in done]
    end = time.time() + args.minutes * 60 if args.minutes else None
    print(f"{len(todo)} questions, {len(done)} already answered", flush=True)
    with open(out, "a", encoding="utf-8", newline="\n") as f:
        for n, ((model, lang, mode, pid), p) in enumerate(todo, 1):
            if end and time.time() > end:
                print(f"time is over; {len(todo) - n + 1} questions left, start again to go on", flush=True)
                break
            row = {"model": model, "lang": lang, "mode": mode, "id": pid}
            began = time.time()
            try:
                if mode == "search":
                    row["ranks"] = search_row(model, p)
                    row["points"] = sum(r == 1 for r in row["ranks"]) / len(row["ranks"])
                else:
                    image = base64.b64encode((HERE / "pictures" / f"{lang}.png").read_bytes()).decode() if mode == "picture" else None
                    again = int(pid.partition("#")[2] or 1) - 1
                    r = (ask_model(model, p["messages"], again, num_ctx=READY_WINDOW) if "messages" in p else
                         ask_model(model, messages(lang, "app" if mode == "picture" else mode, p, image), again))
                    row["answer"] = r["message"].get("content", "")
                    row["tokens"], row["prompt_tokens"] = r.get("eval_count"), r.get("prompt_eval_count")
                    row["tokens_per_s"] = round((r.get("eval_count") or 0) / max(1e-9, (r.get("eval_duration") or 1) / 1e9), 1)
                    row["cut"] = r.get("done_reason") == "length"
                    if "messages" in p:  # a letter: what stands in the documents may be in it
                        row["points"], row["why"] = score_answer(lang, f"{p['ask']}\n{p['given']}", None, p["need"], row["answer"], row["cut"], (), load(lang).get("unasked"), True, None, [tuple(d) for d in p["days"]])
                    else:
                        row["points"], row["why"] = score_answer(lang, p["ask"], p.get("letter") or p.get("letter_in_picture"), p["need"], row["answer"], row["cut"], p.get("avoid"), load(lang).get("unasked"), p.get("kind") == "letter", p.get("age"), DAYS.get(pid.split("#")[0], ()))
            except Exception as e:  # a failed question is asked again at the next start
                row["error"] = str(e)[:300]
            row["seconds"] = round(time.time() - began, 1)
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{n}/{len(todo)}] {model} {lang} {mode} {pid}: {row.get('points', 'ERROR ' + row.get('error', ''))} {' '.join(row.get('why', []))} ({row['seconds']} s)", flush=True)


def rescore(rows):
    texts = {c: {p["id"]: p for p in load(c)["prompts"]} for c in LANGS}
    unasked = {c: load(c).get("unasked") for c in LANGS}
    for (_, lang, mode, pid), r in rows.items():
        if r.get("error") or mode == "search" or mode.startswith("docs-"):
            continue
        p = texts[lang]["appointment" if mode == "picture" else pid.split("#")[0]]
        need = [] if pid == "picture2" else p["need"]
        r["points"], r["why"] = score_answer(lang, p["ask"], p.get("letter"), need, r.get("answer"), r.get("cut"), p.get("avoid"), unasked[lang], p.get("kind") == "letter", p.get("age"), DAYS.get(pid.split("#")[0], ()))


def summary(rows):
    """Percent of the points per model and language, one table per mode (Markdown); "app" also apart for letters to send
    and for everything else (understanding and explaining)."""
    letters = {p["id"] for c in ("en", "fa") for p in load(c)["prompts"] if p.get("kind") == "letter"}
    cells, speed = defaultdict(list), defaultdict(list)
    for (model, lang, mode, pid), r in rows.items():
        if r.get("error"):
            continue
        part = "app: letters" if pid.split("#")[0] in letters else "app: understand and explain"
        for table in (mode, part) if mode == "app" else (mode,):
            cells[table, model, lang].append(r["points"])
            if r.get("tokens_per_s"):
                speed[table, model].append(r["tokens_per_s"])
    most = {t: max(len(v) for (table, _, _), v in cells.items() if table == t) for t in {k[0] for k in cells}}
    lines = []
    for table in ("app", "app: letters", "app: understand and explain", "docs", "bare", *VARIANTS, "picture", "search"):
        models = sorted({m for (t, m, _) in cells if t == table})
        if not models:
            continue
        lines += [f"\n### {table} ({most[table]} per cell, else the number in brackets)\n",
                  "| model | " + " | ".join(LANGS) + " | tokens/s |", "|---" * (len(LANGS) + 2) + "|"]
        for m in models:
            row = []
            for c in LANGS:
                v = cells.get((table, m, c))
                row.append(f"{100 * sum(v) / len(v):.0f}" + ("" if len(v) == most[table] else f" ({len(v)})") if v else "")
            s = speed[table, m]
            lines.append(f"| {m} | " + " | ".join(row) + (f" | {sum(s) / len(s):.1f} |" if s else " | |"))
    return "\n".join(lines)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]  # noqa: E731
    a.add_argument("--models", type=split, default=[])
    a.add_argument("--langs", type=split, default=LANGS)
    a.add_argument("--mode", type=split, default=["app"], help="app, docs, bare, nodate, noreminder, short, native, letters, next, solar, letters2, letters3, letters4, letters5")
    a.add_argument("--parts", type=split, default=["chat"], help="chat, picture, search")
    a.add_argument("--only", type=split, default=[], help="only these prompts, e.g. cancel,school")
    a.add_argument("--prompts", type=Path, help="finished prompts instead of texts/, e.g. letters-documents/prompts.json")
    a.add_argument("--repeat", type=int, default=1, help="ask each prompt so often, each time with another seed")
    a.add_argument("--out", type=Path, default=HERE / "results" / "answers.jsonl")
    a.add_argument("--minutes", type=float, default=0, help="stop after this time (the next start goes on)")
    a.add_argument("--pull", action="store_true", help="download a missing model with Ollama")
    a.add_argument("--summary", action="store_true", help="only the table; --out may be a folder")
    a.add_argument("--rescore", action="store_true", help="the table, with today's rules")
    a.add_argument("--read", action="store_true", help="print the answers")
    a.add_argument("--tokens", type=int, default=OPTIONS["num_predict"], help="longest answer; a thinking model needs 3000")
    args = a.parse_args()
    OPTIONS.update(num_predict=args.tokens, num_ctx=max(OPTIONS["num_ctx"], args.tokens + 2000))
    unknown = set(args.langs) - set(LANGS)
    if unknown:
        a.error(f"unknown language: {', '.join(sorted(unknown))}")
    if not (args.summary or args.rescore or args.read):
        if not args.models:
            a.error("--models is missing")
        run(args, args.out)
    rows = read_rows(args.out)
    if args.rescore:
        rescore(rows)
    if args.read:
        for (model, lang, mode, pid), r in rows.items():
            if (not args.models or model in map(full, args.models)) and lang in args.langs and mode in args.mode + ["picture"]:
                print(f"\n== {model} {lang} {mode} {pid}: {r.get('points')} {' '.join(r.get('why') or [])}\n{r.get('answer', r.get('error'))}")
        return
    print(summary(rows))


if __name__ == "__main__":
    main()
