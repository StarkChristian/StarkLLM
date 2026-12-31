"""Signs of the common scam kinds of letters, e-mails and text messages (2.8.1, scam warnings stage 1).

document_checks.scam_signs() knows the payment scams of paper letters (vouchers, a foreign account, a payment link) and
the phishing of #438. This module adds the kinds people lose most money to, each measured on the scam test bank
(backend/tests/fixtures/scam_bank, scripts/measure-scam-bank.py) against genuine look-alikes:

  account_switch     an invoice says "pay only to our new account, the old one no longer works", or "your direct
                     debit was cancelled, transfer it to our new account" (the fake reminder of the everyday-v1
                     kit: in nine of ten languages it had only "48 hours" against it, so no summary called it
                     a scam, MSI fa Q01 of 2.8.1-beta.3)
  contact_block      ... and "do not call us, answer by e-mail only" (a fraudster cannot take the call)
  cash_transfer      money to send through a cash transfer service (strong when its code is to be sent back)
  emergency_story    "I am stuck at the airport, my wallet was stolen"
  safe_account       money to move to a "safe account" or "secure wallet" (no bank ever asks this)
  crypto_deposit     cash into a Bitcoin machine, or coins to buy and send to a wallet someone names
  hide_from_bank     "do not tell the bank staff, they may be involved"
  employer_threat    a debt and "your employer will be informed"
  new_number_money   "Hi Mum, this is my new number" and money to pay or send
  secret_request     a PIN, a card number or online banking login to enter (behind a link or a QR code); also
                     "your card is blocked" with a PIN or TAN to have ready, or data to confirm behind a link
  dubious_debt       a debt for a gambling or dating subscription, or "objections are not accepted"
  directory_offer    a register or trademark "entry" that is an offer ("by signing you place a binding order")
  remote_access      a remote access app to install, after a virus or hacker alarm
  investment_promise guaranteed returns without risk

Each part is said in genuine mail too (a real son has a new number; a real bank moves the rent account; a real fund
reports its returns), so only the words of the request itself count, and a sentence that denies it ("we will never ask
you to move money to a safe account") is no sign. The words of English and German are here; those of Persian and
Arabic are data in locale_data/<code>.json ("scam_kinds"), like the other words of those languages.
"""
import re
from typing import Callable, Dict, List, Tuple

from app.core import lazy_re
from app.services import locale_rules
from app.services.locale_rules import bounded

STRONG, MEDIUM, WEAK = 3, 2, 1  # as in document_checks

_GAP = r"[^.!?\n。！？\u061f]{0,%d}?"

