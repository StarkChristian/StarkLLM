"""An answer written in another language than it should be is noticed, and the model is asked once more.

MSI, 2.8.1 and 2.8.2: a Japanese question (#592) and a Spanish one (#664, "The available files cover ...") were answered
in English in one of several runs. The language was found and named in the prompt both times (api/chat.py): the model
did not follow it. A prompt alone cannot rule that out, so the answer itself is checked.

- Hold keeps the first sentences of a streamed answer back until their language is clear (mostly the first sentence).
  In the right language they are given out; in another one nothing of the answer is shown and the caller asks the
  model once more with nudge(). The second answer is given out as it comes: there is never a third one.
- is_other() says "another language" only with clear evidence: a short answer, a name, a list of amounts or a mix stays
  as it is. Quotations, code, file names and sentences that stand in the documents word for word do not count.
- repeated() says so for an answer that repeats, word for word, one given before the user changed the language.
- expected() is None, so nothing is checked, when another language may be what the user wants: the message (or the
  user's own instructions) names another language, speaks of one ("in her own language") or asks for a
  translation, or an earlier message asked for answers in
  one and the user has not gone back since ("OK, back to English please", long chat L03). A message that is itself partly in the language of the answer is no reason to ask again either (mixed_in).

Rules only; the languages of LANGUAGES (Ukrainian and Bulgarian are told apart from Russian:
language_detect.cyrillic_language) and Hindi (a Marathi or Nepali answer is not
taken for Hindi when its words say so: language_detect.devanagari_language). Indonesian is known by its common words (Malay is not told apart). Text from documents never decides anything but "does not count".
"""
import logging
import re
from typing import Iterable, List, Optional, Tuple

from app.services import answer_reminders
from app.services.language_detect import _ARABIC, _PERSIAN, _RUSSIAN_LETTERS, apart, hint_scores, language_of, script_weights, words_apart
from app.services.language_detect import written_language as script_language  # with Russian for Cyrillic text
from app.services.language_wish import _NAMES, asked_languages
from app.services.refused_calls import TOOL_CALL

logger = logging.getLogger(__name__)

LATIN = ("English", "German", "Spanish", "French", "Italian", "Turkish", "Portuguese", "Indonesian")
LANGUAGES = LATIN + ("Arabic", "Persian", "Chinese", "Japanese", "Russian", "Ukrainian", "Hindi")

MIN_HINTS = 5         # common words (and letters, counted twice) of the other language before an answer is called wrong
MIN_HINTS_WHOLE = 3   # ... for a whole short answer, when not one word is of the expected language
LEAD = 3.0            # ... and this many times those of the expected language
CLEAR_HINTS = 2       # this many of the expected language, and no other one ahead: the answer may be shown
REPEATED_FROM = 40    # letters of an answer still being written that repeat an earlier one, before it is called a repetition
HOLD_MAX = 700        # characters held back at most

_CODE = re.compile(r"```[\s\S]*?(?:```|$)|<tool_call>[\s\S]*?(?:</tool_call>|$)|`[^`\n]*`")
_QUOTES = re.compile("\"[^\"\\n]*\"|[\u201c\u201e\u201d][^\u201c\u201d\\n]*[\u201c\u201d]|\u00ab[^\u00bb\\n]*\u00bb|\u2039[^\u203a\\n]*\u203a|"
                     "\u300c[^\u300d\\n]*\u300d|\u300e[^\u300f\\n]*\u300f")
_BLOCKQUOTE = re.compile(r"^\s*>.*$", re.M)
_NAMES_OF_THINGS = re.compile(r"\[[^\]\n]*\]|\([^)\n]*\.\w{2,4}\)|https?://\S+|\S+@\S+|\S*[\w-]+\.(?:pdf|txt|docx?|xlsx?|csv|md|eml|png|jpe?g)\b", re.I)
_SENTENCE = re.compile(r"[^.!?\n\u3002\uff01\uff1f\u061f\u0964]+[.!?\u3002\uff01\uff1f\u061f\u0964]?")
_WORD = re.compile(r"[^\W_]+")

