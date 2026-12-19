"""Questions about the app itself: "Who made you?", "Are you ChatGPT?", "Which version is this?", in ten languages.

A local model knows only what it learned: asked who made it, qwen3 says "I was created by Alibaba Cloud", as if the app
came from there. Three steps, only for such a question; every other turn gets no extra word:

1. find() recognises the question. A clause has to be such a question as a whole (about_data/<code>.json, "patterns",
   with the words that may stand around it, "lead" and "tail"), so "who made this contract?" and "who is Christian
   Stark in this letter?" are none. Spelling mistakes of one letter are put right first. A follow-up ("and the model?")
   counts when the question before it was one ("follow").
2. prepare() puts the facts (about_facts.py) into the instructions of this turn.
3. check() reads the answer. A sentence that gives the app to the maker of the model, or the model to the maker of the
   app, is taken out; when the facts asked for are missing then, the ready text of about_facts.py is used. The answer
   is short, so wrap() holds it until it is complete (HOLD characters at most).

Never raises: when something fails, the answer goes on as the model wrote it.
"""
import logging
import re
import unicodedata
from functools import lru_cache
from typing import Dict, Iterable, List, NamedTuple, Optional, Tuple

from app.services import about_facts
from app.services.about_facts import DATA, Model

logger = logging.getLogger(__name__)

MAX_MESSAGE = 300   # a longer message is a text or a task, not this question
HOLD = 1500         # characters of an answer that are held back and checked
MAX_SENTENCES = 6   # more than this is no short answer (2 to 4 sentences are asked for)
CJK = ("zh", "ja")
KINDS = ("person", "other", "maker", "model", "version", "free", "contact", "who", "what")
_NAME = about_facts.MAKER.lower()
_COMPANY = ("openai|open ai|alibaba(?: cloud)?|google(?: deepmind)?|deepmind|meta(?: ai)?|facebook|microsoft|mistral ai|"
            "mistralai|deepseek|anthropic|nvidia|ibm|cohere|baidu|xai|amazon|apple|tongyi lab|eric hartford|"
            "cognitive computations|nomic ai")
_BOTS = ("chat ?gpt(?: ?[\\d.]+o?)?|gpt ?[\\d.]*o?|openai|claude|gemini|bard|copilot|siri|alexa|qwen ?[\\d.]*|llama ?[\\d.]*|"
         "gemma ?[\\d.]*|deepseek|mistral|grok|perplexity|alibaba|google(?: assistant)?")
_CONTRACT = ("contra",)  # a contract is one letter from "contact" in four languages
_SHOWN = {"chatgpt": "ChatGPT", "gpt": "GPT", "openai": "OpenAI", "deepseek": "DeepSeek"}
# a word that gives the sentence to something else of the user: a document, a letter
_QUOTED = re.compile("[\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f][^\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f]*"
                     "[\"\u201c\u201d\u201e\u00ab\u00bb\u300c\u300d\u300e\u300f]")
_CLAUSE = re.compile("(?<!\\d)[.](?!\\w)|[?!;\\n\u061f\u061b\u3002\uff1f\uff01]+")
_SENTENCE = re.compile("(?<=[.!?\u061f])\\s+|(?<=[\u3002\uff01\uff1f])\\s*|\\n+")
_FOLD = {0x064a: "\u06cc", 0x0649: "\u06cc", 0x0643: "\u06a9", 0x0623: "\u0627", 0x0625: "\u0627", 0x0622: "\u0627",
         0x0671: "\u0627", 0x0629: "\u0647", 0x06c0: "\u0647", 0x0640: "", 0x200c: "", 0x200d: "", 0x200e: "", 0x200f: "",
         0x0131: "i", 0xdf: "ss", 0x2019: "", 0x2018: "", 0x27: "", 0x60: "", 0xb4: "", 0x2bc: ""}
# a name in Arabic script as a word of its own, or behind "and", "by", "to", which are written together with it
_WORD = "(?:(?<![\u0600-\u06ff])|(?<=[\u0648\u0628\u0644]))(?:{})(?![\u0600-\u06ff])"
_MARKS = re.compile("[\u0300-\u036f\u064b-\u0655\u0670]")


