"""A question about an amount or a date of one letter the user does not have here (2.10.1).

Found on the Mac and the iPhone (2.9.2 and 2.10): in a workspace with no documents, "Which amount is due on the invoice
TEST-4711?" was answered with an invented amount eight times out of eight ("$250", "471,10 Euro"), without any notice.
With no document indexed the question ran as a general one: nothing was searched, the prompt had no rule about the
documents, and the "no good source" notice needs search results to be given at all. Now it is answered by rule, in the
question's language and without the model: nothing is guessed, add the letter and ask again. The same when the
workspace has documents but none of them holds the reference the question names (TEST-4711): the search would bring
another letter, and its amount would be taken for this one.

Only a question that asks for an amount, a date or what to pay, about one letter it points at (a reference, or "my
invoice", "meine Rechnung"), counts. A request to write a letter, a question about sending one, a general question
("What is usually on an invoice?") and a long message that may hold the letter itself go to the model as before. The
fourteen languages of the app; the Persian and Arabic words are in locale_data/<code>.json, and Arabic script is
written in escapes here (docs/RULES.md, R2).
"""
import os
import re
from typing import Callable, List, Optional

from app.db import models
from app.services import exact_codes, locale_rules

FSI, PDI = "\u2068", "\u2069"

# letter words, words that ask for an amount or a date, a request to write or send one, and "my"/"this" before the
# letter word ({L}: the letter words). None: no word boundary (scripts without spaces, or with marks \b does not know).
_LATIN = {
    "en": (r"invoices?|bills?|letters?|reminders?|statements?|contracts?|notices?|receipts?|payslips?|polic(?:y|ies)",
           r"how much|amount|total|sum|balance|due|deadline|pay|paid|owe|when|what date|which date|by when|until when",
           r"write|draft|create|make|generate|prepare|compose|template|example|sample|format|stamps?|postage|send|"
           r"sending|post it|mail it",
           r"(?:my|this|that)\s+(?:[\w'-]+\s+){0,2}?(?:{L})"),
    # German compounds: "Stromrechnung", "Steuerbescheid"
    "de": (r"\w*(?:rechnung(?:en)?|briefe?s?|mahnung(?:en)?|bescheide?s?|vertrag(?:e?s)?|vertr[aä]ge|kontoausz[uü]ge?s?|"
           r"quittung(?:en)?|belege?s?|schreibens?|zahlungserinnerung(?:en)?|police)",
           r"wie ?viel|betrag|summe|gesamt|f[aä]llig|frist|zahlen|bezahlen|zahlung|bis wann|wann|welches datum|schulde",
           r"schreib\w*|erstell\w*|entw[iu]rf\w*|formulier\w*|vorlage|muster|beispiel|briefmarke\w*|porto|versend\w*|"
           r"verschick\w*|schicken",
           r"(?:mein(?:e[mnrs]?)?|diese[mnrs]?)\s+(?:[\w-]+\s+){0,2}?(?:{L})"),
    "fr": (r"factures?|courriers?|lettres?|relances?|avis|contrats?|relev[ée]s?|re[çc]us?|quittances?|fiches? de paie",
           r"combien|montant|total|somme|[ée]ch[ée]ance|[ée]chu|d[ûu]e?|payer|r[ée]gler|quand|date limite|jusqu'[àa] quand",
           r"[ée]cri\w*|r[ée]dig\w*|cr[ée]\w*|mod[èe]le|exemple|envoy\w*|timbres?|affranchi\w*",
           r"(?:ma|mon|mes|cette|ce)\s+(?:[\w'-]+\s+){0,2}?(?:{L})"),
    "es": (r"facturas?|cartas?|recibos?|avisos?|contratos?|extractos?|recordatorios?|requerimientos?|n[óo]minas?",
           r"cu[áa]nto|importe|monto|total|suma|vence|vencimiento|pagar|cu[áa]ndo|fecha l[íi]mite|plazo",
           r"escrib\w*|redact\w*|cre[ae]\w*|plantilla|ejemplo|env[íi]\w*|sellos?|franqueo",
           r"(?:mi|mis|esta|este|esa)\s+(?:[\w'-]+\s+){0,2}?(?:{L})"),
    "it": (r"fatture?|fattura|lettere?|lettera|bollett[ae]|solleciti?|sollecito|avvisi?|avviso|contratti?|contratto|"
           r"estratti?|estratto|ricevut[ae]|buste? paga",
           r"quanto|importo|totale|somma|scadenza|scade|pagare|quando|entro quando|termine",
           r"scriv\w*|redig\w*|cre[ai]\w*|modello|esempio|invi\w*|spedi\w*|francoboll\w*",
           r"(?:mia|mio|mie|miei|questa|questo)\s+(?:[\w'-]+\s+){0,2}?(?:{L})"),
    "pt": (r"faturas?|cartas?|contas?|boletos?|avisos?|contratos?|extratos?|recibos?|lembretes?",
           r"quanto|valor|montante|total|soma|vence|vencimento|pagar|quando|prazo|data limite|at[ée] quando",
           r"escrev\w*|redi[gj]\w*|cri[ae]\w*|modelo|exemplo|envi\w*|selos?|porte",
           r"(?:minha|meu|minhas|meus|esta|este)\s+(?:[\w'-]+\s+){0,2}?(?:{L})"),
    "ru": (r"сч[её]т\w*|квитанци\w*|письм\w*|напоминани\w*|договор\w*|выписк\w*|уведомлени\w*|извещени\w*",
           r"сколько|сумм\w*|итог\w*|срок\w*|когда|до какого|оплат\w*|заплатить|платить|долг\w*",
           r"напиш\w*|состав\w*|созда\w*|шаблон\w*|пример\w*|отправ\w*|марк[аиу]\w*",
           r"(?:мо[йяеёи]\w*|эт[оаиу]\w*)\s+(?:\w+\s+){0,2}?(?:{L})"),
    "id": (r"tagihan|faktur|invoice|surat|kuitansi|struk|kontrak|pemberitahuan|rekening koran|pengingat|slip gaji",
           r"berapa|jumlah|total|nominal|jatuh tempo|bayar|membayar|kapan|batas waktu|tenggat|sampai kapan",
           r"tulis\w*|buat\w*|membuat|susun\w*|contoh|templat\w*|kirim\w*|mengirim|pe?rangko",
           r"(?:{L})(?:\s+\w+){0,2}\s+(?:saya|aku|ini)|(?:{L})ku"),
    "tr": (r"fatura\w*|mektu[bp]\w*|ihtarname\w*|hat[ıi]rlatma\w*|s[öo]zle[şs]me\w*|dekont\w*|ekstre\w*|makbuz\w*|"
           r"bildirim\w*|tebligat\w*",
           r"ne kadar|ka[çc]|tutar\w*|toplam|miktar\w*|son [öo]deme|vade\w*|[öo]de\w*|ne zaman|son tarih",
           r"yaz\w*|olu[şs]tur\w*|haz[ıi]rla\w*|[öo]rnek|[şs]ablon|g[öo]nder\w*|pul|posta [üu]cret\w*",
           r"(?:benim|bu|[şs]u)\s+(?:\w+\s+){0,2}?(?:{L})|(?:fatura|mektub|s[öo]zle[şs]me|ihtarname|ekstre|makbuz)"
           r"(?:m|[ıiuü]m)\w*"),
}
_CJK = {  # no word boundaries; "my" and "this" stand before the letter word, a few characters between
    "hi": ("बिल|चालान|इनवॉइस|पत्र|चिट्ठी|रसीद|अनुबंध|नोटिस|स्टेटमेंट|रिमाइंडर",
           "कितना|कितनी|कितने|राशि|रकम|कुल|देय|भुगतान|कब|अंतिम तारीख|आखिरी तारीख|तारीख",
           "लिख|बनाओ|बनाएं|बनाएँ|बनाइए|तैयार कर|नमूना|टेम्पलेट|भेज|डाक टिकट",
           r"(?:मेरा|मेरी|मेरे|यह|इस)\s+(?:\S+\s+){0,2}?(?:{L})"),
    "zh": ("发票|账单|帐单|信件|来信|通知|合同|对账单|收据|催款单|催缴单|缴费单",
           "多少|金额|总额|合计|到期|截止|付款|支付|缴|什么时候|何时|哪天",
           "写一|起草|拟一|生成|模板|范例|示例|寄|邮票|邮费",
           r"(?:我的|这张|这份|这封|该)\S{0,4}?(?:{L})"),
    "ja": ("請求書|請求|手紙|通知|契約書|明細|領収書|督促状|催告書|納付書|書類",
           "いくら|金額|合計|総額|期限|支払|払う|払わ|いつ|何日",
           "書いて|作成|作って|テンプレート|例文|見本|送る|送り|切手|郵便料金",
           r"(?:私の|わたしの|この|うちの)\S{0,4}?(?:{L})"),
}