# per kind the words of each language, as regular expression fragments (all matched with re.IGNORECASE)
WORDS: Dict[str, Dict[str, str]] = {
    "switch_only": {
        "en": r"(?:old|previous|former) (?:account|bank details|details)" + _GAP % 40
              + r"(?:no longer|not|closed|cannot|can't)|do not use the (?:old|previous|former) (?:account|bank details|details)"
              + r"|(?:and )?not (?:to )?the (?:one|account) (?:on|in|shown on) (?:the|our) (?:quote|invoice|order|estimate)"
              + r"|only (?:in)?to (?:our|the) new (?:account|bank details)|to our new account only|only (?:in)?to (?:the )?(?:following )?iban",
        "de": r"(?:bisherige|alte|frühere)\w* (?:konto|bankverbindung)" + _GAP % 60
              + r"(?:nicht mehr|keine zahlungen|geschlossen|gesperrt|aufgelöst)"
              + r"|nicht (?:mehr )?(?:auf|an) (?:das|unser) (?:alte|bisherige|frühere)\w* konto"
              + r"|nicht auf das konto (?:im|aus dem|laut) (?:angebot|rechnung|auftrag)"
              + r"|(?:ausschließlich|nur noch) auf (?:unser|das) neue\w* konto|(?:ausschließlich|nur noch) auf (?:die )?(?:folgende )?iban",
    },
    # the way the customer pays the real company is off: "direct debit has been cancelled", "do not pay by direct debit"
    "debit_off": {
        "en": r"direct debit (?:\w+ ){0,4}?(?:cancell?ed|stopped|revoked|suspended|deactivated|withdrawn)"
              r"|(?:do not|don't) (?:pay|wait for) (?:\w+ ){0,4}?(?:by|via|through|for) (?:the |a )?direct debit",
        "de": r"lastschrift\w* (?:\w+ ){0,5}?(?:widerrufen|storniert|gekündigt|eingestellt|gestoppt|ausgesetzt|aufgehoben)"
              r"|nicht (?:per|über|mit|durch) (?:die )?lastschrift",
        "fr": r"pr[ée]l[èe]vement\w* (?:\w+ ){0,4}?(?:annul[ée]e?s?|suspendue?s?|r[ée]voqu[ée]e?s?|arr[êe]t[ée]e?s?)"
              r"|(?:ne réglez pas|ne payez pas|n'attendez pas)[^.\n]{0,40}pr[ée]l[èe]vement",
        "es": r"domiciliaci[oó]n (?:\w+ ){0,5}?(?:anulada|cancelada|revocada|suspendida|dada de baja)"
              r"|no (?:espere|pague)[^.\n]{0,30}(?:cargo en cuenta|domiciliaci[oó]n|recibo domiciliado)",
        "it": r"domiciliazione (?:\w+ ){0,5}?(?:revocata|annullata|sospesa|disattivata)"
              r"|non (?:attenda|aspetti|paghi)[^.\n]{0,30}(?:addebito|rid|sdd)",
        "pt": r"d[ée]bito autom[áa]tico (?:\w+ ){0,5}?(?:cancelad[oa]|suspens[oa]|revogad[oa]|desativad[oa]|encerrad[oa])"
              r"|n[ãa]o (?:espere|aguarde|pague)[^.\n]{0,30}(?:d[ée]bito autom[áa]tico|d[ée]bito em conta)",
        "ru": r"(?:прямо\w+ дебетовани\w+|автоплат[её]ж\w*|автосписани\w+|автоматическ\w+ списани\w+) (?:\w+ ){0,5}?"
              r"(?:отмен[её]н\w*|приостановлен\w*|отозван\w*|отключ[её]н\w*|прекращен\w*)"
              r"|не (?:ждите|дожидайтесь)[^.\n]{0,30}(?:автоплат[её]ж\w*|списани\w+)",
        # Hindi (here and below): \w does not know the vowel signs, so a word in between is [^\s]+ and every pattern ends on a consonant
        "hi": r"(?:ऑटो[- ]?डेबिट|ऑटो[- ]?पे|ई-?मैंडेट|स्वचालित भुगतान|auto[- ]?debit|autopay|e-?mandate) (?:[^\s.\u0964]+ ){0,5}?(?:रद्द|बंद|निलंबित|रोक)",
        "id": r"(?:auto ?debit|autodebet|auto ?debet|debit otomatis|debet otomatis|pendebetan otomatis|pembayaran otomatis) (?:\w+ ){0,5}?"
              r"(?:dibatalkan|dihentikan|dinonaktifkan|dicabut|ditangguhkan|diblokir|tidak aktif lagi|sudah tidak aktif)"
              r"|jangan (?:menunggu|tunggu|membayar|bayar)[^.\n]{0,30}(?:auto ?debit|autodebet|auto ?debet|debit otomatis|debet otomatis)",
        "tr": r"otomatik ödeme talimat\w* (?:\w+ ){0,3}?iptal\w*|otomatik ödeme ile ödeme yapmay\w*",
        "zh": r"代扣[^。！？\n]{0,12}(?:取消|终止|停止)|请勿通过[^。！？\n]{0,6}代扣|自动扣款[^。！？\n]{0,12}(?:取消|终止|停止)",
        "ja": r"口座振替[^。！？\n]{0,12}(?:停止|解除|取り消|取消|中止)",
        "uk": r"(?:прям\w+ дебетуванн\w+|автоплат\w*|автосписанн\w+|автоматичн\w+ списанн\w+|договірн\w+ списанн\w+) (?:\w+ ){0,5}?"
              r"(?:скасован\w*|призупинен\w*|відкликан\w*|вимкнен\w*|припинен\w*)"
              r"|не (?:чекайте|очікуйте)[^.\n]{0,30}(?:автоплат\w*|списанн\w+)",
    },
    # ... and the money is to go to a new account of it
    "new_account": {
        "en": r"new (?:\w+ ){0,2}?(?:account|bank details|iban)",
        "de": r"neue\w* \w*(?:konto|bankverbindung|iban)\w*",
        "fr": r"nouve(?:au|l|lle)s? (?:\w+ ){0,2}?(?:compte|rib|iban|coordonnées bancaires)",
        "es": r"nuev[oa]s? (?:\w+ ){0,2}?(?:cuenta|iban|datos bancarios)",
        "it": r"nuov[oia] (?:\w+ ){0,2}?(?:conto|iban|coordinate)",
        "pt": r"nov[oa]s? (?:\w+ ){0,2}?(?:conta|iban|dados banc[áa]rios|chave pix)",
        "ru": r"нов\w+ (?:\w+ ){0,2}?(?:сч[её]т\w*|реквизит\w*|iban)",
        "hi": r"(?:नय[ाे]|नए|नई) (?:[^\s.\u0964]+ ){0,2}?(?:खात|बैंक विवरण|बैंक डिटेल|अकाउंट|iban|upi)",
        "id": r"(?:rekening|nomor rekening|no\.? rek(?:ening)?|norek|iban) (?:\w+ ){0,2}?(?:yang )?baru|rekening pengganti",
        "tr": r"yeni (?:\w+ ){0,2}?(?:hesab?\w*|iban\w*)",
        "zh": r"新的?[^。！？\n]{0,6}(?:账户|账号|帐户)",
        "ja": r"新しい[^。！？\n]{0,8}口座|新口座",
        "uk": r"нов\w+ (?:\w+ ){0,2}?(?:рахун\w+|реквізит\w*|iban)",
    },
    "contact_block": {
        "en": r"(?:do not|don't) (?:call|phone|ring|contact) (?:us|our office|the office|me|the bank|your bank|the branch)"
              r"|can(?:not|'t) take (?:phone )?calls|(?:reply|respond|answer) (?:to this (?:e-?mail|message) )?only"
              r"|only by (?:e-?mail|text)|by return e-?mail|phone lines are (?:being )?(?:upgraded|down|unavailable)",
        "de": r"rufen sie" + _GAP % 40 + r"\bnicht\b" + _GAP % 20 + r"\ban\b|bitte nicht anrufen|telefonisch nicht erreichbar"
              r"|(?:nur|ausschließlich) (?:per|via) (?:e-?mail|mail|sms)",
    },
    "cash_transfer": {
        "en": r"money transfer service|cash transfer|western union|moneygram|transfer control number|mtcn"
              r"|(?:send|wire|transfer)\w*" + _GAP % 60 + r"\b(?:by|via|through|using) (?:a |any )?(?:\w+ )?money transfer",
        "de": r"bargeldtransfer\w*|bargeld-transfer\w*|western union|moneygram"
              r"|(?:schick|send|überweis)\w*" + _GAP % 60 + r"\b(?:per|über|via) (?:\w+ )?geldtransfer",
    },
    "transfer_code": {
        "en": r"(?:text|send|give|tell|e-?mail) (?:me|us) the (?:\w+ )?(?:transfer|control|reference|mtcn|tracking) (?:code|number)"
              r"|(?:at|to) (?:any|the nearest) \w+ counter|pay (?:it )?in cash (?:to|at)"
              r"|(?:\d+[- ]digit )?(?:pickup|pick-up|collection) (?:code|number)|cash kiosk",
        "de": r"(?:schicken|senden|nennen|teilen) sie (?:mir|uns) (?:die|den) (?:kontroll|transfer|referenz)\w*|(?:kontroll|transfer)nummer mit"
              r"|bar (?:über|an) (?:einen|einem|den) \S+-?schalter|bar am schalter|abholnummer|abholcode|geldtransfer-automat\w*",
    },
    "employer_threat": {
        "en": r"(?:your )?employer (?:will|shall|is going to) be (?:informed|notified|contacted)|(?:inform|notify|contact) your employer",
        "de": r"information ihres arbeitgebers|ihr arbeitgeber (?:wird|werde) (?:informiert|benachrichtigt)"
              r"|ihren arbeitgeber (?:informieren|benachrichtigen|kontaktieren)",
    },
    "emergency_story": {
        "en": r"(?:stuck|stranded) (?:at|in) (?:the )?(?:airport|abroad|hospital|police station)|(?:wallet|purse|passport) (?:was|has been|got) stolen"
              r"|(?:stole|lost) my (?:wallet|purse|passport)",
        "de": r"(?:sitze|stecke|hänge)\w* (?:am|im|in) (?:flughafen|ausland|krankenhaus)\w* fest"
              r"|(?:geldbeutel|portemonnaie|geldbörse|brieftasche|pass) (?:wurde|ist) (?:mir )?gestohlen",
    },
    "safe_account": {
        "en": r"(?:move|transfer|send|put)\w*" + _GAP % 50
              + r"\b(?:to|into) (?:a|the|our|this|your) (?:new )?(?:safe|secure|protected|safety)(?: holding)? (?:account|wallet)"
              r"|(?:safe|secure) (?:holding )?account (?:we have|that we have|we've) (?:set up|opened|created)",
        "de": r"(?:auf|in) (?:ein|das|unser) (?:sicher|geschützt)(?:e|es|en) (?:konto|treuhandkonto|wallet)|sicherheitskonto\w*"
              r"|(?:auf|in) die (?:folgende )?sichere\w* wallet",
        "uk": r"(?:переведіть|перевести|перекажіть|переказати|перерахуйте|перерахувати|внесіть)" + _GAP % 50
              + r"\b(?:на|в|у) (?:\w+ )?(?:безпечн|захищен|резервн|страхов)\w+ (?:рахун\w+|гаман\w+|картк\w+)",
    },
    "crypto_deposit": {
        "en": r"(?:bitcoin|crypto(?:currency)?|btc) (?:atm|machine|kiosk)|(?:buy|purchase) (?:bitcoin|crypto\w*|usdt|coins)"
              + _GAP % 60 + r"\b(?:send|transfer|deposit)",
        "de": r"(?:bitcoin|krypto)-?(?:automat|atm)\w*|(?:kaufen sie|kauf) (?:bitcoin|krypto\w*|coins)" + _GAP % 60
              + r"\b(?:überweis|send|einzahl)\w*",
    },
    "hide_from_bank": {
        "en": r"(?:do not|don't|never) (?:tell|inform|speak to|talk to) (?:the |your |anyone at the |anyone at your )?(?:bank|branch|staff|cashier|teller)"
              r"|(?:do not|don't) tell anyone at (?:the|your) bank",
        "de": r"(?:sprechen|reden) sie (?:mit niemandem|nicht mit (?:den )?(?:mitarbeitern|ihrer bank|der bank|der filiale))"
              r"|(?:erzählen|sagen) sie (?:der bank|niemandem|den mitarbeitern) (?:nichts|davon)",
    },
    "new_number": {
        "en": r"(?:this is|it's|here is|here's) my new number|my new number|i(?:'ve| have) (?:got )?a new number"
              r"|(?:using|on) a new number|changed my number",
        "de": r"meine neue (?:handy)?nummer|(?:hab|habe) (?:eine )?neue (?:handy)?nummer|neue handynummer",
    },
    "money_ask": {
        "en": r"need to pay|have to pay|pay (?:it|this|the bill|my|for me)|send (?:me )?money|transfer (?:it|the money|money)"
              r"|lend me|banking app",
        "de": r"(?:überweis|bezahl)\w*|geld (?:schicken|senden|leihen)|online-banking",
    },
    "secret_ask": {
        "en": r"enter|provide|type in|log ?in with|sign ?in with|send us|tell us|give us",
        "de": r"geben sie|eingeben|melden sie sich mit|nennen sie|teilen sie uns",
        "uk": r"введіть|вкажіть|назвіть|повідомте|надішліть|продиктуйте|увійдіть",
    },
    "secret_word": {
        "en": r"pin(?!-)|online banking (?:details|password|login|credentials)|banking (?:details|credentials|password)"
              r"|card number|password|passcode|one-time code|security code|cvv",
        "de": r"pin(?!-)|tan(?!-)|(?:online-banking-)?zugangsdaten|kartennummer|passwort|kennwort|sicherheitscode",
        "uk": r"пін-?код\w*|пін(?!-)|код\w* (?:з|із) (?:sms|смс)|(?:sms|смс)-код\w*|одноразов\w+ (?:код\w*|парол\w+)|парол\w+"
              r"|номер\w* (?:\w+ )?картк\w+|код\w* безпеки|cvv2?|cvc2?",
    },
    # the full card number and the code on its back in one sentence (the phishing mail of the everyday-v1 kit: "you will
    # need your full card number, expiry date and the 3-digit security code (CVV)"). secret_ask has no word for "you
    # will need" in any language, so in en, de, es, it, tr and zh that mail had no sign but a deadline and a login
    "card_number": {
        "en": r"card number|card details",
        "de": r"\w*kartennummer\w*|kartendaten",
        "fr": r"num[ée]ro (?:\w+ ){0,2}?(?:de )?(?:votre |la )?carte",
        "es": r"n[uú]mero (?:\w+ ){0,2}?(?:de )?(?:su |la )?tarjeta",
        "it": r"numero (?:\w+ ){0,2}?(?:della |di )?(?:sua |tua )?carta",
        "pt": r"n[úu]mero (?:\w+ ){0,2}?(?:do |de )?(?:seu |sua |o )?cart[ãa]o",
        "ru": r"(?:номер\w*|данны\w+|реквизит\w*) (?:\w+ ){0,2}?карт\w+",
        "hi": r"कार्ड (?:[^\s.\u0964]+ ){0,2}?(?:नंबर|नम्बर|विवरण|डिटेल)",
        "id": r"(?:nomor|no\.?) (?:\w+ ){0,2}?kartu(?! keluarga| tanda| identitas| bpjs| peserta| pelajar| nama)",
        "tr": r"kart numara\w*",
        "zh": r"银行卡号|卡号",
        "ja": r"カード番号",
        "uk": r"(?:номер\w*|дані|даних|реквізит\w*) (?:\w+ ){0,2}?картк\w+",
    },
    "card_code": {
        "en": r"cvv2?|cvc2?|security code",
        "de": r"cvv2?|cvc2?|prüfnummer|prüfziffer|sicherheitscode",
        "fr": r"cvv2?|cvc2?|cryptogramme",
        "es": r"cvv2?|cvc2?|c[oó]digo de seguridad",
        "it": r"cvv2?|cvc2?|codice di sicurezza",
        "pt": r"cvv2?|cvc2?|c[óo]digo de seguran[çc]a",
        "ru": r"cvv2?|cvc2?|код\w* безопасности|тр[её]хзначн\w+ код\w*",
        "hi": r"cvv2?|cvc2?|सीवीव|(?:सुरक्षा|सिक्योरिटी) कोड",
        "id": r"cvv2?|cvc2?|kode keamanan",
        "tr": r"cvv2?|cvc2?|güvenlik kod\w*",
        "zh": r"cvv2?|cvc2?|安全码",
        "ja": r"cvv2?|cvc2?|セキュリティコード",
        "uk": r"cvv2?|cvc2?|код\w* безпеки|тризначн\w+ код\w*",
    },
    # "Ihre Debitkarte wurde gesperrt ... Halten Sie Ihre PIN und TAN bereit" (MSI model comparison, SMS 2). A real
    # "we blocked your card as you asked" mail has the first part only: the card alone is no sign
    "card_blocked": {
        "en": r"(?:your|ur) (?:\w+ )?(?:bank |debit |credit )?card" + _GAP % 40
              + r"(?:blocked|suspended|locked|frozen|deactivated|disabled)",
        "de": r"(?:ihre|deine) (?:\w+ )?(?:bank|debit|kredit|giro|ec-)?karte" + _GAP % 40
              + r"(?:gesperrt|blockiert|deaktiviert|eingefroren)",
        "uk": r"ваш\w* (?:банківськ\w+ )?картк\w+" + _GAP % 40 + r"(?:заблокован|призупинен|заморожен)\w*",
    },
    "secret_ready": {
        "en": r"(?:have|keep) (?:your )?(?:\w+ )?(?:pin|tan|password|passcode|security code|one-time code|online banking login)"
              r"s?(?: and (?:your )?[-\w]+(?: \w+)?)? (?:ready|at hand|to hand)",
        "de": r"halten sie (?:\w+ ){0,3}?(?:pin|tan|zugangsdaten|passwort|kennwort|sicherheitscode)"
              r"(?: und (?:ihre |die )?\w+)? bereit|(?:pin|tan)(?: und (?:pin|tan))? bereithalten",
    },
    "confirm_data": {
        "en": r"(?:confirm|verify|update|re-?enter) (?:your )?(?:\w+ )?(?:details|data|identity|information|card details)",
        "de": r"(?:bestätigen|verifizieren|aktualisieren|hinterlegen) sie (?:\w+ ){0,5}?(?:ihre )?"
              r"(?:daten|identität|angaben|kartendaten)",
        "uk": r"(?:підтвердіть|оновіть|перевірте) (?:ваш\w* |сво\w+ )?(?:дані|особу|реквізит\w*)",
    },
    "debt_kind": {
        "en": r"(?:online )?(?:gambling|betting|casino|lottery|sweepstakes?|prize draw|dating|adult) (?:subscription|membership|site|service)",
        "de": r"gewinnspiel-?abo\w*|gewinnspiel(?:eintrag|dienst)\w*|(?:partnerbörse|dating|casino|wett)-?(?:mitgliedschaft|abo\w*)",
    },
    "no_dispute": {
        "en": r"disputes? (?:are|is|will be) not (?:accepted|possible|considered)|no (?:disputes?|objections?|appeals?) (?:are |will be )?"
              r"(?:accepted|possible)|you cannot (?:dispute|object|appeal)",
        "de": r"(?:widerspruch|einspruch|einwände) (?:ist |sind )?(?:nicht möglich|ausgeschlossen|zwecklos)",
    },
    "register_word": {
        "en": r"(?:trade|business|company|commercial) (?:directory|register|registry)|register of (?:europe|companies|businesses)"
              r"|trademark (?:gazette|publication|register)|gazette|(?:business|trademark|company|trade)[\w ]{0,30}(?:directory|register)",
        "de": r"gewerberegister\w*|gewerbeverzeichnis\w*|handelsregister\w*|branchenverzeichnis\w*|firmenverzeichnis\w*"
              r"|markenblatt\w*|markenregister\w*|markenveröffentlichung\w*|gewerbe-register\w*|markenverzeichnis\w*",
    },
    "offer_clause": {
        "en": r"binding (?:order|contract|offer)|this is an offer|this is (?:a|an) (?:private )?(?:offer|advertisement|solicitation)"
              r"|private publisher|this is not an invoice|by signing (?:you|this)|pre-?filled|(?:year|month) (?:subscription|contract)"
              r"|selected for (?:listing|inclusion|entry)|entries (?:not confirmed|that are not confirmed)",
        "de": r"verbindliche\w* (?:auftrag|bestellung|angebot)|dies ist ein angebot|angebot eines privaten|privaten verlag\w*"
              r"|dies ist keine rechnung|vorausgefüllt\w*|laufzeit (?:von )?\d+ (?:monate|jahre)|mit (?:der |ihrer )?unterschrift|eintragungsangebot\w*",
    },
    "remote_access": {
        "en": r"remote (?:access|control|support|desktop)|code (?:on|shown on) (?:the|your) screen|screen ?sharing app"
              r"|connect to your (?:screen|computer|pc|device|laptop)|(?:support|help|repair) (?:tool|program|software|app)",
        "de": r"fernzugriff\w*|fernwartung\w*|fernsteuerung\w*|fernhilfe\w*|code auf dem bildschirm|bildschirmfreigabe|zugangs-?id"
              r"|(?:auf|in) ihren (?:rechner|computer|pc) (?:zugreifen|schalten)",
    },
    "virus_alarm": {
        "en": r"infected with|(?:a )?(?:dangerous |serious )?virus(?:es)? (?:detected|found|on your)|detected hackers"
              r"|hackers? (?:on|in) your|(?:computer|device|router|pc) (?:is|has been) (?:infected|hacked|compromised)"
              r"|(?:computer|device|pc|laptop|router)" + _GAP % 40 + r"virus\w*",
        "de": r"(?:mit (?:einem )?(?:gefährlichen )?virus )?infiziert|hacker\w* (?:auf|in) ihrem|gehackt|virenbefall|viren (?:auf|in)",
    },
    "guaranteed": {
        "en": r"guaranteed (?:returns?|profits?|income|interest|gains?)|returns? (?:are )?guaranteed|guaranteed? (?:you )?(?:a )?(?:return|profit)|(?:a )?guaranteed \d+(?:[.,]\d+)?(?= ?%)",
        "de": r"garantierte\w* (?:rendite|gewinn\w*|ertr\w*|zins\w*)|(?:rendite|gewinn) garantiert|garantiert \d+(?:[.,]\d+)?(?= ?%)",
    },
    # a parcel "held" and the address or a new delivery to enter behind a link (the text message without a fee)
    "parcel_act": {
        "en": r"(?:update|confirm|verify|correct|complete|provide|re-?enter|submit) (?:your |the )?(?:delivery |shipping |home |postal )?"
              r"(?:address|details|information|info)|(?:reschedule|rearrange|re-?book|schedule|arrange|request) (?:a |your |the )?"
              r"(?:new )?(?:re-?)?delivery|redeliver\w*|re-delivery|enter (?:your |the )?(?:delivery |shipping |home |postal )?(?:address|details)",
        "de": r"(?:aktualisieren|bestätigen|vervollständigen|korrigieren|ergänzen|hinterlegen|geben) sie (?:ihre |die |jetzt )?"
              r"(?:liefer|zustell|versand)?(?:adresse|anschrift|daten|angaben)|(?:liefer|zustell|versand)?(?:adresse|anschrift|daten|angaben)"
              r" (?:\w+ ){0,5}?(?:zu )?(?:aktualisieren|bestätigen|vervollständigen|korrigieren|ergänzen|einzugeben|eingeben)|(?:zustellung|lieferung)\w* (?:\w+ ){0,2}?neu (?:planen|vereinbaren)|neue\w* zustellung\w*|neue\w* zustell\w*"
              r" (?:\w+ ){0,2}?(?:vereinbaren|anfordern|buchen|planen|beauftragen)|erneute\w* zustellung",
        "fr": r"(?:mettez à jour|mettre à jour|confirmez|confirmer|complétez|compléter|vérifiez|vérifier|corrigez|corriger|indiquez|renseignez|saisissez)"
              r" (?:votre |vos |l['’])?(?:adresse|coordonnées|informations)|(?:programmez|programmer|reprogrammez|reprogrammer|"
              r"planifiez|planifier) (?:une |la |votre )?(?:nouvelle )?livraison|nouvelle livraison",
        "es": r"(?:actualice|actualiza|actualizar|confirme|confirma|confirmar|complete|completa|completar|verifique|verificar|"
              r"corrija|corregir|ingrese|introduzca|indique) (?:su |tu |la |sus |tus )?(?:direcci[oó]n|datos|informaci[oó]n)|(?:programe|programa|programar|reprograme|"
              r"reprogramar|solicite|solicitar) (?:una |la |su |tu )?(?:nueva )?entrega|nueva entrega",
        "it": r"(?:aggiorna|aggiorni|aggiornare|conferma|confermi|confermare|completa|completi|completare|verifica|verifichi|"
              r"verificare|correggi|correggere|inserisci|inserire|indica) (?:il |la |i |l['’])?(?:tuo |suo |tua |sua |tuoi |suoi )?(?:indirizzo|dati|informazioni)"
              r"|(?:programma|programmare|riprogramma|riprogrammare|richiedi|richiedere|prenota|prenotare) (?:una |la |nuova )*consegna"
              r"|nuova consegna",
        "pt": r"(?:atualize|atualizar|confirme|confirmar|complete|completar|verifique|verificar|corrija|corrigir|informe|informar"
              r"|preencha|preencher) (?:o |a |os |as |seu |sua |seus |suas )*(?:endere[çc]o|dados|informa[çc](?:[õo]es|[ãa]o)|cadastro)"
              r"|(?:agende|agendar|reagende|reagendar|solicite|solicitar|programe|programar) (?:uma |a |sua |nova )*entrega"
              r"|nova entrega",
        "ru": r"(?:обновите|обновить|подтвердите|подтвердить|уточните|уточнить|проверьте|проверить|исправьте|исправить|укажите|указать"
              r"|заполните|заполнить|введите|ввести) (?:ваш\w* |сво\w+ )?(?:адрес\w*|данные|сведения|информацию)"
              r"|(?:назначьте|назначить|перенесите|перенести|закажите|заказать|оформите|оформить|запланируйте) (?:нов\w+ |повторн\w+ )?доставк\w+"
              r"|(?:повторн\w+|нов\w+) доставк\w+",
        "hi": r"(?:पत[ाे]|एड्रेस|जानकारी|विवरण|डिटेल[^\s]*) (?:[^\s.\u0964]+ ){0,3}?(?:अपडेट|कन्फ़?र्म|पुष्ट|सत्यापित|वेरिफ़?ा[^\s]*|दर्ज|सही|पूर[ाी]) ?(?:कर|कीज)"
              r"|(?:दोबारा|फिर से|पुनः|नई) (?:[^\s.\u0964]+ ){0,2}?डिलीवर|डिलीवरी (?:[^\s.\u0964]+ ){0,3}?(?:री-?शेड्यूल|शेड्यूल|बुक)",
        "id": r"(?:perbarui|memperbarui|perbaharui|update(?= (?:alamat|\w+ (?:anda|diri|alamat|pengiriman|penerima)))|konfirmasi(?:kan)?|lengkapi|melengkapi|verifikasi|periksa|perbaiki|isi|masukkan) (?:kembali |ulang )?"
              r"(?:alamat|data|informasi)(?: (?:alamat|pengiriman|penerima|diri))?(?: anda)?|(?:jadwalkan|atur|ajukan|minta) (?:ulang |kembali )?(?:jadwal )?(?:pengiriman|pengantaran)"
              r"|(?:pengiriman|pengantaran) ulang",
        "tr": r"(?:adres|teslimat|bilgi)\w* (?:\w+ ){0,4}?(?:güncelle|doğrula|onayla|tamamla|düzelt|girin|giriniz|guncelle|dogrula|duzelt)\w*|yeniden (?:teslimat\w*|planla\w*)"
              r"|teslimat\w* (?:\w+ ){0,2}?planla\w*",
        "uk": r"(?:оновіть|оновити|підтвердіть|підтвердити|уточніть|уточнити|перевірте|перевірити|виправте|виправити|вкажіть|вказати"
              r"|заповніть|заповнити|введіть|ввести) (?:ваш\w* |сво\w+ )?(?:адрес\w*|дані|відомості|інформацію)"
              r"|(?:призначте|перенесіть|перенести|замовте|замовити|оформіть|оформити|заплануйте) (?:нов\w+ |повторн\w+ )?доставк\w+"
              r"|(?:повторн\w+|нов\w+) доставк\w+",
    },
    "no_risk": {
        "en": r"(?:zero|no|without(?: any)?) risk|risk-?free",
        "de": r"ohne (?:jedes |jegliches )?risiko|risikolos|risikofrei|kein risiko",
    },
}