def _letters(text: str) -> str:
    """Small letters without accents, apostrophes and joiners; Arabic letters that are typed in two ways made one."""
    text = unicodedata.normalize("NFKC", text or "").lower().translate(_FOLD)
    return unicodedata.normalize("NFC", _MARKS.sub("", unicodedata.normalize("NFD", text)).translate(_FOLD))


@lru_cache(maxsize=1)
def _aliases() -> List[Tuple[re.Pattern, str]]:
    out = [(re.compile(r"\bstark[ -]?l[ .]?l[ .]?m\b\.?"), "starkllm")]
    for data in DATA.values():
        for name, written in data["aliases"].items():
            out += [(re.compile(_WORD.format(_letters(w)) if "\u0600" <= w[0] <= "\u06ff" else _letters(w)), name)
                    for w in written]
    return out


def fold(text: str) -> str:
    text = re.sub("[-_/,:()\xa1\xbf\u060c\u3001\uff0c\uff1a*\u2026\u2013\u2014]+", " ", _letters(text))
    # the Persian verb prefix typed apart ("mi tooni") joined to its verb
    text = re.sub("(?<!\\S)(\u0646?\u0645\u06cc) (?=[\u0600-\u06ff])", "\\1", text)
    for pattern, name in _aliases():
        text = pattern.sub(name, text)
    return re.sub(r"\s+", " ", text).strip()


class Grammar:
    """The compiled patterns of one language."""

    def __init__(self, code: str):
        data, self.cjk = DATA[code], code in CJK
        self.variants: Dict[str, List[str]] = data.get("variants", {})
        words = {k: _letters(v) for k, v in data["words"].items()}
        words.update(co=f"(?:{_COMPANY}|{_NAME if not self.cjk else _NAME.replace(' ', '')})", bot=f"(?:{_BOTS})")

        def full(pattern: str) -> str:
            pattern = _letters(pattern)
            for _ in range(3):
                pattern = re.sub(r"<(\w+)>", lambda m: words[m.group(1)], pattern)
            return pattern
        gap = "" if self.cjk else " "
        lead, tail = _letters(data["lead"]), _letters(data["tail"])
        start = "\\u0648?" if code == "ar" else ""  # "and", written together with the next word
        source = {kind: "|".join(full(p) for p in patterns) for kind, patterns in data["patterns"].items()}
        self.kinds = {kind: re.compile(f"{start}(?:{lead}{gap})*(?:{p})(?:{gap}{tail})*") for kind, p in source.items()}
        # a follow-up: the one thing it asks about, with question words, articles and nothing else around it
        follow = {k: _letters(v) for k, v in data["follow"].items()}
        glue = follow.pop("glue")
        self.follow = {kind: re.compile(f"(?:{lead}{gap})*(?:{p})(?:{gap}{tail})*" if kind == "person" else
                                        f"{start}(?:(?:{lead}|{glue}){gap})*(?:{p})(?:{gap}(?:{glue}|{tail}))*")
                       for kind, p in follow.items()}
        self.filler = re.compile(f"(?:{lead}|{tail})(?:{gap}(?:{lead}|{tail}))*")
        self.ands = re.compile(r" (?:and|und|et|\+|y|ve|\u0648) (?=\S+ \S)") if not self.cjk else None
        # the plain words of the patterns, for spelling mistakes
        self.vocabulary = {w for w in re.findall(r"[^\W\d_]{4,}", re.sub(r"\\.", " ", " ".join(source.values())))}

    def prepared(self, clause: str) -> str:
        if self.cjk:
            clause = clause.replace(" ", "")
            for written, others in self.variants.items():  # traditional characters
                for other in others:
                    clause = clause.replace(other, written)
            return clause
        if any(p.fullmatch(clause) for p in self.kinds.values()):
            return clause
        return " ".join(self._spelled(w) for w in clause.split(" "))

    def _spelled(self, word: str) -> str:
        if len(word) < 4 or word in self.vocabulary or word.startswith(_CONTRACT):
            return word
        return next((v for v in sorted(self.vocabulary) if _one_slip(word, v)), word)


