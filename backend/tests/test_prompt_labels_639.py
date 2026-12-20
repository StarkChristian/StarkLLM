"""#639: an answer never names a part of the prompt ("Available files", "[passages]"), in any answer language.

MSI full kit, es Q27: 'En la seccion de "Available files" se mencionan ...'. Persian and Arabic text is written as
escapes (scripts/check-languages.py).
"""
import os

import pytest

from app.services import prompt_labels, web_failed_notice
from app.services.answer_sanitizer import AnswerSanitizer, sanitize_answer
from app.services.chat_pipeline import web_search


def streamed(text, language=None, step=5):
    s = AnswerSanitizer("", language)
    return "".join(s.feed(text[i:i + step]) for i in range(0, len(text), step)) + s.finish()


FA_SECTION, FA_FILES = "\u0628\u062e\u0634", "\u0641\u0627\u06cc\u0644\u200c\u0647\u0627\u06cc \u0645\u0648\u062c\u0648\u062f"
AR_SECTION, AR_FILES = "\u0642\u0633\u0645", "\u0627\u0644\u0645\u0644\u0641\u0627\u062a \u0627\u0644\u0645\u062a\u0627\u062d\u0629"

# (answer language, a fake answer that quotes a label, what must be gone, what must be there)
CASES = [
    ("Spanish", 'En la secci\u00f3n de "Available files" se mencionan dos facturas.', "Available files",
     "En sus documentos se mencionan dos facturas."),
    ("Spanish", 'Seg\u00fan la secci\u00f3n "Archivos disponibles", hay dos facturas.', "Archivos disponibles", "sus documentos"),
    (None, 'In the "Available files" section, two invoices are listed.', "Available files",
     "In your documents, two invoices are listed."),
    (None, "The [passages] show that the bill is due on 5 December.", "[passages]", "your documents"),
    (None, "Available files in this workspace: a.pdf and b.pdf.", "Available files", "a.pdf and b.pdf."),
    ("German", "Im Abschnitt \u201eVerf\u00fcgbare Dateien\u201c stehen zwei Rechnungen.", "Verf\u00fcgbare Dateien",
     "In Ihren Dokumenten stehen zwei Rechnungen."),
    ("German", "Laut [file list] gibt es zwei Briefe.", "[file list]", "Ihren Dokumenten"),
    ("French", "Dans la section \u00ab Fichiers disponibles \u00bb, il y a deux factures.", "Fichiers disponibles",
     "vos documents"),
    ("French", 'La rubrique "Available files" contient deux factures.', "Available files", "vos documents"),
    ("Italian", 'Nella sezione "File disponibili" ci sono due fatture.', "File disponibili", "i Suoi documenti"),
    ("Turkish", '"Mevcut dosyalar" b\u00f6l\u00fcm\u00fcnde iki fatura var.', "Mevcut dosyalar",
     "Belgelerinizde iki fatura var."),
    ("Turkish", "[web results] iki sonu\u00e7 g\u00f6steriyor.", "[web results]", "belgeleriniz"),
    ("Persian", f"\u062f\u0631 {FA_SECTION} \u00ab{FA_FILES}\u00bb \u062f\u0648 \u0642\u0628\u0636 \u0647\u0633\u062a.",
     FA_FILES, "\u0633\u0646\u062f\u0647\u0627\u06cc \u0634\u0645\u0627"),
    ("Arabic", f"\u0641\u064a {AR_SECTION} \"{AR_FILES}\" \u0641\u0627\u062a\u0648\u0631\u062a\u0627\u0646.", AR_FILES,
     "\u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643"),
    ("Chinese", "\u5728\u201c\u53ef\u7528\u6587\u4ef6\u201d\u90e8\u5206\u4e2d\u6709\u4e24\u5f20\u8d26\u5355\u3002",
     "\u53ef\u7528\u6587\u4ef6", "\u60a8\u7684\u6587\u6863"),
    ("Japanese", "\u300c\u5229\u7528\u53ef\u80fd\u306a\u30d5\u30a1\u30a4\u30eb\u300d\u306b\u306f\u8acb\u6c42\u66f8\u304c"
                 "\u4e8c\u901a\u3042\u308a\u307e\u3059\u3002", "\u5229\u7528\u53ef\u80fd\u306a\u30d5\u30a1\u30a4\u30eb",
     "\u304a\u6301\u3061\u306e\u6587\u66f8"),
]


@pytest.mark.parametrize("language,answer,gone,there", CASES)
def test_a_label_in_the_answer_is_said_as_what_it_means(language, answer, gone, there):
    for out in (sanitize_answer(answer, language=language), streamed(answer, language)):
        assert gone.lower() not in out.lower(), out
        assert there.lower() in out.lower(), out


@pytest.mark.parametrize("marker", ["[file list]", "[passages]", "[knowledge base passages]",
                                    "[knowledge base file list]", "[web results]",
                                    "--- Available files in this workspace ---", "Available files in Personal KB:"])
def test_a_line_that_is_only_a_label_goes(marker):
    answer = f"I found two letters.\n{marker}\nThe first one is from the bank."
    for out in (sanitize_answer(answer), streamed(answer)):
        # (a blank line may stay where it was, as for the older headings)
        assert [ln for ln in out.split("\n") if ln.strip()] == ["I found two letters.", "The first one is from the bank."], out


def test_ordinary_words_stay():
    for text in ("The available files are a.pdf and b.pdf.", "Los archivos disponibles son dos.",
                 "Die Dateiliste ist leer.", "These passages of the letter are important.",
                 "See the web results below.", "The list of files is short."):
        assert sanitize_answer(text) == text


def test_the_prompt_has_no_english_heading_for_the_files_and_passages():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = ""
    for part in (("api", "chat.py"), ("services", "web_failed_notice.py")):  # the web part without results stands there
        with open(os.path.join(here, "app", *part), encoding="utf-8") as f:
            code += f.read()
    for old in ("--- Available files", "--- Passages from", "--- Personal Knowledge Base ---", "--- Web Search Results ---"):
        assert old not in code
    assert prompt_labels.WEB == "[web results]" and "{prompt_labels.WEB}" in code
    for reason in (False, web_search.BLOCKED, web_search.UNREACHABLE):
        for documents in (True, False):
            assert web_failed_notice.section(reason, documents).strip().startswith("[web results]\n")
    # the rule not to name a marker comes right before the first one
    assert prompt_labels.FILES.startswith(prompt_labels.RULE) and "Never name a marker" in prompt_labels.RULE
