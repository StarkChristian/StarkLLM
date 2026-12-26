""""This letter" right after an upload means the letter just added.

2.8.4 and 2.8.5, stranger test (5 of 5 tries): a workspace with seven letters, the user adds a dental invoice in the
chat, the app says "... is ready. Ask me about it", and the user types "What does this letter want from me?". The
answer was about another letter (an insurance renewal, a scam letter): the search ranks passages by the fit of their
words, and "this letter" fits every letter. The starter button with the same words was right, because it sends the
newest file's name.

Now a question that points at one document without naming it ("this letter", "das", "darauf", "da drin", or no object
at all: "How much do I have to pay and by when?") means the document added to this chat after its last answer. That
document counts as named in the question (named_files.py: its passages are searched on their own and are not left out
as "no good source"), and the prompt says which document "this" is. Two uploads at once: both count as named and the
prompt says that "this letter" may mean either; none is picked silently.

Where "added to this chat" comes from: the server cannot tell it by itself. A letter from the mail import, a watched
folder, the phone or another chat has the same created_at and added_by as an upload in this chat, so "the newest
document of the workspace" would pull a question in an old chat onto a letter the user never looked at. So the page
sends the ids of the uploads it showed in this chat since the last answer (fresh_document_ids), and the server keeps
only those that are documents of this workspace, read (indexed), not in the trash, and added after the chat's last
answer (with no answer yet: in the last FRESH_MINUTES). A client that sends no list (phone apps, older pages) gets the
same only for a chat without an answer, from the user's own documents added in the last FALLBACK_MINUTES. No name from
the text is trusted.

A question that names another document or kind ("Und was war mit der Stromrechnung?", "my tax notice"), all or several
letters ("all my letters", "these letters", "my deadlines") or any other subject is not forced onto the new letter;
nor is a follow-up of an answer given after the upload (follow_up.py keeps that answer's letter). Every word of the
question has to be one of the little words of a question about "it" (_ALLOWED): an unknown word keeps the old
behaviour. No model call, no new search. Arabic and Persian in escapes (docs/RULES.md, R2).
"""
import re
import unicodedata
from datetime import datetime, timedelta
from typing import Iterable, List, Optional, Set

MAX_WORDS = 16
FRESH_MINUTES = 30      # an upload the page names, in a chat without an answer yet
FALLBACK_MINUTES = 10   # a client that names none: the user's own new documents, in a chat without an answer yet
MAX_FRESH = 5

_AR = "\u0600-\u06ff"
_NOT_AR_BEFORE, _NOT_AR_AFTER = f"(?<![{_AR}])", f"(?![{_AR}])"

# the generic words for a document in a "this ..." phrase
_EN_DOC = r"(?:letter|document|doc|invoice|bill|notice|mail|e-?mail|message|file|scan|photo|picture|page|statement|reminder|form|contract|paper|one)"
_DE_DOC = r"(?:brief|schreiben|dokument|rechnung|bescheid|mahnung|mail|e-mail|nachricht|datei|scan|foto|bild|vertrag|formular|zettel|seite|post)"
_FR_DOC = r"(?:lettre|courrier|document|facture|avis|mail|e-?mail|courriel|message|fichier|contrat|papier)"
_ES_DOC = r"(?:carta|documento|factura|aviso|correo|mensaje|archivo|contrato|recibo|notificaci[oó]n|papel)"
_IT_DOC = r"(?:lettera|documento|fattura|bolletta|avviso|mail|e-?mail|messaggio|file|contratto|foglio)"
_PT_DOC = r"(?:carta|documento|fatura|conta|boleto|aviso|notifica[cç][aã]o|cobran[cç]a|e-?mail|mensagem|arquivo|contrato|recibo|papel)"
_RU_DOC = r"(?:\u043f\u0438\u0441\u044c\u043c\w+|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\w*|\u0441\u0447[\u0435\u0451]\u0442\w*|\u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\w+|\u0438\u0437\u0432\u0435\u0449\u0435\u043d\u0438\w+|\u043a\u0432\u0438\u0442\u0430\u043d\u0446\u0438\w+|\u0441\u043e\u043e\u0431\u0449\u0435\u043d\u0438\w+|\u0444\u0430\u0439\u043b\w*|\u0441\u043a\u0430\u043d\w*|\u0444\u043e\u0442\u043e\w*|\u0434\u043e\u0433\u043e\u0432\u043e\u0440\w*|\u0431\u0443\u043c\u0430\u0433\w+|\u0441\u0442\u0440\u0430\u043d\u0438\u0446\w+)"
_HI_DOC = r"(?:पत्र|चिट्ठी|दस्तावेज़?|बिल|इनवॉइस|चालान|नोटिस|संदेश|मैसेज|ई-?मेल|मेल|फ़?ाइल|स्कैन|फ़?ोटो|तस्वीर|पेज|अनुबंध|काग़?ज़?|रसीद|स्टेटमेंट|फ़?ॉर्म)"
_HI_BEFORE, _HI_AFTER = "(?<![\u0900-\u0963\u0971-\u097f])", "(?![\u0900-\u0963\u0971-\u097f])"
# Indonesian: the pointing word stands behind the noun ("surat ini", "tagihan baru itu")
_ID_DOC = r"(?:surat|dokumen|tagihan|faktur|pemberitahuan|e-?mail|surel|pesan|file|berkas|scan|pindaian|foto|gambar|halaman|kontrak|kuitansi|formulir|kertas)"
_TR_DOC = r"(?:mektu[pb]|belge|fatura|evrak|yaz[ıi]|e-?posta|dosya|s[öo]zle[şs]me|bildirim|tebligat|ka[ğg][ıi]t)\w*"
_ZH_DOC = "(?:\u4fe1\u4ef6|\u4fe1|\u6587\u4ef6|\u8d26\u5355|\u5e33\u55ae|\u53d1\u7968|\u767c\u7968|\u901a\u77e5\u4e66|\u901a\u77e5|\u90ae\u4ef6|\u90f5\u4ef6|\u5408\u540c|\u5355\u5b50|\u55ae\u5b50)"
_JA_DOC = "(?:\u624b\u7d19|\u66f8\u985e|\u8acb\u6c42\u66f8|\u901a\u77e5\u66f8|\u901a\u77e5|\u30e1\u30fc\u30eb|\u6587\u66f8|\u30d5\u30a1\u30a4\u30eb|\u5951\u7d04\u66f8|\u304a\u77e5\u3089\u305b|\u90f5\u4fbf)"
# Arabic: letter, letter (khitab), invoice, document (wathiqa, mustanad), file, notice, contract, paper
_AR_DOC = ("(?:\u0627\u0644)?(?:\u0631\u0633\u0627\u0644\u0629|\u0631\u0633\u0627\u0644\u0647|\u062e\u0637\u0627\u0628|\u0641\u0627\u062a\u0648\u0631\u0629|"
           "\u0648\u062b\u064a\u0642\u0629|\u0645\u0633\u062a\u0646\u062f|\u0645\u0644\u0641|\u0625\u0634\u0639\u0627\u0631|\u0627\u0634\u0639\u0627\u0631|\u0639\u0642\u062f|\u0648\u0631\u0642\u0629)")
