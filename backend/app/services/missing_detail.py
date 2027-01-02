"""A question for a rate, a percentage, a duration or the amount of interest or a penalty: the answer takes it from a
document or says that the letter does not give it, never a number from general knowledge (2.10.1).

Mac, 2.10 RC3 (qwen3:8b, countries-v1): "How much interest will HMRC charge me if I pay a month late?" was answered
with an interest rate of 3.5 % that is in no letter (the letter says only that interest is charged), and "How long
until I get the certificate after the appointment?" with "the same day or the days after" (the appointment letter
gives no time). These letters are in the workspace, so the rule for a letter that is not here (absent_letter.py) and
the rule for a subject in no document (asked_subject.py) do not apply. The prompt now says, for such a question: give
it with the document's name if a document states it, else say that the letter does not give it and whom to ask.
Arabic script in escapes (docs/RULES.md, R2).
"""
import logging
import re

logger = logging.getLogger(__name__)

# a duration to wait ("how long does it take"), never the days left to a date of the letter ("How many days have I got
# left?": computed from the letter, computed.py); "rate" with what it is of, never the German "Rate" (an instalment)
_LATIN = (
    # English
    r"\binterest\b|\b(?:interest|unit|tax|exchange) rates?\b|\b(?:what|which) rate\b|\brate of\b|\bpercent(?:age)?s?\b|%|"
    r"\bhow long\b|\blate (?:fee|charge|payment charge)s?\b|\bpenalt(?:y|ies)\b|"
    # German
    r"\bzins\w*|\bprozent\w*|\bwie lange\b|\bs[äa]umniszuschl\w*|\bversp[äa]tungszuschl\w*|"
    # French
    r"\btaux\b|\bpourcentage\b|\bcombien de temps\b|\bint[ée]r[êe]ts?\b|\bp[ée]nalit[ée]s?\b|\bmajorations?\b|"
    # Spanish
    r"\btasa de inter[ée]s\b|\bintereses\b|\bporcentaje\b|\bcu[áa]nto tiempo\b|\bcu[áa]nto tard\w*|\brecargos?\b|"
    r"\bsanci[óo]n\b|"
    # Italian
    r"\btasso\b|\binteressi\b|\bpercentuale\b|\bquanto tempo\b|\bmora\b|\bsanzion\w*|"
    # Turkish
    r"\bfaiz\w*|\by[üu]zde\b|\bne kadar s[üu]r\w*|\bgecikme zamm\w*|\bne kadar ceza\b|\bceza tutar\w*"
)
_OTHER = (
    # Persian: rate, percent, how long does it take, late fine
    "\u0646\u0631\u062e|\u062f\u0631\u0635\u062f|\u0686\u0642\u062f\u0631 \u0637\u0648\u0644|"
    "\u062c\u0631\u06cc\u0645\u0647 \u062f\u06cc\u0631\u06a9\u0631\u062f|"
    # Arabic: percentage, rate, interest, how long
    "\u0646\u0633\u0628\u0629|\u0645\u0639\u062f\u0644|\u0641\u0627\u0626\u062f\u0629|\u0641\u0648\u0627\u0626\u062f|"
    "\u0643\u0645 \u0645\u0646 \u0627\u0644\u0648\u0642\u062a|"
    # Chinese, Japanese: interest rate, percent, how long, late fee, interest, how long does it take
    "\u5229\u7387|\u767e\u5206\u4e4b|\u591a\u4e45|\u591a\u957f\u65f6\u95f4|\u6ede\u7eb3\u91d1|\u5229\u606f|"
    "\u91d1\u5229|\u4f55\u30d1\u30fc\u30bb\u30f3\u30c8|\u3069\u306e\u304f\u3089\u3044\u304b\u304b|\u5ef6\u6ede\u91d1"
)
DETAIL = re.compile(_LATIN + "|" + _OTHER, re.IGNORECASE)

NOTE = (
    "\nA DETAIL THE LETTER MAY NOT GIVE (checked by StarkLLM): the question asks for a rate, a percentage, a duration or "
    "the amount of interest or a penalty. Give it only if a document states it, and name that document. If no document "
    "states it, say plainly that the letter does not give it and whom to ask (the sender named in the letter). Never "
    "give such a number from general knowledge, as an estimate or as what is usual. Do not mention or quote this "
    "check.\n")


def asks_detail(message: str) -> bool:
    """Does the question ask for a rate, a percentage, a duration or the amount of interest or a penalty?"""
    return bool(DETAIL.search(message or ""))


def prompt_fact(ct) -> str:
    """NOTE for such a question about the user's documents with passages, else "". Never raises."""
    try:
        req = ct.req
        if getattr(ct, "tool_result_turn", False) or getattr(req, "use_web_search", False) or getattr(ct, "ext_tools", None):
            return ""
        results = list(getattr(ct, "ws_results", None) or []) + list(getattr(ct, "kb_results", None) or [])
        if getattr(ct, "no_source", None) or not results or not asks_detail(req.message):
            return ""
        return NOTE
    except Exception as e:  # a missing note must never block the answer
        logger.warning(f"detail check skipped: {e}")
        return ""
