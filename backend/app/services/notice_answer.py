"""The order behind the question for a notice that has to come before a contract ends (notice_end.py).

MSI, 20 Dec 2026 (notice-dates-v1, qwen3:14b): the DATE FACTS held the right day and said that it had passed, but "do I
still have time?" was answered with "yes, you still have time" in 11 of 16 answers, some of them naming the passed day
two sentences later; with two contracts in the passages no order stood behind the question at all, and two answers
counted on their own; for "six weeks before the end of the quarter" quarters of the past were invented. The program knows
the answer in all of these cases, so it says it here:

* "until when" : the day, and whether it has passed or is today;
* "do I still have time", "is it too late": yes or no, then the day;
* several contracts: the one the question names (content words that stand in one document alone), or the day of each;
* a notice to the end of a month or a quarter: the next such end still in reach when the text is plain, or the period as
  written without a date.

Arabic, Persian, Chinese and Japanese as escapes (docs/RULES.md, R2).
"""
import re
from datetime import date
from typing import Dict, List, Optional

from app.services import contract_end, date_facts, notice_end, notice_question

# "do I still have time?", "can I still cancel?"
_STILL = re.compile("|".join([
    r"\bstill (?:have |got |enough |any |some )*time|\b(?:can|could|may) i still\b|\bstill (?:be )?(?:able|possible|allowed)\b|\bstill (?:cancel|terminate|give notice|quit|get out)|\b(?:in|enough|any) time\b|\btime left\b",
    r"\bnoch (?:genug |gen[\u00fcu]gend |ausreichend |etwas )?zeit\b|\b(?:kann|k[\u00f6o]nnte|darf|k[\u00f6o]nnen|d[\u00fcu]rfen) (?:ich|wir)\b[^?.]{0,90}\bnoch\b|\bnoch (?:rechtzeitig|fristgerecht|p[\u00fcu]nktlich|m[\u00f6o]glich)\b|\brechtzeitig\b",
    r"\bencore\b[^?.]{0,25}\btemps\b|\bencore\b[^?.]{0,40}\b(?:r[\u00e9e]silier|annuler|possible)|\b(?:puis|peux|pouvons)[- ](?:je|nous)\b[^?.]{0,30}\bencore\b|\b[\u00e0a] temps\b",
    r"\b(?:todav[\u00edi]a|a[\u00fau]n)\b|\ba tiempo\b|\btiempo (?:de|para)\b",
    r"\bancora\b[^?.]{0,40}\b(?:tempo|disdire|disdett\w*|recedere|annullare|cancellare|possibile)|\b(?:posso|possiamo)\b[^?.]{0,20}\bancora\b|\bin tempo\b",
    r"\bh[\u00e2a]l[\u00e2a]\b|\bhalen\b|\b(?:vakt|zaman|s[\u00fcu]re)\w* (?:var|kald[\u0131i])\b|\byeti[\u015fs]\w* mi",
    "(?:\u0645\u0627 ?\u0632\u0627\u0644|\u0644\u0627 (?:\u064a\u0632\u0627\u0644|\u0632\u0627\u0644)|\u0647\u0644 (?:\u0644\u062f\u064a|\u0639\u0646\u062f\u064a|\u0628\u0642\u064a))",
    "\u0647\u0646\u0648\u0632|(?:\u0648\u0642\u062a|\u0641\u0631\u0635\u062a|\u0645\u0647\u0644\u062a|\u0632\u0645\u0627\u0646) (?:\u06a9\u0627\u0641\u06cc )?(?:\u062f\u0627\u0631|\u0647\u0633\u062a|\u0645\u0627\u0646\u062f\u0647|\u0628\u0627\u0642\u06cc)",
    "\u8fd8(?:\u6709|\u6765\u5f97\u53ca|\u80fd|\u53ef\u4ee5|\u8d76\u5f97\u4e0a)|\u6765\u5f97\u53ca|\u9084(?:\u6709|\u80fd|\u53ef\u4ee5)",
    "\u307e\u3060|\u9593\u306b\u5408"]), re.IGNORECASE)