_TRANSLATE = re.compile("translat|\u00fcbersetz|tradu[icz]|traduz|\u00e7evir|terc\u00fcme|\u062a\u0631\u062c\u0645|"
                        "\u7ffb\u8bd1|\u7ffb\u8b6f|\u8bd1\u6210|\u7ffb\u8a33|\u8a33\u3057|\u8a33\u3059", re.I)

# "answer her in her own language": another language without its name
_A_LANGUAGE = re.compile(r"\blanguages?\b|\bmother tongue\b|\b\w*sprachen?\b|\blangues?\b|\bidiomas?\b|\blenguas?\b|\blingu[ae]\b|\b(?:ana)?dil(?:i|in|ini|inde|de|den|inden|ler\w*)?\b|"
                         "\u0644\u063a\u0629|\u0644\u063a\u062a|\u0632\u0628\u0627\u0646|\u8bed\u8a00|\u8a9e\u8a00|\u6bcd\u8bed|\u8a00\u8a9e|\u6bcd\u8a9e|\u6bcd\u56fd\u8a9e", re.I)


def _name_rules():
    """{language: a rule that finds its name in any of the app's languages}"""
    out = {}
    for language, names in _NAMES.items():
        latin = "|".join(dict.fromkeys(n for group in names for n in group.split("|") if n.isascii() or "\u00c0" <= max(n) <= "\u024f"))
        other = "|".join(dict.fromkeys(n for group in names for n in group.split("|") if max(n) > "\u024f"))
        out[language] = re.compile(rf"\b(?:{latin})(?:e[rnms]?|[ao]s?|s|i)?\b|{other}", re.I)
    return out


_NAMED = _name_rules()


def names_other_language(text: str, language: str) -> bool:
    """The text names a language that is not `language`, or speaks of translating."""
    if not text:
        return False
    return bool(_TRANSLATE.search(text)) or any(rule.search(text) for name, rule in _NAMED.items() if name != language)


# "OK, back to English please": the wish for another language is over
_BACK = re.compile(r"\b(?:back|again|return|wieder|zur\u00fcck|reven\w+|retour\w*|repass\w+|nouveau|volv\w+|vuelv\w+|nuevo|regres\w+|torn\w+|nuovo|"
                   r"yine|yeniden|tekrar|d\u00f6n\w*)\b|\u0644\u0646\u0639\u062f|\u0646\u0639\u0648\u062f|\u0639\u062f \u0625\u0644\u0649|\u0627\u0644\u0639\u0648\u062f\u0629|\u0645\u062c\u062f\u062f|\u062f\u0648\u0628\u0627\u0631\u0647|\u0628\u0631\u06af\u0631\u062f|\u6362\u56de|\u56de\u5230|\u6539\u56de|\u8f6c\u56de|\u623b", re.I)


def _back_to(language: str, text: str) -> bool:
    """The user goes back to `language`: by that word, or by asking for answers in it and in no other."""
    return (asked_languages(text) == [language]
            or bool(_BACK.search(text) and _NAMED[language].search(text)) and not names_other_language(text, language))


def wish_holds(earlier: Iterable[str], message: str, language: str) -> bool:
    """An earlier message asked for answers in another language, and the user has not gone back to this one since."""
    holds = False
    for text in [t or "" for t in earlier] + [message or ""]:
        if _back_to(language, text):
            holds = False
        elif set(asked_languages(text)) - {language}:
            holds = True
    return holds


def expected(language: Optional[str], message: str, wished: Iterable[str] = (), own_texts: Iterable[str] = (),
             earlier: Iterable[str] = ()) -> Optional[str]:
    """The language the answer must be in, or None when that is not certain enough to check it. language: what the
    prompt asks for; wished: languages the message asks for; own_texts: the user's own instructions and memories;
    earlier: the user's earlier messages of the chat."""
    if language not in LANGUAGES or list(wished or []):
        return None
    if _A_LANGUAGE.search(message or "") or names_other_language(message or "", language) or any(names_other_language(t or "", language) for t in own_texts):
        return None
    return None if wish_holds(earlier, message, language) else language


def _norm(text: str) -> str:
    return " ".join(w.lower() for w in _WORD.findall(text or ""))


