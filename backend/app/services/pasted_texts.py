"""What the user wrote and what the user pasted, told apart in one message (summary_check.py).

"This is the letter from my landlady. What matters in it?" and the letter below: the rent in the letter is what the letter
says, not yet a fact the user gave. In the summary of a long chat it stands under DOCUMENTS AND FILES with a label in front
("The pasted text says: ..."), every figure as it was written.

A message counts as pasted from its second line on when the first one asks or announces something ("...?", "...:", "I got
this letter") and the text below is long enough. Two paragraphs a user typed are the user's own words, and so is a list
("Our fixed costs:" and a line for each)."""
import re

from app.services import message_split

MIN_CHARS, ROW_WORDS = 60, 8

LABELS = {
    "en": "The pasted text says:", "de": "Im eingefügten Text steht:", "fr": "Le texte collé dit :",
    "es": "El texto pegado dice:", "it": "Il testo incollato dice:", "pt": "O texto colado diz:", "ru": "Во вставленном тексте сказано:", "uk": "У вставленому тексті сказано:", "hi": "पेस्ट किए गए टेक्स्ट में लिखा है:", "id": "Teks yang ditempel berbunyi:", "tr": "Yapıştırılan metinde yazıyor:",
    "ar": "\u062c\u0627\u0621 \u0641\u064a \u0627\u0644\u0646\u0635 \u0627\u0644\u0645\u0644\u0635\u0642:", "fa": "\u062f\u0631 \u0645\u062a\u0646 \u0686\u0633\u0628\u0627\u0646\u062f\u0647\u200c\u0634\u062f\u0647 \u0622\u0645\u062f\u0647 \u0627\u0633\u062a:",
    "zh": "粘贴的文本中写道：", "ja": "貼り付けた文章の内容：",
}
_ANNOUNCES = re.compile(
    rf"\b(?:{message_split._WORDS}|letter|contract|invoice|bill|offer|notice|statement|brief|schreiben|vertrag|rechnung|angebot|bescheid|lettre|contrat|facture|"
    r"carta|contrato|factura|lettera|contratto|fattura|fatura|boleto|cobran[çc]a|письм\w+|договор\w*|сч[её]т\w*|квитанци\w+|лист(?:а|у|ом|и|і|ів)?|договір|рахунок|рахунк\w+|квитанці\w+|повідомленн\w+|вимог[ауи]|рішенн\w+|mektup|mektubu|sözleşme\w*|fatura\w*|surat|kontrak|perjanjian|tagihan|faktur|kuitansi|kwitansi|pemberitahuan|penawaran|isi pesan|pesan (?:ini|berikut|wa|whatsapp|singkat))\b|信|合同|账单|发票|手紙|契約|請求書|明細|お知らせ|\u0631\u0633\u0627\u0644\u0629|\u062e\u0637\u0627\u0628|\u0639\u0642\u062f|\u0641\u0627\u062a\u0648\u0631\u0629|\u0646\u0627\u0645\u0647|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0641\u0627\u06a9\u062a\u0648\u0631|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:पत्र|चिट्ठी|संदेश|मैसेज|ईमेल|अनुबंध|एग्रीमेंट|बिल|इनवॉइस|चालान|नोटिस|सूचना|स्टेटमेंट|रसीद)(?![\u0900-\u0963\u0971-\u097f])", re.IGNORECASE)
_ASKS = re.compile(r"[?？\u061f:：]\s*$")
_MARKS = re.compile(r"[\u0900-\u0903\u093a-\u094f\u0962\u0963]")  # the vowel signs of Hindi, which \w leaves out: one word stays one
_WORD = re.compile(r"[^\W\d_]+")


def _row(line: str) -> bool:
    return any(c.isdigit() for c in line) and len(_WORD.findall(_MARKS.sub("", line))) <= ROW_WORDS


def lines(message: str) -> tuple:
    """The lines of a message of the user that were pasted, in order; () when everything is the user's own."""
    every = [" ".join(ln.split()) for ln in str(message or "").splitlines() if ln.strip()]
    body = every[1:]
    if not body or sum(map(len, body)) < MIN_CHARS or not (_ASKS.search(every[0]) or _ANNOUNCES.search(every[0])):
        return ()
    if every[0][-1] in ":：" and all(_row(ln) for ln in body):
        return ()
    return tuple(body)


def label(text: str, language) -> str:
    return f"{LABELS.get((language or 'en').lower().split('-')[0], LABELS['en'])} {text}"


def without_label(line: str) -> str:
    """The line without its label, or "" when it has none."""
    return next((line[len(v):].strip() for v in LABELS.values() if line.startswith(v)), "")