# Persian: letter, document (sanad, madrak), bill (qabz), invoice, file, message, notice, contract, sheet
_FA_DOC = ("(?:\u0646\u0627\u0645\u0647|\u0633\u0646\u062f|\u0642\u0628\u0636|\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628|\u0641\u0627\u06a9\u062a\u0648\u0631|"
           "\u0641\u0627\u06cc\u0644|\u067e\u06cc\u0627\u0645|\u0627\u062e\u0637\u0627\u0631\u06cc\u0647|\u0627\u062e\u0637\u0627\u0631|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|\u0645\u062f\u0631\u06a9|\u0628\u0631\u06af\u0647)")

# "this letter" and its kin: one document, pointed at (the plural is _OTHER)
_THIS = re.compile(
    rf"\b(?:this|that|the\s+new|the\s+newest|the\s+latest)\s+{_EN_DOC}\b(?!-)|"
    rf"\b(?:dies(?:e[rsnm]?)?|de[rnm]\s+da|das\s+da|die\s+da|de[rnm]\s+neue[nm]?|das\s+neue|die\s+neue)\s+{_DE_DOC}\b|"
    rf"\b(?:ce|cet|cette)\s+{_FR_DOC}\b|"
    rf"\b(?:esta|este|esa|ese)\s+{_ES_DOC}\b|"
    rf"\b(?:questa|questo|quella|quello)\s+{_IT_DOC}\b|"
    rf"\b(?:esta|este|essa|esse|aquela|aquele|nesta|neste|nessa|nesse|desta|deste|dessa|desse)\s+{_PT_DOC}\b|"
    rf"\b(?:\u044d\u0442(?:\u043e|\u043e\u0442|\u0430|\u0443|\u043e\u043c|\u043e\u0439|\u0438\u043c|\u043e\u0433\u043e|\u043e\u043c\u0443)|\u0442(?:\u043e|\u043e\u0442|\u0430|\u0443|\u043e\u043c|\u043e\u0439)|\u0434\u0430\u043d\u043d(?:\u043e\u0435|\u044b\u0439|\u0430\u044f|\u0443\u044e|\u043e\u043c|\u043e\u0439|\u043e\u0433\u043e))\s+{_RU_DOC}\b|"
    rf"\b(?:bu|[şs]u)\s+{_TR_DOC}|"
    rf"{_HI_BEFORE}(?:यह|ये|इस|इसी|उस|वह|नय[ाे]|नई|नए)\s+{_HI_DOC}{_HI_AFTER}|"
    rf"(?<!\bthe )(?<!\bthis )(?<!\bthat )(?<!-)\b{_ID_DOC}(?:\s+(?:yang\s+)?(?:baru|terbaru))?\s+(?:ini|itu|tersebut)\b|\b{_ID_DOC}\s+(?:yang\s+)?(?:baru|terbaru)\b|"
    f"[\u8fd9\u9019\u90a3](?:\u5c01|\u4efd|\u5f20|\u5f35|\u4e2a|\u500b)?{_ZH_DOC}|"
    f"(?:\u3053\u306e|\u305d\u306e){_JA_DOC}|"
    f"{_NOT_AR_BEFORE}(?:\u0647\u0630\u0647|\u0647\u0630\u0627|\u062a\u0644\u0643|\u0630\u0644\u0643)\\s+{_AR_DOC}{_NOT_AR_AFTER}|"
    f"{_NOT_AR_BEFORE}(?:\u0627\u06cc\u0646|\u0627\u0648\u0646|\u0622\u0646|\u0647\u0645\u06cc\u0646)\\s*{_FA_DOC}(?![\\s\u200c]*\u0647\u0627)(?:\u06cc|\u0647)?{_NOT_AR_AFTER}",
    re.IGNORECASE)

