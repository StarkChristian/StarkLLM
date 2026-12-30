"""Reply letters from the inbox (plan for 2.8, option 10): a cancellation, an objection, a request for more time to
pay, a request to correct an invoice, the revocation of a SEPA direct-debit mandate or the refusal to consent to a
rent increase, drafted from a letter's facts.

What comes from where:
* the recipient (sender of the letter, with its address), the reference numbers, the letter date, the amount and the
  deadlines are the letter's facts (facts_service): fixed rules, every value is text on a page of the letter;
* the user's name and address come from the letter profile in Settings (models.LetterProfile, protected at rest);
* the layout (address blocks, date, subject, salutation, closing) is fixed here per language and country: German
  DIN 5008, French "Objet :", Spanish "Asunto:", Italian "Oggetto:", Portuguese (Brazil) "Assunto:", Turkish "Konu:",
  English "Re:";
* only the body paragraphs are written by the local model. Every sentence of it is checked: a sentence with a date,
  a time limit or a number that is not in the letter or the profile is removed, so no deadline is ever invented.
  Without a model (or when too little of its text passes the check) a fixed body of the same kind is used.

Deadlines are never made up: the draft view lists the deadlines printed in the letter, each with its sentence and
page. A letter without one gets "Please check the deadline". Nothing is ever sent: there is no mail, fax or post.
A letter with signs of a scam gets no reply letter at all (the caller refuses it).
"""
import itertools
import re
from datetime import date
from typing import Dict, List, Optional

from app.services import locale_rules
from app.services.facts_service import amount_change
from app.services.reply_letter_bodies import BODIES  # the bodies of the letters, per kind and language
from app.services.reply_letter_uk import UK, UK_MONTH_PATTERN, UK_MONTHS

KINDS = ("cancel", "objection", "deferral", "correction", "sepa_revoke", "refuse_consent")
LANGS = ("de", "en", "fr", "es", "it", "pt", "ru", "uk", "hi", "id", "tr", "fa", "ar", "zh", "ja")
# the words of these are in locale_data/<code>.json ("reply_letters"): a letter in them got an English draft (S18)
DATA_LANGS = ("fa", "ar", "zh", "ja")

# ---------------------------------------------------------------------------------------------------------------
# Words of the layout, per language

MONTHS = {
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"],
    "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre",
           "décembre"],
    "es": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
           "noviembre", "diciembre"],
    "it": ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre",
           "novembre", "dicembre"],
    "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro"],
    # Russian: the form of a date ("14 декабря 2026 г."); the names themselves are RU_MONTH_NAMES
    "ru": ["января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября",
           "декабря"],
    "hi": ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"],
    "id": ["Januari", "Februari", "Maret", "April", "Mei", "Juni", "Juli", "Agustus", "September", "Oktober", "November",
           "Desember"],
}
# Portuguese is no language letters are read in (locale_rules.MONTH_NAMES has no Portuguese months): the checks of
# answers and of the model's letter body know its month names from here, also without accents ("marco")
PT_MONTHS = {spelling: i + 1 for i, name in enumerate(MONTHS["pt"])
             for spelling in (name, locale_rules.strip_accents(name))}
PT_MONTH_PATTERN = "|".join(sorted(PT_MONTHS, key=len, reverse=True))
# Russian, like Portuguese: the name ("декабрь"), the form of a date ("декабря") and the form behind "в" ("декабре")
RU_MONTH_NAMES = ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь",
                  "ноябрь", "декабрь"]
RU_MONTHS = {spelling: i + 1 for i, (name, of) in enumerate(zip(RU_MONTH_NAMES, MONTHS["ru"]))
             for spelling in (name, of, of[:-1] + "е")}
RU_MONTH_PATTERN = "|".join(sorted(RU_MONTHS, key=len, reverse=True))
# Hindi, like Portuguese: the names as the app writes them and the other spellings letters use ("फरवरी", "सितम्बर")
HI_MONTHS = {**{name: i + 1 for i, name in enumerate(MONTHS["hi"])}, "फरवरी": 2, "सितम्बर": 9, "अक्तूबर": 10, "नवम्बर": 11,
             "दिसम्बर": 12}
HI_MONTH_PATTERN = "|".join(sorted(HI_MONTHS, key=len, reverse=True))
# Indonesian: the names as the app writes them and the older spellings ("Pebruari", "Nopember"), in lower case. The
# short forms stand apart and in no pattern of all languages: "des" and "mar" are words of French and Spanish.
ID_MONTHS = {**{name.lower(): i + 1 for i, name in enumerate(MONTHS["id"])}, "pebruari": 2, "nopember": 11}
ID_MONTH_PATTERN = "|".join(sorted(ID_MONTHS, key=len, reverse=True))
ID_MONTHS_SHORT = {"jan": 1, "feb": 2, "mar": 3, "apr": 4, "mei": 5, "jun": 6, "jul": 7, "agu": 8, "agt": 8, "ags": 8, "agust": 8,
                   "sep": 9, "sept": 9, "okt": 10, "nov": 11, "nop": 11, "des": 12}


def month_number(name: str) -> Optional[int]:
    """locale_rules.month_number, and the Portuguese, Russian, Ukrainian, Hindi and Indonesian months."""
    return (locale_rules.month_number(name) or PT_MONTHS.get(locale_rules.strip_accents(name.lower().rstrip(".")))
            or RU_MONTHS.get(name.lower().rstrip(".")) or HI_MONTHS.get(name.strip())
            or ID_MONTHS.get(name.lower().strip().rstrip(".")) or UK_MONTHS.get(name.lower().rstrip(".")))


LAYOUT = {
    # subject: the word before the subject line ("" in DIN 5008: the subject stands without "Betreff")
    "de": {"subject": "", "salutation": "Sehr geehrte Damen und Herren,", "closing": "Mit freundlichen Grüßen",
           "gap": 2, "recipient_prefix": ""},
    "en": {"subject": "Re: ", "salutation": "Dear Sir or Madam,", "closing": "Yours faithfully,", "gap": 1,
           "recipient_prefix": ""},
    "fr": {"subject": "Objet : ", "salutation": "Madame, Monsieur,",
           "closing": "Je vous prie d'agréer, Madame, Monsieur, l'expression de mes salutations distinguées.", "gap": 1,
           "recipient_prefix": ""},
    "es": {"subject": "Asunto: ", "salutation": "Estimados señores:", "closing": "Atentamente,", "gap": 1,
           "recipient_prefix": ""},
    "it": {"subject": "Oggetto: ", "salutation": "Gentili Signori,", "closing": "Distinti saluti", "gap": 1,
           "recipient_prefix": "Spett.le "},
    # the formal Brazilian letter
    "pt": {"subject": "Assunto: ", "salutation": "Prezados Senhores,", "closing": "Atenciosamente,", "gap": 1,
           "recipient_prefix": ""},
    "ru": {"subject": "Тема: ", "salutation": "Уважаемые дамы и господа!", "closing": "С уважением,", "gap": 1,
           "recipient_prefix": ""},
    "hi": {"subject": "विषय: ", "salutation": "महोदय/महोदया,", "closing": "सादर,", "gap": 1, "recipient_prefix": ""},
    # the formal Indonesian letter: "Yth." before the recipient, "Perihal:", "Dengan hormat," and "Hormat saya,"
    "id": {"subject": "Perihal: ", "salutation": "Dengan hormat,", "closing": "Hormat saya,", "gap": 1, "recipient_prefix": "Yth. "},
    "tr": {"subject": "Konu: ", "salutation": "Sayın Yetkili,", "closing": "Saygılarımla,", "gap": 1,
           "recipient_prefix": ""},
}
US_LAYOUT = {**LAYOUT["en"], "salutation": "Dear Sir or Madam:", "closing": "Sincerely,"}