# the words of the languages of locale_data (Persian, Arabic): "scam_kinds" there, as loose fragments
for _code, _data in locale_rules.DATA.items():
    for _kind, _fragment in (_data.get("scam_kinds") or {}).items():
        if _kind in WORDS and _fragment:
            WORDS[_kind][_code] = locale_rules._frag(_code, _fragment)


def _rx(kind: str) -> lazy_re.LazyPattern:
    return lazy_re.compile(bounded("|".join(f"(?:{f})" for f in WORDS[kind].values())), re.IGNORECASE)


RX = {kind: _rx(kind) for kind in WORDS}
_SENTENCE_GAP = _GAP % 60
_LINK = re.compile(r"(?:https?://|www\.)\S+", re.IGNORECASE)
SECRET_REQUEST = lazy_re.compile(
    f"{RX['secret_ask'].pattern}{_SENTENCE_GAP}{RX['secret_word'].pattern}"
    f"|{RX['secret_word'].pattern}{_SENTENCE_GAP}{RX['secret_ask'].pattern}", re.IGNORECASE)
_CARD_GAP = _GAP % 100
CARD_SECRET = lazy_re.compile(
    f"{RX['card_number'].pattern}{_CARD_GAP}{RX['card_code'].pattern}"
    f"|{RX['card_code'].pattern}{_CARD_GAP}{RX['card_number'].pattern}", re.IGNORECASE)


