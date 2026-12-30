"""Dates in a document that are no day to act on, whatever words stand around them (#676).

Tablet round of 16 Dec 2026 (everyday kit, workspace with the Chinese and Turkish letters): the overdue list showed the
booking dates of a bank statement (2026-11-01, -03, -05, -10: the first rows of 03_bank_statement_2026-11.txt, whose
lines read "2026-11-01  自动转账 ... 4,200.00") and the day a contract was signed ("İşbu sözleşme 16 Şubat 2026
tarihinde ... imzalanmıştır"), and the payslips' pay dates stood there as well. None of these asks the user to do
anything. Real due dates (pay by, answer by, cancel by, an appointment, a hearing) stay; these do not become deadlines:

* the rows of an account statement: a line that starts with a date and carries an amount, when the document has three
  such lines or more and the line names no deadline; only a row date up to the day the document is read from (the date
  of the letter, else the day it was added): a plan of future instalments is a list of real due dates;
* a booking, value or transaction date by its label ("Buchungstag", "Valuta", "value date", "交易日期", ...);
* the day a document was signed ("signed on", "unterzeichnet am", "imzalanmıştır", "签订于", ...), unless the date is a
  day to sign by ("Bitte unterschrieben bis zum 18.12. zurücksenden");
* in a record without a date of its own (a payslip, a statement: it names a period at the start of a line, "Pay
  period: November 2026"), a past payment or deadline date that no "by" and no due word marks: the day the salary was
  paid, not a bill.

The words of Arabic, Persian, Chinese and Japanese are in locale_data/<code>.json (rules "signed" and "booking_date").
"""
import re
from datetime import date
from typing import Optional, Tuple

from app.services import devanagari
from app.services.locale_rules import RULES, compiled, rule