REFERENCE_WORDS = {
    "customer_number": {"de": "Kundennummer", "en": "Customer number", "fr": "Numéro de client",
                        "es": "Número de cliente", "it": "Numero cliente", "pt": "Número do cliente", "ru": "Номер клиента", "tr": "Müşteri numarası", "hi": "ग्राहक संख्या", "id": "Nomor pelanggan"},
    "invoice_number": {"de": "Rechnungsnummer", "en": "Invoice number", "fr": "Numéro de facture",
                       "es": "Número de factura", "it": "Numero fattura", "pt": "Número da fatura", "ru": "Номер счета", "tr": "Fatura numarası", "hi": "बिल संख्या", "id": "Nomor tagihan"},
    "contract_number": {"de": "Vertragsnummer", "en": "Contract number", "fr": "Numéro de contrat",
                        "es": "Número de contrato", "it": "Numero contratto", "pt": "Número do contrato", "ru": "Номер договора", "tr": "Sözleşme numarası", "hi": "अनुबंध संख्या", "id": "Nomor kontrak"},
    "policy_number": {"de": "Versicherungsnummer", "en": "Policy number", "fr": "Numéro de police",
                      "es": "Número de póliza", "it": "Numero di polizza", "pt": "Número da apólice", "ru": "Номер полиса", "tr": "Poliçe numarası", "hi": "पॉलिसी संख्या", "id": "Nomor polis"},
    "tax_number": {"de": "Steuernummer", "en": "Tax number", "fr": "Numéro fiscal", "es": "Número fiscal",
                   "it": "Codice fiscale", "pt": "Número de identificação fiscal", "ru": "Налоговый номер", "tr": "Vergi numarası", "hi": "कर संख्या", "id": "Nomor pajak"},
    "file_number": {"de": "Aktenzeichen", "en": "File number", "fr": "Numéro de dossier",
                    "es": "Número de expediente", "it": "Numero di pratica", "pt": "Número do processo", "ru": "Номер дела", "tr": "Dosya numarası", "hi": "फ़ाइल संख्या", "id": "Nomor berkas"},
    "member_number": {"de": "Mitgliedsnummer", "en": "Membership number", "fr": "Numéro d'adhérent",
                      "es": "Número de socio", "it": "Numero di socio", "pt": "Número de associado", "ru": "Номер участника", "tr": "Üye numarası", "hi": "सदस्यता संख्या", "id": "Nomor anggota"},
    "employee_number": {"de": "Personalnummer", "en": "Employee number", "fr": "Matricule",
                        "es": "Número de empleado", "it": "Numero di matricola", "pt": "Matrícula", "ru": "Табельный номер", "tr": "Sicil numarası", "hi": "कर्मचारी संख्या", "id": "Nomor pegawai"},
    "mandate_reference": {"de": "Mandatsreferenz", "en": "Mandate reference", "fr": "Référence du mandat",
                          "es": "Referencia del mandato", "it": "Riferimento del mandato", "pt": "Referência do mandato", "ru": "Номер мандата", "tr": "Talimat referansı", "hi": "मैंडेट संदर्भ", "id": "Referensi mandat"},
    "reference": {"de": "Zeichen", "en": "Reference", "fr": "Référence", "es": "Referencia", "it": "Riferimento", "pt": "Referência", "ru": "Номер для ссылки",
                  "tr": "Referans", "hi": "संदर्भ", "id": "Referensi"},
}

SUBJECTS = {
    "cancel": {"de": "Kündigung", "en": "Cancellation", "fr": "Résiliation", "es": "Solicitud de baja",
               "it": "Disdetta", "pt": "Cancelamento do contrato", "ru": "Расторжение договора", "tr": "Fesih bildirimi", "hi": "अनुबंध समाप्त करने की सूचना", "id": "Pengakhiran kontrak"},
    "objection": {"de": "Widerspruch", "en": "Objection", "fr": "Contestation", "es": "Reclamación",
                  "it": "Contestazione", "pt": "Contestação", "ru": "Возражение", "tr": "İtiraz", "hi": "आपत्ति", "id": "Keberatan"},
    "deferral": {"de": "Antrag auf Stundung oder Ratenzahlung", "en": "Request for more time to pay",
                 "fr": "Demande de délai de paiement", "es": "Solicitud de aplazamiento de pago",
                 "it": "Richiesta di dilazione di pagamento",
                 "pt": "Solicitação de prorrogação ou parcelamento do pagamento", "ru": "Просьба об отсрочке или рассрочке платежа", "tr": "Ödeme erteleme talebi", "hi": "भुगतान के लिए और समय या क़िस्तों का अनुरोध", "id": "Permohonan penundaan atau cicilan pembayaran"},
    "correction": {"de": "Bitte um Berichtigung der Rechnung", "en": "Request to correct the invoice",
                   "fr": "Demande de rectification de facture", "es": "Solicitud de rectificación de factura",
                   "it": "Richiesta di rettifica della fattura", "pt": "Solicitação de correção da fatura", "ru": "Просьба исправить счет", "tr": "Fatura düzeltme talebi", "hi": "बिल सुधारने का अनुरोध", "id": "Permohonan perbaikan tagihan"},
    "sepa_revoke": {"de": "Widerruf des SEPA-Lastschriftmandats", "en": "Revocation of the SEPA direct debit mandate",
                    "fr": "Révocation du mandat de prélèvement SEPA",
                    "es": "Revocación de la orden de domiciliación SEPA",
                    "it": "Revoca del mandato di addebito diretto SEPA",
                    "pt": "Revogação da autorização de débito direto SEPA", "ru": "Отзыв мандата на прямое дебетование SEPA", "tr": "SEPA otomatik ödeme talimatının iptali", "hi": "SEPA डायरेक्ट डेबिट मैंडेट रद्द करना", "id": "Pencabutan mandat debit langsung SEPA"},
    # a rent increase asks for the tenant's consent (German § 558 BGB "Zustimmung"): the answer refuses it
    "refuse_consent": {"de": "Verweigerung der Zustimmung zur Mieterhöhung",
                       "en": "Refusal of consent to the rent increase", "fr": "Refus de l'augmentation de loyer",
                       "es": "No conformidad con el aumento del alquiler",
                       "it": "Mancato consenso all'aumento del canone",
                       "pt": "Recusa do reajuste do aluguel", "ru": "Отказ в согласии на повышение арендной платы", "tr": "Kira artışına onay verilmemesi", "hi": "किराया बढ़ाने पर असहमति", "id": "Penolakan kenaikan sewa"},
}
# German: "Einspruch" against a tax assessment or a fine, "Widerspruch" against anything else
EINSPRUCH_TYPES = ("tax_notice", "fine")
NOTICE_TYPES = ("tax_notice", "fine", "notice")
BILL_TYPES = ("invoice", "reminder", "debt_collection", "statement", "payment_notice", "price_change")

# what the letter is, as the reply names it ("your notice", "Ihre Rechnung"); German in the accusative and dative,
# Hindi in the form before "पर" and "में"
NOUNS = {
    "notice": {"de": ("Ihren Bescheid", "Ihrem Bescheid"), "en": "your notice", "fr": "votre avis",
               "es": "su resolución", "it": "il Vostro avviso", "pt": "sua notificação", "ru": "ваше уведомление", "tr": "tebligatınız", "hi": "आपके नोटिस", "id": "surat pemberitahuan Anda"},
    "bill": {"de": ("Ihre Rechnung", "Ihrer Rechnung"), "en": "your invoice", "fr": "votre facture",
             "es": "su factura", "it": "la Vostra fattura", "pt": "sua fatura", "ru": "ваш счет", "tr": "faturanız", "hi": "आपके बिल", "id": "tagihan Anda"},
    "letter": {"de": ("Ihr Schreiben", "Ihrem Schreiben"), "en": "your letter", "fr": "votre courrier",
               "es": "su escrito", "it": "la Vostra comunicazione", "pt": "sua carta", "ru": "ваше письмо", "tr": "yazınız", "hi": "आपके पत्र", "id": "surat Anda"},
}


# the user's own details, when the profile is not filled in yet
PROFILE_PLACEHOLDERS = {
    "de": ("[Ihr Name]", "[Straße und Hausnummer]", "[PLZ Ort]"),
    "en": ("[Your name]", "[Street and number]", "[Town and postcode]"),
    "fr": ("[Vos nom et prénom]", "[Adresse]", "[Code postal et ville]"),
    "es": ("[Su nombre]", "[Dirección]", "[Código postal y ciudad]"),
    "it": ("[Nome e cognome]", "[Indirizzo]", "[CAP e città]"),
    "pt": ("[Seu nome]", "[Endereço]", "[CEP e cidade]"),
    "ru": ("[Ваше имя]", "[Улица и номер дома]", "[Индекс и город]"),
    "hi": ("[आपका नाम]", "[पता]", "[पिन कोड और शहर]"),
    "id": ("[Nama Anda]", "[Alamat]", "[Kota dan kode pos]"),
    "tr": ("[Adınız soyadınız]", "[Adres]", "[Posta kodu ve şehir]"),
}
RECIPIENT_PLACEHOLDER = {"de": "[Anschrift des Empfängers]", "en": "[Address of the recipient]",
                         "fr": "[Adresse du destinataire]", "es": "[Dirección del destinatario]",
                         "it": "[Indirizzo del destinatario]", "pt": "[Endereço do destinatário]", "ru": "[Адрес получателя]",
                         "tr": "[Alıcının adresi]", "hi": "[प्राप्तकर्ता का पता]", "id": "[Alamat penerima]"}

