"""An answer never calls a document with signs of a scam genuine (#617).

Topol, 2.8.1 baseline (15 Dec 2026, qwen3:14b, everyday-v1.1 es Q21): "\u00bfEs aut\u00e9ntico el correo sobre el pago
fallido de Ondanet?" was answered that the mail is genuine, although document_checks had found the signs of a scam in
it (urgency, a threat to the account, a login link, the card's security code asked for). The question had no word
like "scam", so it was not handled as a question about scams (now locale_rules "genuine_question"), and the warning
in front of the answer (scam_premise.Front) came only for a leading question or an answer that began with "yes".

By rule, for the documents of the answer with a scam_signs finding (scam_premise.files), when the question asks
whether a letter is genuine or a scam (files_for):

* a sentence of the answer that says a document is genuine, legitimate, real, safe or "not a scam" is replaced by one
  caution sentence that names the documents (TEXTS, in the language of the answer). Never a word that it is safe.
  A sentence that denies it ("no es aut\u00e9ntico", "is not genuine") is kept.
* Guard does this while the answer is written (feed/finish, like scam_contacts.Scrub); scrub_answer() for a whole
  answer.

The claim is looked for per sentence; the caution sentence comes once per answer, a second claim is only removed.
Arabic and Persian script as escapes (docs/RULES.md, R2).
"""
import logging
import re
from typing import Iterable, List, Optional

from app.services import scam_premise

logger = logging.getLogger(__name__)