def _one_slip(a: str, b: str) -> bool:
    """One wrong, missing or extra letter, or two swapped ones; in a word of four letters only a swap."""
    if a[:1] != b[:1] or abs(len(a) - len(b)) > 1:
        return False
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    if len(a) == len(b) and a[i + 2:] == b[i + 2:] and a[i:i + 2] == b[i:i + 2][::-1]:
        return True
    if min(len(a), len(b)) < 5:
        return False
    return a[i + 1:] == b[i + 1:] or a[i:] == b[i + 1:] or a[i + 1:] == b[i:]


@lru_cache(maxsize=None)
def _grammar(code: str) -> Grammar:
    return Grammar(code)


class Found(NamedTuple):
    kinds: Tuple[str, ...]   # what is asked, KINDS
    code: str                # the language it is asked in
    pure: bool               # the message asks nothing else
    named: str = ""          # "Are you ChatGPT?": the name it asks about


def _clauses(message: str) -> List[str]:
    # the Italian "e" (and) is marked: without its accent "\xe8" (is) would be the same word
    message = re.sub(r"(?<=\S )[eE](?= \S)", "+", _QUOTED.sub(" \u25a1 ", message.replace("+", " ")))
    return [c for c in (fold(part) for part in _CLAUSE.split(message)) if c]


def _in_language(clauses: List[str], code: str, before: bool) -> Optional[Found]:
    grammar, kinds, pure, named = _grammar(code), [], True, ""
    parts = []
    for clause in clauses:
        whole = grammar.prepared(clause.replace("+", "e"))
        if grammar.ands and not any(p.fullmatch(whole) for p in grammar.kinds.values()):
            parts += [p for p in (grammar.prepared(x) for x in grammar.ands.split(clause)) if p]
        else:
            parts.append(whole)
    for part in parts:
        kind = next((k for k in KINDS if k in grammar.kinds and grammar.kinds[k].fullmatch(part)), None)
        if not kind and before and len(part) <= (20 if grammar.cjk else 60):
            kind = next((k for k in ("person", "version", "free", "contact", "model", "maker") if grammar.follow[k].fullmatch(part)), None)
        if kind:
            kinds.append(kind)
            if kind in ("other", "maker"):
                hit = re.search(_BOTS if kind == "other" else _COMPANY, part)
                named = named or (hit.group(0).strip() if hit and kind == "other" else "")
        elif not grammar.filler.fullmatch(part):
            pure = False
    return Found(tuple(dict.fromkeys(kinds)), code, pure, named) if kinds else None


def find(message: str, code: Optional[str] = None, before: bool = False) -> Optional[Found]:
    """What the message asks about the app, or None. code: the language of the message, tried first; before: the
    question before this one was about the app, so "and the model?" is about it too."""
    if not message or len(message) > MAX_MESSAGE:
        return None
    clauses = _clauses(message)
    if not clauses or len(clauses) > 8:
        return None
    for c in sorted(DATA, key=lambda c: (c != code, c != "en")):
        found = _in_language(clauses, c, before)
        if found:
            return found
    return None


def only_about_app(message: str) -> bool:
    """Nothing but a question about the app, so the documents are not searched. "Who is Christian Stark?" may be about
    somebody in them."""
    found = find(message)
    return bool(found and found.pure and "person" not in found.kinds)


def beside_image(message: str, model_name: str) -> List[str]:
    """"Who made you?" with a picture attached (api/chat.py, image_question): the ready answer, the model is not asked.
    Only when the question speaks to the assistant or names StarkLLM: "who made this app?" and "who made it?" are
    about the picture, and so is everything else ([])."""
    found = find(message)
    if not found or not found.pure or not set(found.kinds) <= {"maker", "other"}:
        return []
    asked, to_you = fold(message), DATA[found.code]["to_you"]  # "Sie" only with its capital letter, so in the message
    if "starkllm" not in asked and not re.search(to_you, asked) and not re.search(to_you, message):
        return []
    return [Turn(found, found.code, about_facts.model_info(model_name)).ready()]


def find_in_chat(message: str, earlier: Iterable[str], code: Optional[str] = None) -> Optional[Found]:
    """find() with the questions before this one, oldest first: a follow-up of a follow-up counts as well."""
    before = False
    for question in earlier:
        before = bool(find(question, before=before))
    return find(message, code, before)


