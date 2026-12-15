"""Questions about a whole document ("Summarise the book", "Worum geht es?", "总结一下这份文件") and about its end, in the ten
languages of the app (2.8.1).

The layered summaries of a large document (summaries.py) are only handed to the model for such a question. Before 2.8.1
the words were English and German, with a few French, Spanish, Italian and Turkish stems: "要約してください",
"总结一下" or a Persian or Arabic "summarise the book" got five passages of a 300-page document instead of its summary.
Arabic script in escapes (docs/RULES.md, R2).
"""
import re

_LATIN = (
    r"summar|zusammenfass|fass\w* .{0,60}zusammen|überblick|overview|outline|"
    r"how does .{0,60}\bend\b|\bending\b|wie endet|wie geht .{0,40} aus|\bschluss\b|\bend of the (book|story|novel)|"
    r"\b(whole|entire) (book|document|novel|story|text|report)\b|ganze[nmrs]? (buch|roman|dokument|text|geschichte|bericht)|gesamte[nmrs]?\b|"
    r"main (characters?|themes?|points?|ideas?|people)|hauptfigur|hauptperson|"
    r"\ball (the )?(characters|people|persons|chapters|names)\b|alle (personen|figuren|kapitel|namen)|"
    r"\bwho are the\b|\bname the\b|\blist (the|all)\b|wer sind die|nenne (die|alle)|"
    r"\brole (of|do|does|did)\b|welche rolle|\bthemes?\b|\bthema\b|worum geht|what is .{0,60} about\b|"
    r"in (two|three|four|five|\d+) sentences|in (zwei|drei|vier|fünf|\d+) sätzen|"
    r"résum|resum|riassun|riassum|sintesi|özet|"
    # French, Spanish, Italian, Turkish
    r"de quoi (parle|traite)|vue d.ensemble|aperçu|personnages? principa\w*|tout le (livre|document|roman|texte)|"
    r"comment (se termine|finit)|en (deux|trois|quatre|cinq|\d+) phrases|"
    r"de qué (trata|va)|visión general|personajes principales|todo el (libro|documento|texto)|cómo (termina|acaba)|"
    r"en (dos|tres|cuatro|cinco|\d+) frases|"
    r"di (che )?cosa (parla|tratta)|panoramica|personaggi principali|tutto il (libro|documento|testo)|come finisce|"
    r"in (due|tre|quattro|cinque|\d+) frasi|"
    r"ne hakkında|neyi anlatıyor|genel bakış|ana karakter\w*|(tüm|bütün) (kitap|belge|metin)\w*|nasıl bitiyor|"
    # Chinese, Japanese
    r"总结|總結|概括|摘要|概述|归纳|歸納|主要内容|主要內容|讲了什么|講了什麼|讲的是什么|关于什么|關於什麼|大意|全文|整本|"
    r"主要人物|结局|結局|"
    r"要約|まとめ|要点|概要|あらすじ|何について|主な内容|全体|登場人物|結末"
)
# Arabic: summarise, summary, what is it about, the main idea / points, overview, main characters, how does it end;
# Persian: summary, summing up, what is it about, main subject / points, main characters, the end
_ARABIC_SCRIPT = (
    "\u0644\u062e\u0635|\u0644\u062e\u0651\u0635|\u0645\u0644\u062e\u0635|\u062a\u0644\u062e\u064a\u0635|"
    "\u062e\u0644\u0627\u0635\u0629|\u0639\u0646 \u0645\u0627\u0630\u0627|\u0645\u0627\u0630\u0627 \u064a\u062a\u0646\u0627\u0648\u0644|"
    "\u0627\u0644\u0641\u0643\u0631\u0629 \u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629|"
    "\u0627\u0644\u0646\u0642\u0627\u0637 \u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629|\u0646\u0638\u0631\u0629 \u0639\u0627\u0645\u0629|"
    "\u0627\u0644\u0634\u062e\u0635\u064a\u0627\u062a \u0627\u0644\u0631\u0626\u064a\u0633\u064a\u0629|"
    "\u0643\u064a\u0641 (?:\u064a\u0646\u062a\u0647\u064a|\u062a\u0646\u062a\u0647\u064a)|"
    "\u062e\u0644\u0627\u0635\u0647|\u062c\u0645\u0639[\u200c ]?\u0628\u0646\u062f\u06cc|"
    "(?:\u062f\u0631\u0628\u0627\u0631\u0647|\u062f\u0631 \u0645\u0648\u0631\u062f) \u0686\u06cc\u0633\u062a|"
    "\u0645\u0648\u0636\u0648\u0639 \u0627\u0635\u0644\u06cc|\u0646\u06a9\u0627\u062a \u0627\u0635\u0644\u06cc|"
    "\u0634\u062e\u0635\u06cc\u062a[\u200c ]?\u0647\u0627\u06cc \u0627\u0635\u0644\u06cc|"
    "\u0686\u0637\u0648\u0631 \u062a\u0645\u0627\u0645 \u0645\u06cc[\u200c ]?\u0634\u0648\u062f"
)
WHOLE_DOCUMENT = re.compile(_LATIN + "|" + _ARABIC_SCRIPT, re.IGNORECASE)