# the other way round, where "yes" means that it is too late: "is it too late?", "have I missed the deadline?"
_LATE = re.compile("|".join([
    r"\btoo late\b|\bmissed\b", r"\bzu sp[\u00e4a]t\b|\bverpasst\b|\bvers[\u00e4a]umt\b", r"\btrop tard\b|\b(?:rat[\u00e9e]|manqu[\u00e9e])\b",
    r"\b(?:demasiado|muy) tarde\b|\bse me (?:ha )?pas", r"\btroppo tardi\b|\bho perso\b", r"\b[\u00e7c]ok (?:mu )?ge[\u00e7c]\b|\bge[\u00e7c] (?:mi|kal\w*)\b|\bka[\u00e7c][\u0131i]rd[\u0131i]m\b",
    "\u0641\u0627\u062a(?:\u0646\u064a)?(?!\\w)|\u0645\u062a\u0623\u062e\u0631|\u062a\u0623\u062e\u0631\u062a", "\u062f\u06cc\u0631 (?:\u0634\u062f\u0647|\u0627\u0633\u062a)|\u062f\u06cc\u0631\u0645|\u06af\u0630\u0634\u062a\u0647",
    "\u592a\u665a|\u6765\u4e0d\u53ca|\u4f86\u4e0d\u53ca|\u9519\u8fc7|\u932f\u904e", "\u9045\u3059\u304e|\u3082\u3046\u9045|\u624b\u9045\u308c|\u904e\u304e(?:\u3066|\u307e\u3057\u305f)"]), re.IGNORECASE)
# "do I still have a deadline?": these nouns alone do not ask for a day
_DEADLINE = re.compile("\\bdeadline\\b|\\bstichtag\\b|\u0645\u0648\u0639\u062f|\u0645\u0647\u0644\u062a|\u671f\u9650|\u622a\u6b62", re.IGNORECASE)
# words that name no contract among several: every one of them is a contract with a term
_ANY_CONTRACT = re.compile(
    r"contract|agreement|vertrag|vertraege|contrat|contrato|contratto|sozlesme\w*|term|laufzeit|ende?|kuendig\w*|cancel\w*|terminat\w*|resili\w*|annul\w*|"
    r"disdir\w*|recede\w*|iptal\w*|fesh?\w*|notice|month\w*|monat\w*|still|noch|zeit|time|temps|tiempo|tempo|encore|todavia|ancora|hala|vakt\w*|zaman\w*|late|spaet|tard\w*|"
    "\u0639\u0642\u062f\\w*|\u0627\u0644\u063a\u0627\\w*|\u0627\u0646\u0647\u0627\\w*|\u0641\u0633\u062e\\w*|\u0648\u0642\u062a\\w*|\u0642\u0631\u0627\u0631\u062f\u0627\u062f\\w*|\u0644\u063a\u0648|"
    "\u5408\u540c|\u5408\u7ea6|\u5951\u7d04|\u5951\u7ea6|\u89e3\u7ea6|\u89e3\u7d04|\u53d6\u6d88|\u7ec8\u6b62", re.IGNORECASE)