# words that point at "it" without a noun
_POINTS = re.compile(
    r"\b(?:it|this|that|"
    r"das|dies|es|dazu|davon|darauf|darin|daraus|daf[üu]r|darum|drin|drinnen|"
    r"[çc]a|cela|ceci|"
    r"esto|eso|ello|"
    r"questo|questa|ci[òo]|"
    r"isso|isto|nisso|disso|nela|nele|"
    r"\u044d\u0442\u043e|\u044d\u0442\u043e\u0433\u043e|\u044d\u0442\u043e\u043c\u0443|\u044d\u0442\u0438\u043c|\u044d\u0442\u043e\u043c|\u043d[\u0435\u0451]\u043c|\u043d\u0435\u0433\u043e|\u043d\u0435\u0439|"
    r"bu|bunu|buna|bunun|bunda|onu|ona|[şs]unu|"
    r"ini|itu|isinya|dalamnya)\b|"
    rf"{_HI_BEFORE}(?:यह|ये|इसे|इसको|इसका|इसकी|इसके|इसमें|इससे|इस पर|वह|उसमें){_HI_AFTER}|"
    "\u5b83|\u8fd9\u662f|\u9019\u662f|\u3053\u308c|\u305d\u308c|"
    f"{_NOT_AR_BEFORE}(?:\u0647\u0630\u0627|\u0647\u0630\u0647|\u0630\u0644\u0643|\u062a\u0644\u0643|\u0639\u0644\u064a\u0647\u0627|\u0639\u0644\u064a\u0647|"
    f"\u0627\u06cc\u0646|\u0627\u06cc\u0646\u0648|\u0627\u0648\u0646|\u0622\u0646|\u0647\u0645\u06cc\u0646){_NOT_AR_AFTER}",
    re.IGNORECASE)
_QUESTION_MARK = re.compile("[?\uff1f\u061f]")