RULES.setdefault("signed", {}).update({
    "de": r"unterzeichne\w*|unterschrieben|unterschrift\w*|ausgefertigt",
    "en": r"signed|signature\w*|executed on",
    "fr": r"sign[ée]e?s?|signature\w*",
    "es": r"firmad[oa]s?|firmó|firma\w*|suscrit[oa]s?",
    "it": r"firmat[oa]|firmati|firmate|sottoscritt[oa]|firma\w*",
    "pt": r"assinad[oa]s?|assinou|assinatura\w*|firmad[oa]s?",
    "id": r"ditandatangani|menandatangani|penandatanganan|tanda ?tangan\w*|diteken",
    "ru": r"подписа\w*|подпис[ьи]\w*",
    "tr": r"imzala\w*|imza\w*",
})
RULES.setdefault("booking_date", {}).update({
    "de": r"(?<!ab)buchungs(?:tag|datum)|valuta(?:datum)?|wertstellung|umsatztag|belastungsdatum|gutschriftsdatum",
    "en": r"value date|posting date|transaction date|booking date|posted on|date posted",
    "fr": r"date de valeur|date (?:d['’]|de l['’])op[ée]ration|date comptable|valeur",
    "es": r"fecha (?:de )?valor|fecha (?:de (?:la )?)?operaci[óo]n|fecha contable",
    "it": r"data (?:di )?valuta|valuta|data (?:dell['’])?operazione|data contabile",
    "pt": r"data (?:de |do )?(?:valor|lan[çc]amento|movimento|opera[çc][ãa]o|transa[çc][ãa]o)|data cont[áa]bil",
    "id": r"(?:tanggal|tgl\.?) (?:transaksi|pembukuan|posting|valuta|efektif|mutasi)",
    "ru": r"дата (?:валютирования|проводки|проведения|операции|списания|зачисления|транзакции)",
    "tr": r"val[öo]r|i[şs]lem tarihi",
})
RULES.setdefault("contract_term", {}).update({
    # and "if the contract ends before ...": the condition of an early-termination fee ("Se il contratto cessa prima del
    # 31 luglio 2027, ... si applicano i costi")
    "de": r"(?:mindest)?(?:vertrags)?laufzeit|befristet|probezeit|vertragsdauer|(?:wenn|falls|sollte) (?:der|ihr) vertrag|vertrag endet vor|vorzeitige kündigung",
    "en": r"minimum term|contract term|fixed term|initial term|term of (?:the|this) (?:contract|agreement)|"
          r"probation(?:ary)? period|trial period|if (?:the|your|this) (?:contract|agreement)|(?:contract|agreement) ends? before|end (?:the|your) contract early",
    "fr": r"durée d['’]engagement|durée (?:minimale|du contrat)|période d['’]essai|si le contrat|le contrat (?:prend fin|cesse) avant|"
          r"résiliation anticipée",
    "es": r"permanencia|duración (?:mínima|del contrato)|per[íi]odo de prueba|si el contrato|el contrato (?:termina|finaliza) antes|"
          r"baja anticipada",
    "it": r"vincolo|durata (?:minima|del contratto)|periodo di prova|se il contratto|il contratto cessa prima|recesso anticipato",
    "pt": r"fidelidade|fideliza[çc][ãa]o|per[íi]odo m[íi]nimo|prazo (?:m[íi]nimo|do contrato)|vig[êe]ncia do contrato|"
          r"per[íi]odo de (?:experi[êe]ncia|teste)|se o contrato|o contrato (?:terminar|for encerrado) antes|rescis[ãa]o antecipada",
    "id": r"masa (?:kontrak|sewa|percobaan|minimum|berlaku (?:kontrak|perjanjian))|jangka waktu (?:kontrak|perjanjian|sewa|minimum)|periode minimum|"
          r"(?:jika|apabila|bila) (?:kontrak|perjanjian)|(?:kontrak|perjanjian) (?:berakhir|diakhiri) sebelum|pengakhiran (?:lebih )?(?:awal|dini)|diakhiri lebih awal",
    "ru": r"минимальн\w+ срок\w*|срок\w* (?:действия )?договора|испытательн\w+ срок\w*|пробн\w+ период\w*|если договор|"
          r"договор (?:закончится|прекратится|будет расторгнут) до|досрочн\w+ расторжени\w+",
    "tr": r"taahhüt süresi|sözleşme süresi|deneme süresi|sözleşme\w* [^.]{0,30}önce sona er\w*|sona ermesi halinde|erken fesih",
})
# Ukrainian, the words of the tables above and below ("renewal", "refuse_renewal", "recurring", "act_window")
for _name, _words in {
    "signed": r"підписан\w*|підписав\w*|підписала|підписали|підпис(?:у|ом|и|ів)?",
    "booking_date": r"дата (?:валютування|проведення|операції|списання|зарахування|транзакції)",
    "contract_term": r"мінімальн\w+ (?:строк|термін)\w*|(?:строк|термін)\w* (?:дії )?договору|випробувальн\w+ (?:строк|термін)\w*|"
                     r"пробн\w+ період\w*|якщо договір|договір (?:закінчиться|припиниться|буде розірвано) до|достроков\w+ розірванн\w+",
    "renewal": r"продовж\w+|пролонг\w+|поновл\w+",
    "refuse_renewal": r"розірв\w*|відмов\w*|скасу\w*|повідом\w*|не (?:бажаєте|хочете)",
    "recurring": r"кож(?:ен|ного) р(?:ік|оку)|щороку|щорічн\w+",
    "act_window": r"подати|подайте|подач\w+|подання|зареєстр\w+|реєстрац\w+|записатися|запишіться|заявк\w+|заяв\w+",
}.items():
    RULES.setdefault(_name, {})["uk"] = _words
# Hindi: its words end in vowel signs, which \b does not know, so they are added with the edges of devanagari.word()
SIGNED = devanagari.added(compiled("signed"), r"हस्ताक्षर(?:ित)?|दस्तख़त|साइन (?:किया|किए|की)")
TERM = devanagari.added(compiled("contract_term"), r"न्यूनतम अवधि|अनुबंध (?:की )?अवधि|लॉक-?इन(?: अवधि| पीरियड)?|परिवीक्षा अवधि|"
                        r"प्रोबेशन|अगर अनुबंध|यदि अनुबंध|समय से पहले समाप्त")