# the first sentence of the answer, to be copied and not translated: yes, no, too late, still time. MSI, 20 Dec 2026, with
# an English "No" in the order: qwen3:14b began in Persian with "no, there is not yet time"
_OPEN = {
    "English": ("Yes, ", "No, ", "it is too late.", "you still have time."),
    "German": ("Ja, ", "Nein, ", "daf\u00fcr ist es zu sp\u00e4t.", "Sie haben noch Zeit."),
    "French": ("Oui, ", "Non, ", "il est trop tard.", "vous avez encore le temps."),
    "Spanish": ("S\u00ed, ", "No, ", "ya es demasiado tarde.", "todav\u00eda est\u00e1 a tiempo."),
    "Italian": ("S\u00ec, ", "No, ", "\u00e8 troppo tardi.", "\u00e8 ancora in tempo."),
    "Turkish": ("Evet, ", "Hay\u0131r, ", "art\u0131k \u00e7ok ge\u00e7.", "h\u00e2l\u00e2 vaktiniz var."),
    "Arabic": ("\u0646\u0639\u0645\u060c ", "\u0644\u0627\u060c ", "\u0644\u0642\u062f \u0641\u0627\u062a \u0627\u0644\u0623\u0648\u0627\u0646.", "\u0644\u0627 \u064a\u0632\u0627\u0644 \u0644\u062f\u064a\u0643\u0645 \u0648\u0642\u062a."),
    "Persian": ("\u0628\u0644\u0647\u060c ", "\u062e\u06cc\u0631\u060c ", "\u062f\u06cc\u06af\u0631 \u0648\u0642\u062a \u0646\u062f\u0627\u0631\u06cc\u062f.", "\u0647\u0646\u0648\u0632 \u0648\u0642\u062a \u062f\u0627\u0631\u06cc\u062f."),
    "Chinese": ("\u662f\u7684\uff0c", "\u4e0d\uff0c", "\u73b0\u5728\u5df2\u7ecf\u592a\u665a\u4e86\u3002", "\u60a8\u8fd8\u6765\u5f97\u53ca\u3002"),
    "Japanese": ("\u306f\u3044\u3001", "\u3044\u3044\u3048\u3001", "\u3082\u3046\u9593\u306b\u5408\u3044\u307e\u305b\u3093\u3002", "\u307e\u3060\u9593\u306b\u5408\u3044\u307e\u3059\u3002"),
}


def asks_whether(question: str) -> str:
    """"still" for "do I still have time?", "late" for "is it too late?", "both" for "can I still cancel or is it too late?", ""
    for neither or when a day is asked for."""
    if notice_end.writes(question):
        return ""
    text = notice_end._asking(question)
    if notice_end._WHEN.search(_DEADLINE.sub(" ", text)):
        return ""
    late, still = bool(_LATE.search(text)), bool(_STILL.search(text))
    return "both" if late and still else "late" if late else "still" if still else ""


def named_file(question: str, documents: Dict[str, str]) -> Optional[str]:
    """The one document that holds content words of the question no other one holds, or None."""
    from app.services import rag_service, search_words
    words = [w for w in dict.fromkeys(search_words.tokens(rag_service._fold(question or "")))
             if len(w) > 1 and not w.isdigit() and w not in rag_service.KEYWORD_STOP_WORDS and not _ANY_CONTRACT.fullmatch(w)]
    held = {name: " " + " ".join(search_words.tokens(rag_service._fold(f"{name}\n{text}"))) + " " for name, text in documents.items()}
    only = set()
    for w in words:
        part = f" {w[:5]}" if len(w) >= 4 else w if not w.isascii() else f" {w} "
        having = [name for name, text in held.items() if part in text]
        if len(having) == 1:
            only.add(having[0])
    return only.pop() if len(only) == 1 else None


def _day(p, cal: str, today: date) -> str:
    """One contract of several, with its day."""
    say = lambda d: date_facts.say(d, cal)
    if not p.last:
        return f"[{p.file}]: say the period as written, without a date"
    if p.end < today:
        return f"[{p.file}]: the end it gives, {say(p.end)}, has passed; say what the document says about the time after it"
    state = "this day has passed, it is too late" if p.last < today else "this is today" if p.last == today else "still in time"
    return f"[{p.file}]: {say(p.last)} ({state}; for the end on {say(p.end)})"