def _arabic_script(code: str):
    """The rules of Persian or Arabic from locale_data: no letter of the same script before the letter word."""
    data = locale_rules.DATA.get(code, {}).get("absent_letter") or {}
    if not data:
        return None
    letter = rf"(?<![\u0620-\u064a\u066e-\u06d3])(?:\u0627\u0644)?(?:{data['letter']})"  # the article of Arabic
    own = (rf"(?:{letter})\s?(?:{data['mine_suffix']})(?![\u0620-\u064a\u066e-\u06d3])"
           rf"|(?:{letter})(?:\s+\S+){{0,2}}\s+(?:{data['mine']})(?![\u0620-\u064a\u066e-\u06d3])|(?:{data['this']})\s+(?:{letter})")
    edge = r"(?<![\u0620-\u064a\u066e-\u06d3])(?:{})"
    return letter, edge.format(data["ask"]), edge.format(data["write"]), own


def _rules(code: str):
    if code in ("fa", "ar"):
        return _arabic_script(code)
    if code in _CJK:
        letter, ask, write, own = _CJK[code]
        return letter, ask, write, own.replace("{L}", letter)
    letter, ask, write, own = _LATIN[code]
    return (rf"\b(?:{letter})\b", rf"\b(?:{ask})(?!\w)", rf"\b(?:{write})\b",
            r"\b(?:" + own.replace("{L}", letter) + r")\b")