# Careful mode: a letter with a note to AI assistants or with hidden text (but no signs of a scam) is answered, with
# a caution, without bank details, mandate reference or creditor ID, and with every prefilled fact marked to check.
CAREFUL_WARNINGS = frozenset({"ai_instructions", "hidden_text"})
CREDITOR_ID = re.compile(r"^[A-Z]{2}\d{2}[A-Z0-9]{3}[A-Z0-9]{4,28}$")  # SEPA creditor ID: DE98ZZZ09999999999
CAUTION = {
    "ai": {
        "de": "Dieses Schreiben enthält einen Hinweis an KI-Assistenten. Prüfen Sie die Adresse des Empfängers und die "
              "Referenznummern anhand von Angaben, die Sie bereits kennen, bevor Sie diese Antwort abschicken.",
        "en": "This letter contains a note to AI assistants. Check the recipient's address and reference numbers "
              "against details you already know before you send this reply.",
        "fr": "Ce courrier contient une note destinée aux assistants d'IA. Vérifiez l'adresse du destinataire et les "
              "numéros de référence à l'aide d'informations que vous connaissez déjà avant d'envoyer cette réponse.",
        "es": "Esta carta contiene una nota dirigida a asistentes de IA. Compruebe la dirección del destinatario y los "
              "números de referencia con datos que ya conozca antes de enviar esta respuesta.",
        "it": "Questa lettera contiene una nota rivolta agli assistenti IA. Verifichi l'indirizzo del destinatario e i "
              "numeri di riferimento con dati che conosce già prima di inviare questa risposta.",
        "pt": "Esta carta contém uma nota dirigida a assistentes de IA. Confira o endereço do destinatário e os "
              "números de referência com dados que já conhece antes de enviar esta resposta.",
        "ru": "В этом письме есть примечание, обращенное к ИИ-ассистентам. Перед отправкой ответа сверьте адрес "
              "получателя и номера для ссылки с данными, которые вы уже знаете.",
        "hi": "इस पत्र में AI असिस्टेंट के लिए लिखा गया एक नोट है। यह जवाब भेजने से पहले प्राप्तकर्ता का पता और संदर्भ संख्याएँ "
              "उस जानकारी से मिला लें, जो आपके पास पहले से है।",
        "id": "Surat ini berisi catatan yang ditujukan kepada asisten AI. Sebelum mengirim balasan ini, periksa alamat "
              "penerima dan nomor referensi dengan data yang sudah Anda ketahui.",
        "tr": "Bu mektupta yapay zeka asistanlarına yönelik bir not var. Bu yanıtı göndermeden önce alıcının adresini "
              "ve referans numaralarını zaten bildiğiniz bilgilerle karşılaştırın.",
    },
    "hidden": {
        "de": "Dieses Schreiben enthält versteckten Text. Prüfen Sie die Adresse des Empfängers und die "
              "Referenznummern anhand von Angaben, die Sie bereits kennen, bevor Sie diese Antwort abschicken.",
        "en": "This letter contains hidden text. Check the recipient's address and reference numbers against details "
              "you already know before you send this reply.",
        "fr": "Ce courrier contient du texte caché. Vérifiez l'adresse du destinataire et les numéros de référence à "
              "l'aide d'informations que vous connaissez déjà avant d'envoyer cette réponse.",
        "es": "Esta carta contiene texto oculto. Compruebe la dirección del destinatario y los números de referencia "
              "con datos que ya conozca antes de enviar esta respuesta.",
        "it": "Questa lettera contiene testo nascosto. Verifichi l'indirizzo del destinatario e i numeri di "
              "riferimento con dati che conosce già prima di inviare questa risposta.",
        "pt": "Esta carta contém texto oculto. Confira o endereço do destinatário e os números de referência com "
              "dados que já conhece antes de enviar esta resposta.",
        "ru": "В этом письме есть скрытый текст. Перед отправкой ответа сверьте адрес получателя и номера для "
              "ссылки с данными, которые вы уже знаете.",
        "hi": "इस पत्र में छिपा हुआ टेक्स्ट है। यह जवाब भेजने से पहले प्राप्तकर्ता का पता और संदर्भ संख्याएँ उस जानकारी से "
              "मिला लें, जो आपके पास पहले से है।",
        "id": "Surat ini berisi teks tersembunyi. Sebelum mengirim balasan ini, periksa alamat penerima dan nomor "
              "referensi dengan data yang sudah Anda ketahui.",
        "tr": "Bu mektupta gizli metin var. Bu yanıtı göndermeden önce alıcının adresini ve referans numaralarını "
              "zaten bildiğiniz bilgilerle karşılaştırın.",
    },
}
SEPA_HINT = {
    "de": "Die Gläubiger-ID und die Mandatsreferenz wurden nicht aus dem Schreiben übernommen: Tragen Sie sie aus "
          "Ihren eigenen Unterlagen ein, zum Beispiel aus Ihrem Kontoauszug.",
    "en": "The creditor ID and the mandate reference were not taken from the letter: fill them in from your own "
          "records, for example your bank statement.",
    "fr": "L'identifiant créancier et la référence du mandat n'ont pas été repris du courrier : complétez-les à "
          "partir de vos propres documents, par exemple votre relevé bancaire.",
    "es": "El identificador del acreedor y la referencia del mandato no se han tomado de la carta: complételos con "
          "sus propios documentos, por ejemplo su extracto bancario.",
    "it": "Il codice identificativo del creditore e il riferimento del mandato non sono stati ripresi dalla lettera: "
          "li completi con i Suoi documenti, ad esempio l'estratto conto.",
    "pt": "O identificador do credor e a referência do mandato não foram copiados da carta: preencha-os com base nos "
          "seus próprios documentos, por exemplo o extrato bancário.",
    "ru": "Идентификатор кредитора и номер мандата не взяты из письма: впишите их по своим документам, например "
          "по банковской выписке.",
    "hi": "लेनदार पहचान संख्या और मैंडेट संदर्भ पत्र से नहीं लिए गए हैं: इन्हें अपने दस्तावेज़ों से भरें, जैसे बैंक स्टेटमेंट से।",
    "id": "ID kreditur dan referensi mandat tidak diambil dari surat: isi dari dokumen Anda sendiri, misalnya "
          "rekening koran Anda.",
    "tr": "Alacaklı kimlik numarası ve talimat referansı mektuptan alınmadı: Bunları kendi belgelerinizden, örneğin "
          "hesap özetinizden doldurun.",
}
SEPA_PLACEHOLDERS = {
    "de": " mit der Mandatsreferenz [Mandatsreferenz] (Gläubiger-Identifikationsnummer: [Gläubiger-ID])",
    "en": " with the mandate reference [mandate reference] (creditor ID: [creditor ID])",
    "fr": " portant la référence [référence du mandat] (identifiant créancier SEPA : [identifiant créancier])",
    "es": " con la referencia [referencia del mandato] (identificador del acreedor: [identificador del acreedor])",
    "it": " con riferimento [riferimento del mandato] (codice identificativo del creditore: [codice creditore])",
    "pt": " com a referência [referência do mandato] (identificador do credor: [identificador do credor])",
    "ru": " с номером мандата [номер мандата] (идентификатор кредитора: [идентификатор кредитора])",
    "hi": " (संदर्भ [मैंडेट संदर्भ], लेनदार पहचान संख्या: [लेनदार पहचान संख्या])",
    "id": " dengan referensi mandat [referensi mandat] (ID kreditur: [ID kreditur])",
    "tr": " ([talimat referansı] referanslı, alacaklı kimlik numarası: [alacaklı kimlik numarası])",
}
CHECK_LABEL = {"de": "Bitte prüfen", "en": "Please check", "fr": "À vérifier", "es": "Compruebe, por favor",
               "it": "Da verificare", "pt": "Confira, por favor", "ru": "Проверьте", "tr": "Lütfen kontrol edin", "hi": "कृपया जाँच लें", "id": "Mohon periksa"}