# another document, a kind of letter, several or all letters, a time span: the question is about something else
_OTHER = re.compile(
    # English
    r"\b(?:all|every|these|those|other|another|previous|earlier|older|both|any|which|my|our|a|an)\s+(?:\w+\s+)?(?:letters?|documents?|docs?|"
    r"invoices?|bills?|notices?|mails?|e-?mails?|files?|scans?|contracts?|statements?)\b|"
    r"\b(?:letters|documents|invoices|bills|notices|deadlines|dates|payments|files|mails|emails|contracts|statements)\b|"
    r"\b(?:tax|rent|insurance|electricity|power|gas|water|phone|internet|bank|doctor|dentist|school|job|salary|pension)\b|"
    r"\b(?:this|next|last)\s+(?:month|week|year|time)\b|"
    # German: another letter, a kind (also in a compound: "Stromrechnung"), several letters, my letters
    r"\b(?:alle\w*|jede[snmr]?|andere\w*|vorige\w*|fr[üu]here\w*|beide\w*|mein\w*|unser\w*|ein|eine[nm]?|kein\w*|welche\w*)\s+"
    r"(?:\w+\s+)?(?:\w*brief\w*|\w*schreiben|\w*dokument\w*|\w*rechnung\w*|\w*bescheid\w*|\w*vertrag\w*|post|mails?)\b|"
    r"\b(?:briefe|dokumente|rechnungen|bescheide|vertr[äa]ge|fristen|termine|zahlungen|unterlagen|dateien|mails)\b|"
    r"\w*(?:strom|steuer|miet|versicher|gas|wasser|telefon|handy|internet|bank|arzt|schul|lohn|gehalt|rente|kranken|kfz|auto)\w*|"
    r"\w+(?:rechnung|brief|bescheid|vertrag|mahnung|schreiben)\w*|"
    r"\b(?:diese[nm]?|n[äa]chste[nm]?|letzte[nm]?)\s+(?:monat|woche|jahr)\b|"
    # French, Spanish, Italian (Portuguese below)
    r"\b(?:tou(?:te)?s|mes|nos|ces|autres?|lettres|documents|factures|[ée]ch[ée]ances|d[ée]lais|paiements|imp[ôo]ts?|loyer|"
    r"assurance|[ée]lectricit[ée]|banque|ce\s+mois)\b|"
    r"\b(?:tod[oa]s|mis|nuestr[oa]s|est[oa]s|otr[oa]s?|cartas|documentos|facturas|plazos|pagos|impuestos?|alquiler|seguro|luz|"
    r"electricidad|banco|este\s+mes)\b|"
    r"\b(?:tutt[ie]|miei|mie|nostr[ie]|quest[ie]|altr[ie]|lettere|documenti|fatture|bollette|scadenze|pagamenti|tasse|affitto|"
    r"assicurazione|luce|elettricit[àa]|banca|questo\s+mese)\b|"
    # Portuguese
    r"\b(?:meus|minhas|nossos|nossas|estes|esses|essas|outr[oa]s?|cartas|faturas|contas|boletos|prazos|pagamentos|aluguel|"
    r"energia|este\s+m[eê]s)\b|"
    # Russian
    r"\b(?:\u0432\u0441\u0435\u0445|\u0432\u0441\u0435\u043c|\u0432\u0441\u0435\s+(?:\u043f\u0438\u0441\u044c\u043c\u0430|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b|\u0441\u0447\u0435\u0442\u0430)|\u043c\u043e\u0438|\u043c\u043e\u0438\u0445|\u043d\u0430\u0448\u0438|\u043d\u0430\u0448\u0438\u0445|\u044d\u0442\u0438|\u044d\u0442\u0438\u0445|\u0434\u0440\u0443\u0433(?:\u0438\u0435|\u0438\u0445|\u043e\u0435|\u043e\u0439|\u043e\u0433\u043e)|\u043e\u0441\u0442\u0430\u043b\u044c\u043d\w+|(?<!\b\u0438\u0437 )(?<!\b\u043e\u0442 )(?<!\b\u0434\u043b\u044f )(?<!\b\u0442\u0435\u043a\u0441\u0442 )(?<!\b\u0442\u0435\u043a\u0441\u0442\u0435 )\u043f\u0438\u0441\u044c\u043c\u0430|\u043f\u0438\u0441\u0435\u043c|\u043f\u0438\u0441\u044c\u043c\u0430\u0445|"
    r"\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u044b|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u043e\u0432|\u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0430\u0445|(?<!\b\u0438\u0437 )(?<!\b\u043f\u043e )(?<!\b\u0434\u043b\u044f )(?<!\b\u043d\u043e\u043c\u0435\u0440 )(?<!\b\u0441\u0443\u043c\u043c\u0430 )(?<!\b\u0441\u0443\u043c\u043c\u0443 )(?<!\b\u0441\u0443\u043c\u043c\u044b )(?<!\b\u043e\u043f\u043b\u0430\u0442\u044b )\u0441\u0447\u0435\u0442\u0430|\u0441\u0447\u0435\u0442\u043e\u0432|\u0441\u0447\u0435\u0442\u0430\u0445|\u0441\u0440\u043e\u043a\u0438|\u0441\u0440\u043e\u043a\u043e\u0432|\u043f\u043b\u0430\u0442\u0435\u0436\u0438|\u043f\u043b\u0430\u0442\u0435\u0436\u0435\u0439|\u043d\u0430\u043b\u043e\u0433\w*|\u0430\u0440\u0435\u043d\u0434\w+|\u0441\u0442\u0440\u0430\u0445\u043e\u0432\u043a\w+|\u044d\u043b\u0435\u043a\u0442\u0440\u0438\u0447\u0435\u0441\u0442\u0432\w+|\u0431\u0430\u043d\u043a\w*|"
    r"\u0432\s+\u044d\u0442\u043e\u043c\s+\u043c\u0435\u0441\u044f\u0446\u0435)\b|"
    # Hindi: all, other, earlier, both, which; the plural of a document word; a kind of letter; a time span
    rf"{_HI_BEFORE}(?:सभी|सारे|सारी|सब|बाक़?ी|दूसर[ाेी]|अन्य|पिछल[ाेी]|पुरान[ाेी]|दोनों|कौन ?स[ाेी]|हर|मेरे|हमारे){_HI_AFTER}|"
    r"(?:पत्रों|चिट्ठियाँ|चिट्ठियां|चिट्ठियों|दस्तावेज़?ों|बिलों|नोटिसों|फ़?ाइलें|फ़?ाइलों|तारीख़?ें|तारीख़?ों|भुगतानों)|"
    rf"{_HI_BEFORE}(?:टैक्स|आयकर|किराय[ाे]|किराए|बीमा|बीमे|बिजली|गैस|पानी|फ़?ोन|इंटरनेट|बैंक|डॉक्टर|स्कूल|नौकरी|वेतन|सैलरी|पेंशन)|"
    rf"{_HI_BEFORE}(?:इस|अगले|पिछले)\s+(?:महीने|माह|हफ़?्ते|सप्ताह|साल|वर्ष){_HI_AFTER}|"
    # Turkish
    # Indonesian: all, other, earlier, both, my letters ("surat saya"), a doubled plural; a kind of letter; a time span.
    # Not "air" (water) or "para" alone: words of other languages
    r"\b(?:semua|seluruh|setiap|tiap|kedua|beberapa|lainnya|sebelumnya|yang\s+(?:lain|mana|lama|dulu))\b|"
    rf"\b{_ID_DOC}(?:-{_ID_DOC}|\s+(?:saya|aku|kami|kita|lain))\b|\b(?:surat|dokumen|tagihan|berkas)ku\b|"
    r"\b(?:pajak|sewa|kontrakan|asuransi|listrik|pln|pdam|tagihan\s+air|telepon|ponsel|dokter|sekolah|gaji|pensiun|bpjs|tilang|"
    r"cicilan|angsuran)\b|\b(?:bulan|minggu|tahun)\s+(?:ini|depan|lalu|kemarin)\b|"
    r"\b(?:t[üu]m|b[üu]t[üu]n|hepsi\w*|di[ğg]er\w*|benim)\b|"
    r"\w*(?:mektup|belge|fatura|evrak|dosya|[öo]deme|tarih)\w*l[ae]r\w*|"
    r"\b(?:vergi|kira|sigorta|elektrik|do[ğg]algaz|banka)\w*|\bsu\b|\bbu\s+ay\b|"
    # Chinese and Japanese: all, these, other, this month; tax, rent, insurance, electricity, gas, water, bank
    "\u6240\u6709|\u5168\u90e8|\u8fd9\u4e9b|\u9019\u4e9b|\u90a3\u4e9b|\u54ea\u4e9b|\u5176\u4ed6|\u522b\u7684|\u5225\u7684|\u8fd9\u4e2a\u6708|\u9019\u500b\u6708|\u672c\u6708|"
    "\u7a0e|\u623f\u79df|\u4fdd\u9669|\u4fdd\u96aa|\u7535\u8d39|\u96fb\u8cbb|\u6c34\u8d39|\u71c3\u6c14|\u94f6\u884c|\u9280\u884c|"
    "\u3059\u3079\u3066|\u5168\u3066|\u3053\u308c\u3089|\u305d\u308c\u3089|\u4ed6\u306e|\u307b\u304b\u306e|\u4eca\u6708|"
    "\u5bb6\u8cc3|\u4fdd\u967a|\u96fb\u6c17|\u30ac\u30b9|\u6c34\u9053|"
    # Arabic: all, my letters/invoices, letters, invoices, documents, deadlines, electricity, tax, rent, insurance, bank
    f"{_NOT_AR_BEFORE}(?:\u0643\u0644|\u062c\u0645\u064a\u0639|\u0631\u0633\u0627\u0626\u0644\\w*|\u0641\u0648\u0627\u062a\u064a\u0631\\w*|"
    f"\u0648\u062b\u0627\u0626\u0642\\w*|\u0645\u0633\u062a\u0646\u062f\u0627\u062a\\w*|\u0645\u0648\u0627\u0639\u064a\u062f\\w*|\u0627\u0644\u0643\u0647\u0631\u0628\u0627\u0621|"
    f"\u0643\u0647\u0631\u0628\u0627\u0621|\u0627\u0644\u0636\u0631\u064a\u0628\u0629|\u0636\u0631\u064a\u0628\u0629|\u0627\u0644\u0625\u064a\u062c\u0627\u0631|\u0627\u0644\u062a\u0623\u0645\u064a\u0646|"
    f"\u0627\u0644\u0628\u0646\u0643|\u0641\u0627\u062a\u0648\u0631\u0629|\u0627\u0644\u0641\u0627\u062a\u0648\u0631\u0629){_NOT_AR_AFTER}|"
    # Persian: all, the plural "-ha" of a document word, electricity, gas, water, tax, rent, insurance, bank, other
    f"{_NOT_AR_BEFORE}(?:\u0647\u0645\u0647|\u062a\u0645\u0627\u0645|\u0628\u0642\u06cc\u0647|\u062f\u06cc\u06af\u0631|\u0645\u0627\u0644\u06cc\u0627\u062a|"
    f"\u0627\u062c\u0627\u0631\u0647|\u0628\u06cc\u0645\u0647|\u0628\u0627\u0646\u06a9|\u0628\u0631\u0642|\u06af\u0627\u0632|\u0622\u0628|\u0645\u0647\u0644\u062a[\\s\u200c]*\u0647\u0627){_NOT_AR_AFTER}|"
    f"{_FA_DOC}[\\s\u200c]*\u0647\u0627",
    re.IGNORECASE)