LANGUAGES = ("en", "de", "fr", "es", "it", "pt", "ru", "hi", "id", "tr", "zh", "ja", "fa", "ar")
_RULES = {code: _rules(code) for code in LANGUAGES}


def _plain(text: str, code: str) -> str:
    """Persian yeh and kaf, Arabic alef without hamza, a space for a zero-width non-joiner."""
    text = text.replace("\u200c", " ")
    if code == "fa":
        return text.replace("\u064a", "\u06cc").replace("\u0643", "\u06a9")
    if code == "ar":
        return re.sub("[\u0623\u0625\u0622]", "\u0627", text).replace("\u0640", "")
    return text


def _one_letter(text: str, code: str, has_code: bool) -> bool:
    rules = _RULES.get(code)
    if not rules:
        return False
    letter, ask, write, own = rules
    low = _plain(text, code).lower()
    if not (re.search(letter, low) and re.search(ask, low)) or re.search(write, low):
        return False
    return has_code or bool(re.search(own, low))


def _told_of(told: str, refs: List[str]) -> bool:
    """A letter or its reference in what the user wrote earlier in this chat."""
    if any(exact_codes.pattern(r).search(exact_codes.plain(told)) for r in refs):
        return True
    return any(_RULES[c] and re.search(_RULES[c][0], _plain(told, c).lower()) for c in LANGUAGES)


def asks_about_one_letter(message: str, told: str = "") -> bool:
    """The question asks for an amount, a date or what to pay of one letter it points at. told: what the user wrote
    earlier in this chat; a letter pasted there, or its reference, is answered from the chat by the model."""
    text = re.sub(r"\s+", " ", message or "").strip()
    if not text or len(text) > 300:
        return False  # a long message may hold the letter itself
    refs = exact_codes.codes(text)
    if told and _told_of(told, refs):
        return False
    return any(_one_letter(text, code, bool(refs)) for code in LANGUAGES)