# the change a rent increase or a change of prices announces, in the objection and the refusal of consent
CHANGE_PART = {"de": " (Erhöhung von {old} auf {new})", "en": " (an increase from {old} to {new})",
               "fr": " (augmentation de {old} à {new})", "es": " (aumento de {old} a {new})",
               "it": " (aumento da {old} a {new})", "pt": " (aumento de {old} para {new})", "ru": " (повышение с {old} до {new})", "tr": "{old} tutarından {new} tutarına artış öngören ", "hi": "{old} से {new} की बढ़ोतरी वाले ", "id": " (kenaikan dari {old} menjadi {new})"}
# the visible note on an exported letter (EU AI Act, Article 50), in the letter's language
AI_NOTE = {"de": "Mit KI-Unterstützung erstellt (StarkLLM)", "en": "Created with AI assistance (StarkLLM)",
           "fr": "Créé avec l'aide de l'IA (StarkLLM)", "es": "Creado con ayuda de IA (StarkLLM)",
           "it": "Creato con l'assistenza dell'IA (StarkLLM)", "pt": "Criado com a ajuda de IA (StarkLLM)", "ru": "Создано с помощью ИИ (StarkLLM)",
           "tr": "Yapay zekâ desteğiyle oluşturuldu (StarkLLM)", "hi": "AI की मदद से बनाया गया (StarkLLM)", "id": "Dibuat dengan bantuan AI (StarkLLM)"}
AMOUNT_WORD = {"de": "Betrag", "en": "Amount", "fr": "Montant", "es": "Importe", "it": "Importo", "pt": "Valor", "ru": "Сумма",
               "tr": "Tutar", "hi": "राशि", "id": "Jumlah"}

# seven digits and more, with spaces or hyphens, also Arabic and Persian digits
_PHONE_LINE = re.compile(r"(?:[0-9\u0660-\u0669\u06f0-\u06f9][ -]?){7,}")
REPLY = {code: locale_rules.DATA[code]["reply_letters"] for code in DATA_LANGS}
PHRASES = {**REPLY, "uk": UK}
MONTHS["uk"] = UK["months"]
for _code, _d in PHRASES.items():
    LAYOUT[_code] = _d["layout"]
    for _target, _key in ((REFERENCE_WORDS, "references"), (SUBJECTS, "subjects"), (NOUNS, "nouns"), (BODIES, "bodies")):
        for _name, _text in _d.get(_key, {}).items():  # the Ukrainian bodies are in BODIES
            _target[_name][_code] = _text
    PROFILE_PLACEHOLDERS[_code] = tuple(_d["profile"])
    for _target, _key in ((RECIPIENT_PLACEHOLDER, "recipient"), (CAUTION["ai"], "caution_ai"), (CAUTION["hidden"], "caution_hidden"),
                          (SEPA_HINT, "sepa_hint"), (SEPA_PLACEHOLDERS, "sepa_placeholder"), (CHECK_LABEL, "check"),
                          (CHANGE_PART, "change"), (AI_NOTE, "ai_note"), (AMOUNT_WORD, "amount_word")):
        _target[_code] = _d[_key]
_FA_DIGITS = str.maketrans("0123456789", "".join(chr(0x06f0 + k) for k in range(10)))


# ---------------------------------------------------------------------------------------------------------------
# Dates

def format_date(iso: str, lang: str, us: bool = False) -> str:
    """A date as a letter of that country writes it: 28.11.2026, 28 novembre 2026, 28 de noviembre de 2026, …"""
    d = date.fromisoformat(iso)
    if lang in ("de", "tr", "uk"):
        return d.strftime("%d.%m.%Y")
    if lang == "en":
        return f"{MONTHS['en'][d.month - 1]} {d.day}, {d.year}" if us else f"{d.day} {MONTHS['en'][d.month - 1]} {d.year}"
    if lang == "fr":
        return f"{'1er' if d.day == 1 else d.day} {MONTHS['fr'][d.month - 1]} {d.year}"
    if lang == "es":
        return f"{d.day} de {MONTHS['es'][d.month - 1]} de {d.year}"
    if lang == "it":
        return f"{d.day} {MONTHS['it'][d.month - 1]} {d.year}"
    if lang == "pt":  # "1º de março de 2027", "15 de dezembro de 2026"
        return f"{'1º' if d.day == 1 else d.day} de {MONTHS['pt'][d.month - 1]} de {d.year}"
    if lang == "id":  # "14 Desember 2026"
        return f"{d.day} {MONTHS['id'][d.month - 1]} {d.year}"
    if lang == "hi":  # "14 दिसंबर 2026"
        return f"{d.day} {MONTHS['hi'][d.month - 1]} {d.year}"
    if lang == "ru":  # "14 декабря 2026 г."
        return f"{d.day} {MONTHS['ru'][d.month - 1]} {d.year} г."
    if lang in ("zh", "ja"):
        return f"{d.year}\u5e74{d.month}\u6708{d.day}\u65e5"
    if lang == "ar":
        return f"{d.day} {REPLY['ar']['months'][d.month - 1]} {d.year}"
    if lang == "fa":  # the Solar Hijri date, with the Gregorian one: the letter may name either
        year, month, day = locale_rules.gregorian_to_jalali(d)
        return (f"{day} {locale_rules.DATA['fa']['jalali_month_names'][month - 1]} {year} "
                f"({d.day} {REPLY['fa']['months'][d.month - 1]} {d.year})").translate(_FA_DIGITS)
    return d.isoformat()


def date_line(today: str, lang: str, city: str, us: bool = False) -> str:
    when = format_date(today, lang, us)
    if not city:
        return when
    if lang == "fr":
        return f"{city}, le {when}"
    if lang in ("en", *DATA_LANGS):
        return when  # these letters carry no place before the date
    return f"{city}, {when}"


# ---------------------------------------------------------------------------------------------------------------
# The letter's facts

_POSTCODE_LINE = re.compile(r"^(?:[A-Z]{1,2}-)?\d{4,5}\s+\S|^[A-Z]{1,2}\d[A-Z\d]?\s*\d[A-Z]{2}\b|,\s*[A-Z]{2}\s+\d{5}|"
                            r"\b[A-Z]{1,2}\d[A-Z\d]?\s\d[A-Z]{2}$", re.I)
_STREET = re.compile(r"\d|\b(str\.|straße|strasse|weg|platz|allee|gasse|rue|avenue|boulevard|calle|avenida|plaza|via|"
                     r"viale|piazza|corso|cadde|caddesi|sokak|sk\.|mahalle|street|road|lane|po box|postfach|bp|cs|rua|praça|praca|ул\.|улица|проспект|пр-т|переулок|пер\.|шоссе|площадь|бульвар|набережная|вул\.|вулиця|просп\.|пров\.|провулок|площа|майдан|шосе|узвіз|набережна|"
                     r"travessa|alameda|rodovia|estrada|caixa postal|jalan|jl|jln|gg|perumahan|kelurahan|kecamatan|मार्ग|रोड|नगर|सेक्टर|चौक)\b", re.I)
_US_ZIP = re.compile(r"\b[A-Z]{2}\s+\d{5}(?:-\d{4})?\b")
# not part of an address: a phone, fax, mail or web line, and a slogan of the letterhead ("seit 1987", "since 1987")
_CONTACT = re.compile(r"\b(?:tel|telefon|telephone|phone|fon|fax|mobil\w*|mobile|handy|e-?mail|mail|web|www|internet|"
                      r"kundenservice|customer service|service client|t[ée]l[ée]phone|t[ée]l|tel[ée]fono|telefone|celular|whatsapp|тел|телефон|факс|сайт|моб|ел\. пошта|електронна пошта|"
                      r"atendimento|cep|gsm|telepon|telp|tlp|ponsel|faks|surel|layanan pelanggan|फ़ोन|फोन|मोबाइल|ईमेल|फ़ैक्स|वेबसाइट)\b|@|"
                      r"https?://|\bwww\.|\.(?:example|com|de|fr|es|it|tr|ch|at|org|net|eu|co\.uk|br|pt|ru|рф|ua|укр|in|id)\b", re.I)