# Chinese and Japanese have no spaces to count words by: a question with no object at all is one of these
_CJK_NO_OBJECT = re.compile(
    "\u6211?(?:\u8981|\u9700\u8981|\u5f97)?\u4ed8\u591a\u5c11|\u8981\u4ea4\u591a\u5c11|"
    "\u3044\u304f\u3089(?:\u6255|\u652f\u6255)|\u4f55\u3092\u3059\u308c\u3070")
_CJK = re.compile("[\u3040-\u30ff\u3400-\u9fff]")

# the little words of a question about "it": what it wants, what to pay and by when, whether it is real, a reply to it.
# Folded (lower case, no accents); with the stop words of the search (rag_service) also allowed.
_ALLOWED = set((
    # English
    "what whats does do did want wants from me i my have has to pay paid owe much many and by when until is it this that "
    "real genuine fake scam fraud legit legitimate or a an the reply answer write short brief please say says mean means "
    "need must should can could about in there anything something explain tell who sent send sends due deadline date "
    "one new newest latest just added how why where which will would of for with on be are am you us me some respond "
    "letter document doc file scan photo picture mail email e message page "
    # German
    "was will wollen moechte von mir ich muss muessen wie viel bis wann ist das echt oder betrug schreib schreibe mir "
    "bitte eine einen kurze kurzen antwort darauf steht da drin drinnen und machen tun zahlen bezahlen dieser diese dieses "
    "diesen diesem es dazu davon darin daraus dafuer darum soll sollte kann koennen gefaelscht falsch frist zahlen "
    "erklaer erklaere sag sage worum geht wer hat geschickt neue neuen neues den der dem die eigentlich denn noch "
    "brief schreiben dokument post nachricht datei seite ab absender betrag faellig "
    # French
    "que quoi veut veulent me moi cette ce cet combien dois je payer et avant quand est vrai ou une arnaque reponse courte "
    "ecris ecrire reponds faire faut il y a lettre courrier document qui envoye cela ca ceci c dedans quel quelle date "
    "s agit de du l en des un dit demande attend pour jusqu au "
    # Spanish
    "que quiere esta este de mi cuanto tengo pagar y hasta cuando es real o estafa escribe respuesta corta por favor esto eso "
    "hacer hay carta documento quien envio dice debo pide para el la un una lo plazo "
    # Italian
    "cosa vuole da me questa questo lettera quanto devo pagare ed e entro quando vero truffa scrivi risposta breve per favore "
    "fare chi ha mandato dice chiede mi cio documento una un il lo la di scadenza "
    # Portuguese (folded)
    "o que quer querem de mim esta este essa esse carta documento quanto tenho preciso devo pagar e ate quando verdadeira "
    "verdadeiro real ou golpe fraude escreva resposta curta por favor isso isto fazer tem quem enviou mandou diz pede para a "
    "um uma prazo vence me eu do da no na nela nele sobre qual responda responder significa conta fatura boleto "
    # Russian
    "\u0447\u0442\u043e \u0447\u0435\u0433\u043e \u0445\u043e\u0447\u0435\u0442 \u0445\u043e\u0442\u044f\u0442 \u043e\u0442 \u043c\u0435\u043d\u044f \u044d\u0442\u043e \u044d\u0442\u043e\u0442 \u044d\u0442\u0430 \u043f\u0438\u0441\u044c\u043c\u043e \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442 \u0441\u043a\u043e\u043b\u044c\u043a\u043e \u043c\u043d\u0435 \u043d\u0443\u0436\u043d\u043e \u043d\u0430\u0434\u043e \u0434\u043e\u043b\u0436\u0435\u043d \u0434\u043e\u043b\u0436\u043d\u0430 \u0437\u0430\u043f\u043b\u0430\u0442\u0438\u0442\u044c \u043f\u043b\u0430\u0442\u0438\u0442\u044c \u0438 \u0434\u043e "
    "\u043a\u043e\u0433\u0434\u0430 \u043a\u0430\u043a\u043e\u0433\u043e \u0447\u0438\u0441\u043b\u0430 \u043d\u0430\u0441\u0442\u043e\u044f\u0449\u0435\u0435 \u043f\u043e\u0434\u043b\u0438\u043d\u043d\u043e\u0435 \u0438\u043b\u0438 \u043c\u043e\u0448\u0435\u043d\u043d\u0438\u0447\u0435\u0441\u0442\u0432\u043e \u043e\u0431\u043c\u0430\u043d \u043d\u0430\u043f\u0438\u0448\u0438 \u043d\u0430\u043f\u0438\u0448\u0438\u0442\u0435 \u043e\u0442\u0432\u0435\u0442 \u043a\u0440\u0430\u0442\u043a\u0438\u0439 \u043a\u043e\u0440\u043e\u0442\u043a\u0438\u0439 \u043f\u043e\u0436\u0430\u043b\u0443\u0439\u0441\u0442\u0430 "
    "\u0441\u0434\u0435\u043b\u0430\u0442\u044c \u0434\u0435\u043b\u0430\u0442\u044c \u0435\u0441\u0442\u044c \u043a\u0442\u043e \u043e\u0442\u043f\u0440\u0430\u0432\u0438\u043b \u043f\u0440\u0438\u0441\u043b\u0430\u043b \u0433\u043e\u0432\u043e\u0440\u0438\u0442\u0441\u044f \u043d\u0430\u043f\u0438\u0441\u0430\u043d\u043e \u043f\u0440\u043e\u0441\u0438\u0442 \u043f\u0440\u043e\u0441\u044f\u0442 \u0442\u0440\u0435\u0431\u0443\u0435\u0442 \u0442\u0440\u0435\u0431\u0443\u044e\u0442 \u0434\u043b\u044f \u0432 \u043d\u0430 \u043e \u043e\u0431 \u043f\u043e \u0441\u0440\u043e\u043a "
    "\u043e\u043f\u043b\u0430\u0442\u044b \u0437\u0430 \u043d\u0435 \u043b\u0438 \u044f \u043c\u044b \u0441 \u044d\u0442\u0438\u043c \u043d\u0435\u043c \u043e\u0437\u043d\u0430\u0447\u0430\u0435\u0442 \u0437\u043d\u0430\u0447\u0438\u0442 \u043e\u0442\u0432\u0435\u0442\u044c \u043e\u0442\u0432\u0435\u0442\u0438\u0442\u044c \u0441\u0447\u0435\u0442 \u0443\u0432\u0435\u0434\u043e\u043c\u043b\u0435\u043d\u0438\u0435 \u0442\u0443\u0442 \u0437\u0434\u0435\u0441\u044c \u0442\u0430\u043c \u0432\u043d\u0443\u0442\u0440\u0438 "
    "\u043e\u043f\u043b\u0430\u0442\u0438\u0442\u044c \u043a\u0430\u043a\u043e\u0439 \u043a\u0430\u043a\u0430\u044f \u0441\u0443\u043c\u043c\u0430 \u0441\u0443\u043c\u043c\u0443 \u043f\u0438\u0441\u044c\u043c\u0435 \u043f\u0438\u0441\u044c\u043c\u0430 \u0434\u043e\u043a\u0443\u043c\u0435\u043d\u0442\u0435 \u0441\u0447\u0435\u0442\u0430 \u0441\u0447\u0435\u0442\u0435 \u0447\u0435\u043c \u0438\u0437 \u043e\u0431\u044a\u044f\u0441\u043d\u0438 \u043e\u0431\u044a\u044f\u0441\u043d\u0438\u0442\u0435 \u043e\u0441\u0442\u0430\u043b\u043e\u0441\u044c "
    # Hindi
    "यह ये इस इसे इसको इसका इसकी इसके इसमें इससे वह उसमें पत्र चिट्ठी दस्तावेज़ फ़ाइल स्कैन फ़ोटो मेल ईमेल संदेश मैसेज पेज क्या कितना कितनी कितने कब "
    "कौन किसने कहाँ कहां क्यों कैसे मुझे मुझसे मुझको मैं हम हमें चाहता चाहते चाहती चाहिए है हैं था हो करना करनी होगा होगी पड़ेगा पड़ेगी देना देनी "
    "देने चुकाना चुकानी भरना भरनी भुगतान तक और या असली नक़ली फ़र्ज़ी धोखाधड़ी धोखा सही जवाब उत्तर छोटा छोटी संक्षिप्त सा सी लिखें लिखिए लिखो "
    "लिख दें दो दीजिए कृपया बताएं बताएँ बताइए बताओ बता समझाएँ समझाएं समझाइए समझा मतलब लिखा कहा गया भेजा भेजी से का की के को में पर लिए "
    "अंतिम आख़िरी तारीख़ तिथि राशि रक़म एक नया नई नए अभी वाला वाली जोड़ा जोड़ी हुआ हुई करूँ करूं करें दूँ दूं नहीं तो बारे अंदर ज़रूरी कुछ कोई "
    "भी ही न ना अब क्या-क्या इसपर कह रहा रही रहे जाना चाहिए "
    # Turkish
    "bu mektup benden ne istiyor kadar ödemem ödemeliyim ödemek gerekiyor ve zamana gerçek mi yoksa dolandırıcılık "
    "kısa cevap yaz lütfen bunu buna bunun onu ona belge kim gönderdi yapmam yapmalıyım içinde neler var son tarih "
    "mektubu belgesi istiyorlar zaman "
    # Arabic (folded and without the article): what, want(s), from me, this, letter, how much, must, pay, until, when,
    # real, fraud, or, write, reply, short, please, it, who, sent, do
    "\u0645\u0627\u0630\u0627 \u062a\u0631\u064a\u062f \u064a\u0631\u064a\u062f \u0645\u0646\u064a \u0647\u0630\u0647 \u0647\u0630\u0627 "
    "\u0631\u0633\u0627\u0644\u0629 \u062e\u0637\u0627\u0628 \u0643\u0645 \u064a\u062c\u0628 \u0627\u0646 \u0623\u0646 \u0627\u062f\u0641\u0639 \u0623\u062f\u0641\u0639 "
    "\u062d\u062a\u0649 \u0645\u062a\u0649 \u0648\u062d\u062a\u0649 \u0647\u0644 \u062d\u0642\u064a\u0642\u064a \u062d\u0642\u064a\u0642\u064a\u0629 \u0627\u062d\u062a\u064a\u0627\u0644 \u0623\u0645 \u0627\u0645 "
    "\u0627\u0643\u062a\u0628 \u0631\u062f \u0631\u062f\u0627 \u0642\u0635\u064a\u0631 \u0642\u0635\u064a\u0631\u0627 \u0645\u0646 \u0641\u0636\u0644\u0643 \u0639\u0644\u064a\u0647\u0627 \u0639\u0644\u064a\u0647 "
    "\u0644\u064a \u0645\u0646 \u0623\u0631\u0633\u0644 \u0627\u0631\u0633\u0644 \u0623\u0641\u0639\u0644 \u0627\u0641\u0639\u0644 \u0645\u0627 \u0641\u064a\u0647\u0627 \u0648\u062b\u064a\u0642\u0629 "
    # Persian: this, letter, from, me, what, wants, how much, must, pay, until, when, real, is, or, fraud, write, reply,
    # short, please, to it, who, sent, do
    "\u0627\u06cc\u0646 \u0646\u0627\u0645\u0647 \u0627\u0632 \u0645\u0646 \u0686\u0647 \u0645\u06cc \u062e\u0648\u0627\u0647\u062f \u0686\u0642\u062f\u0631 \u0628\u0627\u06cc\u062f "
    "\u0628\u067e\u0631\u062f\u0627\u0632\u0645 \u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u0645 \u062a\u0627 \u06a9\u06cc \u0648\u0627\u0642\u0639\u06cc \u0627\u0633\u062a \u06cc\u0627 "
    "\u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0628\u0646\u0648\u06cc\u0633 \u062c\u0648\u0627\u0628 \u06a9\u0648\u062a\u0627\u0647 \u0644\u0637\u0641\u0627 \u0628\u0647\u0634 "
    "\u0628\u0631\u0627\u06cc\u0634 \u06a9\u06cc \u0641\u0631\u0633\u062a\u0627\u062f\u0647 \u0686\u06cc \u0686\u06cc\u0647 \u062a\u0648\u0634 \u0647\u0633\u062a \u06cc\u06a9 \u0648 \u0633\u0646\u062f "
    "\u0631\u0627 \u0627\u06cc\u0646\u0648 \u0627\u0648\u0646 \u0622\u0646").split())