# the day a contract or policy renews itself ("poliçeniz 1 Ocak 2027 tarihinde yenilenecek", "Your policy renewal on 1
# January 2027"): no task, unless the sentence says to cancel or give notice by it
RULES.setdefault("renewal", {}).update({
    "de": r"verlänger\w*|erneuer\w*|verlängerung", "en": r"renew\w*|auto-?renew\w*|roll(?:s|ed)? over",
    "fr": r"renouvel\w*|reconduction|reconduit\w*", "es": r"renov\w*|prórroga|prorroga\w*",
    "it": r"rinnov\w*|proroga\w*", "pt": r"renova\w*|renov[ae]\w*|prorroga\w*", "id": r"\w*perpanjang\w*|diperbarui|memperbarui|pembaruan", "ru": r"продл\w+|пролонг\w+|возобновл\w+", "tr": r"yenilen\w*|yenileme\w*|uzatıl\w*",
})
RENEWAL = devanagari.added(compiled("renewal"), r"नवीनीकरण|नवीकरण|नवीनीकृत|रिन्यू(?:अल)?|अपने आप (?:आगे )?बढ़")
RULES.setdefault("refuse_renewal", {}).update({  # "If you do not wish to renew, ... notice by 15 December 2026"
    "de": r"kündig\w*|widerspr\w*|widerruf\w*", "en": r"cancel\w*|notice|terminat\w*|do not wish|opt out",
    "fr": r"résili\w*|préavis|annul\w*", "es": r"baja|cancel\w*|preaviso", "it": r"disdett\w*|recesso|annull\w*",
    "pt": r"cancel\w*|rescis\w*|rescind\w*|aviso pr[ée]vio|n[ãa]o (?:deseja|quiser)",
    "id": r"mengakhiri|diakhiri|pengakhiran|berhenti berlangganan|membatalkan|dibatalkan|pembatalan|tidak (?:ingin|mau|berkenan|bermaksud)",
    "ru": r"расторг\w*|расторж\w*|отказ\w*|отмен\w*|уведом\w*|не (?:хотите|желаете)",
    "tr": r"iptal\w*|fesih\w*|cayma\w*",
})
REFUSE = devanagari.added(compiled("refuse_renewal"), r"रद्द|समाप्त कर(?:ना|ने|ें)?|नोटिस|सूचना (?:दें|देनी|देना)|नहीं चाहते")
# tr "1 Ocak 2027 tarihinde yenilenecek" is "on", not "by": a renewal on that day still is no task
# a renewal that charges money ("Your subscription renews on 1 December 2026 for EUR 9.99") is a payment after all
_PRICE = re.compile(r"[€$£¥₺₹]|\b(?:EUR|USD|GBP|CHF|TL|TRY|INR|Rs|IDR)\b|\bRp\.?\s?(?=\d)|\b[Rr]upiah\b|元|円|रुपये|रुपए|रु\.|"
                    r"\u0631\u06cc\u0627\u0644|\u062a\u0648\u0645\u0627\u0646|\u062f\u0631\u0647\u0645|\u0631\u064a\u0627\u0644|\u062c\u0646\u064a\u0647")