def prose(text: str, passages: str = "") -> str:
    """The answer's own words: without code, quotations, file names and sentences of the documents (passages: their
    normalised text, _norm)."""
    for rule in (_CODE, _BLOCKQUOTE, _QUOTES, _NAMES_OF_THINGS):
        text = rule.sub(" ", text or "")
    if not passages:
        return text
    return " ".join(s for s in _SENTENCE.findall(text) if len(_norm(s)) < 12 or _norm(s) not in passages)


def _only_letters_of(language: str, text: str) -> bool:
    """Arabic or Persian text with hardly a letter that only the other one uses (a Persian answer may hold Arabic yeh
    and kaf: some models and keyboards write them)."""
    persian, arabic = len(_PERSIAN.findall(text)), len(_ARABIC.findall(text))
    own, other = (persian, arabic) if language == "Persian" else (arabic, persian)
    return own >= 4 and other <= own * 0.15


def other_language(text: str, language: str, whole: bool = False) -> Optional[str]:
    """The language the prose is in when that is clearly not `language`, else None."""
    weights = script_weights(text)
    total = sum(weights.values())
    if not total:
        return None
    by_script = script_language(text)
    if language in LATIN:
        if by_script and by_script != language and total - weights.get("Latin", 0) >= max(20, total * 0.6):
            return by_script
    elif by_script:
        if by_script == language or by_script not in LANGUAGES:
            return None
        if {by_script, language} == {"Arabic", "Persian"}:  # the same script: a whole sentence, not one word
            return by_script if weights.get("Arabic", 0) >= 40 and _only_letters_of(by_script, text) else None
        # Ukrainian words without і, ї, є look Russian: a letter only Russian has must be there as well
        if (language, by_script) == ("Ukrainian", "Russian") and not _RUSSIAN_LETTERS.search(text.lower()):
            return None
        # Japanese is found by one kana, Chinese by Han alone: names of the other language are no answer in it
        if {by_script, language} == {"Chinese", "Japanese"}:
            kana, han = weights.get("Kana", 0), weights.get("Han", 0)
            return by_script if (kana >= 0.25 * (kana + han) if by_script == "Japanese" else han >= 40) else None
        return by_script if total >= 30 else None
    found = []
    for name in LATIN:
        if name != language:
            its, own = apart(text, name, language)  # what both languages have says nothing
            if (its >= MIN_HINTS and its >= LEAD * own) or (whole and not own and its >= MIN_HINTS_WHOLE):
                found.append((its - own, name))
    return max(found)[1] if found else None


def right_language(text: str, language: str) -> bool:
    """Enough of the text is in `language` to give it out."""
    if language not in LATIN:
        weights = script_weights(text)
        return script_language(text) == language and sum(v for k, v in weights.items() if k != "Latin") >= 8
    if hint_scores(text).get(language, 0) < CLEAR_HINTS:
        return False
    for name in LATIN:
        own, its = apart(text, language, name) if name != language else (1, 0)
        if own <= its:
            return False
    return True


def mixed_in(message: str, found: str, language: str) -> bool:
    """The user's own message is partly in the language the answer came in."""
    if found in LATIN:
        return words_apart(message or "", found, language) >= 2
    return found == script_language(message or "")