# Indonesian: its little words are words of other languages too ("total", "tempo", "dan", "di", "data"), so they count
# only in a question with an Indonesian word in it (_INDONESIAN; not "ini" or "itu" alone: "the file ini")
_ALLOWED_ID = set((
    "apa apakah apaan yang surat dokumen file berkas scan foto gambar email surel pesan halaman tagihan ini itu tersebut dari saya "
    "aku kami gue mau ingin inginkan diinginkan diminta minta meminta maksud maksudnya isi isinya berapa banyak harus perlu wajib "
    "bayar membayar dibayar dibayarkan dan atau kapan sampai hingga paling lambat tenggat tenggatnya batas waktu jatuh tempo "
    "temponya tanggal tgl asli palsu penipuan benar benarkah beneran sungguhan tolong mohon tulis tuliskan buat buatkan balas balasan "
    "membalas jawab jawaban menjawab singkat pendek ringkas jelaskan jelasin terangkan arti artinya siapa pengirim pengirimnya "
    "mengirim mengirimnya dikirim kirim lakukan dilakukan melakukan di dalam dalamnya tentang untuk utk dengan dgn ke kepada pada bisa "
    "dapat ada tidak tdk nggak gak enggak bukan ya kah sih dong nih deh gimana bagaimana kenapa mengapa mana baru terbaru saja aja "
    "tadi barusan ditambahkan jumlah jumlahnya total totalnya bilang katanya dikatakan menyebutkan tertulis sebenarnya jadi lalu "
    "terus sesuatu saya-nya nya yg sudah udah belum akan sekarang dulu oleh sebuah satu hal soal mengenai anda kamu").split())