_ANY_BY = re.compile("|".join(f"(?:{rule(k)})" for k in ("by_date", "by_date_after")), re.IGNORECASE)
_ON_THE_DAY = re.compile(r"\s*tarih(?:inde|te|li)\s*$", re.IGNORECASE)
# a day that comes back every year ("On 1 April each year your monthly price will rise", "El 1 de abril de cada año"):
# information about the contract, no single day to act
RULES.setdefault("recurring", {}).update({
    "de": r"jedes jahr|jährlich|alljährlich", "en": r"each year|every year|annually|yearly",
    "fr": r"chaque année|tous les ans", "es": r"(?:de )?cada año|todos los años",
    "it": r"(?:di )?ogni anno|tutti gli anni", "pt": r"(?:de )?cada ano|todos os anos|anualmente", "id": r"(?:se)?tiap tahun(?:nya)?|per tahun|tahunan", "ru": r"кажд\w+ год\w*|ежегодн\w+", "tr": r"her yıl\w*",
})
RECURRING = devanagari.added(compiled("recurring"), r"हर साल|हर वर्ष|प्रति ?वर्ष|सालाना|वार्षिक")
# a window to act in ("vom 1. bis 15. Dezember können Sie Einspruch einlegen", "pay between 1 and 10 Dey"): its end is a
# deadline after all; a billing or leave period is not
RULES.setdefault("act_window", {}).update({
    "de": r"anmeld\w*|beantrag\w*|einreich\w*|registrier\w*|bewerb\w*", "en": r"apply|register\w*|submit\w*|enrol\w*",
    "fr": r"inscri\w*|déposer|présenter", "es": r"inscrib\w*|inscripci\w*|solicit\w*|presentar",
    "it": r"iscriv\w*|iscrizion\w*|presentare", "pt": r"inscrev\w*|inscri[çc]\w*|candidat\w*|apresentar",
    "id": r"mendaftar\w*|pendaftaran|didaftarkan|mengajukan|diajukan|pengajuan|melapor\w*|pelaporan",
    "ru": r"подать|подайте|подач\w+|зарегистрир\w+|регистрац\w+|записаться|запишитесь|заявк\w+|заявлени\w+",
    "tr": r"başvur\w*|kayıt\w*",
})
ACT = devanagari.added(re.compile("|".join(f"(?:{rule(k)})" for k in ("act_window", "pay_verb", "objection")), re.IGNORECASE),
                       r"आवेदन|पंजीकरण|रजिस्टर|रजिस्ट्रेशन|जमा कर(?:ें|ना|ने)?|भुगतान कर(?:ें|ना|ने)?|चुका(?:एँ|ना|ने)|आपत्ति")
_PERIOD_WORD = re.compile(rule("period_label"), re.IGNORECASE)


def acts(before: str, sentence: str, m) -> bool:
    """The date ends a window to act in: an act (pay, object, apply, register) stands right around the range, and no
    word of a billing or other period in front of it."""
    near = f"{before[-50:]} {sentence[m.end():m.end() + 40]}"
    return bool(ACT.search(near)) and not _PERIOD_WORD.search(before[-50:])
# the end of a range in Chinese and Japanese: "自2026年3月1日起至2026年8月31日止", "2026年12月2日から2026年12月6日までの5日間"
# (a contract term, a sick note); "...から12月15日までに" is a day to act by and stays
RANGE_END = re.compile(r"\d\s*日\s*(?:起\s*)?(?:至|到|から|より)\s*$")
# Persian and Arabic: "\u0627\u0632 1 \u0641\u0631\u0648\u0631\u062f\u06cc\u0646 \u062a\u0627 29 \u0627\u0633\u0641\u0646\u062f" (from ... to ..., the leave year of a contract), "\u0645\u0646 ... \u0625\u0644\u0649 ..."; a lone "\u062a\u0627" is "by"
RANGE_END_ARABIC = re.compile("(?:^|\\s)(?:\u0627\u0632|\u0645\u0646)\\s+\\d{1,2}\\s*[\u0600-\u06ff\u200c ]{2,24}?(?:\\s+1[34]\\d\\d|\\s+20\\d\\d)?\\s+"
                              "(?:\u062a\u0627|\u0625\u0644\u0649|\u0627\u0644\u0649)\\s*$")