class Turn(NamedTuple):
    """One turn that asks about the app: what is asked and what the right answer holds."""
    found: Found
    code: str            # the language of the answer
    model: Model
    docs: bool = False   # the passages of the user name a person with the maker's name
    persona: bool = False  # the user gave the chat a role of its own: "I am Max" is not wrong there

    def section(self) -> str:
        return about_facts.section(self.model, self.docs)

    def ready(self) -> str:
        kinds = self.found.kinds
        kind = next((k for k in KINDS if k in kinds), "maker")
        name = self.found.named
        if kind == "other" and (not name or self._is_model(name)):
            name = ""
        shown = _SHOWN.get(name.replace(" ", ""), name[:1].upper() + name[1:])
        parts = [about_facts.ready("person_docs" if kind == "person" and self.docs else kind, self.code, self.model, shown)]
        # "Who made you, and which version is this?": one sentence for each other thing that is asked
        parts += [about_facts.ready(k, self.code, self.model) for k in ("version", "free", "contact", "person")
                  if k in kinds and k != kind]
        return ("" if self.code in CJK else " ").join(parts)

    def _is_model(self, name: str) -> bool:
        own = fold(f"{self.model.name} {self.model.family or ''} {self.model.maker or ''} {self.model.provider or ''}")
        return re.sub(r"[ \d.]+$", "", name) in own

    # ---- reading the answer

    def _own(self) -> str:
        """The companies a right answer may name."""
        return fold(" ".join(x for x in (self.model.name, self.model.maker, self.model.base, self.model.provider) if x))

    def _wrong(self, sentence: str) -> bool:
        s, words = fold(sentence), {k: re.compile(_letters(v)) for k, v in DATA[self.code]["check"].items()}
        companies = [m.group(0) for m in re.finditer(rf"(?<![a-z])(?:{_COMPANY})(?![a-z])", s)]
        stark, app = _NAME in s, "starkllm" in s or bool(words["app"].search(s))
        model = bool(words["model"].search(s.replace("starkllm", ""))) or bool(
            self.model.family and self.model.family.lower() in s)
        if self.found.named and words["yes"].search(s) and not self._is_model(self.found.named):
            return True
        if any(c not in self._own() for c in companies) and not words["uses"].search(s):
            return True  # "a model by OpenAI" from qwen3
        if companies and not stark:
            if words["me"].search(s) and not words["uses"].search(s):
                return True  # "I was created by Alibaba Cloud"
            if app and not model:
                return True  # "StarkLLM was developed by Alibaba"
        return stark and model and not app and not companies  # "a language model made by Christian Stark"

    def _right(self, answer: str) -> bool:
        s, kinds = fold(answer), set(self.found.kinds)
        if "version" in kinds and about_facts.settings.VERSION not in answer:
            return False
        if "contact" in kinds and (about_facts.EMAIL not in answer
                                   or len(set(re.findall(r"[\w.+-]+@[\w-]+\.\w+", answer))) > 1):
            return False
        if "free" in kinds and "apache" not in s:
            return False
        if "person" in kinds and not (_NAME in s and "starkllm" in s):
            return False
        if kinds & {"maker", "who", "other", "model"}:
            if self.model.provider:
                named = [self.model.provider, self.model.name]
            else:
                named = [self.model.maker or self.model.name]
            if _NAME not in s or not any(re.split(" (?:and|ai)\\b", fold(n))[0] in s for n in named):
                return False
        return True

    def check(self, answer: str) -> str:
        """The answer, put right where it is wrong."""
        try:
            if not answer.strip():
                return answer  # nothing came: the chat asks the model once more
            # what the documents say about a person with the maker's name is never replaced
            pure = self.found.pure and not self.docs
            if pure and ("```tool_call" in answer or "<tool_call>" in answer or "ABOUT THIS APP" in answer):
                return self.ready()
            if pure and self.found.kinds == ("person",):
                return self.ready()  # the app knows one thing about the maker: nothing can be invented
            parts = _SENTENCE.split(answer)
            gaps = [m.group(0) for m in _SENTENCE.finditer(answer)] + [""]
            kept = [(p, g) for p, g in zip(parts, gaps) if not (p.strip() and self._wrong(p))]
            text = answer if len(kept) == len(parts) else "".join(p + g for p, g in kept).rstrip()
            good = text.strip() and (self._right(text) or (self.persona and text == answer))
            if good and not (pure and self.found.kinds != ("what",) and sum(1 for p in parts if p.strip()) > MAX_SENTENCES):
                return text
            if pure:
                logger.info("Question about the app: the ready answer is used instead of the model's")
                return self.ready()
            return f"{self.ready()}\n\n{text}".rstrip()
        except Exception as e:  # a check of its own may never cost the answer
            logger.warning(f"answer about the app not checked: {type(e).__name__}")
            return answer