def _one(p, asked: str, cal: str, today: date, language: str = "") -> str:
    say = lambda d: date_facts.say(d, cal)
    if not p.last:
        return ("No day can be worked out from the document for this question: say the notice period as it is written there, "
                "and that the day follows from the end it is counted to. Give no example dates and no dates of past periods.")
    if not asked and p.kind == "fixed":
        # the end comes first and the day last: with the end behind the day, two German answers named the end
        return (f"The contract can next end on {say(p.end)}; that is not the last day to give notice. The last day the question asks "
                f"for, worked out by StarkLLM, is {p.n} {p.unit} before that end. Assume nothing and ask nothing back. Say in the first "
                f"sentence, with day, month and year, that notice can be given until {say(p.last)}.")
    if not asked:
        day = f"The last day the question asks for, worked out by StarkLLM: {say(p.last)}."
        if p.last < today:
            return (f"{day} It {notice_end.PASSED}: name this exact date, say first that it is too late for this end of the "
                    "contract, and then what the document says happens without a notice. Never name a later day as the last one.")
        return (f"{day} Name this exact date in the answer with day, month and year, never only the period, a vague time such as "
                "\"early December\" or \"end of January\", or another day." + (" That day is today: say so." if p.last == today else ""))
    late = p.last < today
    yes, no, over, left = _OPEN.get(language) or _OPEN["English"]
    said = over if late else left
    # "can I still cancel or is it too late?": neither yes nor no answers it
    first = said[0].upper() + said[1:] if asked == "both" else (yes if late == (asked == "late") else no) + said
    how = "exactly this sentence" if language in _OPEN else "this sentence, in the language of the answer"
    start = f"The question is answered by StarkLLM from the dates. Begin the answer with {how}: \"{first}\""
    if late:
        return (f"{start} Then say that it is too late for the end of the contract on {say(p.end)}: the last day to give notice was "
                f"{say(p.last)}, and today is {say(today)}. After that say what the document says happens without a notice. "
                "Do not write that there is still time, and name no later day as the last one.")
    when = f"today, {say(p.last)}, is the last day" if p.last == today else f"there is still time until {say(p.last)}"
    return (f"{start} Then say that {when}, for the end of the contract on {say(p.end)}. Name this exact date and no other day as "
            "the last one.")


def _special(notices: List, cal: str, today: date) -> str:
    """The question gives a reason (a price increase, a move, a defect ...): a right of its own can hold, so no yes and no no."""
    ordinary = ""
    if len(notices) == 1 and notices[0].last and notices[0].end >= today:
        p = notices[0]
        ordinary = (f" The last day of the ordinary notice, without this reason, is {date_facts.say(p.last, cal)}"
                    + (", and it has passed" if p.last < today else "") + ": say that this is the ordinary notice only.")
    return ("The question gives a special reason. StarkLLM cannot decide whether it gives a right to end the contract early. Do not begin "
            "with yes or no. Say what the document says about this reason and its time limit, and if it says nothing about it, say "
            f"exactly that and point to the contract.{ordinary}")


def order(question: str, passages: str, today: date, cal: str, language: str = "") -> Optional[str]:
    """The order behind the question (language: the one of the answer), "" when no day may be ordered, None when this module has nothing to say."""
    asked = asks_whether(question)
    if not (asked or notice_end.asks_last_day(question)) or not contract_end.asked(question):
        return None
    today = date_facts.stated_today(question) or today
    notices: List = notice_end.in_passages(passages, today)
    if not any(p.kind != "today" for p in notices):
        return None
    documents: Dict[str, str] = {}
    for name, text in contract_end._blocks(passages):
        documents[name] = documents.get(name, "") + "\n" + text
    files = list(dict.fromkeys(p.file for p in notices))
    contracts = [f"{name}\n{documents.get(name, '')}" for name in files]
    if notice_question.about_something_else(question, contracts) or (asked and not notice_question.means_the_contract(question, contracts)):
        return ""
    prefix = suffix = ""
    if len(files) > 1:
        named = named_file(question, documents)
        if named:
            notices = [p for p in notices if p.file == named]
            prefix = f"The question is about [{named}]. "
            suffix = " The other documents are other contracts: take no period and no day from them."
        elif notice_question.REASON.search(question):
            return _special([], cal, today)
        elif len(files) == len(notices) <= 4 and all(p.kind != "today" for p in notices):
            return ("The question does not say which contract it means. Answer for each one, with its name and its own last day to "
                    "give notice, worked out by StarkLLM: " + "; ".join(_day(p, cal, today) for p in notices)
                    + ". Never mix them, and name no other day as a last day.")
    if notice_question.REASON.search(question):
        return prefix + _special(notices, cal, today) + suffix
    if len(notices) != 1 or notices[0].kind == "today":
        return ""
    if notices[0].kind == "back" and (not notices[0].end or notices[0].end < today):
        return ""  # the document says what holds then (notice_end.fact)
    return prefix + _one(notices[0], asked, cal, today, language) + suffix