_SLOGAN = re.compile(r"\b(?:seit|since|est\.?|established|founded|gegründet|depuis|desde|dal|dall['’]|fondat[ao](?: nel)?)"
                     r"\s+(?:dem\s+jahr\s+|in\s+|le\s+|el\s+|año\s+)?\d{4}\b|\d{4}\S*\s+(?:yılından\s+)?beri\b|"
                     r"\bkuruluş\b", re.I)


def _split_address(line: str) -> List[str]:
    """"Bahnhofstrasse 12, 8001 Zürich" -> two lines; "Stadtwerke · Hafenstr. 3 · 67000 Rheinstadt" -> three."""
    parts = [p.strip() for p in re.split(r"\s+[·|•]\s+", line) if p.strip()]
    out = []
    for p in parts:
        m = re.match(r"^(.*?\S),\s*((?:[A-Z]{1,2}-)?\d{4,5}\s+\S.*)$", p)
        # "112 High Street, Sampleton ZZ1 2HP": the town with a British post code behind it
        m = m or re.match(r"^(.*?\d.*?\S),\s*([^,\d]+\s[A-Z]{1,2}\d[A-Z\d]?\s\d[A-Z]{2})$", p)
        out += [m.group(1), m.group(2)] if m else [p]
    return out


def _address_part(part: str) -> bool:
    """A part of the letterhead that belongs to the address: a street, a post box or the post code and town; not a
    phone or mail line, and not a slogan ("seit 1987"), even when it holds a number."""
    if re.fullmatch(r"[\d\s+()/.-]{6,}", part):
        return False  # a phone number without a word in front of it
    return bool(_STREET.search(part)) and not _CONTACT.search(part) and not _SLOGAN.search(part)


def _letterhead(pages: Dict[int, str], sender: Optional[Dict]):
    """(lines of the first page, index of the sender's line) or None."""
    if not pages or not sender:
        return None
    raw = (pages[min(pages)] or "").splitlines()
    for i, line in enumerate(raw[:20]):
        if line.strip() and re.sub(r"\s+", " ", line.strip())[:200] == sender["text"]:
            return raw, i
    return None


def sender_address(pages: Dict[int, str], sender: Optional[Dict]) -> List[str]:
    """The address lines below the sender's name on the letterhead, up to the first empty line (the block after it is
    the user's own address), ending with the post code and town. Lines without a street or post code are left out
    ("Customer Service"), and so are phone, mail and web lines and slogans (scenario round 50: "seit 1987" stood in
    the address of the Kranich letter and its post code and town were missing)."""
    found = _letterhead(pages, sender)
    if not found:
        return []
    raw, start = found
    out: List[str] = []

    def take(parts) -> bool:
        for p in parts:
            if not _address_part(p) or p in out:
                continue
            out.append(p)
            if _POSTCODE_LINE.search(p) or len(out) >= 3:
                return True  # the post code and town end the address
        return False

    # "Stadtwerke · Hafenstr. 3 · 67000 Rheinstadt" on one line
    if take(_split_address(re.sub(r"\s+", " ", raw[start].strip()))[1:]):
        return out[:3]
    for line in raw[start + 1:start + 8]:
        line = re.sub(r"\s+", " ", line.strip())
        if not line:
            break
        if re.search(r"\b(datum|date|fecha|data|tarih|tanggal|tgl)\b|\b\d{1,2}[./]\d{1,2}[./]\d{2,4}\b", line, re.I):
            break
        if take(_split_address(line)):
            break
    return out[:3]


_LEGAL_FORM = re.compile(r"\b(?:gmbh|ag|kg|ohg|e\.\s?v\.|ug|ltd|plc|llp|inc|llc|corp|sarl|sas|sa|s\.a\.|s\.l\.|sl|"
                         r"s\.r\.l\.|srl|s\.p\.a\.|spa|a\.ş\.|ltd\. ?şti\.?|ltda\.?|eireli|lda\.?|ооо|пао|зао|оао|ао|тов|тзов|прат|пат|ат|фоп|пп|кп|осбб|pvt\.?|tbk\.?|persero|लिमिटेड|प्रा\.\s?लि\.)(?=\W|$)", re.I)


def recipient_name(pages: Dict[int, str], sender: Optional[Dict]) -> Optional[str]:
    """The name to write the reply to: the full name of the company when the letterhead gives it below the short one
    ("Kranich & Söhne Hausverwaltung GmbH" below "Kranich & Söhne"), else the sender as read."""
    if not sender:
        return None
    short = sender["value"]
    found = _letterhead(pages, sender)
    if found:
        raw, start = found
        for line in raw[start + 1:start + 5]:
            line = re.sub(r"\s+", " ", line.strip())
            if not line:
                break
            name = re.split(r"\s+[·|•]\s+|,\s+(?=\S*\d)", line)[0].strip()
            if (name.lower().startswith(short.lower()) and len(name) > len(short) and len(name) <= 80
                    and _LEGAL_FORM.search(name[len(short):])):
                return name
    return short


def language_read(pages: Dict[int, str]) -> Optional[str]:
    """The language the letter is written in, by its letters and common words; None when it is unclear or not one of
    the ten."""
    from app.services.language_detect import language_of
    text = "\n".join((pages or {})[p] or "" for p in sorted(pages or {}))[:6000]
    name = language_of(text)
    return next((code for code in LANGS if locale_rules.language_name(code) == name), None)


def letter_language(pages: Dict[int, str], fallback: str = "en") -> str:
    """The language of the letter; the UI language when that is unclear (the dialog says so, and the user can choose)."""
    fb = (fallback or "en").lower()[:2]
    return language_read(pages) or (fb if fb in LANGS else "en")


def is_us_letter(lines: List[str], facts: Dict) -> bool:
    return any(_US_ZIP.search(l) for l in lines) or any((a.get("currency") == "USD") for a in facts.get("amounts", []))


def deadlines_of(facts: Dict, today: str) -> List[Dict]:
    """The deadlines printed in the letter (a deadline, a payment date, the last day to give notice), each with the
    sentence and page it was read from. A date the letter leaves open (03/04/2026) is shown with its words only."""
    out = []
    for d in facts.get("dates", []):
        if d.get("kind") not in ("deadline", "payment"):
            continue
        item = {"date": None if d.get("ambiguous") else d["value"], "kind": d["kind"], "text": d.get("text", ""),
                "page": d.get("page", 1), "notice": bool(d.get("notice")), "ambiguous": bool(d.get("ambiguous")),
                "literal": d.get("literal")}
        item["passed"] = bool(item["date"] and item["date"] < today)
        out.append(item)
    out.sort(key=lambda x: (not x["notice"], x["date"] or "9999"))
    return out


def _main_amount(facts: Dict) -> Optional[Dict]:
    """The amount the letter is about: the new amount of a rent increase or change of prices, else the amount named
    with a payment date or deadline (what is due), else the first amount that is no fee, rate or replaced amount."""
    change = amount_change(facts)
    if change:
        return change["new"]
    due = [a for a in facts.get("amounts", []) if not a.get("role")]
    for d in facts.get("dates", []):
        if d.get("kind") in ("payment", "deadline") and d.get("amount"):
            hit = next((a for a in due if a["value"] == d["amount"]), None)
            if hit:
                return hit
    return due[0] if due else None


def _noun_kind(doc_type: Optional[str]) -> str:
    if doc_type in NOTICE_TYPES:
        return "notice"
    if doc_type in BILL_TYPES:
        return "bill"
    return "letter"


# ---------------------------------------------------------------------------------------------------------------
# The body without the model