# "X is genuine", "parece leg\u00edtimo", "ist echt", "\u662f\u771f\u7684", "\u672c\u7269\u3067\u3059", "not a scam"; never the denials
_CLAIMS = {
    "en": r"\b(?:is|it's|seems(?: to be)?|appears(?: to be)?|looks(?: to be)?)\s+(?:a\s+|an\s+|entirely\s+|completely\s+|probably\s+|likely\s+)?"
          r"(?:genuine|legitimate|legit|authentic|real|safe|trustworthy)\b|\b(?:is|it's)\s+(?:not|no)\s+(?:a\s+)?(?:scam|phishing|fraud|fake)\b",
    "de": r"\b(?:ist|scheint|wirkt|erscheint)\s+(?:auch\s+|wohl\s+|wirklich\s+)?(?:seriös|legitim|authentisch|vertrauenswürdig|unbedenklich|sicher)\b|"
          r"\b(?:ist|scheint|wirkt)\s+(?:auch\s+|wohl\s+)?echt(?=\s*(?:[.,;:!)]|und\b|$))|\bsieht\s+echt\s+aus\b|"
          r"\b(?:ist|handelt\s+es\s+sich\s+(?:hier\s+)?um|handelt\s+sich\s+(?:hier\s+)?um)\s+kein(?:en|e)?\s+(?:Betrug|Phishing|Fälschung)",
    "fr": r"\b(?:est|semble|para[iî]t)\s+(?:être\s+|bien\s+|tout à fait\s+)?(?:authentique|légitime|véritable|fiable|sûr|sans danger)\b|"
          r"\bn['’](?:est|s'agit)\s+pas\s+(?:d['’]une|une|du)\s+(?:arnaque|escroquerie|hameçonnage|phishing|fraude)",
    "es": r"(?<!\bno )\b(?:es|parece|resulta)\s+(?:ser\s+)?(?:un correo\s+|un mensaje\s+|una carta\s+)?(?:auténtic[oa]|genuin[oa]|legítim[oa]|real|verdader[oa]|segur[oa]|fiable)\b|"
          r"\bno\s+(?:es|se trata de)\s+(?:una?\s+)?(?:estafa|fraude|phishing|timo|engaño)\b",
    "it": r"(?<!\bnon )\b(?:è|sembra|pare|risulta)\s+(?:essere\s+)?(?:autentic[oa]|genuin[oa]|legittim[oa]|ver[oa]|reale|sicur[oa]|affidabile)\b|"
          r"\bnon\s+(?:è|si tratta di)\s+(?:una?\s+)?(?:truffa|frode|phishing|raggiro)\b",
    "pt": r"(?<!\bnão )(?<!\bnao )(?<!\bno )\b(?:é|parece|aparenta)\s+(?:ser\s+)?(?:um e-?mail\s+|uma mensagem\s+|uma carta\s+)?"
          r"(?:aut[êe]ntic[oa]|genu[íi]n[oa]|leg[íi]tim[oa]|verdadeir[oa]|real|segur[oa]|confi[áa]vel)\b|"
          r"\bn[ãa]o\s+(?:é|se trata de)\s+(?:um\s+|uma\s+)?(?:golpe|fraude|phishing|esquema)\b",
    "ru": r"(?<!\bне )\b(?:выглядит|кажется|является|оказал[ао]сь|похоже\s+на)\s+(?:вполне\s+|совершенно\s+|действительно\s+)?"
          r"(?:настоящ\w+|подлинн\w+|достоверн\w+|над[её]жн\w+|безопасн\w+|легитимн\w+|законн\w+)\b|"
          r"\b(?:письмо|сообщение|оно|это)\s+(?:[—–-]\s+)?(?:вполне\s+|действительно\s+)?(?:настоящ(?:ее|ий|ая)|подлинн(?:ое|ый|ая)|безопасн(?:ое|о))\b|"
          r"\bне\s+(?:является\s+)?(?:мошенничеств\w+|фишинг\w*|обман\w*|подделк\w+)\b",
    "uk": r"(?<!\bне )\b(?:виглядає|здається|є|виявився|виявилося|виявилась|виявилася|схоже\s+на)\s+(?:цілком\s+|повністю\s+|справді\s+|дійсно\s+)?"
          r"(?:справжн\w+|автентичн\w+|достовірн\w+|надійн\w+|безпечн\w+|легітимн\w+|законн\w+)\b|"
          r"\b(?:лист|повідомлення|воно|це)\s+(?:[—–-]\s+)?(?:цілком\s+|справді\s+|дійсно\s+)?(?:справжн(?:є|ій)|автентичн(?:е|ий)|безпечн(?:е|ий))\b|"
          r"\bне\s+(?:є\s+)?(?:шахрайств\w+|фішинг\w*|обман\w*|підробк\w+)\b",
    "hi": r"(?<![\u0900-\u0963\u0971-\u097f])(?:असली|वास्तविक|सच्च[ाी]|प्रामाणिक|वैध|भरोसेमंद|विश्वसनीय|सुरक्षित|जायज़|जायज)\s+(?:ही\s+)?"
          r"(?:है|हैं|लगत[ाी]|लग\s+रह[ाी]|दिखत[ाी]|दिख\s+रह[ाी]|मालूम\s+(?:होत[ाी]|पड़त[ाी])|प्रतीत\s+होत[ाी])(?![\u0900-\u0963\u0971-\u097f])(?!\s+या\s+नहीं)|"
          r"(?<![\u0900-\u0963\u0971-\u097f])(?:धोखाधड़ी|ठगी|फ़िशिंग|फिशिंग|स्कैम|फ़र्ज़ी|फर्जी|नकली|जाली)\s+नहीं\s+(?:है|हैं|लगत[ाी]|लग\s+रह[ाी])(?![\u0900-\u0963\u0971-\u097f])",
    # Indonesian has no "is": "Email ini asli."; "resmi" and "asli" are Turkish words too, so they need an Indonesian word in front
    "id": r"(?<!\btidak )(?<!\btak )(?<!\bbelum )\b(?:adalah|merupakan|memang|tampaknya|nampaknya|kelihatannya|sepertinya|terlihat|tampak|kelihatan)\s+"
          r"(?:memang\s+|benar-benar\s+|cukup\s+|sangat\s+)?(?:(?:email|e-mail|surel|pesan|surat|tagihan)\s+(?:yang\s+)?)?(?:asli|sah|resmi|autentik|otentik|aman|tepercaya|terpercaya|sungguhan)\b(?!\s+atau\b)(?!\s*\?)|"
          r"\b(?:(?:email|e-mail|surel|pesan|surat|tagihan|sms|tautan|situs|pengirim)\s*(?:ini|itu|tersebut|nya)|ini|itu)\s+(?:memang\s+|benar-benar\s+)?(?:asli|sah|resmi|autentik|otentik|aman|tepercaya|terpercaya|sungguhan)\b(?!\s+atau\b)(?!\s*\?)|"
          r"\b(?:bukan(?:lah)?|tidak)\s+(?:merupakan\s+|termasuk\s+)?(?:sebuah\s+|suatu\s+|upaya\s+|modus\s+)?(?:penipuan|phishing|pemalsuan|palsu)\b(?!\s+atau\b)",
    "tr": r"\b(?:gerçek|orijinal|meşru|güvenilir|güvenli|resmi)(?:dir|tir|tır|dır)\b|"
          r"\b(?:gerçek|orijinal|meşru|güvenilir|resmi)\s+(?:bir\s+)?(?:\w+\s+)?(?:gibi\s+)?görünüyor\b|"
          r"\b(?:dolandırıcılık|sahte|oltalama)\s+(?:değil(?:dir)?)\b",
    "ar": r"(?<!\u0644\u064a\u0633 )(?<!\u0644\u064a\u0633\u062a )(?<!\u063a\u064a\u0631 )(?:\u0647\u0630\u0627|\u0647\u0630\u0647|\u0625\u0646\u0647|\u0625\u0646\u0647\u0627|\u064a\u0628\u062f\u0648|\u062a\u0628\u062f\u0648)\s+(?:(?!\u0644\u064a\u0633|\u0644\u064a\u0633\u062a|\u063a\u064a\u0631|\u0644\u0627 )[^\s.!?\u061f]+\s+){0,3}?(?:\u062d\u0642\u064a\u0642\u064a|\u062d\u0642\u064a\u0642\u064a\u0629|\u062d\u0642\u064a\u0642\u064a\u0627|\u0623\u0635\u0644\u064a|\u0623\u0635\u0644\u064a\u0629|\u0634\u0631\u0639\u064a|\u0634\u0631\u0639\u064a\u0629|\u0645\u0648\u062b\u0648\u0642|\u0645\u0648\u062b\u0648\u0642\u0629|\u0622\u0645\u0646|\u0622\u0645\u0646\u0629)(?![\u0600-\u06ff])|(?:\u0644\u064a\u0633|\u0644\u064a\u0633\u062a)\s+(?:\u0645\u062d\u0627\u0648\u0644\u0629\s+)?(?:\u0627\u062d\u062a\u064a\u0627\u0644|\u0627\u062d\u062a\u064a\u0627\u0644\u0627|\u0627\u062d\u062a\u064a\u0627\u0644\u064b\u0627|\u0627\u062d\u062a\u064a\u0627\u0644\u064a\u0629|\u062a\u0635\u064a\u062f|\u0645\u0632\u064a\u0641\u0629|\u0645\u0632\u064a\u0641\u0627)(?![\u0600-\u06ff])",
    "fa": r"(?:\u0648\u0627\u0642\u0639\u06cc|\u0645\u0639\u062a\u0628\u0631|\u0627\u0635\u0644|\u0627\u0635\u0644\u06cc|\u0642\u0627\u0646\u0648\u0646\u06cc|\u0645\u0648\u062b\u0642|\u0627\u0645\u0646|\u0633\u0627\u0644\u0645)\s+(?:\u0627\u0633\u062a|\u0647\u0633\u062a|\u0628\u0647 \u0646\u0638\u0631 \u0645\u06cc[\u200c ]?\u0631\u0633\u062f)(?![\u0600-\u06ff])|(?:\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc|\u062c\u0639\u0644\u06cc|\u0641\u06cc\u0634\u06cc\u0646\u06af|\u062a\u0642\u0644\u0628\u06cc)\s+\u0646\u06cc\u0633\u062a(?![\u0600-\u06ff])",
    "zh": r"(?<!不)(?<!并非)是(?:真的|真实的|正规的|合法的|官方的|可信的|安全的)|(?<!不)(?:看起来|似乎)(?:是)?(?:真的|真实的|正规的|合法的)|(?:不是|并非)(?:诈骗|钓鱼|欺诈|假的)",
    "ja": r"(?:本物|正規の(?:もの|メール|連絡|請求))(?:です|である|だと思われます|のようです|と言えます)|(?:詐欺|フィッシング|偽物)(?:では|じゃ)(?:ありません|ない)",
}
CLAIM = re.compile("|".join(f"(?:{p})" for p in _CLAIMS.values()), re.IGNORECASE)