# Hindi: "1 अप्रैल 2026 से 31 मार्च 2027 तक" (from ... to ...); a lone "तक" behind a date is "by"
RANGE_END_HINDI = re.compile(r"(?:\d{1,2}\s+[\u0900-\u0963\u0971-\u097f]{2,12}(?:\s+20\d\d)?|\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\s+से\s*$")
RANGE_BY = re.compile(r"^\s*(?:まで(?:に|には)|前(?![往去来進进行面述列回年])|以前|之前)")
# the header of an e-mail: "差出人：…" / "宛先：…" / "日時：2026年12月6日 6:12", "From: … / To: … / Date: …": its date is
# the day the mail was sent
HEADER_LINE = re.compile(r"^[ \t]*(?:from|to|sent|date|subject|von|an|gesendet|datum|betreff|de|à|envoyé|objet|para|"
                         r"enviado|fecha|asunto|da|inviato|oggetto|data|assunto|от|кому|отправлено|дата|тема|від|надіслано|kimden|kime|tarih|konu|dari|kepada|dikirim|tanggal|perihal|subjek|差出人|宛先|送信日時|日時|件名|"
                         r"发件人|收件人|发送时间|日期|主题|寄件者|收件者|प्रेषक|प्राप्तकर्ता|सेवा में|दिनांक|तारीख़|तारीख|विषय|"
                         "\u0627\u0644\u0645\u0631\u0633\u0644|\u0625\u0644\u0649|\u0627\u0644\u062a\u0627\u0631\u064a\u062e|"
                         "\u0627\u0644\u0645\u0648\u0636\u0648\u0639|\u0641\u0631\u0633\u062a\u0646\u062f\u0647|"
                         "\u06af\u06cc\u0631\u0646\u062f\u0647|\u062a\u0627\u0631\u06cc\u062e|\u0645\u0648\u0636\u0648\u0639)"
                         r"\s*[:：]", re.IGNORECASE)
_SENDER_LINE = re.compile(r"^[ \t]*(?:from|von|de|kimden|dari|pengirim|差出人|发件人|寄件者|प्रेषक|\u0627\u0644\u0645\u0631\u0633\u0644|"
                          r"\u0641\u0631\u0633\u062a\u0646\u062f\u0647)\s*[:：]", re.IGNORECASE)
_HI_BOOKING = devanagari.word(r"(?:लेन-?देन|ट्रांज़ैक्शन|वैल्यू|पोस्टिंग|बुकिंग|एंट्री) (?:की )?(?:तारीख़|तिथि|दिनांक|डेट)")
BOOKING_LABEL = re.compile(rf"(?:{rule('booking_date')}|{_HI_BOOKING})\s*[:：]?\s*$", re.IGNORECASE)
# a period at the start of a line (one word may stand before it): "Pay period: November 2026", "Ekstre dönemi: 01.11.2026 - 30.11.2026", "查询期间："
PERIOD_LINE = re.compile(rf"^[ \t]*(?:[^\W\d_]+[ \t]+)?(?:{rule('period_label')})[^\n:：]{{0,24}}[:：]", re.IGNORECASE | re.MULTILINE)
# an amount of a statement row, with or without a currency: "4,200.00", "17.500,00", "6,840", "150,000,000"
_MONEY = re.compile(r"(?<![\d.,])(?:\d{1,3}(?:[.,'’ ]\d{3})+(?:[.,]\d{1,2})?|\d+[.,]\d{2})(?!\d)")
MIN_ROWS = 3  # rows that make a table of bookings


def statement_rows(text: str, order: str) -> list:
    """[(start, end, date or None)] of the dates that start a row of a statement table: a line that starts with a date
    and carries an amount behind it, and names no deadline. Empty when the text has fewer than MIN_ROWS such rows."""
    from app.services.dates_service import DATE_PATTERNS, DEADLINE_WORDS, _parse
    rows, offset = [], 0
    for line in text.split("\n"):
        lead = len(line) - len(line.lstrip())
        hit = next((m for p in DATE_PATTERNS for m in [p.match(line, lead)] if m), None)
        if hit and _MONEY.search(line, hit.end()) and not DEADLINE_WORDS.search(line):
            rows.append((offset + hit.start(), offset + hit.end(), _parse(hit, order)))
        offset += len(line) + 1
    return rows if len(rows) >= MIN_ROWS else []


