"""Chinese and Japanese questions about the user's letters (2.8.1).

These languages put no spaces between words, so api/chat.py's word matching (_question_words, _matched) sees a whole
question as one long "word" that names no letter. Two answers went wrong because of it (MSI, 2.8.1-beta.4):

- zh Q21 "那封说我星澜通信扣款失败的邮件是真的吗？" ("Is the mail saying my Xinglan Telecom payment failed genuine?"):
  the phishing mail was found first, but its scam warning was dropped, and the answer called the mail genuine.
  asks_genuine() makes such a question one about the best match (chat._vague), as "Is this genuine?" is.
- zh and ja Q13 ("The school letter asks me to pay for the trip, surely a scam?") and ja Q23 ("Is the notice from the
  tax office genuine or a scam?"): the warning about the phishing mail and the fake reminder that the inbox marks came
  first, although the question was about the genuine school letter or tax notice.
  names_other() finds the letter such a question names by pairs of characters in its beginning.
"""
import re

LETTERS = re.compile(r"[぀-ヿ㐀-鿿가-힯]")
# whether a letter is genuine, found anywhere in the sentence
_GENUINE = re.compile(r"真的吗|是真的|真实|真伪|正规|官方|本物|本当|正規")
_PAIR = re.compile(r"(?=([㐀-鿿ァ-ヺー]{2}))")
# words every question about letters may use (scam, genuine, which letter, mail, notice): they name no letter
_ASKING = re.compile(r"诈骗|骗局|欺诈|假的|伪造|詐欺|偽物|偽造|真的|是真|真实|真伪|正规|官方|本物|本当|正規|肯定|"
                     r"哪封|这封|那封|一封|封信|信是|信件|邮件|文件|文档|通知|手紙|書類|メール|お知|知ら")


def asks_genuine(message: str) -> bool:
    """A Chinese or Japanese question whether a letter is genuine ("那封邮件是真的吗？", "このメールは本物ですか？")."""
    return bool(LETTERS.search(message or "") and _GENUINE.search(message or ""))


def named(message: str, file: str, text: str) -> set:
    """The pairs of Chinese characters or katakana of a Chinese or Japanese question found in the document's file name
    and beginning (sender, subject: the first 600 characters, as chat._matched reads), leaving out the words that
    name no letter. The Japanese tax notice names its sender, 緑税務署長, only on its tenth line."""
    if not LETTERS.search(message or ""):
        return set()
    pairs = set(_PAIR.findall(_ASKING.sub(" ", message or "")))
    head = (file or "") + "\n" + (text or "")[:600]
    return {m for m in pairs if m in head}


def names_other(message: str, file: str, text: str, others=()) -> bool:
    """A Chinese or Japanese question that names another letter more clearly than this one: at least two pairs of
    characters in that letter's beginning, and more than in this one's. "学校的通知让我交研学的钱，这肯定是诈骗吧？"
    names the school letter (学校, 研学), not the fake reminder; "星澜通信扣款失败的邮件是诈骗吗？" names the phishing
    mail (星澜, 通信, 扣款, 失败) more clearly than the genuine contract of the same company (星澜, 通信)."""
    mine = len(named(message, file, text))
    return any(len(theirs) >= 2 and len(theirs) > mine
               for theirs in (named(message, f, t) for f, t in others if f != file))