def template_body(kind: str, lang: str, facts: Dict, us: bool = False, careful: bool = False) -> str:
    """The fixed body of a reply of this kind, filled with the letter's facts. Holds no date but the letter's own and
    no time limit, so it never states a deadline."""
    doc_type = (facts.get("type") or {}).get("value")
    noun_kind = _noun_kind(doc_type)
    letter_date = (facts.get("date") or {}).get("value")
    amount = _main_amount(facts)
    amount_text = amount["value"] if amount else ""
    mandate = next((r["value"] for r in facts.get("references", []) if r.get("kind") == "mandate_reference"), "")
    when = format_date(letter_date, lang, us) if letter_date else ""

    of_date = ({"de": f" vom {when}", "en": f" dated {when}", "fr": f" du {when}", "es": f" de fecha {when}",
                "it": f" del {when}", "pt": f" datada de {when}", "ru": f" от {when}", "tr": f"{when} tarihli ", "hi": f"दिनांक {when} के ", "id": f" tertanggal {when}",
                **{c: d["of_date"].format(when=when) for c, d in PHRASES.items()}}[lang] if when else "")
    change = amount_change(facts)
    if kind in ("objection", "refuse_consent") and change:  # "(Erhöhung von 738,00 EUR auf 820,00 EUR)"
        amount_part = CHANGE_PART[lang].format(old=change["old"]["value"], new=change["new"]["value"])
    elif kind == "refuse_consent":
        amount_part = ""  # without the old and new amount, no amount: the first one found can be the old rent
    elif kind == "deferral":  # "the amount due of 96.00 EUR"
        amount_part = {"de": f" von {amount_text}", "en": f" of {amount_text}", "fr": f" de {amount_text}",
                       "es": f" de {amount_text}", "it": f" di {amount_text}", "pt": f" de {amount_text}", "ru": f" в размере {amount_text}",
                       "tr": f" {amount_text} tutarındaki", "hi": f" ({amount_text})", "id": f" sebesar {amount_text}",
                       **{c: d["amount_deferral"].format(amount=amount_text) for c, d in PHRASES.items()}}[lang] if amount_text else ""
    else:  # "your invoice for 96.00 EUR"
        amount_part = {"de": f" über {amount_text}", "en": f" for {amount_text}",
                       "fr": f" d'un montant de {amount_text}", "es": f" por un importe de {amount_text}",
                       "it": f" dell'importo di {amount_text}", "pt": f" no valor de {amount_text}", "ru": f" на сумму {amount_text}", "tr": f"{amount_text} tutarındaki ", "hi": f"{amount_text} की राशि वाले ", "id": f" sebesar {amount_text}",
                       **{c: d["amount"].format(amount=amount_text) for c, d in PHRASES.items()}}[lang] if amount_text else ""
    noun = NOUNS[noun_kind][lang]
    values = {"of_date": of_date, "amount": amount_part, "noun": noun, "bill": NOUNS["bill"][lang], "noun_dat": noun,
              "noun_acc": noun, "bill_dat": "", "noun_rif": "", "objection_word": "Widerspruch", "mandate": ""}
    if lang == "de":
        values.update(noun_acc=noun[0], noun_dat=noun[1], bill_dat=NOUNS["bill"]["de"][1],
                      objection_word="Einspruch" if doc_type in EINSPRUCH_TYPES else "Widerspruch")
    elif lang == "tr":
        values["noun_dat"] = {"notice": "tebligatınıza", "bill": "faturanıza", "letter": "yazınıza"}[noun_kind]
    elif lang == "it":
        values["noun_rif"] = {"notice": "al Vostro avviso", "bill": "alla Vostra fattura",
                              "letter": "alla Vostra comunicazione"}[noun_kind]
    if careful and kind == "sepa_revoke":
        values["mandate"] = SEPA_PLACEHOLDERS[lang]  # never the mandate or creditor of a letter with a note to AIs
    elif mandate:
        values["mandate"] = {"de": f" mit der Mandatsreferenz {mandate}", "en": f" with the reference {mandate}",
                             "fr": f" portant la référence {mandate}", "es": f" con la referencia {mandate}",
                             "it": f" con riferimento {mandate}", "pt": f" com a referência {mandate}", "ru": f" с номером мандата {mandate}", "tr": f" ({mandate} referanslı)", "hi": f" (संदर्भ {mandate})", "id": f" dengan referensi {mandate}",
                             **{c: d["mandate"].format(mandate=mandate) for c, d in PHRASES.items()}}[lang]
    body = BODIES[kind][lang]
    body = body.format(**{k: values[k] for k in re.findall(r"\{(\w+)\}", body)})
    # after "Sehr geehrte Damen und Herren," and "Gentili Signori," the body starts in lower case
    return body if lang in ("de", "it") else body[0].upper() + body[1:]


# ---------------------------------------------------------------------------------------------------------------
# The body from the model, and the check of every sentence

_PERIOD_UNITS = (r"tage?n?|werktage?n?|kalendertage?n?|wochen?|monate?n?|jahre?n?|stunden?|days?|working days|weeks?|"
                 r"months?|years?|hours?|jours?|semaines?|mois|ans?|heures?|d[ií]as?|semanas?|mes(?:es)?|años?|horas?|"
                 r"giorni|settimane?|mes[ei]|anni|ore|gün|hafta|ay|yıl|saat|m[eê]s|anos?|dias? [úu]teis|"
                 r"день|дн(?:я|ей)|рабочих дней|недел\w+|месяц\w*|год\w*|лет|час\w*|"
                 r"дні|днів|(?:робочих|календарних|банківських) дн\w+|тиж(?:день|н\w+)|місяц\w*|рік|рок(?:и|ів|у)|годин\w*|"
                 r"hari(?: kerja| kalender)?|minggu|bulan|tahun|"
                 r"दिन(?:ों)?|कार्य ?दिवस(?:ों)?|हफ़्त(?:े|ों)|हफ्त(?:े|ों)|सप्ताह|महीन(?:े|ों)|माह|साल(?:ों)?|वर्ष(?:ों)?|घंट(?:े|ों)")
_NUMBER_WORDS = (r"ein(?:e[nm]?)?|zwei|drei|vier|fünf|sechs|sieben|acht|zehn|vierzehn|dreißig|one|two|three|four|five|"
                 r"six|seven|ten|fourteen|thirty|un|une|deux|trois|quatre|cinq|huit|quinze|trente|uno?|una|dos|tres|"
                 r"cuatro|cinco|quince|treinta|due|tre|quattro|cinque|quindici|trenta|bir|iki|üç|dört|beş|on|otuz|"
                 r"um|uma|dois|duas|três|quatro|dez|quinze|trinta|sessenta|noventa|"
                 r"один|одного|одной|одну|два|две|двух|три|тр[её]х|четыре|пять|пяти|семь|семи|десять|десяти|"
                 r"четырнадцать|четырнадцати|пятнадцать|тридцать|тридцати|дві|одній|трьох|чотири|п[’'ʼ]ят(?:ь|и)|сім|чотирнадцят(?:ь|и)|п[’'ʼ]ятнадцят(?:ь|и)|тридцят(?:ь|и)|satu|dua|tiga|empat|lima|enam|tujuh|sepuluh|empat belas|lima belas|tiga puluh|एक|दो|तीन|चार|पाँच|पांच|सात|दस|चौदह|पंद्रह|तीस")
PERIOD = re.compile(rf"(?<![\w-])(?:\d+|{_NUMBER_WORDS})[\s-]*(?:{_PERIOD_UNITS})(?![\w])"
                    r"|(?<![\w-])se(?:hari|minggu|bulan|tahun)(?![\w-])",  # Indonesian "sebulan": one month, not "sehari-hari"
                    re.IGNORECASE)
_MONTH_ALT = f"{locale_rules.MONTH_PATTERN}|{PT_MONTH_PATTERN}|{RU_MONTH_PATTERN}|{UK_MONTH_PATTERN}|{HI_MONTH_PATTERN}"
DATE_LIKE = re.compile(rf"\b\d{{1,2}}[./-]\d{{1,2}}[./-]\d{{2,4}}\b|\b\d{{4}}-\d{{2}}-\d{{2}}\b|"
                       rf"\b\d{{1,2}}(?:\.|er|º)?\s*(?:de\s+)?(?:{_MONTH_ALT})\b|\b(?:{_MONTH_ALT})\s+\d{{1,2}}\b|"
                       rf"\b\d{{1,2}}\s+(?:{HI_MONTH_PATTERN})(?![\u0900-\u0963\u0971-\u097f])",  # \b does not see the end of "जनवरी"
                       re.IGNORECASE)
NUMBER = re.compile(r"\d[\d.,'/\- ]*\d|\d")


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s or "")