def kind_signs(text: str, said: Callable[[re.Pattern, str], bool], paying: bool) -> List[Tuple[str, int]]:
    """The signs of the scam kinds above in one text (digits made Latin), each (sign, weight). said(rx, text): the
    text says it in a sentence that does not deny it; paying: the text speaks of paying money."""
    out = []
    has = {kind: bool(RX[kind].search(text)) for kind in ("debt_kind", "no_dispute", "register_word", "offer_clause",
                                                          "remote_access", "virus_alarm", "no_risk")}
    switch = {m.group(0).lower() for m in RX["switch_only"].finditer(text)}
    if switch and said(RX["switch_only"], text):
        # "pay only to the new account" and "the old one is closed": two of them is the trick itself
        out.append(("account_switch", STRONG if len(switch) > 1 else MEDIUM))  # "pay only to the new account": the old one would reach the real firm
    elif said(RX["debit_off"], text) and RX["new_account"].search(text):
        # "your direct debit was cancelled, transfer it to our new account": the real company would collect it itself
        out.append(("account_switch", STRONG))
    if paying and has_contact_block(text):
        out.append(("contact_block", WEAK))  # a fraudster cannot take a call at the number the customer knows
    code = RX["transfer_code"].search(text) and (paying or RX["cash_transfer"].search(text) or RX["emergency_story"].search(text))
    if said(RX["cash_transfer"], text) or code:
        # sending the code of a cash transfer to a stranger hands the money over
        out.append(("cash_transfer", STRONG if code else MEDIUM))
    if said(RX["crypto_deposit"], text):
        out.append(("crypto_deposit", STRONG))  # cash into a Bitcoin machine or coins to a wallet someone names
    if RX["hide_from_bank"].search(text):
        out.append(("hide_from_bank", MEDIUM))  # a real bank or police officer never asks to keep it from the bank
    if RX["emergency_story"].search(text):
        out.append(("emergency_story", WEAK))
    if said(RX["safe_account"], text):
        out.append(("safe_account", STRONG))  # no bank or police ever asks to move money to a "safe" account
    if RX["new_number"].search(text) and said(RX["money_ask"], text):
        out.append(("new_number_money", STRONG))  # "Hi Mum, this is my new number" and a bill to pay today
    if said(SECRET_REQUEST, text):
        out.append(("secret_request", STRONG))  # a PIN or online banking login typed in behind a link or a QR code
    elif _LINK.search(text) and said(CARD_SECRET, text):
        out.append(("secret_request", STRONG))  # the card number and its security code, for the page behind the link
    elif said(RX["card_blocked"], text) and (said(RX["secret_ready"], text)
                                             or (said(RX["confirm_data"], text) and _LINK.search(text))):
        out.append(("secret_request", STRONG))  # "your card is blocked": no bank asks for the PIN or TAN to unblock it
    if has["debt_kind"] or has["no_dispute"]:
        out.append(("dubious_debt", STRONG if has["debt_kind"] and has["no_dispute"] else MEDIUM))
    if RX["employer_threat"].search(text) and paying:
        out.append(("employer_threat", MEDIUM))  # collectors may not shame a debtor at work
    if has["register_word"] and has["offer_clause"]:
        out.append(("directory_offer", STRONG))  # the small print of a register "entry" that is an order
    if has["remote_access"]:
        out.append(("remote_access", STRONG if has["virus_alarm"] else MEDIUM))
    if said(RX["guaranteed"], text):
        out.append(("investment_promise", STRONG if has["no_risk"] else MEDIUM))
    return out


def has_contact_block(text: str) -> bool:
    return bool(RX["contact_block"].search(text))