class Check:
    """The language check of one turn; language None: nothing is checked."""

    def __init__(self, language: Optional[str], message: str = "", passages: str = "", tools: bool = False,
                 before: Iterable[Tuple[str, str]] = ()):
        self.language, self.message = language, message
        self.tools = tools   # the model may call a tool after a few words in any language: the call must not be lost
        self.passages = _norm(passages) if language else ""
        # the chat's answers to questions in another language: (that language, the answer, normalised)
        self.before = [(lang, _norm(answer)) for lang, answer in before if lang != language] if language else []

    def repeated(self, text: str, whole: bool) -> Optional[str]:
        """The language of an earlier answer this one repeats word for word, after the user changed the language
        (MSI, 2.8.3: a Spanish question, then a French one, and the Spanish answer once more). Also for an answer too
        short for other_language(); never for one that is the same in both languages (an amount, a list of names)."""
        said = _norm(text)
        for lang, answer in self.before:
            if said and (said == answer if whole else len(said) >= REPEATED_FROM and answer.startswith(said)):
                if script_language(text) == lang or (lang in LATIN and self._speaks_for(text, lang)):
                    return lang
        return None

    def _speaks_for(self, text: str, lang: str) -> bool:
        its, own = apart(text, lang, self.language)
        return its > own

    def found_other(self, text: str, whole: bool = True) -> Optional[str]:
        """The other language an answer (or its start) is in, or None; never for an answer that calls a tool."""
        if not self.language or TOOL_CALL.search(text or ""):
            return None
        found = self.repeated(text, whole) or other_language(prose(text, self.passages), self.language, whole)
        if found and mixed_in(self.message, found, self.language):
            return None
        return found

    def nudge(self, found: str) -> str:
        """The last line of the second try. The names come from this module, never from the answer or a document."""
        from app.services.chat_pipeline.answer_text import NATIVE_REMINDERS
        native = {**answer_reminders.SHORT_REMINDERS, **NATIVE_REMINDERS}.get(self.language, "")
        return (f"Your last reply was in {found}. That is the wrong language: the user writes {self.language}. Answer the "
                f"question again, all of it in {self.language}, and do not mention this. Do not call any tool. {native}").strip()

    def wrap(self, sanitizer):
        """The sanitizer of a streamed answer with its first sentences held until their language is clear."""
        return Hold(sanitizer, self) if self.language else sanitizer


class Hold:
    """In place of the sanitizer of an answer (the same feed/finish; its other attributes pass through). wrong: the
    other language the answer is in; nothing of it is given out then."""

    def __init__(self, sanitizer, check: Check):
        self.sanitizer = sanitizer
        self.check = check
        self.held = ""
        self.passing = False
        self.wrong: Optional[str] = None

    def __getattr__(self, name):
        return getattr(self.__dict__["sanitizer"], name)

    def _decide(self, whole: bool) -> str:
        if self.wrong:
            return ""
        text = prose(self.held, self.check.passages)
        if not right_language(text, self.check.language):
            enough = whole or not self.check.tools or len(self.held) >= HOLD_MAX
            self.wrong = self.check.found_other(self.held, whole) if enough else None
            if self.wrong:
                logger.warning("language guard: the answer came in %s instead of %s", self.wrong, self.check.language)
                self.held = ""
                return ""
            if not whole and len(self.held) < HOLD_MAX:
                return ""
        self.passing, out, self.held = True, self.held, ""
        return out

    def feed(self, chunk: str) -> str:
        out = self.sanitizer.feed(chunk)
        if self.passing or not out:
            return out
        self.held += out
        return self._decide(whole=False)

    def finish(self) -> str:
        out = self.sanitizer.finish()
        if self.passing:
            return out
        self.held += out
        return self._decide(whole=True) if self.held else ""


def wrong(stream) -> Optional[str]:
    """The other language a streamed answer was held back for (stream: an AnswerStream), or None."""
    return getattr(getattr(stream, "sanitizer", None), "wrong", None)


UNCHECKED = Check(None)   # for the second answer: it is given out as it comes


def answers_before(messages: List[dict]) -> List[Tuple[str, str]]:
    """(language of the question, the answer) for the answers of the chat whose question tells its language."""
    out, asked = [], None
    for m in messages:
        text = m.get("content")
        if not isinstance(text, str):
            continue
        if m.get("role") == "user":
            asked = language_of(text) or asked
        elif m.get("role") == "assistant" and asked:
            out.append((asked, text))
    return out


def for_turn(ct) -> Check:
    """The check of a chat turn (api/chat.py), from what its prompt says about the language."""
    earlier: List[str] = [m["content"] for m in ct.messages[:-1] if m.get("role") == "user" and isinstance(m.get("content"), str)]
    question = ct._tool_question or ct.req.message
    earlier = [t for t in earlier if not t.startswith(question)]  # the question itself, with the reminders behind it
    # a fixed answer language (answer_persona.py) is the user's own choice: their texts naming others do not stop the check
    own = () if getattr(ct, "_fixed_lang", None) else (ct.ws.system_prompt, ct.custom_instructions_section, ct.memory_context)
    language = expected(ct._lang, question, ct._wished, own, earlier)
    return Check(language, question, ct._passages, bool(ct.active_tools), answers_before(ct.messages[:-1]) if language else ())