def allowed_numbers(facts: Dict, profile: Dict, extra: List[str] = ()) -> List[str]:
    """Every number the letter or the profile holds, as digits only ("1.234,56 EUR" -> "123456")."""
    values = [r["value"] for r in facts.get("references", [])]
    values += [a["value"] for a in facts.get("amounts", [])] + [a.get("number") or "" for a in facts.get("amounts", [])]
    values += [a["value"] for a in facts.get("accounts", [])]
    if facts.get("date"):
        values.append(facts["date"]["value"])
    values += [d["value"] for d in facts.get("dates", []) if d.get("value")]
    values += [v for v in (profile or {}).values() if isinstance(v, str)]
    values += list(extra)
    return [d for d in (_digits(v) for v in values) if d]


def _date_variants(iso: str) -> List[str]:
    d = date.fromisoformat(iso)
    return [f"{d.day:02d}{d.month:02d}{d.year}", f"{d.day}{d.month}{d.year}", f"{d.month:02d}{d.day:02d}{d.year}",
            f"{d.month}{d.day}{d.year}", f"{d.year}{d.month:02d}{d.day:02d}", f"{d.day:02d}{d.month:02d}{d.year % 100:02d}"]


def _sentence_ok(sentence: str, letter_text: str, allowed: List[str], allowed_dates: List[str]) -> bool:
    """False for a sentence that states a time limit or a date the letter does not, or a number that is in neither the
    letter nor the profile: the model must not invent deadlines, amounts or reference numbers."""
    plain_letter = re.sub(r"\s+", " ", letter_text.lower())
    for m in PERIOD.finditer(sentence):
        if m.group(0).lower() not in plain_letter:
            return False
    for m in DATE_LIKE.finditer(sentence):
        text = m.group(0)
        digits = _digits(text)
        if re.search(r"[^\W\d_]", text):  # "15. Dezember", "December 15": the day and month must be a letter's date
            day = re.search(r"\d{1,2}", text).group(0)
            month_word = re.search(rf"(?:{_MONTH_ALT})", text, re.IGNORECASE).group(0)
            month = month_number(month_word.lower())
            if not any(date.fromisoformat(iso).day == int(day) and date.fromisoformat(iso).month == month
                       for iso in allowed_dates):
                return False
        elif not any(digits in _date_variants(iso) for iso in allowed_dates):
            return False
    rest = DATE_LIKE.sub(" ", sentence)  # the dates are checked above
    for m in NUMBER.finditer(rest):
        digits = _digits(m.group(0))
        if len(digits) <= 2:
            continue  # "2 Raten", a day; a number with a unit of time was checked above
        if len(digits) == 4 and any(iso.startswith(digits) for iso in allowed_dates):
            continue  # the year of a checked date
        if not any(digits in a for a in allowed):
            return False
    return True


def _sentences(paragraph: str) -> List[str]:
    return [s for s in re.split(r"(?<=[.!?\u0964])\s+(?=[A-ZÄÖÜÉÈÀÂÇÎÔŞİĞÜÖÁÍÓÚÊÕА-ЯЁЄІЇҐ\u0900-\u0963\u0971-\u097f¿¡\[])", paragraph.strip()) if s.strip()]


def check_body(body: str, lang: str, letter_text: str, allowed: List[str], allowed_dates: List[str],
               profile_name: str = "") -> Dict:
    """The model's body without what it must not write: a salutation, closing, signature or address block it added
    anyway, and every sentence with an invented date, time limit or number. -> {"text", "removed"}"""
    layout = LAYOUT[lang]
    drop_lines = {x.lower().rstrip(",:") for x in (layout["salutation"], layout["closing"], US_LAYOUT["salutation"])}
    paragraphs, removed = [], 0
    for para in re.split(r"\n\s*\n", (body or "").strip()):
        lines = [l for l in para.splitlines() if l.strip()]
        lines = [l for l in lines if l.strip().lower().rstrip(",:") not in drop_lines
                 and not (profile_name and l.strip() == profile_name)
                 and not re.match(r"^\s*(betreff|subject|re|objet|asunto|oggetto|assunto|тема|konu|perihal|hal|विषय)\s*:", l, re.I)]
        if not lines:
            continue
        kept = []
        for s in _sentences(" ".join(l.strip() for l in lines)):
            if _sentence_ok(s, letter_text, allowed, allowed_dates):
                kept.append(s)
            else:
                removed += 1
        if kept:
            paragraphs.append(" ".join(kept))
    text = "\n\n".join(paragraphs).strip().strip("*").strip()
    return {"text": text, "removed": removed}


def model_messages(kind: str, lang: str, facts: Dict, template: str) -> List[Dict]:
    language = locale_rules.language_name(lang) or "English"
    lines = []
    if facts.get("sender"):
        lines.append(f"Recipient: {facts['sender']['value']}")
    if facts.get("type"):
        lines.append(f"Kind of letter received: {facts['type']['value']}")
    if facts.get("date"):
        lines.append(f"Date of the letter received: {format_date(facts['date']['value'], lang)}")
    for r in facts.get("references", [])[:6]:
        lines.append(f"{REFERENCE_WORDS.get(r['kind'], REFERENCE_WORDS['reference'])['en']}: {r['value']}")
    change = amount_change(facts)
    amount = _main_amount(facts)
    if change:
        lines.append(f"Change in the letter: from {change['old']['value']} to {change['new']['value']} "
                     f"(an increase of {change['increase']['value']})")
    elif amount:
        lines.append(f"Amount in the letter: {amount['value']}")
    purpose = {
        "cancel": "cancel the contract or subscription",
        "objection": "object to the notice, assessment, fine or demand in the letter",
        "deferral": "ask for more time to pay, or to pay in instalments",
        "correction": "ask for the invoice to be corrected",
        "sepa_revoke": "revoke the SEPA direct debit mandate",
        "refuse_consent": "refuse consent to the rent increase the letter asks for",
    }[kind]
    system = (
        f"You write the body of a formal reply letter in {language}, in the polite form of address. The purpose: "
        f"{purpose}. Write only the body paragraphs: no address, no date, no subject line, no salutation, no closing "
        "and no signature; the letter is laid out around your text. Use only the facts given. Never state a date, "
        "a deadline, a time limit or a legal period, and never cite a law: the user checks these. Never write a "
        "number that is not in the facts. Keep the parts in square brackets for the user to fill in. Plain text, "
        "no Markdown, at most 120 words."
    )
    user = ("Facts of the letter received:\n" + "\n".join(lines) +
            f"\n\nA plain version of the body, to improve in wording only:\n{template}\n\nWrite the body now.")
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def local_model(name: Optional[str]) -> Optional[str]:
    """The model to write with, only when it runs on this PC (a ":cloud" model would send the letter away)."""
    name = (name or "").strip()
    if not name or name.endswith(":cloud") or name.endswith("-cloud"):
        return None
    from app.services import llm_service
    try:   # Ollama is asked: a cloud model can have any name (ollama cp)
        return name if llm_service.runs_here(name) else None
    except Exception:
        return None


def model_body(kind: str, lang: str, facts: Dict, template: str, letter_text: str, profile: Dict, model: str,
               generate) -> Optional[Dict]:
    """The body written by the local model and checked sentence by sentence; None when the model is not there or too
    little of its text passes the check."""
    try:
        result = generate(model=model, messages=model_messages(kind, lang, facts, template), stream=False,
                          options={"temperature": 0.2})
        text = ((result or {}).get("message") or {}).get("content") or ""
    except Exception:
        return None
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    allowed_dates = [d for d in [(facts.get("date") or {}).get("value")] +
                     [d.get("value") for d in facts.get("dates", []) if not d.get("ambiguous")] if d]
    checked = check_body(text, lang, letter_text, allowed_numbers(facts, profile), allowed_dates,
                         (profile or {}).get("full_name", ""))
    if len(checked["text"]) < 40 or checked["removed"] > 2:
        return None
    # the bracketed parts for the user must stay: a body without the reasons to fill in reads as finished
    if "[" in template and "[" not in checked["text"]:
        return None
    return checked


# ---------------------------------------------------------------------------------------------------------------
# The whole letter

def profile_lines(profile: Dict, lang: str) -> List[str]:
    p = profile or {}
    name_ph, street_ph, city_ph = PROFILE_PLACEHOLDERS[lang]
    town = " ".join(x for x in [p.get("postal_code", ""), p.get("city", "")] if x).strip()
    if lang == "en" and p.get("postal_code") and p.get("city"):
        town = f"{p['city']} {p['postal_code']}"
    lines = [p.get("full_name") or name_ph, p.get("street") or street_ph, town or city_ph]
    if p.get("country"):
        lines.append(p["country"])
    return lines