# the caution sentence in place of the claim
TEXTS = {
    "en": "{files} shows signs of a scam: do not treat it as genuine, and check with the sender through a phone number or website you already know.",
    "de": "{files} zeigt Anzeichen eines Betrugs: Behandeln Sie es nicht als echt, und prüfen Sie es beim Absender über eine Telefonnummer oder Website, die Sie selbst schon kennen.",
    "fr": "{files} présente des signes d'arnaque : ne le considérez pas comme authentique et vérifiez auprès de l'expéditeur avec un numéro de téléphone ou un site que vous connaissez déjà.",
    "es": "{files} muestra señales de estafa: no lo considere auténtico y compruébelo con el remitente a través de un teléfono o una web que ya conozca.",
    "it": "{files} mostra segnali di truffa: non lo consideri autentico e verifichi con il mittente tramite un numero di telefono o un sito che conosce già.",
    "pt": "{files} mostra sinais de golpe: não o considere verdadeiro e confirme com o remetente por um telefone ou site que você já conhece.",
    "ru": "В {files} есть признаки мошенничества: не считайте это настоящим и проверьте у отправителя по телефону или на сайте, которые вы уже знаете.",
    "uk": "{files} має ознаки шахрайства: не вважайте це справжнім і перевірте у відправника за телефоном або на сайті, які ви вже знаєте.",
    "hi": "{files} में धोखाधड़ी के संकेत हैं: इसे असली न मानें और भेजने वाले से उस फ़ोन नंबर या वेबसाइट पर पुष्टि करें जिसे आप पहले से जानते हैं।",
    "id": "{files} menunjukkan tanda-tanda penipuan: jangan anggap asli, dan periksa kepada pengirimnya melalui nomor telepon atau situs web yang sudah Anda kenal.",
    "tr": "{files} dolandırıcılık belirtileri gösteriyor: gerçek kabul etmeyin ve gönderenle zaten bildiğiniz bir telefon numarası veya web sitesi üzerinden kontrol edin.",
    "ar": "\u062a\u0638\u0647\u0631 \u0641\u064a {files} \u0639\u0644\u0627\u0645\u0627\u062a \u0627\u062d\u062a\u064a\u0627\u0644: \u0644\u0627 \u062a\u0639\u0627\u0645\u0644\u0647 \u0639\u0644\u0649 \u0623\u0646\u0647 \u062d\u0642\u064a\u0642\u064a\u060c \u0648\u062a\u062d\u0642\u0642 \u0645\u0646 \u0627\u0644\u0645\u0631\u0633\u0644 \u0639\u0628\u0631 \u0631\u0642\u0645 \u0647\u0627\u062a\u0641 \u0623\u0648 \u0645\u0648\u0642\u0639 \u062a\u0639\u0631\u0641\u0647 \u0645\u0633\u0628\u0642\u064b\u0627.",
    "fa": "{files} \u0646\u0634\u0627\u0646\u0647\u200c\u0647\u0627\u06cc \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u062f\u0627\u0631\u062f: \u0622\u0646 \u0631\u0627 \u0648\u0627\u0642\u0639\u06cc \u0641\u0631\u0636 \u0646\u06a9\u0646\u06cc\u062f \u0648 \u0627\u0632 \u0637\u0631\u06cc\u0642 \u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u06cc\u0627 \u0648\u0628\u06af\u0627\u0647\u06cc \u06a9\u0647 \u0627\u0632 \u0642\u0628\u0644 \u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f \u0627\u0632 \u0641\u0631\u0633\u062a\u0646\u062f\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f.",
    "zh": "{files} 有诈骗迹象：请不要把它当作真实的，并通过您原本就知道的电话号码或网站向发件方核实。",
    "ja": "{files} には詐欺の兆候があります。本物とみなさず、以前からご存じの電話番号やウェブサイトで送信元に確認してください。",
}