EMPTY = {
    "en": ("I don't have this letter: there are no documents here yet, so I won't guess an amount or a date. Add it "
           "with “Add a letter or document”, then ask again."),
    "de": ("Dieses Schreiben habe ich nicht: Hier gibt es noch keine Dokumente, deshalb rate ich keinen Betrag und kein "
           "Datum. Fügen Sie es mit „Brief oder Dokument hinzufügen“ hinzu und fragen Sie dann noch einmal."),
    "fr": ("Je n'ai pas ce courrier : il n'y a encore aucun document ici, je ne devine donc ni montant ni date. "
           "Ajoutez-le avec « Ajouter un courrier ou un document », puis posez de nouveau la question."),
    "es": ("No tengo esta carta: aquí aún no hay documentos, así que no adivino importes ni fechas. Añádala con "
           "«Añadir una carta o un documento» y vuelva a preguntar."),
    "it": ("Non ho questa lettera: qui non ci sono ancora documenti, quindi non indovino importi né date. La aggiunga "
           "con «Aggiungi una lettera o un documento» e chieda di nuovo."),
    "pt": ("Não tenho esta carta: ainda não há documentos aqui, por isso não adivinho valores nem datas. Adicione-a "
           "com «Adicionar uma carta ou documento» e pergunte de novo."),
    "ru": ("У меня нет этого письма: здесь пока нет документов, поэтому я не угадываю суммы и даты. Добавьте его "
           "кнопкой «Добавить письмо или документ» и спросите еще раз."),
    "hi": ("यह पत्र मेरे पास नहीं है: यहाँ अभी कोई दस्तावेज़ नहीं है, इसलिए मैं कोई रकम या तारीख़ अंदाज़े से नहीं "
           "बताऊँगा। इसे “पत्र या दस्तावेज़ जोड़ें” से जोड़ें और फिर से पूछें।"),
    "id": ("Saya tidak memiliki surat ini: di sini belum ada dokumen, jadi saya tidak menebak jumlah atau tanggal. "
           "Tambahkan dengan “Tambahkan surat atau dokumen”, lalu tanyakan lagi."),
    "tr": ("Bu mektup bende yok: burada henüz belge yok, bu yüzden tutar ya da tarih tahmin etmiyorum. “Mektup veya "
           "belge ekle” ile ekleyin, sonra yeniden sorun."),
    "zh": "我没有这封信：这里还没有任何文档，所以我不会猜测金额或日期。请用“添加信件或文档”添加后再问一次。",
    "ja": ("この書類は手元にありません。ここにはまだドキュメントがないため、金額や日付を推測しません。"
           "「手紙やドキュメントを追加」で追加してから、もう一度質問してください。"),
    "fa": "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0631\u0627 \u0646\u062f\u0627\u0631\u0645: \u0647\u0646\u0648\u0632 \u0647\u06cc\u0686 \u0633\u0646\u062f\u06cc \u0627\u06cc\u0646\u062c\u0627 \u0646\u06cc\u0633\u062a\u060c \u067e\u0633 \u0647\u06cc\u0686 \u0645\u0628\u0644\u063a \u06cc\u0627 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0631\u0627 \u062d\u062f\u0633 \u0646\u0645\u06cc\u200c\u0632\u0646\u0645. \u0622\u0646 \u0631\u0627 \u0628\u0627 \u00ab\u0627\u0641\u0632\u0648\u062f\u0646 \u0646\u0627\u0645\u0647 \u06cc\u0627 \u0633\u0646\u062f\u00bb \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646\u06cc\u062f \u0648 \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f.",
    "ar": "\u0644\u064a\u0633\u062a \u0644\u062f\u064a\u0651 \u0647\u0630\u0647 \u0627\u0644\u0631\u0633\u0627\u0644\u0629: \u0644\u0627 \u062a\u0648\u062c\u062f \u0645\u0633\u062a\u0646\u062f\u0627\u062a \u0647\u0646\u0627 \u0628\u0639\u062f\u060c \u0644\u0630\u0644\u0643 \u0644\u0646 \u0623\u062e\u0645\u0651\u0646 \u0623\u064a \u0645\u0628\u0644\u063a \u0623\u0648 \u062a\u0627\u0631\u064a\u062e. \u0623\u0636\u0641\u0647\u0627 \u0639\u0628\u0631 \u00ab\u0625\u0636\u0627\u0641\u0629 \u062e\u0637\u0627\u0628 \u0623\u0648 \u0645\u0633\u062a\u0646\u062f\u00bb \u062b\u0645 \u0627\u0633\u0623\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649.",
}

