"""The names of the prompt's parts, kept out of the answer (#639).

The prompt used English headings for its parts ("--- Available files in this workspace ---"), and a model quoted one in
a Spanish answer (MSI, es Q27: 'En la secci\u00f3n de "Available files" se mencionan ...'). The parts are now separated by
short markers in square brackets, with a rule not to name them, and an answer that names a part anyway (a marker, one
of the old headings, or a heading translated into the language of the answer) gets "your documents" in its place, in
the language of the answer (answer_sanitizer.without_prompt_names).

Persian and Arabic words are written as escapes here: scripts/check-languages.py keeps Arabic script out of the code.
"""
import re

# the markers of the parts of the prompt (api/chat.py)
RULE = ("(The markers in square brackets below only separate the parts of this message. Never name a marker or any "
        "other heading of this message in your answer; say \"your documents\" in the language of the answer instead.)")
FILES = RULE + "\n[file list]"
KB_FILES = "[knowledge base file list]"
PASSAGES = "[passages]"
KB_PASSAGES = "[knowledge base passages]"
WEB = "[web results]"

_QUOTE = "[\"'\u201c\u201d\u201e\u2018\u2019\u00ab\u00bb\u300c\u300d\u300e\u300f*_`]*"

# names a model can only have from the prompt: the markers, and the old headings with their own words
_MARKER = r"\[(?:(?:knowledge base )?(?:file list|passages)|web results)\]"
_OLD = (r"(?:Available\s+files\s+in\s+(?:this\s+workspace|(?:the\s+)?Personal\s+KB)|Personal\s+KB\s+files)")
# a heading in a few words, in English or translated into an answer language: only in quotation marks (as words of
# their own they are ordinary words: "the available files are ...")
_TRANSLATED = ("Available files|File list|Archivos disponibles|Lista de archivos|Verf\u00fcgbare Dateien|Dateiliste|"
               "Fichiers disponibles|Liste des fichiers|File disponibili|Elenco dei file|Mevcut dosyalar|Dosya listesi|"
               "\u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u0645\u0648\u062c\u0648\u062f|"   # fa: available files
               "\u0641\u0627\u06cc\u0644\u0647\u0627\u06cc \u0645\u0648\u062c\u0648\u062f|"
               "\u0627\u0644\u0645\u0644\u0641\u0627\u062a \u0627\u0644\u0645\u062a\u0627\u062d\u0629|"   # ar: available files
               "\u53ef\u7528\u6587\u4ef6|\u6587\u4ef6\u5217\u8868|"                                         # zh
               "\u5229\u7528\u53ef\u80fd\u306a\u30d5\u30a1\u30a4\u30eb|\u30d5\u30a1\u30a4\u30eb\u4e00\u89a7")  # ja
_QUOTED = (r"[\"'\u201c\u201d\u201e\u2018\u2019\u00ab\u00bb\u300c\u300e*`]+[ \u00a0\u202f]?(?:" + _TRANSLATED + r")"
           r"[ \u00a0\u202f]?[\"'\u201c\u201d\u201e\u2018\u2019\u00ab\u00bb\u300d\u300f*`]+")
_NAME = r"(?:" + _QUOTE + r"(?:" + _MARKER + "|" + _OLD + r")" + _QUOTE + "|" + _QUOTED + ")"

# the words around a name: "la secci\u00f3n de ...", "im Abschnitt ...", "the ... section", "... b\u00f6l\u00fcm\u00fcnde", "...\u90e8\u5206"
_ARTICLE = r"(?:\b(?:the|la|el|le|il|lo|die|der|den|dem|das)\s+)?"
_SECTION = (r"(?:section|part|list|secci\u00f3n|apartado|parte|lista|Abschnitt|Bereich|Liste|rubrique|liste|sezione|"
            r"elenco)")
_LEAD = (r"(?:(?P<im>\bim)\s+" + _SECTION + r"\s+|" + _ARTICLE + _SECTION + r"\s+(?:(?:of|de|del|du|des|della|di|von)\s+)?"
         r"|(?:\u062f\u0631\s+)?(?:\u0628\u062e\u0634|(?:\u0627\u0644)?\u0642\u0633\u0645)\s+|" + _ARTICLE + ")")
_TAIL = (r"(?:\s+(?:section|list)\b|\s+(?P<tr>b\u00f6l\u00fcm\u00fcnde|k\u0131sm\u0131nda|listesinde)|"
         r"\s+(?:b\u00f6l\u00fcm\u00fc|listesi)\b|\s*(?:\u90e8\u5206|\u30bb\u30af\u30b7\u30e7\u30f3|\u6b04)(?:\u4e2d|\u306b|\u3067)?)?")
_IN_TEXT = re.compile(_LEAD + _NAME + _TAIL, re.IGNORECASE)
_ONLY = re.compile(r"^[\s\-\u2550=*#_>]*(?:" + _MARKER + "|" + _OLD + r")[\s\-\u2550=*#_:]*$", re.IGNORECASE)
_CHEAP = re.compile(r"\[(?:file|passages|web|knowledge)|vailable|ersonal KB|" + _TRANSLATED, re.IGNORECASE)


def scrub(text: str, meant: str = "your documents") -> str:
    """The text with the names of the prompt's parts replaced by meant ("sus documentos"); a line that is only such a
    name goes."""
    if not text or not _CHEAP.search(text):
        return text
    if _ONLY.match(text.strip()):
        return ""

    def say(m):
        word = meant + ("de" if m.group("tr") else "")
        if m.group("im"):
            word = "in " + word
        capital = text[:m.start()].strip() == "" and word[:1].isascii()
        return (word[:1].upper() + word[1:]) if capital else word
    return _IN_TEXT.sub(say, text)
