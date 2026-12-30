"""The line in front of an answer when a document of the workspace is still being read.

A long scan is read for minutes (services/read_progress.py). A question asked meanwhile is answered from the finished
documents; this line, written by rule in the language of the answer, says which document is not included yet (with the
page, when it is known), so nobody thinks the document has no text. A document that failed is not "still being read".

The texts in fr, es, it, tr, ar, fa, zh and ja are drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import List, Optional, Tuple

from app.db import models
from app.services import named_files, read_progress

# language -> (one document, one document with its page, several documents)
TEXTS = {
    'en': ('“{name}” is still being read and is not included in this answer yet.',
           '“{name}” is still being read (page {page} of {total}) and is not included in this answer yet.',
           '{count} documents are still being read and are not included in this answer yet: {names}.'),
    'de': ('„{name}“ wird noch gelesen und ist in dieser Antwort noch nicht enthalten.',
           '„{name}“ wird noch gelesen (Seite {page} von {total}) und ist in dieser Antwort noch nicht enthalten.',
           '{count} Dokumente werden noch gelesen und sind in dieser Antwort noch nicht enthalten: {names}.'),
    'es': ('«{name}» aún se está leyendo y todavía no está incluido en esta respuesta.',
           '«{name}» aún se está leyendo (página {page} de {total}) y todavía no está incluido en esta respuesta.',
           'Aún se están leyendo {count} documentos y todavía no están incluidos en esta respuesta: {names}.'),
    'fr': ('«\u202f{name}\u202f» est encore en cours de lecture et n’est pas encore inclus dans cette réponse.',
           '«\u202f{name}\u202f» est encore en cours de lecture (page {page} sur {total}) et n’est pas encore inclus dans cette réponse.',
           '{count} documents sont encore en cours de lecture et ne sont pas encore inclus dans cette réponse\u202f: {names}.'),
    'it': ('«{name}» è ancora in lettura e non è ancora incluso in questa risposta.',
           '«{name}» è ancora in lettura (pagina {page} di {total}) e non è ancora incluso in questa risposta.',
           '{count} documenti sono ancora in lettura e non sono ancora inclusi in questa risposta: {names}.'),
    'pt': ('“{name}” ainda está sendo lido e ainda não faz parte desta resposta.',
           '“{name}” ainda está sendo lido (página {page} de {total}) e ainda não faz parte desta resposta.',
           '{count} documentos ainda estão sendo lidos e ainda não fazem parte desta resposta: {names}.'),
    'hi': ('“{name}” अभी पढ़ा जा रहा है और इस जवाब में अभी शामिल नहीं है।',
           '“{name}” अभी पढ़ा जा रहा है (पेज {page} / {total}) और इस जवाब में अभी शामिल नहीं है।',
           '{count} दस्तावेज़ अभी पढ़े जा रहे हैं और इस जवाब में अभी शामिल नहीं हैं: {names}।'),
    'id': ('“{name}” masih dibaca dan belum termasuk dalam jawaban ini.',
           '“{name}” masih dibaca (halaman {page} dari {total}) dan belum termasuk dalam jawaban ini.',
           '{count} dokumen masih dibaca dan belum termasuk dalam jawaban ini: {names}.'),
    'ru': ('«{name}» еще читается и пока не учтен в этом ответе.',
           '«{name}» еще читается (страница {page} из {total}) и пока не учтен в этом ответе.',
           'Еще читаются документы ({count}), в этом ответе они пока не учтены: {names}.'),
    'uk': ('«{name}» ще читається й поки не враховано в цій відповіді.',
           '«{name}» ще читається (сторінка {page} з {total}) і поки не враховано в цій відповіді.',
           'Ще читаються документи ({count}), у цій відповіді їх поки не враховано: {names}.'),
    'tr': ('“{name}” hâlâ okunuyor ve henüz bu yanıta dahil değil.',
           '“{name}” hâlâ okunuyor (sayfa {page} / {total}) ve henüz bu yanıta dahil değil.',
           '{count} belge hâlâ okunuyor ve henüz bu yanıta dahil değil: {names}.'),
    'zh': ('“{name}”仍在读取中，尚未包含在此回答中。',
           '“{name}”仍在读取中（第 {page} 页，共 {total} 页），尚未包含在此回答中。',
           '仍有 {count} 个文档在读取中，尚未包含在此回答中：{names}。'),
    'ja': ('「{name}」はまだ読み取り中のため、この回答にはまだ含まれていません。',
           '「{name}」はまだ読み取り中（{total} ページ中 {page} ページ）のため、この回答にはまだ含まれていません。',
           '{count} 件の文書がまだ読み取り中のため、この回答にはまだ含まれていません：{names}。'),
    'ar': ("\u00ab{name}\u00bb \u0644\u0627 \u064a\u0632\u0627\u0644 \u0642\u064a\u062f \u0627\u0644\u0642\u0631\u0627\u0621\u0629 \u0648\u0644\u0645 \u064a\u064f\u062f\u0631\u062c \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0639\u062f.",
           "\u00ab{name}\u00bb \u0644\u0627 \u064a\u0632\u0627\u0644 \u0642\u064a\u062f \u0627\u0644\u0642\u0631\u0627\u0621\u0629 (\u0627\u0644\u0635\u0641\u062d\u0629 {page} \u0645\u0646 {total}) \u0648\u0644\u0645 \u064a\u064f\u062f\u0631\u062c \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0639\u062f.",
           "\u0627\u0644\u0645\u0633\u062a\u0646\u062f\u0627\u062a \u0627\u0644\u062a\u0627\u0644\u064a\u0629 ({count}) \u0644\u0627 \u062a\u0632\u0627\u0644 \u0642\u064a\u062f \u0627\u0644\u0642\u0631\u0627\u0621\u0629 \u0648\u0644\u0645 \u062a\u064f\u062f\u0631\u062c \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0628\u0639\u062f: {names}."),
    'fa': ("\u00ab{name}\u00bb \u0647\u0646\u0648\u0632 \u062f\u0631 \u062d\u0627\u0644 \u062e\u0648\u0627\u0646\u062f\u0647 \u0634\u062f\u0646 \u0627\u0633\u062a \u0648 \u0647\u0646\u0648\u0632 \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0644\u062d\u0627\u0638 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.",
           "\u00ab{name}\u00bb \u0647\u0646\u0648\u0632 \u062f\u0631 \u062d\u0627\u0644 \u062e\u0648\u0627\u0646\u062f\u0647 \u0634\u062f\u0646 \u0627\u0633\u062a (\u0635\u0641\u062d\u0647\u0654 {page} \u0627\u0632 {total}) \u0648 \u0647\u0646\u0648\u0632 \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0644\u062d\u0627\u0638 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.",
           "{count} \u0633\u0646\u062f \u0647\u0646\u0648\u0632 \u062f\u0631 \u062d\u0627\u0644 \u062e\u0648\u0627\u0646\u062f\u0647 \u0634\u062f\u0646 \u0627\u0633\u062a \u0648 \u0647\u0646\u0648\u0632 \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0644\u062d\u0627\u0638 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a: {names}."),
}

SHOWN_NAMES = 3

PROMPT_NOTE = (
    "\nDOCUMENTS STILL BEING READ: %s. They cannot be searched yet, so nothing of them is in the passages. The app tells "
    "the user so above your answer: do not repeat it. NEVER say that such a document has no text, is empty or cannot be "
    "read: it is only not finished. If the other documents answer the question, answer from them; otherwise say briefly "
    "that you will be able to answer once the reading is finished.\n")

Reading = Tuple[str, Optional[int], Optional[int]]  # file name, page being read, pages in all


def reading(db, workspace_id: int, question: str, document_question: bool) -> List[Reading]:
    """The documents of the workspace that are still being read and that the question is about: every one when it is a
    question about documents, else only those it names. Empty when nothing is being read."""
    rows = (db.query(models.Document).filter(models.Document.workspace_id == workspace_id,
                                             models.Document.status.in_(read_progress.IN_PROGRESS)).order_by(models.Document.id).all())
    names = [d.filename for d in rows if d.filename]
    if not names:
        return []
    asked = set(names) if document_question else named_files.named(question, names)
    return [(d.filename, *(read_progress.of(d.id) or (None, None))) for d in rows if d.filename in asked]


def _names(items: List[Reading]) -> str:
    shown = ", ".join(f"\u201c{n}\u201d" for n, _, _ in items[:SHOWN_NAMES])
    return shown + (", \u2026" if len(items) > SHOWN_NAMES else "")


def notice(items: List[Reading], language: Optional[str]) -> str:
    """The line (with two line breaks after it), or "" when nothing is being read."""
    if not items:
        return ""
    one, with_page, many = TEXTS.get((language or "en").lower().split("-")[0], TEXTS["en"])
    if len(items) > 1:
        return many.format(count=len(items), names=_names(items)) + "\n\n"
    name, page, total = items[0]
    return (with_page.format(name=name, page=page, total=total) if page and total else one.format(name=name)) + "\n\n"


def prompt_note(items: List[Reading]) -> str:
    return PROMPT_NOTE % _names(items) if items else ""


def _pattern(text: str) -> str:
    return re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", re.escape(text))


_NOTICE = re.compile(r"\A(?:" + "|".join(_pattern(t) for texts in TEXTS.values() for t in texts) + r")\s*(?:\n+|\Z)")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without this line in front of it."""
    return _NOTICE.sub("", answer or "")