def header_dates(text: str) -> list:
    """[(start, end)] of the dates in the header block of an e-mail (the first lines, up to the first empty one, when
    there are at least two header lines and one of them names the sender): the day the mail was sent, nothing to do."""
    from app.services.dates_service import DATE_PATTERNS
    head = text.lstrip("\n").split("\n\n")[0]
    lines = head.split("\n")
    if len(lines) > 8 or sum(bool(HEADER_LINE.match(x)) for x in lines) < 2 or not any(_SENDER_LINE.match(x) for x in lines):
        return []
    at = text.index(head)
    return [(at + m.start(), at + m.end()) for p in DATE_PATTERNS for m in p.finditer(head)]


def records(text: str, reference: date, order: str, written: Optional[str]) -> Tuple[str, Optional[str]]:
    """(text, record day). The text with the booking dates of statement rows up to the reference day and the date of an
    e-mail header blanked out (the same length, so places and lines stay); the record day is the ISO day a past date is measured against in a record
    without a date of its own (it names a period at the start of a line), else None."""
    from app.services.letter_periods import _repair  # a scan: "Péri0de : 0ctobre 2026"
    spans = [(s, e) for s, e, when in statement_rows(text, order) if when and when <= reference] + header_dates(text)
    for start, end in spans:
        text = text[:start] + " " * (end - start) + text[end:]
    return text, (reference.isoformat() if not written and PERIOD_LINE.search(_repair(text)) else None)


def not_to_act(kind: str, when: date, reference: date, record: Optional[str], by, notice, before: str, sentence: str,
               m) -> bool:
    """True for a date found in a letter that asks nothing of the user:
    * the end of a Chinese, Japanese, Persian or Arabic range ("自…起至2026年8月31日止", "…から2026年12月6日までの5日間",
      "from 1 Farvardin to 29 Esfand"), unless the range is a window to act in (acts);
    * the end of a contract term ("Minimum term: 24 months (until 31 July 2027)"), the day a contract renews, a day that
      comes back every year, unless it is the day to give notice or to opt out;
    * the day a document was signed: before the reference day (the letter's date, else the day it was added) even with
      a "by" ("tarihinde" reads as one: "16 Şubat 2026 tarihinde ... imzalanmıştır"; a day to sign by is never in the
      past of the letter that asks for it);
    * without a "by", a booking or value date by its label, or, in a record (record: its day), a past payment or
      deadline date no due word marks.
    by: the date has a "by" or a day of receipt; notice: it is the last day to give notice; before: the words in front
    of the date, with the label on the line above it."""
    from app.services.dates_service import _DUE_BESIDE, OPT_OUT
    after = sentence[m.end():m.end() + 60]
    ranged = (RANGE_END.search(before[-12:]) and not RANGE_BY.match(after)) or RANGE_END_ARABIC.search(before[-48:]) or (
        RANGE_END_HINDI.search(devanagari.digits(before[-32:])))
    if ranged and not acts(before, sentence, m):
        return True
    near = f"{before[-60:]} {after}"
    refused = REFUSE.search(sentence) or OPT_OUT.search(sentence) or any(  # "if you do not want to renew, tell us by",
        not _ON_THE_DAY.fullmatch(x.group(0)) for x in _ANY_BY.finditer(sentence))  # "renew by the next release"
    renews = RENEWAL.search(near) and not refused and not _PRICE.search(sentence)
    if kind in ("deadline", "payment") and not notice and not OPT_OUT.search(near) and (
            renews or RECURRING.search(f"{before[-20:]} {after[:20]}")):
        return True
    if TERM.search(before[-80:]) and not notice and kind in ("deadline", "payment") and not OPT_OUT.search(
            f"{before[-60:]} {after}"):
        return True
    if SIGNED.search(f"{before[-60:]} {after}") and (not (by or notice) or when < reference):
        return True
    if by or notice:
        return False
    if BOOKING_LABEL.search(before[-34:]):
        return True
    return bool(record and kind in ("deadline", "payment") and when.isoformat() < record
                and not _DUE_BESIDE.search(f"{before[-40:]} {sentence[m.end():m.end() + 22]}"))