_INDONESIAN = re.compile(r"\b(?:apa|apakah|apaan|yang|yg|saya|aku|surat|berapa|maksudnya|artinya|asli|palsu|dibayar|temponya|kapan|bayar|harus|tolong|mohon|gimana|bagaimana|"
                         r"nggak|gak|tidak|untuk|dengan|penipuan|siapa|kenapa|mengapa|isinya|balasan)\b", re.IGNORECASE)


def _fold(text: str) -> str:
    text = unicodedata.normalize("NFKC", text or "").lower()
    text = text.translate({0x0643: "\u06a9", 0x064a: "\u06cc", 0x0649: "\u06cc", 0x0629: "\u0647", 0x0623: "\u0627",
                           0x0625: "\u0627", 0x0622: "\u0622", 0x200c: " ", 0x0640: None})
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), ("ı", "i")):
        text = text.replace(a, b)
    return "".join(c for c in unicodedata.normalize("NFD", text) if not unicodedata.combining(c))


def _allowed() -> Set[str]:
    from app.services.rag_service import ENGLISH_STOP_WORDS, GERMAN_STOP_WORDS, OTHER_STOP_WORDS
    return {_fold(w) for w in _ALLOWED | ENGLISH_STOP_WORDS | GERMAN_STOP_WORDS | OTHER_STOP_WORDS}