NOT_FOUND = {
    "en": ("None of your documents contains {ref}, so I won't guess an amount or a date. If the letter is not added "
           "yet, add it with “Add a letter or document”, then ask again."),
    "de": ("Keines Ihrer Dokumente enthält {ref}, deshalb rate ich keinen Betrag und kein Datum. Ist das Schreiben "
           "noch nicht hinzugefügt, fügen Sie es mit „Brief oder Dokument hinzufügen“ hinzu und fragen Sie dann noch "
           "einmal."),
    "fr": ("Aucun de vos documents ne contient {ref}, je ne devine donc ni montant ni date. Si le courrier n'est pas "
           "encore ajouté, ajoutez-le avec « Ajouter un courrier ou un document », puis posez de nouveau la question."),
    "es": ("Ninguno de sus documentos contiene {ref}, así que no adivino importes ni fechas. Si la carta aún no está "
           "añadida, añádala con «Añadir una carta o un documento» y vuelva a preguntar."),
    "it": ("Nessuno dei suoi documenti contiene {ref}, quindi non indovino importi né date. Se la lettera non è ancora "
           "stata aggiunta, la aggiunga con «Aggiungi una lettera o un documento» e chieda di nuovo."),
    "pt": ("Nenhum dos seus documentos contém {ref}, por isso não adivinho valores nem datas. Se a carta ainda não foi "
           "adicionada, adicione-a com «Adicionar uma carta ou documento» e pergunte de novo."),
    "ru": ("Ни в одном из ваших документов нет {ref}, поэтому я не угадываю суммы и даты. Если письмо еще не "
           "добавлено, добавьте его кнопкой «Добавить письмо или документ» и спросите еще раз."),
    "hi": ("आपके किसी भी दस्तावेज़ में {ref} नहीं है, इसलिए मैं कोई रकम या तारीख़ अंदाज़े से नहीं बताऊँगा। अगर पत्र अभी "
           "जोड़ा नहीं गया है, तो उसे “पत्र या दस्तावेज़ जोड़ें” से जोड़ें और फिर से पूछें।"),
    "id": ("Tidak ada dokumen Anda yang memuat {ref}, jadi saya tidak menebak jumlah atau tanggal. Jika surat itu belum "
           "ditambahkan, tambahkan dengan “Tambahkan surat atau dokumen”, lalu tanyakan lagi."),
    "tr": ("Belgelerinizin hiçbirinde {ref} yok, bu yüzden tutar ya da tarih tahmin etmiyorum. Mektup henüz "
           "eklenmediyse “Mektup veya belge ekle” ile ekleyin, sonra yeniden sorun."),
    "zh": "您的文档中都没有 {ref}，所以我不会猜测金额或日期。如果这封信还没有添加，请用“添加信件或文档”添加后再问一次。",
    "ja": ("どのドキュメントにも {ref} はないため、金額や日付を推測しません。まだ追加していない場合は、"
           "「手紙やドキュメントを追加」で追加してから、もう一度質問してください。"),
    "fa": "\u0647\u06cc\u0686\u200c\u06a9\u062f\u0627\u0645 \u0627\u0632 \u0627\u0633\u0646\u0627\u062f \u0634\u0645\u0627 {ref} \u0631\u0627 \u0646\u062f\u0627\u0631\u062f\u060c \u067e\u0633 \u0647\u06cc\u0686 \u0645\u0628\u0644\u063a \u06cc\u0627 \u062a\u0627\u0631\u06cc\u062e\u06cc \u0631\u0627 \u062d\u062f\u0633 \u0646\u0645\u06cc\u200c\u0632\u0646\u0645. \u0627\u06af\u0631 \u0646\u0627\u0645\u0647 \u0647\u0646\u0648\u0632 \u0627\u0636\u0627\u0641\u0647 \u0646\u0634\u062f\u0647\u060c \u0622\u0646 \u0631\u0627 \u0628\u0627 \u00ab\u0627\u0641\u0632\u0648\u062f\u0646 \u0646\u0627\u0645\u0647 \u06cc\u0627 \u0633\u0646\u062f\u00bb \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646\u06cc\u062f \u0648 \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f.",
    "ar": "\u0644\u0627 \u064a\u062d\u062a\u0648\u064a \u0623\u064a \u0645\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643 \u0639\u0644\u0649 {ref}\u060c \u0644\u0630\u0644\u0643 \u0644\u0646 \u0623\u062e\u0645\u0651\u0646 \u0623\u064a \u0645\u0628\u0644\u063a \u0623\u0648 \u062a\u0627\u0631\u064a\u062e. \u0625\u0630\u0627 \u0644\u0645 \u062a\u0643\u0646 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0642\u062f \u0623\u064f\u0636\u064a\u0641\u062a \u0628\u0639\u062f\u060c \u0641\u0623\u0636\u0641\u0647\u0627 \u0639\u0628\u0631 \u00ab\u0625\u0636\u0627\u0641\u0629 \u062e\u0637\u0627\u0628 \u0623\u0648 \u0645\u0633\u062a\u0646\u062f\u00bb \u062b\u0645 \u0627\u0633\u0623\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649.",
}