# the end of the story: the last sections are added to the summary of the whole
ENDING = re.compile(
    r"\bend(s|ing)?\b|endet|\bende\b|\bschluss\b|ausgeht|\bfin\b|finale?\b|son(u|unda)|termin[ae]|acaba|finisce|"
    r"结局|結局|结尾|結尾|最后|最後|結末|"
    "\u0627\u0644\u0646\u0647\u0627\u064a\u0629|\u064a\u0646\u062a\u0647\u064a|\u062a\u0646\u062a\u0647\u064a|"
    "\u067e\u0627\u06cc\u0627\u0646|\u062a\u0645\u0627\u0645 \u0645\u06cc",
    re.IGNORECASE)


# A summary of the documents or a question about all of them (narrower than WHOLE_DOCUMENT: "What is the letter
# about the household insurance?" asks about one thing). The "no good source" check never leaves the passages of such
# a question out (api/chat.py, MSI 12 Dec 2026: "brief summary of my documents" in en, es and fr got no document).
SUMMARY = re.compile(
    r"summar|zusammenfass|fass\w* .{0,60}zusammen|überblick|overview|résum|resum|riassun|riassum|sintesi|özet|"
    r"vue d.ensemble|aperçu|visión general|panoramica|genel bakış|"
    r"\ball (?:of )?(?:my |our |the )?(?:documents|files|letters)\b|alle (?:meine[n]? |unsere[n]? )?(?:dokumente|dateien|briefe)|"
    r"tous (?:mes|nos|les) (?:documents|fichiers)|todos (?:mis|los) (?:documentos|archivos)|"
    r"tutti i (?:miei )?(?:documenti|file)|(?:tüm|bütün) belge|"
    r"总结|總結|概括|摘要|概述|要約|まとめ|概要|"
    "\u0644\u062e\u0635|\u0644\u062e\u0651\u0635|\u0645\u0644\u062e\u0635|\u062a\u0644\u062e\u064a\u0635|"
    "\u062e\u0644\u0627\u0635\u0629|\u0646\u0638\u0631\u0629 \u0639\u0627\u0645\u0629|"
    "\u062e\u0644\u0627\u0635\u0647|\u062c\u0645\u0639[\u200c ]?\u0628\u0646\u062f\u06cc",
    re.IGNORECASE)


# Several documents at once: "the three documents", "alle Unterlagen", "i tre documenti", "\u00dc\u00e7 belgeyi", "\u8fd9\u4e09\u4efd\u6587\u4ef6",
# the Persian "these three documents" and the Arabic "the three documents" (MSI kit, 2.8.1-beta.3 Q1). With a summary
# question this is a summary of all of them, not of one letter ("Riassumi l'avviso TARI.").
SEVERAL = re.compile(
    r"\b(?:documents|files|letters|two|three|four|five|all|both|"
    r"dokumente|dateien|briefe|unterlagen|zwei|drei|vier|f\u00fcnf|alle|beide|"
    r"fichiers|lettres|deux|trois|quatre|cinq|tous|toutes|"
    r"documentos|archivos|cartas|dos|tres|cuatro|cinco|todos|todas|"
    r"documenti|lettere|due|tre|quattro|cinque|tutti|tutte|"
    r"belgeler\w*|dosyalar\w*|iki|\u00fc\u00e7|d\u00f6rt|be\u015f|t\u00fcm|b\u00fct\u00fcn|hepsi\w*)\b|"
    "\u8fd9\u4e9b|\u9019\u4e9b|\u6240\u6709|\u5168\u90e8|[\u4e24\u5169\u4e8c\u4e09\u56db\u4e9423-9][ ]?[\u4efd\u4e2a\u500b\u5c01]|"
    "\u3059\u3079\u3066|\u5168\u3066|[\u4e8c\u4e09\u56db\u4e9423-9\uff12-\uff19][ ]?\u3064|\u66f8\u985e|"
    "\u0627\u0633\u0646\u0627\u062f|\u0633\u0646\u062f[\u200c ]?\u0647\u0627|\u0645\u062f\u0627\u0631\u06a9|\u0647\u0645\u0647|"
    "(?<!\\S)(?:\u062f\u0648|\u0633\u0647|\u0686\u0647\u0627\u0631)(?!\\S)|"
    "\u0627\u0644\u0648\u062b\u0627\u0626\u0642|\u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a|"
    "\u0627\u0644\u0645\u0644\u0641\u0627\u062a|\u0627\u0644\u0631\u0633\u0627\u0626\u0644|\u062c\u0645\u064a\u0639|"
    "\u0627\u0644\u062b\u0644\u0627\u062b",
    re.IGNORECASE)


def names_several(message: str) -> bool:
    """Does the question speak of several documents at once ("the three documents", "all my letters")?"""
    return bool(SEVERAL.search(message or ""))


def is_summary_question(message: str) -> bool:
    return bool(SUMMARY.search(message or ""))


def is_whole_document_question(message: str) -> bool:
    return bool(WHOLE_DOCUMENT.search(message or ""))