def _known(word: str, allowed: Set[str]) -> bool:
    if word in allowed or word.isdigit():
        return True
    if re.match(f"[{_AR}]", word):
        # Arabic joins "and", "with", "for", "so" and the article to the word; Persian "mi-" and "be-" to the verb
        for prefix in ("\u0648\u0627\u0644", "\u0628\u0627\u0644", "\u0627\u0644", "\u0644\u0644", "\u0648", "\u0641", "\u0628", "\u0644"):
            if word.startswith(prefix) and len(word) - len(prefix) >= 2 and word[len(prefix):] in allowed:
                return True
    return False


def points_at_one(message: str) -> bool:
    """The question is about one document it does not name: "this letter", "it", "das", "darauf", or no object at all
    ("Wie viel muss ich zahlen und bis wann?"). False for a question about another document, a kind of letter, several
    or all letters, or any other subject."""
    text = (message or "").strip()
    if not text:
        return False
    this = _THIS.search(text)
    rest = _THIS.sub(" ", text)
    if _OTHER.search(rest):
        return False
    if _CJK.search(text):
        # no words to check one by one: only "this letter", "it", or a question without an object, with no other subject
        return bool(this or _POINTS.search(rest) or _CJK_NO_OBJECT.search(rest))
    # a Hindi word with its vowel signs, which are no letters for \w
    words = re.findall(r"(?:[^\W_][\u0900-\u0903\u093a-\u094f\u0962\u0963]*)+", _fold(rest))
    if len(words) > MAX_WORDS:
        return False
    allowed = _allowed() | _ALLOWED_ID if _INDONESIAN.search(rest) or (this and _INDONESIAN.search(text)) else _allowed()
    if not all(_known(w, allowed) for w in words):
        return False
    return bool(this or _POINTS.search(rest) or _QUESTION_MARK.search(text))


def names_other(message: str) -> bool:
    """The question is about another document, a kind of letter, several or all letters ("my documents", "all
    letters", "the electricity bill"), not about the one in front of the user."""
    return bool(_OTHER.search(_THIS.sub(" ", (message or "").strip())))


def fresh_documents(db, chat_id: Optional[int], workspace_id: int, user_id: int, ids: Optional[Iterable[int]],
                    now: Optional[datetime] = None) -> List[tuple]:
    """[(filename, filepath)] of the documents added to this chat after its last answer: of ids (the uploads the page
    showed in this chat), those of the workspace that are read and not in the trash; with ids None, in a chat without an
    answer, the user's own documents of the last FALLBACK_MINUTES."""
    from app.db import models
    now = now or datetime.utcnow()
    last = None
    if chat_id:
        last = (db.query(models.Message.created_at).filter(models.Message.chat_id == chat_id,
                                                           models.Message.role == "assistant")
                .order_by(models.Message.created_at.desc()).first())
        last = last[0] if last else None
    q = db.query(models.Document.filename, models.Document.filepath, models.Document.created_at).filter(
        models.Document.workspace_id == workspace_id, models.Document.status == models.DocStatus.INDEXED,
        models.Document.trashed_at.is_(None))
    if ids is None:
        if last is not None:
            return []
        q = q.filter(models.Document.added_by == user_id,
                     models.Document.created_at >= now - timedelta(minutes=FALLBACK_MINUTES))
    else:
        ids = [int(i) for i in ids if isinstance(i, int) and not isinstance(i, bool)][:MAX_FRESH]
        if not ids:
            return []
        q = q.filter(models.Document.id.in_(ids))
        q = q.filter(models.Document.created_at > last) if last is not None else q.filter(
            models.Document.created_at >= now - timedelta(minutes=FRESH_MINUTES))
    rows = q.order_by(models.Document.created_at.desc()).limit(MAX_FRESH).all()
    return [(name, path) for name, path, _ in rows if name and path]


def prompt_note(names: Iterable[str]) -> str:
    """The line that says which document "this" is (in English, like the other notes of the prompt)."""
    names = [n for n in dict.fromkeys(names or []) if n]
    if not names:
        return ""
    if len(names) == 1:
        return (f"The user has just added the document [{names[0]}] to this chat. This question does not name a document: "
                f"\"this letter\", \"this document\", \"it\" or a question without an object means [{names[0]}]. Answer it "
                "from that document, not from the other documents.")
    listed = ", ".join(f"[{n}]" for n in names)
    return (f"The user has just added {len(names)} documents to this chat: {listed}. This question does not say which of "
            "them it means: answer it for each of them, by name, or ask which one is meant. Do not pick one silently.")


def prepare(ct) -> None:
    """Sets ct.fresh_names (the documents the question means, as named) and ct.fresh_note; a question about the fresh
    document is searched alone, not with the question before it (follow_up.py)."""
    ct.fresh_names, ct.fresh_note = set(), ""
    req = ct.req
    if getattr(ct, "tool_result_turn", False) or getattr(ct, "no_documents", False) or getattr(req, "page", None) is not None:
        return
    if not points_at_one(req.message):
        return
    from app.services import named_files
    from app.db import models
    try:
        chat_obj = getattr(ct, "chat_obj", None)
        fresh = fresh_documents(ct.db, getattr(chat_obj, "id", None), req.workspace_id, ct.current_user.id,
                                getattr(req, "fresh_document_ids", None))
        if not fresh:
            return
        names = [n for n, _ in ct.db.query(models.Document.filename, models.Document.id).filter(
            models.Document.workspace_id == req.workspace_id).all() if n]
    except Exception:
        return
    if named_files.named(req.message, names):
        return  # the question names a file itself
    ct.fresh_names = {name for name, _ in fresh}
    ct.fresh_note = prompt_note(sorted(ct.fresh_names))
    ct.retrieval_query, ct.matched_filepaths, ct.follow_up_question = req.message, [], None