def text(language_code: Optional[str], ref: str = "") -> str:
    """The answer in the language of the question (English for a code without a text): the workspace has no
    documents, or (ref) none of them holds that reference; the reference is isolated, so it keeps its direction."""
    code = (language_code or "").lower().split("-")[0]
    if not ref:
        return EMPTY.get(code, EMPTY["en"])
    return NOT_FOUND.get(code, NOT_FOUND["en"]).replace("{ref}", f"{FSI}{ref}{PDI}")


def _digit_forms(digits: str) -> List[str]:
    """The digits as written in Latin, Persian and Arabic-Indic figures."""
    return list(dict.fromkeys([digits, digits.translate(str.maketrans("0123456789", "\u06f0\u06f1\u06f2\u06f3\u06f4\u06f5\u06f6\u06f7\u06f8\u06f9")),
                               digits.translate(str.maketrans("0123456789", "\u0660\u0661\u0662\u0663\u0664\u0665\u0666\u0667\u0668\u0669"))]))


def in_documents(ref: str, names: List[str], collections: list) -> bool:
    """Is the reference in a file name or in the text of a document (any spelling exact_codes knows)? The pieces with
    its longest run of digits are read; an error counts as found."""
    pattern = exact_codes.pattern(ref)
    if any(pattern.search(exact_codes.plain(os.path.splitext(n or "")[0])) for n in names):
        return True
    digits = max(re.findall(r"\d+", ref), key=len, default="")
    if not digits:
        return True
    for col in collections:
        for form in _digit_forms(digits):
            got = col.get(where_document={"$contains": form}, limit=500, include=["documents"]) or {}
            if any(pattern.search(exact_codes.plain(t or "")) for t in got.get("documents") or []):
                return True
    return False


def missing_reference(message: str, told: str, lookup: Callable[[str], bool]) -> str:
    """The reference the question names when it asks about one letter and no document holds it, else ""."""
    refs = exact_codes.codes(re.sub(r"\s+", " ", message or ""))
    if not refs or not asks_about_one_letter(message, told):
        return ""
    for ref in refs:
        try:
            if lookup(ref):
                return ""
        except Exception:
            return ""  # when it cannot be looked up, it counts as found
    return refs[0]


def answer(ct, rag) -> Optional[str]:
    """For the answer by rule: "" (the workspace has no document at all), the reference no document holds, or None
    (the model answers). Not with web search or the user's own tools on (they may find the letter), not on
    a turn of a tool's result, and not when the user asked not to use the documents."""
    req = ct.req
    if (ct.tool_result_turn or ct.no_documents or getattr(req, "use_web_search", False) or ct.ext_tools
            or getattr(ct, "matched_filepaths", None)):
        return None
    told = ct.told or ""
    if not ct.kb_docs and not ct.db.query(models.Document.id).filter(models.Document.workspace_id == req.workspace_id).first():
        return "" if asks_about_one_letter(req.message, told) else None
    if not ct.docs_available or ct.reading_docs:
        return None  # a letter still being read may hold it

    def lookup(ref: str) -> bool:
        names = [n for (n,) in ct.db.query(models.Document.filename).filter(models.Document.workspace_id == req.workspace_id).all()]
        cols = [rag.get_or_create_collection(req.workspace_id, ct.current_user.id)]
        if req.use_knowledge_base:
            cols.append(rag.get_or_create_kb_collection(ct.current_user.id))
        return in_documents(ref, names + [d.filename for d in ct.kb_docs if getattr(d, "filename", None)], cols)
    ref = missing_reference(req.message, told, lookup)
    return ref or None