def turn(message: str, model: Model, code: Optional[str] = None, earlier: Iterable[str] = (), wished: Optional[str] = None,
         docs: str = "", persona: bool = False) -> Optional[Turn]:
    """The turn when the message asks about the app, else None. wished: the code of a language the user asks for."""
    found = find_in_chat(message, earlier, code)
    if not found:
        return None
    return Turn(found, wished if wished in DATA else found.code, model,
                docs="person" in found.kinds and _NAME in fold(docs or ""), persona=persona)


# ---- the chat (api/chat.py)

def _earlier(ct) -> List[str]:
    """The last questions of the chat before this one, oldest first."""
    from app.db import models
    rows = (ct.db.query(models.Message.content)
            .filter(models.Message.chat_id == ct.chat_obj.id, models.Message.role == "user",
                    models.Message.id < ct.question_id)
            .order_by(models.Message.id.desc()).limit(4).all())
    return [content or "" for (content,) in reversed(rows)]


def prepare(ct) -> str:
    """When the prompt is made (_fit_prompt): sets ct.about_turn and returns the facts for the instructions, "" for every
    question that is not about the app."""
    ct.about_turn = None
    if ct.tool_result_turn:
        return ""
    try:
        from app.services.locale_rules import LANGUAGE_NAMES
        from app.services.language_detect import language_of
        codes = {name: c for c, name in reversed(list(LANGUAGE_NAMES.items()))}
        message = ct.req.message or ""
        wished = codes.get(ct._wished[0]) if len(ct._wished) == 1 else None
        ct.about_turn = turn(
            message, about_facts.model_info(ct.model_name, ct.req.provider, ct.req.base_url),
            codes.get(language_of(message) or "") or (ct.req.language or "").lower().split("-")[0],
            _earlier(ct) if ct.req.chat_id and len(message) <= MAX_MESSAGE else (), wished,
            f"{ct.ws_context or ''}\n{ct.kb_context or ''}", bool((ct.ws.system_prompt or "").strip()))
    except Exception as e:
        logger.warning(f"question about the app not recognised: {type(e).__name__}")
    return ct.about_turn.section() if ct.about_turn else ""


class Stream:
    """Around a sanitizer of the answer stream (feed/finish): the answer is held until it is complete, then checked."""

    def __init__(self, inner, about: Turn, stopped=lambda: False):
        self.inner, self.about, self.stopped = inner, about, stopped
        self.held, self.open = "", False

    def __getattr__(self, name):  # copied, ... of the sanitizer
        return getattr(self.inner, name)

    def feed(self, chunk: str) -> str:
        text = self.inner.feed(chunk)
        if self.open:
            return text
        self.held += text
        if len(self.held) <= HOLD:
            return ""
        self.open = True
        end = [m.end() for m in _SENTENCE.finditer(self.held)]
        cut = end[-1] if end else len(self.held)
        return self.about.check(self.held[:cut]) + ("\n\n" if end else "") + self.held[cut:]

    def finish(self) -> str:
        rest = self.inner.finish()
        if self.open:
            return rest
        self.open = True
        text = self.held + rest
        return text if self.stopped() else self.about.check(text)


def wrap(sanitizer, ct):
    """The chat's answer stream (_call_prepare); the same object when the question is not about the app."""
    about = getattr(ct, "about_turn", None)
    return Stream(sanitizer, about, lambda: bool(ct.run and ct.run.stopped)) if about else sanitizer


def fix(text: str, ct) -> str:
    """The chat's whole answer (_call_json)."""
    about = getattr(ct, "about_turn", None)
    return about.check(text) if about else text