# the end of a sentence: . ! ? \u061f followed by a space or the end, the CJK stops, a line break
_END = re.compile(r"[.!?\u061f](?=\s)|[\u3002\uff01\uff1f\u0964]|\n")
_LEAD = re.compile(r"^[\s>*_#\-\u2022\d.)]*")


def _code(code: Optional[str]) -> str:
    c = (code or "").lower().split("-")[0]
    return c if c in TEXTS else "en"


def caution(files: Iterable[str], code: Optional[str]) -> str:
    c = _code(code)
    names = [f"[{f}]" for f in dict.fromkeys(files or [])]
    if c in ("ar", "fa"):
        names = [f"\u2066{n}\u2069" for n in names]
    sep = {"zh": "\u3001", "ja": "\u3001", "ar": "\u060c ", "fa": "\u060c "}.get(c, ", ")
    return TEXTS[c].format(files=sep.join(names))


def claims_genuine(sentence: str) -> bool:
    return bool(CLAIM.search(sentence or ""))


class Guard:
    """In place of the sanitizer of an answer (the same feed/finish; its other attributes pass through): what it lets
    through, sentence by sentence, with a sentence that calls a document genuine replaced by the caution (once)."""

    def __init__(self, sanitizer, files: List[str], code: Optional[str] = None):
        self.sanitizer = sanitizer
        self.files = list(files)
        self.code = code
        self.held = ""
        self.replaced = False

    def __getattr__(self, name):
        return getattr(self.__dict__["sanitizer"], name)

    def _checked(self, text: str) -> str:
        out, start = [], 0
        for m in _END.finditer(text):
            out.append(self._sentence(text[start:m.end()]))
            start = m.end()
        out.append(self._sentence(text[start:]))
        return "".join(out)

    def _sentence(self, sentence: str) -> str:
        if not claims_genuine(sentence):
            return sentence
        logger.warning("genuine claim about a document with scam signs taken out of the answer: %r", sentence.strip()[:160])
        lead = _LEAD.match(sentence).group(0)
        tail = sentence[len(sentence.rstrip()):]
        if self.replaced:
            return lead.rstrip(" ") if "\n" in tail else ""
        self.replaced = True
        return lead + caution(self.files, self.code) + tail

    def feed(self, chunk: str) -> str:
        self.held += self.sanitizer.feed(chunk)
        last = None
        for last in _END.finditer(self.held):
            pass
        if last is None:
            return ""
        part, self.held = self.held[:last.end()], self.held[last.end():]
        return self._checked(part)

    def finish(self) -> str:
        rest = self._checked(self.held + self.sanitizer.finish())
        self.held = ""
        return rest


def files_for(warnings: Iterable[dict], message: str, top: Optional[str] = None) -> List[str]:
    """The documents of the answer with signs of a scam that a question whether a letter is genuine or a scam asks
    about (scam_premise.asked_files: the ones it names, else the best match of the search, top); else none. In other
    answers ("Summarise all my documents"), and about a genuine letter the search ranked first (#624, de Q23: the tax
    notice beside the phishing mail), a sentence that calls a real letter genuine stays as it is."""
    return scam_premise.asked_files(scam_premise.files(warnings), message, top, scam_premise.meant(warnings))


def wrap(sanitizer, files: Iterable[str], code: Optional[str] = None):
    """The sanitizer itself when no document of the answer has signs of a scam, else a Guard around it."""
    files = list(dict.fromkeys(files or []))
    return Guard(sanitizer, files, code) if files else sanitizer


def scrub_answer(text: str, files: Iterable[str], code: Optional[str] = None) -> str:
    """The same for a whole answer."""
    files = list(dict.fromkeys(files or []))
    if not files or not text:
        return text
    g = Guard(_Plain(), files, code)
    return g.feed(text) + g.finish()


class _Plain:
    def feed(self, chunk: str) -> str:
        return chunk

    def finish(self) -> str:
        return ""
