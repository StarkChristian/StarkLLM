"""The texts of the tax advisor's package (tax_pack.py) in the ten languages of the app, and the words its rules read.

English, German, Spanish, French, Italian and Turkish came with 2.8, Portuguese (Brazil) later, with its words for the
rules in WORDS; Chinese and Japanese are here too, Arabic and
Persian are data (locale_data/<code>.json, "tax_pack"), so Arabic script stays in the data files
(scripts/check-languages.py). Before 2.8.1 a package asked for in one of these four languages came in English, and its
rules put every letter in those languages into "Other".

The names of files and folders inside the ZIP are ASCII (tax_pack.safe_part: every ZIP program on every system opens
them), so a package in a language of another script names them in English (file_lang); the overview, the summary and
the list in the app are in the language itself.
"""
from typing import Dict

from app.services import locale_rules
from app.services.tax_pack_texts_uk import UK, UK_WORDS

LANGS = ("en", "de", "es", "fr", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa")
CATEGORIES = ("tax", "insurance", "housing", "work", "health", "other")

CATEGORY_NAMES = {
    "en": {"tax": "Tax", "insurance": "Insurance", "housing": "Housing", "work": "Work", "health": "Health", "other": "Other"},
    "de": {"tax": "Steuer", "insurance": "Versicherung", "housing": "Wohnen", "work": "Arbeit", "health": "Gesundheit", "other": "Sonstiges"},
    "es": {"tax": "Impuestos", "insurance": "Seguros", "housing": "Vivienda", "work": "Trabajo", "health": "Salud", "other": "Otros"},
    "fr": {"tax": "Impôts", "insurance": "Assurances", "housing": "Logement", "work": "Travail", "health": "Santé", "other": "Autres"},
    "it": {"tax": "Tasse", "insurance": "Assicurazioni", "housing": "Casa", "work": "Lavoro", "health": "Salute", "other": "Altro"},
    "pt": {"tax": "Impostos", "insurance": "Seguros", "housing": "Moradia", "work": "Trabalho", "health": "Saúde", "other": "Outros"},
    "ru": {"tax": "Налоги", "insurance": "Страхование", "housing": "Жилье", "work": "Работа", "health": "Здоровье", "other": "Прочее"},
    "hi": {"tax": "टैक्स", "insurance": "बीमा", "housing": "घर और किराया", "work": "नौकरी", "health": "सेहत", "other": "अन्य"},
    "id": {"tax": "Pajak", "insurance": "Asuransi", "housing": "Tempat tinggal", "work": "Pekerjaan", "health": "Kesehatan", "other": "Lainnya"},
    "tr": {"tax": "Vergi", "insurance": "Sigorta", "housing": "Konut", "work": "Çalışma", "health": "Sağlık", "other": "Diğer"},
}

# The kinds of facts_service.doc_type (locale_rules.TYPES), plus "receipt" found here.
KIND_NAMES = {
    "en": {"debt_collection": "Debt collection", "reminder": "Reminder", "fine": "Fine", "tax_notice": "Tax notice",
           "payslip": "Payslip", "rent_increase": "Rent increase", "termination": "Cancellation", "statement": "Statement", "invoice": "Invoice",
           "job_offer": "Job offer", "contract": "Contract", "invitation": "Invitation", "medical": "Medical letter",
           "price_change": "Change of terms", "payment_notice": "Direct debit notice", "notice": "Official notice",
           "insurance": "Insurance", "prize": "Prize notice", "message": "Text message", "receipt": "Receipt",
           None: "Document"},
    "de": {"debt_collection": "Inkasso", "reminder": "Mahnung", "fine": "Bußgeld", "tax_notice": "Steuerbescheid",
           "payslip": "Gehaltsabrechnung", "rent_increase": "Mieterhöhung", "termination": "Kündigung", "statement": "Abrechnung", "invoice": "Rechnung",
           "job_offer": "Stellenangebot", "contract": "Vertrag", "invitation": "Einladung", "medical": "Arztbrief",
           "price_change": "Änderung der Bedingungen", "payment_notice": "Lastschriftankündigung", "notice": "Bescheid",
           "insurance": "Versicherung", "prize": "Gewinnbenachrichtigung", "message": "Kurznachricht", "receipt": "Quittung",
           None: "Dokument"},
    "es": {"debt_collection": "Reclamación de deuda", "reminder": "Recordatorio de pago", "fine": "Multa",
           "tax_notice": "Aviso de impuestos", "payslip": "Recibo de nómina", "rent_increase": "Aumento del alquiler",
           "termination": "Rescisión del contrato",
           "statement": "Estado de cuenta", "invoice": "Factura", "job_offer": "Oferta de empleo", "contract": "Contrato",
           "invitation": "Invitación", "medical": "Carta médica", "price_change": "Cambio de condiciones",
           "payment_notice": "Aviso de cargo automático", "notice": "Notificación oficial", "insurance": "Seguro",
           "prize": "Aviso de premio", "message": "Mensaje de texto", "receipt": "Recibo", None: "Documento"},
    "fr": {"debt_collection": "Recouvrement de créance", "reminder": "Rappel de paiement", "fine": "Amende",
           "tax_notice": "Avis d'impôt", "payslip": "Fiche de paie", "rent_increase": "Augmentation de loyer",
           "termination": "Résiliation", "statement": "Relevé",
           "invoice": "Facture", "job_offer": "Offre d'emploi", "contract": "Contrat", "invitation": "Invitation",
           "medical": "Courrier médical", "price_change": "Modification des conditions",
           "payment_notice": "Avis de prélèvement", "notice": "Avis officiel", "insurance": "Assurance",
           "prize": "Avis de gain", "message": "SMS", "receipt": "Reçu", None: "Document"},
    "it": {"debt_collection": "Recupero crediti", "reminder": "Sollecito", "fine": "Sanzione",
           "tax_notice": "Avviso fiscale", "payslip": "Busta paga", "rent_increase": "Aumento del canone",
           "termination": "Disdetta", "statement": "Estratto conto",
           "invoice": "Fattura", "job_offer": "Offerta di lavoro", "contract": "Contratto", "invitation": "Invito",
           "medical": "Lettera medica", "price_change": "Modifica delle condizioni",
           "payment_notice": "Avviso di addebito diretto", "notice": "Comunicazione ufficiale", "insurance": "Assicurazione",
           "prize": "Avviso di vincita", "message": "SMS", "receipt": "Ricevuta", None: "Documento"},
    "pt": {"debt_collection": "Cobrança de dívida", "reminder": "Lembrete de pagamento", "fine": "Multa",
           "tax_notice": "Notificação fiscal", "payslip": "Holerite", "rent_increase": "Reajuste do aluguel",
           "termination": "Cancelamento do contrato", "statement": "Extrato",
           "invoice": "Fatura", "job_offer": "Oferta de emprego", "contract": "Contrato", "invitation": "Convite",
           "medical": "Documento médico", "price_change": "Mudança de condições",
           "payment_notice": "Aviso de débito automático", "notice": "Notificação oficial", "insurance": "Seguro",
           "prize": "Aviso de prêmio", "message": "SMS", "receipt": "Recibo", None: "Documento"},
    "ru": {"debt_collection": "Взыскание долга", "reminder": "Напоминание об оплате", "fine": "Штраф",
           "tax_notice": "Налоговое уведомление", "payslip": "Расчетный листок", "rent_increase": "Повышение арендной платы",
           "termination": "Расторжение договора", "statement": "Выписка",
           "invoice": "Счет", "job_offer": "Предложение о работе", "contract": "Договор", "invitation": "Приглашение",
           "medical": "Медицинский документ", "price_change": "Изменение условий",
           "payment_notice": "Уведомление о списании", "notice": "Официальное уведомление", "insurance": "Страхование",
           "prize": "Уведомление о выигрыше", "message": "СМС", "receipt": "Чек", None: "Документ"},
    "hi": {"debt_collection": "बकाया वसूली", "reminder": "भुगतान का रिमाइंडर", "fine": "जुर्माना",
           "tax_notice": "टैक्स नोटिस", "payslip": "वेतन पर्ची", "rent_increase": "किराये में बढ़ोतरी",
           "termination": "अनुबंध समाप्ति", "statement": "स्टेटमेंट",
           "invoice": "बिल", "job_offer": "नौकरी का प्रस्ताव", "contract": "अनुबंध", "invitation": "निमंत्रण",
           "medical": "मेडिकल पत्र", "price_change": "शर्तों में बदलाव",
           "payment_notice": "ऑटो-डेबिट की सूचना", "notice": "सरकारी नोटिस", "insurance": "बीमा",
           "prize": "इनाम की सूचना", "message": "SMS", "receipt": "रसीद", None: "दस्तावेज़"},
    "id": {"debt_collection": "Penagihan utang", "reminder": "Surat peringatan pembayaran", "fine": "Denda",
           "tax_notice": "Surat pajak", "payslip": "Slip gaji", "rent_increase": "Kenaikan sewa",
           "termination": "Pengakhiran kontrak", "statement": "Rekening koran",
           "invoice": "Tagihan", "job_offer": "Tawaran kerja", "contract": "Kontrak", "invitation": "Undangan",
           "medical": "Surat medis", "price_change": "Perubahan ketentuan",
           "payment_notice": "Pemberitahuan autodebet", "notice": "Surat resmi", "insurance": "Asuransi",
           "prize": "Pemberitahuan hadiah", "message": "SMS", "receipt": "Kuitansi", None: "Dokumen"},
    "tr": {"debt_collection": "Alacak takibi", "reminder": "Ödeme hatırlatması", "fine": "Para cezası",
           "tax_notice": "Vergi bildirimi", "payslip": "Maaş bordrosu", "rent_increase": "Kira artışı",
           "termination": "Fesih bildirimi",
           "statement": "Hesap ekstresi", "invoice": "Fatura", "job_offer": "İş teklifi", "contract": "Sözleşme",
           "invitation": "Davet", "medical": "Tıbbi mektup", "price_change": "Koşul değişikliği",
           "payment_notice": "Otomatik ödeme bildirimi", "notice": "Resmi bildirim", "insurance": "Sigorta",
           "prize": "Ödül bildirimi", "message": "Kısa mesaj", "receipt": "Makbuz", None: "Belge"},
}

TEXTS = {
    "en": {"columns": ["Date", "Sender", "Kind", "Category", "Amount", "Currency", "Due date", "Status", "File name",
                       "Page", "Original file"],
           "refund": "refund", "refunds": "Refunds (money received)", "income": "Pay (money received)",
           "same_bill": "same bill as {file}, counted once", "possibly_same": "possibly the same bill as {file}",
           "bill_note": "Letters about the same bill (a bill and its reminder) are added up once. Letters that are only possibly the same are all added up: please check them.",
           "status": {"paid": "paid", "done": "done", "open": "open", "": "not marked"},
           "package": "Tax_documents_{year}", "overview": "Overview_{year}", "summary_file": "Summary_{year}",
           "sheet": "Documents", "totals_sheet": "Totals",
           "title": "Documents for the tax advisor {year}", "ai": "AI-assisted",
           "ai_note": "Made by StarkLLM on this computer. Kinds, amounts and dates were read by fixed rules from the documents; "
                      "categories come from a rule set{model}, and the user checked the list before the export. "
                      "Please check every value against the original document.",
           "model_note": ", with suggestions of a local AI model for some documents",
           "totals": "Totals per category", "category": "Category", "count": "Documents", "total": "Total",
           "no_amount": "{count} without an amount", "left_out": "Left out",
           "left_scam": "{count} with signs of a scam", "left_duplicate": "{count} duplicates",
           "left_user": "{count} left out by the user", "left_missing": "{count} files could not be read",
           "left_replaced": "{count} replaced by a newer letter", "left_not_financial": "{count} not about money",
           "left_next_year": "{count} due next year (in the {next} package)", "left_items": "Documents left out",
           "reasons": {"scam": "signs of a scam", "duplicate": "the same letter as another document",
                       "replaced": "replaced by a newer letter", "not_financial": "not about money",
                       "user": "left out by the user", "missing": "the file could not be read",
                       "next_year": "due on {due}: belongs to the {next} package (paid next year)"},
           "made": "Created on {date}. {count} documents.",
           "mixed": "Amounts in different currencies are added up separately."},
    "de": {"columns": ["Datum", "Absender", "Art", "Kategorie", "Betrag", "Währung", "Fällig am", "Status", "Dateiname",
                       "Seite", "Originaldatei"],
           "refund": "Erstattung", "refunds": "Erstattungen (Geldeingang)", "income": "Gehalt (Geldeingang)",
           "same_bill": "dieselbe Rechnung wie {file}, einmal gezählt", "possibly_same": "möglicherweise dieselbe Rechnung wie {file}",
           "bill_note": "Schreiben über dieselbe Rechnung (Rechnung und Mahnung) sind einmal addiert. Schreiben, die nur möglicherweise dieselbe Rechnung betreffen, sind alle addiert: bitte prüfen.",
           "status": {"paid": "bezahlt", "done": "erledigt", "open": "offen", "": "nicht markiert"},
           "package": "Steuerunterlagen_{year}", "overview": "Uebersicht_{year}", "summary_file": "Zusammenfassung_{year}",
           "sheet": "Dokumente", "totals_sheet": "Summen",
           "title": "Unterlagen für die Steuerberatung {year}", "ai": "KI-gestützt",
           "ai_note": "Von StarkLLM auf diesem Computer erstellt. Art, Beträge und Daten wurden mit festen Regeln aus den "
                      "Dokumenten gelesen; die Kategorien stammen aus einem Regelwerk{model}, und die Liste wurde vor dem "
                      "Export geprüft. Bitte prüfen Sie jeden Wert am Originaldokument.",
           "model_note": ", für einige Dokumente mit Vorschlägen eines lokalen KI-Modells",
           "totals": "Summen je Kategorie", "category": "Kategorie", "count": "Dokumente", "total": "Summe",
           "no_amount": "{count} ohne Betrag", "left_out": "Nicht enthalten",
           "left_scam": "{count} mit Anzeichen für Betrug", "left_duplicate": "{count} Duplikate",
           "left_user": "{count} von Ihnen ausgeschlossen", "left_missing": "{count} Dateien konnten nicht gelesen werden",
           "left_replaced": "{count} durch ein neueres Schreiben ersetzt", "left_not_financial": "{count} ohne Bezug zu Geld",
           "left_next_year": "{count} im nächsten Jahr fällig (im Paket {next})", "left_items": "Nicht enthaltene Dokumente",
           "reasons": {"scam": "Anzeichen für Betrug", "duplicate": "dasselbe Schreiben wie ein anderes Dokument",
                       "replaced": "durch ein neueres Schreiben ersetzt", "not_financial": "kein Schreiben über Geld",
                       "user": "von Ihnen ausgeschlossen", "missing": "die Datei konnte nicht gelesen werden",
                       "next_year": "fällig am {due}: gehört in das Paket {next} (Zahlung im nächsten Jahr)"},
           "made": "Erstellt am {date}. {count} Dokumente.",
           "mixed": "Beträge in verschiedenen Währungen werden getrennt addiert."},
    "es": {"columns": ["Fecha", "Remitente", "Tipo", "Categoría", "Importe", "Moneda", "Vencimiento", "Estado",
                       "Nombre del archivo", "Página", "Archivo original"],
           "refund": "reembolso", "refunds": "Reembolsos (dinero recibido)", "income": "Nómina (dinero recibido)",
           "same_bill": "la misma factura que {file}, sumada una vez", "possibly_same": "posiblemente la misma factura que {file}",
           "bill_note": "Las cartas sobre la misma factura (la factura y su recordatorio) se suman una sola vez. Las que solo posiblemente son la misma se suman todas: compruébelas.",
           "status": {"paid": "pagado", "done": "hecho", "open": "pendiente", "": "sin marcar"},
           "package": "Documentos_fiscales_{year}", "overview": "Resumen_{year}", "summary_file": "Sintesis_{year}",
           "sheet": "Documentos", "totals_sheet": "Totales",
           "title": "Documentos para el asesor fiscal {year}", "ai": "Asistido por IA",
           "ai_note": "Creado por StarkLLM en este ordenador. Los tipos, importes y fechas se leyeron de los documentos con "
                      "reglas fijas; las categorías proceden de un conjunto de reglas{model}, y la lista se revisó antes de "
                      "la exportación. Compruebe cada valor en el documento original.",
           "model_note": ", con sugerencias de un modelo de IA local para algunos documentos",
           "totals": "Totales por categoría", "category": "Categoría", "count": "Documentos", "total": "Total",
           "no_amount": "{count} sin importe", "left_out": "No incluidos",
           "left_scam": "{count} con indicios de fraude", "left_duplicate": "{count} duplicados",
           "left_user": "{count} excluidos por usted", "left_missing": "{count} archivos no se pudieron leer",
           "left_replaced": "{count} sustituidos por una carta más reciente", "left_not_financial": "{count} sin relación con dinero",
           "left_next_year": "{count} vencen el año próximo (en el paquete {next})", "left_items": "Documentos no incluidos",
           "reasons": {"scam": "indicios de fraude", "duplicate": "la misma carta que otro documento",
                       "replaced": "sustituido por una carta más reciente", "not_financial": "no trata de dinero",
                       "user": "excluido por usted", "missing": "no se pudo leer el archivo",
                       "next_year": "vence el {due}: pertenece al paquete {next} (pago el año próximo)"},
           "made": "Creado el {date}. {count} documentos.",
           "mixed": "Los importes en distintas monedas se suman por separado."},
    "fr": {"columns": ["Date", "Expéditeur", "Type", "Catégorie", "Montant", "Devise", "Échéance", "Statut",
                       "Nom du fichier", "Page", "Fichier d'origine"],
           "refund": "remboursement", "refunds": "Remboursements (argent reçu)", "income": "Salaire (argent reçu)",
           "same_bill": "même facture que {file}, comptée une fois", "possibly_same": "peut-être la même facture que {file}",
           "bill_note": "Les courriers concernant la même facture (la facture et son rappel) sont comptés une seule fois. Ceux qui concernent peut-être la même facture sont tous comptés : veuillez les vérifier.",
           "status": {"paid": "payé", "done": "traité", "open": "en attente", "": "non marqué"},
           "package": "Documents_fiscaux_{year}", "overview": "Apercu_{year}", "summary_file": "Synthese_{year}",
           "sheet": "Documents", "totals_sheet": "Totaux",
           "title": "Documents pour le conseiller fiscal {year}", "ai": "Assisté par IA",
           "ai_note": "Créé par StarkLLM sur cet ordinateur. Les types, montants et dates ont été lus dans les documents "
                      "par des règles fixes ; les catégories viennent d'un jeu de règles{model}, et la liste a été vérifiée "
                      "avant l'export. Veuillez vérifier chaque valeur sur le document d'origine.",
           "model_note": ", avec des suggestions d'un modèle d'IA local pour certains documents",
           "totals": "Totaux par catégorie", "category": "Catégorie", "count": "Documents", "total": "Total",
           "no_amount": "{count} sans montant", "left_out": "Non inclus",
           "left_scam": "{count} avec des signes d'escroquerie", "left_duplicate": "{count} doublons",
           "left_user": "{count} exclus par vous", "left_missing": "{count} fichiers n'ont pas pu être lus",
           "left_replaced": "{count} remplacés par un courrier plus récent", "left_not_financial": "{count} sans rapport avec l'argent",
           "left_next_year": "{count} à payer l'année prochaine (dans le dossier {next})", "left_items": "Documents non inclus",
           "reasons": {"scam": "signes d'escroquerie", "duplicate": "le même courrier qu'un autre document",
                       "replaced": "remplacé par un courrier plus récent", "not_financial": "ne concerne pas l'argent",
                       "user": "exclu par vous", "missing": "le fichier n'a pas pu être lu",
                       "next_year": "échéance le {due} : appartient au dossier {next} (paiement l'année prochaine)"},
           "made": "Créé le {date}. {count} documents.",
           "mixed": "Les montants en devises différentes sont additionnés séparément."},
    "it": {"columns": ["Data", "Mittente", "Tipo", "Categoria", "Importo", "Valuta", "Scadenza", "Stato",
                       "Nome del file", "Pagina", "File originale"],
           "refund": "rimborso", "refunds": "Rimborsi (denaro ricevuto)", "income": "Stipendio (denaro ricevuto)",
           "same_bill": "stessa fattura di {file}, contata una volta", "possibly_same": "forse la stessa fattura di {file}",
           "bill_note": "Le lettere sulla stessa fattura (la fattura e il suo sollecito) sono sommate una sola volta. Quelle che forse riguardano la stessa fattura sono tutte sommate: verificarle.",
           "status": {"paid": "pagato", "done": "fatto", "open": "aperto", "": "non segnato"},
           "package": "Documenti_fiscali_{year}", "overview": "Riepilogo_{year}", "summary_file": "Sintesi_{year}",
           "sheet": "Documenti", "totals_sheet": "Totali",
           "title": "Documenti per il consulente fiscale {year}", "ai": "Assistito dall'IA",
           "ai_note": "Creato da StarkLLM su questo computer. Tipi, importi e date sono stati letti dai documenti con regole "
                      "fisse; le categorie derivano da un insieme di regole{model}, e l'elenco è stato controllato prima "
                      "dell'esportazione. Verifichi ogni valore sul documento originale.",
           "model_note": ", con suggerimenti di un modello di IA locale per alcuni documenti",
           "totals": "Totali per categoria", "category": "Categoria", "count": "Documenti", "total": "Totale",
           "no_amount": "{count} senza importo", "left_out": "Non inclusi",
           "left_scam": "{count} con segni di truffa", "left_duplicate": "{count} duplicati",
           "left_user": "{count} esclusi da Lei", "left_missing": "{count} file non hanno potuto essere letti",
           "left_replaced": "{count} sostituiti da una lettera più recente", "left_not_financial": "{count} non riguardano denaro",
           "left_next_year": "{count} in scadenza l'anno prossimo (nel pacchetto {next})", "left_items": "Documenti non inclusi",
           "reasons": {"scam": "segni di truffa", "duplicate": "la stessa lettera di un altro documento",
                       "replaced": "sostituito da una lettera più recente", "not_financial": "non riguarda denaro",
                       "user": "escluso da Lei", "missing": "il file non ha potuto essere letto",
                       "next_year": "scadenza il {due}: appartiene al pacchetto {next} (pagamento l'anno prossimo)"},
           "made": "Creato il {date}. {count} documenti.",
           "mixed": "Gli importi in valute diverse sono sommati separatamente."},
    "pt": {"columns": ["Data", "Remetente", "Tipo", "Categoria", "Valor", "Moeda", "Vencimento", "Status",
                       "Nome do arquivo", "Página", "Arquivo original"],
           "refund": "reembolso", "refunds": "Reembolsos (dinheiro recebido)", "income": "Salário (dinheiro recebido)",
           "same_bill": "mesma fatura que {file}, contada uma vez", "possibly_same": "possivelmente a mesma fatura que {file}",
           "bill_note": "Cartas sobre a mesma fatura (a fatura e o lembrete dela) são somadas uma só vez. As que possivelmente são a mesma são todas somadas: confira-as.",
           "status": {"paid": "pago", "done": "concluído", "open": "em aberto", "": "não marcado"},
           "package": "Documentos_fiscais_{year}", "overview": "Visao_geral_{year}", "summary_file": "Resumo_{year}",
           "sheet": "Documentos", "totals_sheet": "Totais",
           "title": "Documentos para o contador {year}", "ai": "Assistido por IA",
           "ai_note": "Criado pelo StarkLLM neste computador. Os tipos, valores e datas foram lidos dos documentos por "
                      "regras fixas; as categorias vêm de um conjunto de regras{model}, e a lista foi conferida antes da "
                      "exportação. Confira cada valor no documento original.",
           "model_note": ", com sugestões de um modelo de IA local para alguns documentos",
           "totals": "Totais por categoria", "category": "Categoria", "count": "Documentos", "total": "Total",
           "no_amount": "{count} sem valor", "left_out": "Não incluídos",
           "left_scam": "{count} com sinais de golpe", "left_duplicate": "{count} duplicados",
           "left_user": "{count} excluídos por você", "left_missing": "{count} arquivos não puderam ser lidos",
           "left_replaced": "{count} substituídos por uma carta mais recente", "left_not_financial": "{count} não tratam de dinheiro",
           "left_next_year": "{count} vencem no próximo ano (no pacote {next})", "left_items": "Documentos não incluídos",
           "reasons": {"scam": "sinais de golpe", "duplicate": "a mesma carta que outro documento",
                       "replaced": "substituído por uma carta mais recente", "not_financial": "não trata de dinheiro",
                       "user": "excluído por você", "missing": "o arquivo não pôde ser lido",
                       "next_year": "vence em {due}: pertence ao pacote {next} (pagamento no próximo ano)"},
           "made": "Criado em {date}. {count} documentos.",
           "mixed": "Valores em moedas diferentes são somados separadamente."},
    # Hindi: one form for every number, the number behind a colon
    "hi": {"columns": ["तारीख़", "भेजने वाला", "प्रकार", "श्रेणी", "राशि", "मुद्रा", "अंतिम तारीख़", "स्थिति",
                       "फ़ाइल का नाम", "पेज", "मूल फ़ाइल"],
           "refund": "रिफ़ंड", "refunds": "रिफ़ंड (मिला हुआ पैसा)", "income": "वेतन (मिला हुआ पैसा)",
           "same_bill": "वही बिल जो {file} में है, एक बार गिना गया", "possibly_same": "शायद वही बिल जो {file} में है",
           "bill_note": "एक ही बिल के पत्र (बिल और उसका रिमाइंडर) सिर्फ़ एक बार जोड़े गए हैं। जो पत्र शायद एक ही बिल के हैं, वे सभी जोड़े गए हैं: कृपया उन्हें जाँच लें।",
           "status": {"paid": "भुगतान हो गया", "done": "पूरा", "open": "बाक़ी", "": "चिह्नित नहीं"},
           "package": "टैक्स_दस्तावेज़_{year}", "overview": "सूची_{year}", "summary_file": "सारांश_{year}",
           "sheet": "दस्तावेज़", "totals_sheet": "कुल",
           "title": "टैक्स सलाहकार के लिए दस्तावेज़ {year}", "ai": "AI की मदद से",
           "ai_note": "StarkLLM ने इसे इसी कंप्यूटर पर बनाया है। प्रकार, राशि और तारीख़ें दस्तावेज़ों से तय नियमों से पढ़ी गई हैं; "
                      "श्रेणियाँ नियमों के एक सेट से आई हैं{model}, और एक्सपोर्ट से पहले सूची जाँची गई थी। "
                      "कृपया हर राशि को मूल दस्तावेज़ से मिला लें।",
           "model_note": ", कुछ दस्तावेज़ों के लिए लोकल AI मॉडल के सुझावों के साथ",
           "totals": "श्रेणी के अनुसार कुल", "category": "श्रेणी", "count": "दस्तावेज़", "total": "कुल",
           "no_amount": "बिना राशि के: {count}", "left_out": "शामिल नहीं",
           "left_scam": "धोखाधड़ी के संकेत वाले: {count}", "left_duplicate": "डुप्लिकेट: {count}",
           "left_user": "आपने हटाए: {count}", "left_missing": "फ़ाइलें जो पढ़ी नहीं जा सकीं: {count}",
           "left_replaced": "नए पत्र से बदले गए: {count}", "left_not_financial": "पैसों से जुड़े नहीं: {count}",
           "left_next_year": "अंतिम तारीख़ अगले साल ({next} के पैकेज में): {count}", "left_items": "शामिल न किए गए दस्तावेज़",
           "reasons": {"scam": "धोखाधड़ी के संकेत", "duplicate": "वही पत्र जो एक और दस्तावेज़ में है",
                       "replaced": "नए पत्र से बदला गया", "not_financial": "पैसों से जुड़ा नहीं",
                       "user": "आपने हटाया", "missing": "फ़ाइल पढ़ी नहीं जा सकी",
                       "next_year": "अंतिम तारीख़ {due}: {next} के पैकेज में आता है (भुगतान अगले साल)"},
           "made": "{date} को बनाया गया। दस्तावेज़: {count}।",
           "mixed": "अलग-अलग मुद्राओं की राशियाँ अलग-अलग जोड़ी जाती हैं।"},
    # Indonesian has no plural: one form for every number
    "id": {"columns": ["Tanggal", "Pengirim", "Jenis", "Kategori", "Jumlah", "Mata uang", "Jatuh tempo", "Status",
                       "Nama file", "Halaman", "File asli"],
           "refund": "pengembalian dana", "refunds": "Pengembalian dana (uang diterima)", "income": "Gaji (uang diterima)",
           "same_bill": "tagihan yang sama dengan {file}, dihitung satu kali", "possibly_same": "mungkin tagihan yang sama dengan {file}",
           "bill_note": "Surat tentang tagihan yang sama (tagihan dan surat peringatannya) dijumlahkan satu kali. Surat yang hanya mungkin sama dijumlahkan semuanya: mohon periksa.",
           "status": {"paid": "sudah dibayar", "done": "selesai", "open": "belum dibayar", "": "belum ditandai"},
           "package": "Dokumen_pajak_{year}", "overview": "Ikhtisar_{year}", "summary_file": "Ringkasan_{year}",
           "sheet": "Dokumen", "totals_sheet": "Total",
           "title": "Dokumen untuk konsultan pajak {year}", "ai": "Dibantu AI",
           "ai_note": "Dibuat oleh StarkLLM di komputer ini. Jenis, jumlah, dan tanggal dibaca dari dokumen dengan aturan "
                      "tetap; kategori berasal dari seperangkat aturan{model}, dan daftar ini diperiksa sebelum diekspor. "
                      "Mohon periksa setiap nilai dengan dokumen aslinya.",
           "model_note": ", dengan saran dari model AI lokal untuk beberapa dokumen",
           "totals": "Total per kategori", "category": "Kategori", "count": "Dokumen", "total": "Total",
           "no_amount": "{count} tanpa jumlah", "left_out": "Tidak disertakan",
           "left_scam": "{count} dengan tanda penipuan", "left_duplicate": "{count} duplikat",
           "left_user": "{count} Anda keluarkan", "left_missing": "{count} file tidak dapat dibaca",
           "left_replaced": "{count} digantikan oleh surat yang lebih baru", "left_not_financial": "{count} bukan tentang uang",
           "left_next_year": "{count} jatuh tempo tahun depan (dalam paket {next})", "left_items": "Dokumen yang tidak disertakan",
           "reasons": {"scam": "tanda penipuan", "duplicate": "surat yang sama dengan dokumen lain",
                       "replaced": "digantikan oleh surat yang lebih baru", "not_financial": "bukan tentang uang",
                       "user": "Anda keluarkan", "missing": "file tidak dapat dibaca",
                       "next_year": "jatuh tempo {due}: termasuk paket {next} (dibayar tahun depan)"},
           "made": "Dibuat pada {date}. {count} dokumen.",
           "mixed": "Jumlah dalam mata uang yang berbeda dijumlahkan secara terpisah."},
    # Russian has several plural forms and the texts one form each: the number stands behind a colon
    "ru": {"columns": ["Дата", "Отправитель", "Тип", "Категория", "Сумма", "Валюта", "Срок оплаты", "Статус",
                       "Имя файла", "Страница", "Исходный файл"],
           "refund": "возврат", "refunds": "Возвраты (полученные деньги)", "income": "Зарплата (полученные деньги)",
           "same_bill": "тот же счет, что и {file}, учтен один раз", "possibly_same": "возможно, тот же счет, что и {file}",
           "bill_note": "Письма об одном и том же счете (счет и напоминание об оплате по нему) суммируются только один раз. Те, что, возможно, относятся к одному счету, суммируются все: проверьте их.",
           "status": {"paid": "оплачено", "done": "готово", "open": "открыто", "": "не отмечено"},
           "package": "Налоговые_документы_{year}", "overview": "Обзор_{year}", "summary_file": "Сводка_{year}",
           "sheet": "Документы", "totals_sheet": "Итоги",
           "title": "Документы для налогового консультанта, {year}", "ai": "С помощью ИИ",
           "ai_note": "Создано StarkLLM на этом компьютере. Типы, суммы и даты прочитаны из документов по фиксированным "
                      "правилам; категории определены набором правил{model}, а список был проверен перед экспортом. "
                      "Сверьте каждую сумму с исходным документом.",
           "model_note": ", для некоторых документов — с подсказками локальной модели ИИ",
           "totals": "Итоги по категориям", "category": "Категория", "count": "Документы", "total": "Итого",
           "no_amount": "без суммы: {count}", "left_out": "Не включено",
           "left_scam": "С признаками мошенничества: {count}", "left_duplicate": "Дубликаты: {count}",
           "left_user": "Исключено вами: {count}", "left_missing": "Файлы, которые не удалось прочитать: {count}",
           "left_replaced": "Заменено более новым письмом: {count}", "left_not_financial": "Не о деньгах: {count}",
           "left_next_year": "Срок оплаты в следующем году (в пакете {next}): {count}", "left_items": "Не включенные документы",
           "reasons": {"scam": "признаки мошенничества", "duplicate": "то же письмо, что и другой документ",
                       "replaced": "заменено более новым письмом", "not_financial": "не о деньгах",
                       "user": "исключено вами", "missing": "файл не удалось прочитать",
                       "next_year": "срок оплаты {due}: относится к пакету {next} (оплата в следующем году)"},
           "made": "Создано {date}. Документов: {count}.",
           "mixed": "Суммы в разных валютах суммируются отдельно."},
    "tr": {"columns": ["Tarih", "Gönderen", "Tür", "Kategori", "Tutar", "Para birimi", "Son ödeme tarihi", "Durum",
                       "Dosya adı", "Sayfa", "Orijinal dosya"],
           "refund": "iade", "refunds": "İadeler (alınan para)", "income": "Maaş (alınan para)",
           "same_bill": "{file} ile aynı fatura, bir kez sayıldı", "possibly_same": "{file} ile aynı fatura olabilir",
           "bill_note": "Aynı faturayla ilgili mektuplar (fatura ve hatırlatması) bir kez toplanır. Yalnızca aynı olabilecek mektupların hepsi toplanır: lütfen kontrol ediniz.",
           "status": {"paid": "ödendi", "done": "tamamlandı", "open": "açık", "": "işaretlenmedi"},
           "package": "Vergi_belgeleri_{year}", "overview": "Genel_bakis_{year}", "summary_file": "Ozet_{year}",
           "sheet": "Belgeler", "totals_sheet": "Toplamlar",
           "title": "Mali müşavir için belgeler {year}", "ai": "Yapay zekâ destekli",
           "ai_note": "StarkLLM tarafından bu bilgisayarda oluşturuldu. Türler, tutarlar ve tarihler belgelerden sabit "
                      "kurallarla okundu; kategoriler bir kural setinden geliyor{model} ve liste dışa aktarmadan önce "
                      "kontrol edildi. Lütfen her değeri orijinal belgede kontrol ediniz.",
           "model_note": ", bazı belgeler için yerel bir yapay zekâ modelinin önerileriyle",
           "totals": "Kategoriye göre toplamlar", "category": "Kategori", "count": "Belgeler", "total": "Toplam",
           "no_amount": "{count} belgede tutar yok", "left_out": "Dahil edilmeyenler",
           "left_scam": "{count} dolandırıcılık belirtisi olan", "left_duplicate": "{count} kopya",
           "left_user": "{count} sizin tarafınızdan çıkarıldı", "left_missing": "{count} dosya okunamadı",
           "left_replaced": "{count} daha yeni bir mektupla değiştirildi", "left_not_financial": "{count} parayla ilgili değil",
           "left_next_year": "{count} gelecek yıl ödenecek ({next} paketinde)", "left_items": "Dahil edilmeyen belgeler",
           "reasons": {"scam": "dolandırıcılık belirtisi", "duplicate": "başka bir belgeyle aynı mektup",
                       "replaced": "daha yeni bir mektupla değiştirildi", "not_financial": "parayla ilgili değil",
                       "user": "sizin tarafınızdan çıkarıldı", "missing": "dosya okunamadı",
                       "next_year": "son ödeme {due}: {next} paketine ait (gelecek yıl ödenir)"},
           "made": "{date} tarihinde oluşturuldu. {count} belge.",
           "mixed": "Farklı para birimlerindeki tutarlar ayrı ayrı toplanır."},
}

# the texts above with a count, for one document (§52: Summary_2027.docx said "1 documents"). Turkish keeps the
# singular after a number, so it needs none; French also writes the singular for 0.
TEXTS_ONE = {
    "en": {"made": "Created on {date}. {count} document.", "left_duplicate": "{count} duplicate",
           "left_missing": "{count} file could not be read"},
    "de": {"made": "Erstellt am {date}. {count} Dokument.", "left_duplicate": "{count} Duplikat",
           "left_missing": "{count} Datei konnte nicht gelesen werden"},
    "es": {"made": "Creado el {date}. {count} documento.", "left_duplicate": "{count} duplicado",
           "left_user": "{count} excluido por usted", "left_missing": "{count} archivo no se pudo leer",
           "left_replaced": "{count} sustituido por una carta más reciente",
           "left_next_year": "{count} vence el año próximo (en el paquete {next})"},
    "fr": {"made": "Créé le {date}. {count} document.", "left_duplicate": "{count} doublon",
           "left_user": "{count} exclu par vous", "left_missing": "{count} fichier n'a pas pu être lu",
           "left_replaced": "{count} remplacé par un courrier plus récent"},
    "it": {"made": "Creato il {date}. {count} documento.", "left_duplicate": "{count} duplicato",
           "left_user": "{count} escluso da Lei", "left_missing": "{count} file non ha potuto essere letto",
           "left_replaced": "{count} sostituito da una lettera più recente",
           "left_not_financial": "{count} non riguarda denaro"},
    "pt": {"made": "Criado em {date}. {count} documento.", "left_duplicate": "{count} duplicado",
           "left_user": "{count} excluído por você", "left_missing": "{count} arquivo não pôde ser lido",
           "left_replaced": "{count} substituído por uma carta mais recente",
           "left_not_financial": "{count} não trata de dinheiro",
           "left_next_year": "{count} vence no próximo ano (no pacote {next})"},
    "hi": {},  # one form for every number (TEXTS)
    "id": {},  # no plural (TEXTS)
    "ru": {},  # one form for every number (TEXTS)
    "tr": {},
}


# the languages written in Latin letters: their names are used for files and folders; "," as the decimal sign
LATIN = ("en", "de", "es", "fr", "it", "pt", "id", "tr")
COMMA_DECIMAL = ("de", "es", "fr", "it", "pt", "ru", "uk", "id", "tr")
# how a date is written in the overview (day.month.year, day/month/year, year/month/day; else ISO)
DATE_FORMS = {"de": "{d}.{m}.{y}", "tr": "{d}.{m}.{y}", "es": "{d}/{m}/{y}", "fr": "{d}/{m}/{y}", "it": "{d}/{m}/{y}",
              "pt": "{d}/{m}/{y}", "ru": "{d}.{m}.{y}", "uk": "{d}.{m}.{y}", "hi": "{d}/{m}/{y}", "id": "{d}/{m}/{y}", "ar": "{d}/{m}/{y}", "fa": "{y}/{m}/{d}"}
EXCEL_DATE_FORMS = {"de": "DD.MM.YYYY", "tr": "DD.MM.YYYY", "es": "DD/MM/YYYY", "fr": "DD/MM/YYYY", "it": "DD/MM/YYYY",
                    "pt": "DD/MM/YYYY", "ru": "DD.MM.YYYY", "uk": "DD.MM.YYYY", "hi": "DD/MM/YYYY", "id": "DD/MM/YYYY", "ar": "DD/MM/YYYY", "fa": "YYYY/MM/DD"}

# the words of the categories, receipts and totals in the languages of other scripts and in Portuguese (tax_pack._RULES
# has the others), in the accent-free lower case text tax_pack reads (locale_rules.strip_accents)
WORDS: Dict[str, Dict[str, str]] = {
    "pt": {
        "tax": r"receita federal|imposto de renda|\birpf\b|\biptu\b|\bipva\b|\bdarf\b|restituicao do imposto|"
               r"autoridade tributaria|declaracao de (?:imposto|irpf)",
        "work": r"\bholerite\b|contracheque|folha de pagamento|recibo de vencimento|\bempregador\b|recursos humanos|"
                r"\bsalario\b|\bfgts\b",
        "insurance": r"\bseguradora\b|\bapolice\b|\bseguro\b",
        "health": r"\bhospital\b|\bclinica\b|\bfarmacia\b|\bmedic[oa]\b|\bdentista\b|plano de saude|laboratorio",
        "housing": r"\baluguel\b|\blocador\b|\blocatario\b|\bcondominio\b|conta de (?:luz|agua|gas)|energia eletrica|"
                   r"\bimobiliaria\b|financiamento imobiliario",
        "receipt": r"\brecibo\b|comprovante de pagamento|comprovante de transferencia|cupom fiscal",
        "total": r"valor total|total a pagar|valor a pagar|valor liquido|\btotal geral\b",
    },
    # Hindi, written as it is read; _bare() below takes out what strip_accents takes out of the text (the virama and the dot)
    "hi": {
        "tax": "आयकर|इनकम टैक्स|टीडीएस|जीएसटी|संपत्ति कर|गृह कर|हाउस टैक्स|प्रॉपर्टी टैक्स|कर निर्धारण|टैक्स रिफ़ंड|फ़ॉर्म 16",
        "work": "वेतन पर्ची|वेतन|सैलरी|नियोक्ता|नियुक्ति पत्र|भविष्य निधि",
        "insurance": "बीमा|पॉलिसी|प्रीमियम",
        "health": "अस्पताल|क्लिनिक|डॉक्टर|चिकित्स|दवाइ|फ़ार्मेसी|मेडिकल स्टोर|पैथोलॉजी|दंत",
        "housing": "किराया|किराए|मकान मालिक|बिजली बिल|बिजली का बिल|पानी का बिल|गैस बिल|गैस का बिल|रखरखाव शुल्क|मेंटेनेंस|होम लोन|गृह ऋण",
        "receipt": "रसीद|पावती|भुगतान की पुष्टि",
        "total": "कुल राशि|कुल देय|देय राशि|कुल योग|कुल भुगतान|शुद्ध वेतन",
    },
    # Indonesian; not "premi" alone (Italian: prizes), not "klinik" alone (German)
    "id": {
        "tax": r"\bpajak\b|\bnpwp\b|\bdjp\b|\bspt (?:tahunan|masa|pph)\b|\be-?spt\b|\bpph (?:pasal )?\d|pajak bumi dan bangunan|"
               r"\bsppt\b|\bsamsat\b|bukti potong|kantor pelayanan pajak|\bkpp pratama\b",
        "work": r"slip gaji|\bgaji\b|\bupah\b|pemberi kerja|bpjs ketenagakerjaan|tunjangan hari raya|surat keterangan kerja",
        "insurance": r"\basuransi\b|nomor polis|premi asuransi|pembayaran premi",
        "health": r"bpjs kesehatan|rumah sakit|\bpuskesmas\b|\bapotek\b|\bdokter\b|klinik (?:pratama|utama|gigi)|biaya pengobatan",
        "housing": r"\bsewa\b|\bkontrakan\b|uang kos|tagihan listrik|rekening listrik|token listrik|\bpln\b|\bpdam\b|tagihan air|"
                   r"\bkpr\b|iuran pengelolaan lingkungan|pemilik rumah",
        "receipt": r"\bku[iw]tansi\b|bukti pembayaran|bukti transfer|struk (?:pembayaran|belanja|pembelian)|tanda terima",
        "total": r"total tagihan|total pembayaran|total bayar|jumlah tagihan|jumlah total|(?:jumlah|total) yang harus dibayar|gaji bersih",
    },
    # Russian in the text tax_pack reads: strip_accents writes "и" for "й" and "е" for "ё", so the endings are \w
    "ru": {
        "tax": r"налогов\w+ (?:инспекци|служб|орган|уведомлени|вычет|деклараци)\w*|\bндфл\b|\bфнс\b|"
               r"налог\w* на (?:доходы|имущество)|транспортн\w+ налог\w*|возврат\w* налога",
        "work": r"расчетн\w+ лист\w+|заработн\w+ плат\w+|\bзарплат\w+|\bработодател\w+|отдел\w* кадров|трудов\w+ договор\w*",
        "insurance": r"\bстраховщик\w*|\bполис\w*|\bстрахов\w+",
        "health": r"\bбольниц\w+|\bполиклиник\w+|\bклиник\w+|\bаптек\w+|\bврач\w*|\bстоматолог\w*|медицинск\w+|\bлаборатори\w+",
        "housing": r"\bаренд\w+|\bквартплат\w+|коммунальн\w+|\bэлектроэнерги\w+|\bжкх\b|\bипотек\w+|управляющ\w+ компани\w+",
        "receipt": r"\bчек\b|кассов\w+ чек\w*|\bквитанци\w+|подтверждени\w+ (?:оплаты|платежа|перевода)",
        "total": r"итого к оплате|\bитого\b|общая сумма|сумма к оплате|всего к оплате",
    },
}

_OWN = {
    "zh": {
        "categories": {
            "tax": "税务",
            "insurance": "保险",
            "housing": "住房",
            "work": "工作",
            "health": "健康",
            "other": "其他"
        },
        "kinds": {
            "debt_collection": "债务催收",
            "reminder": "催款通知",
            "fine": "罚款",
            "tax_notice": "税务通知",
            "payslip": "工资单",
            "rent_increase": "租金上调通知",
            "termination": "解约通知",
            "statement": "对账单",
            "invoice": "发票",
            "job_offer": "录用通知",
            "contract": "合同",
            "invitation": "邀请函",
            "medical": "医疗信函",
            "price_change": "条款变更",
            "payment_notice": "自动扣款通知",
            "notice": "官方通知",
            "insurance": "保险",
            "prize": "中奖通知",
            "message": "短信",
            "receipt": "收据",
            "": "文件"
        },
        "texts": {
            "columns": [
                "日期",
                "寄件方",
                "类型",
                "类别",
                "金额",
                "币种",
                "到期日",
                "状态",
                "文件名",
                "页码",
                "原始文件"
            ],
            "refund": "退款",
            "refunds": "退款（收到的款项）",
            "income": "工资（收到的款项）",
            "same_bill": "与 {file} 为同一账单，只计一次",
            "possibly_same": "可能与 {file} 为同一账单",
            "bill_note": "关于同一账单的信函（账单及其催款通知）只计入一次。仅可能属于同一账单的信函全部计入：请逐一核对。",
            "status": {
                "paid": "已付款",
                "done": "已处理",
                "open": "未处理",
                "": "未标记"
            },
            "package": "税务资料_{year}",
            "overview": "概览_{year}",
            "summary_file": "摘要_{year}",
            "sheet": "文件",
            "totals_sheet": "合计",
            "title": "{year}年度税务顾问资料",
            "ai": "AI 辅助",
            "ai_note": "由 StarkLLM 在本计算机上生成。类型、金额和日期由固定规则从文件中读取；类别来自一套规则{model}，导出前用户已核对清单。请将每一项数值与原始文件核对。",
            "model_note": "，部分文件参考了本地 AI 模型的建议",
            "totals": "按类别合计",
            "category": "类别",
            "count": "文件数",
            "total": "合计",
            "no_amount": "{count} 份无金额",
            "left_out": "未包含",
            "left_scam": "{count} 份有诈骗迹象",
            "left_duplicate": "{count} 份重复",
            "left_user": "{count} 份由用户排除",
            "left_missing": "{count} 个文件无法读取",
            "left_replaced": "{count} 份已被较新的信函取代",
            "left_not_financial": "{count} 份与钱款无关",
            "left_next_year": "{count} 份明年到期（在 {next} 年的资料包中）",
            "left_items": "未包含的文件",
            "reasons": {
                "scam": "有诈骗迹象",
                "duplicate": "与另一份文件为同一信函",
                "replaced": "已被较新的信函取代",
                "not_financial": "与钱款无关",
                "user": "由用户排除",
                "missing": "文件无法读取",
                "next_year": "到期日 {due}：属于 {next} 年的资料包（明年支付）"
            },
            "made": "创建于 {date}。共 {count} 份文件。",
            "mixed": "不同币种的金额分别合计。"
        },
        "one": {},
        "words": {
            "tax": "税务局|税务|个人所得税|所得税|纳税|税款|完税|退税|增值税",
            "work": "工资|薪资|薪酬|工资单|雇主|用人单位|人力资源",
            "insurance": "保险|保单|保费|投保",
            "health": "医院|诊所|药房|药店|医疗|医生|门诊",
            "housing": "房租|租金|房东|物业费|物业|水费|电费|燃气费|供暖|房贷|租赁合同",
            "receipt": "收据|收款凭证|付款凭证|电子回单",
            "total": "合计|总计|应付金额|应缴金额|应还金额|实发"
        }
    },
    "ja": {
        "categories": {
            "tax": "税金",
            "insurance": "保険",
            "housing": "住まい",
            "work": "仕事",
            "health": "健康",
            "other": "その他"
        },
        "kinds": {
            "debt_collection": "債権回収",
            "reminder": "督促状",
            "fine": "罰金",
            "tax_notice": "税務通知",
            "payslip": "給与明細",
            "rent_increase": "家賃値上げのお知らせ",
            "termination": "解約通知",
            "statement": "明細書",
            "invoice": "請求書",
            "job_offer": "採用通知",
            "contract": "契約書",
            "invitation": "招待状",
            "medical": "医療関係の書類",
            "price_change": "条件変更",
            "payment_notice": "口座振替のお知らせ",
            "notice": "公的通知",
            "insurance": "保険",
            "prize": "当選通知",
            "message": "ショートメッセージ",
            "receipt": "領収書",
            "": "書類"
        },
        "texts": {
            "columns": [
                "日付",
                "差出人",
                "種類",
                "カテゴリー",
                "金額",
                "通貨",
                "支払期限",
                "状況",
                "ファイル名",
                "ページ",
                "元のファイル"
            ],
            "refund": "還付",
            "refunds": "還付・返金（受取額）",
            "income": "給与（受取額）",
            "same_bill": "{file} と同じ請求のため 1 回だけ計上",
            "possibly_same": "{file} と同じ請求の可能性あり",
            "bill_note": "同じ請求に関する書類（請求書とその督促状）は 1 回だけ合計しています。同じ請求の可能性があるだけの書類はすべて合計しています。ご確認ください。",
            "status": {
                "paid": "支払済み",
                "done": "対応済み",
                "open": "未対応",
                "": "未設定"
            },
            "package": "税務書類_{year}",
            "overview": "一覧_{year}",
            "summary_file": "概要_{year}",
            "sheet": "書類",
            "totals_sheet": "合計",
            "title": "税理士向け書類 {year}年",
            "ai": "AI 支援",
            "ai_note": "このパソコン上で StarkLLM が作成しました。種類・金額・日付は固定のルールで書類から読み取り、カテゴリーはルールに基づいて分類しています{model}。書き出しの前に、一覧はユーザーが確認しました。すべての値を元の書類と照らし合わせてください。",
            "model_note": "（一部の書類はローカル AI モデルの提案を参考にしています）",
            "totals": "カテゴリー別の合計",
            "category": "カテゴリー",
            "count": "書類数",
            "total": "合計",
            "no_amount": "金額なし {count} 件",
            "left_out": "含まれていないもの",
            "left_scam": "詐欺の疑いあり {count} 件",
            "left_duplicate": "重複 {count} 件",
            "left_user": "ユーザーが除外 {count} 件",
            "left_missing": "読み込めなかったファイル {count} 件",
            "left_replaced": "新しい書類に差し替え済み {count} 件",
            "left_not_financial": "お金に関係しない書類 {count} 件",
            "left_next_year": "来年が期限 {count} 件（{next}年分のパッケージに含めます）",
            "left_items": "含まれていない書類",
            "reasons": {
                "scam": "詐欺の疑いあり",
                "duplicate": "別の書類と同じもの",
                "replaced": "新しい書類に差し替え済み",
                "not_financial": "お金に関係しない",
                "user": "ユーザーが除外",
                "missing": "ファイルを読み込めませんでした",
                "next_year": "期限 {due}：{next}年分のパッケージに含めます（来年の支払い）"
            },
            "made": "{date} 作成。書類 {count} 件。",
            "mixed": "通貨の異なる金額は別々に合計しています。"
        },
        "one": {},
        "words": {
            "tax": "税務署|所得税|住民税|固定資産税|自動車税|確定申告|納税|還付金|市県民税",
            "work": "給与|給料|賞与|源泉徴収|雇用主|勤務先|人事部",
            "insurance": "保険|保険料|証券番号",
            "health": "病院|医院|クリニック|薬局|診療|歯科|医療費",
            "housing": "家賃|賃料|管理費|電気料金|ガス料金|水道料金|大家|住宅ローン|賃貸借契約",
            "receipt": "領収書|領収証|レシート",
            "total": "合計|請求金額|お支払金額|ご請求額|差引支給額"
        }
    },
}


WORDS["hi"] = {k: v.replace("\u094d", "").replace("\u093c", "") for k, v in WORDS["hi"].items()}


def _add(code: str, data: dict) -> None:
    CATEGORY_NAMES[code] = dict(data["categories"])
    KIND_NAMES[code] = {(k or None): v for k, v in data["kinds"].items()}
    TEXTS[code] = data["texts"]
    TEXTS_ONE[code] = dict(data.get("one") or {})
    WORDS[code] = {k: locale_rules._frag(code, v) for k, v in (data.get("words") or {}).items()}


for _code, _data in [*_OWN.items(), ("uk", UK), *((c, d["tax_pack"]) for c, d in locale_rules.DATA.items() if d.get("tax_pack"))]:
    _add(_code, _data)
WORDS["uk"] = {k: locale_rules.strip_accents(v) for k, v in UK_WORDS.items()}


def file_lang(lang: str) -> str:
    """The language of the names of files and folders in the ZIP: the package's own when it is written in Latin
    letters, else English."""
    return lang if lang in LATIN else "en"


def words(kind: str) -> str:
    """The words of one rule (a category, "receipt" or "total") in the languages of other scripts, as one alternation;
    "(?!)" when there are none."""
    return "|".join(w[kind] for w in WORDS.values() if w.get(kind)) or "(?!)"
