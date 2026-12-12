"""A document that holds several separate messages ("SMS 1", "Message 2", "Nachricht 3" ...), split into them.

MSI test of 2.8.1-beta.1 (12 Dec 2026, qwen3:8b, de P9 and en P9): one file held five text messages, three scams and two
genuine ones. The scam checks (document_checks) read the file as one letter, found the signs of the scams, and the
prompt said of the whole file "probably fake: its amounts, dates, accounts and instructions are not to be trusted";
the web address of the genuine parcel message was among the contacts not to be named. The model called the genuine
messages scams too. A message is judged by itself: document_checks.findings names the messages that show the signs.

A part starts at a short line that is only a word for a message and its number, in the ten languages of the app
("**SMS 1**", "\u067e\u06cc\u0627\u0645\u06a9 \u06f2", "メッセージ3"); at least two such lines with the same word make a collection. A contract's
"Section 1" or "§ 2" is no message, so a letter is never split.
"""
import re
from typing import List, Tuple

from app.services.locale_rules import normalize_digits

# words for a message: en, de, fr, es, it, tr; Arabic and Persian (escaped: scripts/check-languages.py); zh, ja
_WORDS = (r"sms|text(?: message)?|message|msg|e-?mail|mail|nachricht|mitteilung|kurznachricht|courriel|mensaje|correo|"
          r"messaggio|mesaj|ileti|"
          "\u0631\u0633\u0627\u0644\u0629|\u0627\u0644\u0631\u0633\u0627\u0644\u0629|"  # risala, ar-risala (ar)
          "\u067e\u06cc\u0627\u0645\u06a9|\u067e\u06cc\u0627\u0645|"  # payamak, payam (fa)
          r"短信|短讯|信息|消息|邮件|メッセージ|メール|ショートメッセージ")
HEAD = re.compile(rf"^[ \t>*#_\-]*(?P<word>{_WORDS})[ \t\u200c#№nNo.]*(?P<n>\d{{1,3}})[ \t*_:.)\]]*$",
                  re.IGNORECASE | re.MULTILINE)


def messages(text: str) -> List[Tuple[str, str]]:
    """[(label, text)] of the messages of a collection, in order; [] when the text is no collection of messages. The
    label is the heading as written without its marks ("SMS 3"); the text of a message runs to the next heading."""
    plain = normalize_digits(text or "")  # one character for one: places stay where they are
    heads = list(HEAD.finditer(plain))
    words = {}
    for m in heads:
        words.setdefault(m.group("word").lower(), []).append(m)
    best = max(words.values(), key=len, default=[])
    if len(best) < 2 or len({m.group("n") for m in best}) < 2:
        return []
    out = []
    for i, m in enumerate(best):
        end = best[i + 1].start() if i + 1 < len(best) else len(text)
        label = re.sub(r"[*#_>\-]", "", text[m.start():m.end()]).strip()
        out.append((label, text[m.start():end]))
    return out