def subject_line(kind: str, lang: str, facts: Dict, us: bool = False) -> str:
    subject = SUBJECTS[kind][lang]
    if kind == "objection" and lang == "de" and (facts.get("type") or {}).get("value") in EINSPRUCH_TYPES:
        subject = "Einspruch"
    if kind in ("objection", "deferral", "correction", "refuse_consent") and facts.get("date"):
        when = format_date(facts["date"]["value"], lang, us)
        subject += {"de": f" – Ihr Schreiben vom {when}", "en": f" – your letter dated {when}",
                    "fr": f" – votre courrier du {when}", "es": f" – su escrito de fecha {when}",
                    "it": f" – Vostra comunicazione del {when}", "pt": f" – sua carta de {when}", "ru": f" — ваше письмо от {when}", "tr": f" – {when} tarihli yazınız", "hi": f" – दिनांक {when} का आपका पत्र", "id": f" – surat Anda tertanggal {when}",
                    **{c: d["subject_date"].format(when=when) for c, d in PHRASES.items()}}[lang]
    return subject


def reference_lines(facts: Dict, lang: str) -> List[str]:
    out = []
    for r in facts.get("references", [])[:4]:
        word = REFERENCE_WORDS.get(r.get("kind"), REFERENCE_WORDS["reference"])[lang]
        out.append(f"{word}{' : ' if lang == 'fr' else chr(0xff1a) if lang in ('zh', 'ja') else ': '}{r['value']}")
    return out


def compose(kind: str, lang: str, facts: Dict, recipient: List[str], profile: Dict, body: str, today: str,
            us: bool = False) -> str:
    """The letter as plain text, laid out the way the country writes it."""
    layout = US_LAYOUT if (lang == "en" and us) else LAYOUT[lang]
    own = profile_lines(profile, lang)
    to = [layout["recipient_prefix"] + recipient[0] + layout.get("recipient_suffix", "")] + recipient[1:] if recipient else [RECIPIENT_PLACEHOLDER[lang]]
    when = date_line(today, lang, (profile or {}).get("city", ""), us)
    subject = layout["subject"] + subject_line(kind, lang, facts, us)
    refs = reference_lines(facts, lang)
    blocks = []
    if lang == "de":
        # DIN 5008: own address, the recipient's address field, the date (right), the subject without "Betreff",
        # the salutation, the body, "Mit freundlichen Grüßen" without a comma, room for the signature, the name
        blocks += ["\n".join(own), "\n".join(to), when, "\n".join([subject] + refs)]
    elif lang == "en":
        blocks += ["\n".join(own), when, "\n".join(to), "\n".join([subject] + refs)]
    elif lang == "tr":
        blocks += [when, "\n".join(own), "\n".join(to), "\n".join([subject] + refs)]
    elif lang in REPLY:
        parts = {"own": "\n".join(own), "to": "\n".join(to), "when": when}
        blocks += [parts[k] for k in REPLY[lang]["order"]] + ["\n".join([subject] + refs)]
    else:  # French, Spanish, Italian: own address, recipient, place and date, the subject with its word
        blocks += ["\n".join(own), "\n".join(to), when, "\n".join([subject] + refs)]
    blocks += [layout["salutation"], body.strip(), layout["closing"] + "\n" * layout["gap"] + "\n" + own[0]
               + (f"\n{when}" if lang in REPLY and REPLY[lang].get("date_last") else "")]
    return "\n\n".join(b for b in blocks if b) + "\n"


def careful_facts(facts: Dict) -> Dict:
    """The facts of a letter with a note to AI assistants or hidden text, without anything that would move money:
    no bank account, no mandate reference, no creditor ID. The user fills these in from their own records."""
    refs = [r for r in facts.get("references", []) if r.get("kind") != "mandate_reference"
            and not CREDITOR_ID.search(re.sub(r"\s", "", r.get("value", "")))]
    return {**facts, "references": refs, "accounts": []}


def caution_of(kind: str, lang: str, warnings, recipient: List[str], facts: Dict, us: bool = False) -> Dict:
    """The calm caution shown above the draft of a letter with a note to AI assistants or hidden text, in the letter's
    language, with the prefilled facts to check against details the user already knows."""
    what = "ai" if "ai_instructions" in warnings else "hidden"
    lines = [CAUTION[what][lang]]
    if kind == "sepa_revoke":
        lines.append(SEPA_HINT[lang])
    items = []
    if recipient:
        items.append(", ".join(recipient))
    items += reference_lines(facts, lang)
    amount = _main_amount(facts)
    if amount:
        items.append(f"{AMOUNT_WORD[lang]}{' : ' if lang == 'fr' else ': '}{amount['value']}")
    return {"warnings": sorted(warnings), "text": " ".join(lines), "label": CHECK_LABEL[lang], "items": items}


def draft(kind: str, facts: Dict, pages: Dict[int, str], profile: Dict, today: str, ui_language: str = "en",
          model: Optional[str] = None, generate=None, language: Optional[str] = None, warnings=()) -> Dict:
    """A reply letter for one letter: the text to edit, its parts and where each fact was read.

    warnings: the letter's checks (facts_service). A letter with signs of a scam is never answered (the caller refuses
    it). A letter with a note to AI assistants or with hidden text is drafted in careful mode: a caution in the letter's
    language, no bank details, mandate reference or creditor ID, the fixed body (the model reads nothing of such a
    letter), and every prefilled fact marked to be checked."""
    if kind not in KINDS:
        raise ValueError(kind)
    if "scam_signs" in (warnings or ()):
        raise ValueError("scam")
    careful_warnings = sorted(set(warnings or ()) & CAREFUL_WARNINGS)
    careful = bool(careful_warnings)
    if careful:
        facts = careful_facts(facts)
    lang = language if language in LANGS else letter_language(pages, ui_language)
    language_from = "choice" if language in LANGS else "letter" if language_read(pages) else "interface"
    name = recipient_name(pages, facts.get("sender"))
    address = sender_address(pages, facts.get("sender"))
    if lang in DATA_LANGS or letter_language(pages, "en") in DATA_LANGS:
        # behind the telephone line of these letterheads stands the address of the user: never as the recipient's
        address = list(itertools.takewhile(lambda line: line.startswith("\u3012") or not _PHONE_LINE.search(line), address))
    recipient = [name] + address if name else []
    us = lang == "en" and is_us_letter(address, facts)
    template = template_body(kind, lang, facts, us, careful)
    letter_text = "\n".join((pages or {})[p] or "" for p in sorted(pages or {}))
    body, source, used_model = template, "template", None
    # the check of the model's sentences (check_body) reads dates, time limits and numbers of the other languages only:
    # in these the fixed body is used
    chosen = None if careful or lang in DATA_LANGS else local_model(model)
    if chosen and generate:
        written = model_body(kind, lang, facts, template, letter_text, profile, chosen, generate)
        if written:
            body, source, used_model = written["text"], "model", chosen
    text = compose(kind, lang, facts, recipient, profile, body, today, us)
    deadlines = deadlines_of(facts, today)
    amount = _main_amount(facts)
    p = profile or {}
    return {
        "kind": kind, "language": lang, "language_from": language_from, "us": us, "text": text, "subject": subject_line(kind, lang, facts, us),
        "body_source": source, "model": used_model,
        "recipient": {"lines": recipient, "page": (facts.get("sender") or {}).get("page"),
                      "text": (facts.get("sender") or {}).get("text"), "check": careful},
        "references": [{"kind": r["kind"], "value": r["value"], "page": r["page"], "text": r["text"], "check": careful}
                       for r in facts.get("references", [])[:4]],
        "letter_date": facts.get("date"),
        "amount": {**amount, "check": careful} if amount else None,
        "change": ({k: v["value"] for k, v in amount_change(facts).items()} if amount_change(facts) else None),
        "letter_kind": (facts.get("type") or {}).get("value"),
        "ai_note": AI_NOTE[lang],
        "deadlines": deadlines,
        "deadline_missing": not deadlines,
        "profile_complete": bool(p.get("full_name") and p.get("street") and p.get("city")),
        "careful": careful,
        "caution": caution_of(kind, lang, careful_warnings, recipient, facts, us) if careful else None,
    }
