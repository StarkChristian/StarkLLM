""""This letter" with no letter attached: the answer asks which one, or names the one it used.

2.9.0-beta.1, Windows test PC: a workspace with eleven letters in several languages (a German fine of 147,00 EUR, a
French fine of 90 euros, ...), nothing attached to the message. "Combien dois-je payer pour cette lettre uniquement ?"
was answered "En ce moment, vous devez payer 147,00 EUR." - the German letter's amount, without a word about which
letter it was. Nothing told the turn which letter "cette lettre" was: none was added to the chat (this_document.py),
the question names no file, and no answer before had one letter as its only source (one_letter.py). A small workspace
goes to the local model whole (retrieval_plan.py, file by file, in the order of the file names), so the model was
given every letter and took the amount that stood out most, whatever the language of the question.

Now, when the question says "this letter" in any of the app's languages and no letter is the one in front of the user
(one_letter.prepare: nothing added, named, pinned or carried over from the answer before) and the passages come from
two or more documents:

* when the words of the question that are not the little words of a question about "it" fit one letter clearly better
  than every other (meant_letter.scores: a word only that letter has, LEAD times the next best), the answer gets that
  letter alone, and a line written by rule in front of the answer names it and says how to choose another one;
* otherwise the app does not guess: it answers by rule, without the model, that no letter is attached, and asks which
  letter is meant, with up to SHOWN candidate names (the best fits first, then the search's order).

No model call, no new search. Arabic and Persian in escapes (docs/RULES.md, R2).

STARKLLM_THIS_LETTER_ASK=0 turns it off (docs/settings.md): "this letter" is then read as before, the answer neither
asks nor names a letter.
"""
import logging
import os
from typing import Callable, Dict, List, Optional, Tuple

from app.services import meant_letter, this_document

logger = logging.getLogger(__name__)

SHOWN = 3

# language -> (the question back, the line in front of an answer that used one letter)
TEXTS = {
    "en": ("No letter is attached to your question, and I do not want to guess which one you mean. Which letter do you "
           "mean? For example: {names}. You can attach the letter or write its name.",
           "No letter is attached to your question. I used \u201c{name}\u201d for this answer. If you mean another "
           "letter, attach it or write its name."),
    "de": ("An Ihrer Frage h\u00e4ngt kein Brief, und ich m\u00f6chte nicht raten, welchen Sie meinen. Welchen Brief "
           "meinen Sie? Zum Beispiel: {names}. Sie k\u00f6nnen den Brief anh\u00e4ngen oder seinen Namen schreiben.",
           "An Ihrer Frage h\u00e4ngt kein Brief. F\u00fcr diese Antwort habe ich \u201e{name}\u201c genommen. Wenn Sie "
           "einen anderen Brief meinen, h\u00e4ngen Sie ihn an oder schreiben Sie seinen Namen."),
    "es": ("Su pregunta no lleva ninguna carta adjunta y no quiero adivinar cu\u00e1l es. \u00bfQu\u00e9 carta quiere "
           "decir? Por ejemplo: {names}. Puede adjuntar la carta o escribir su nombre.",
           "Su pregunta no lleva ninguna carta adjunta. Para esta respuesta he usado \u00ab{name}\u00bb. Si se refiere "
           "a otra carta, adj\u00fantela o escriba su nombre."),
    "fr": ("Aucune lettre n\u2019est jointe \u00e0 votre question, et je ne veux pas deviner laquelle. De quelle lettre "
           "parlez-vous\u202f? Par exemple\u202f: {names}. Vous pouvez joindre la lettre ou \u00e9crire son nom.",
           "Aucune lettre n\u2019est jointe \u00e0 votre question. Pour cette r\u00e9ponse, j\u2019ai utilis\u00e9 "
           "\u00ab\u202f{name}\u202f\u00bb. Si vous parlez d\u2019une autre lettre, joignez-la ou \u00e9crivez son nom."),
    "it": ("Alla sua domanda non \u00e8 allegata nessuna lettera e non voglio indovinare quale intende. Quale lettera "
           "intende? Per esempio: {names}. Pu\u00f2 allegare la lettera o scriverne il nome.",
           "Alla sua domanda non \u00e8 allegata nessuna lettera. Per questa risposta ho usato \u00ab{name}\u00bb. Se "
           "intende un\u2019altra lettera, la alleghi o ne scriva il nome."),
    "pt": ("Nenhuma carta est\u00e1 anexada \u00e0 sua pergunta, e n\u00e3o quero adivinhar qual \u00e9. De qual "
           "carta est\u00e1 falando? Por exemplo: {names}. Voc\u00ea pode anexar a carta ou escrever o nome dela.",
           "Nenhuma carta est\u00e1 anexada \u00e0 sua pergunta. Para esta resposta usei \u201c{name}\u201d. Se "
           "estiver falando de outra carta, anexe-a ou escreva o nome dela."),
    "tr": ("Sorunuza ekli bir mektup yok ve hangisini kastetti\u011finizi tahmin etmek istemiyorum. Hangi mektubu "
           "kastediyorsunuz? \u00d6rne\u011fin: {names}. Mektubu ekleyebilir veya ad\u0131n\u0131 yazabilirsiniz.",
           "Sorunuza ekli bir mektup yok. Bu yan\u0131t i\u00e7in \u201c{name}\u201d belgesini kulland\u0131m. "
           "Ba\u015fka bir mektubu kastediyorsan\u0131z, onu ekleyin veya ad\u0131n\u0131 yaz\u0131n."),
    "zh": ("\u60a8\u7684\u95ee\u9898\u6ca1\u6709\u9644\u4e0a\u4fe1\u4ef6\uff0c\u6211\u4e0d\u60f3\u731c\u60a8\u6307\u7684\u662f\u54ea\u4e00\u5c01\u3002"
           "\u60a8\u6307\u7684\u662f\u54ea\u5c01\u4fe1\uff1f\u4f8b\u5982\uff1a{names}\u3002\u60a8\u53ef\u4ee5\u9644\u4e0a\u8fd9\u5c01\u4fe1\uff0c"
           "\u6216\u5199\u51fa\u5b83\u7684\u540d\u79f0\u3002",
           "\u60a8\u7684\u95ee\u9898\u6ca1\u6709\u9644\u4e0a\u4fe1\u4ef6\u3002\u8fd9\u4e2a\u56de\u7b54\u7528\u7684\u662f\u201c{name}\u201d\u3002"
           "\u5982\u679c\u60a8\u6307\u7684\u662f\u53e6\u4e00\u5c01\u4fe1\uff0c\u8bf7\u9644\u4e0a\u5b83\u6216\u5199\u51fa\u5b83\u7684\u540d\u79f0\u3002"),
    "ja": ("\u3054\u8cea\u554f\u306b\u306f\u624b\u7d19\u304c\u6dfb\u4ed8\u3055\u308c\u3066\u3044\u306a\u3044\u305f\u3081\u3001"
           "\u3069\u306e\u624b\u7d19\u304b\u63a8\u6e2c\u3057\u307e\u305b\u3093\u3002\u3069\u306e\u624b\u7d19\u306e\u3053\u3068\u3067\u3059\u304b\uff1f"
           "\u4f8b\uff1a{names}\u3002\u624b\u7d19\u3092\u6dfb\u4ed8\u3059\u308b\u304b\u3001\u305d\u306e\u540d\u524d\u3092\u66f8\u3044\u3066\u304f\u3060\u3055\u3044\u3002",
           "\u3054\u8cea\u554f\u306b\u306f\u624b\u7d19\u304c\u6dfb\u4ed8\u3055\u308c\u3066\u3044\u307e\u305b\u3093\u3002"
           "\u3053\u306e\u56de\u7b54\u306b\u306f\u300c{name}\u300d\u3092\u4f7f\u3044\u307e\u3057\u305f\u3002"
           "\u5225\u306e\u624b\u7d19\u306e\u3053\u3068\u3067\u3042\u308c\u3070\u3001\u305d\u308c\u3092\u6dfb\u4ed8\u3059\u308b\u304b\u540d\u524d\u3092\u66f8\u3044\u3066\u304f\u3060\u3055\u3044\u3002"),
    "ar": ("\u0644\u0627 \u062a\u0648\u062c\u062f \u0631\u0633\u0627\u0644\u0629 \u0645\u0631\u0641\u0642\u0629 \u0628\u0633\u0624\u0627\u0644\u0643\u060c "
           "\u0648\u0644\u0627 \u0623\u0631\u064a\u062f \u0623\u0646 \u0623\u062e\u0645\u0651\u0646 \u0623\u064a\u0651\u0647\u0627 \u062a\u0642\u0635\u062f. "
           "\u0623\u064a\u0651 \u0631\u0633\u0627\u0644\u0629 \u062a\u0642\u0635\u062f\u061f \u0645\u062b\u0644\u064b\u0627: {names}. "
           "\u064a\u0645\u0643\u0646\u0643 \u0625\u0631\u0641\u0627\u0642 \u0627\u0644\u0631\u0633\u0627\u0644\u0629 \u0623\u0648 \u0643\u062a\u0627\u0628\u0629 \u0627\u0633\u0645\u0647\u0627.",
           "\u0644\u0627 \u062a\u0648\u062c\u062f \u0631\u0633\u0627\u0644\u0629 \u0645\u0631\u0641\u0642\u0629 \u0628\u0633\u0624\u0627\u0644\u0643. "
           "\u0627\u0633\u062a\u062e\u062f\u0645\u062a \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u00ab{name}\u00bb. "
           "\u0625\u0630\u0627 \u0643\u0646\u062a \u062a\u0642\u0635\u062f \u0631\u0633\u0627\u0644\u0629 \u0623\u062e\u0631\u0649\u060c "
           "\u0641\u0623\u0631\u0641\u0642\u0647\u0627 \u0623\u0648 \u0627\u0643\u062a\u0628 \u0627\u0633\u0645\u0647\u0627."),
    "fa": ("\u0647\u06cc\u0686 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0647 \u067e\u0631\u0633\u0634 \u0634\u0645\u0627 \u067e\u06cc\u0648\u0633\u062a \u0646\u0634\u062f\u0647 "
           "\u0648 \u0646\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645 \u062d\u062f\u0633 \u0628\u0632\u0646\u0645 \u06a9\u062f\u0627\u0645 \u0631\u0627 \u0645\u06cc\u200c\u06af\u0648\u06cc\u06cc\u062f. "
           "\u0645\u0646\u0638\u0648\u0631\u062a\u0627\u0646 \u06a9\u062f\u0627\u0645 \u0646\u0627\u0645\u0647 \u0627\u0633\u062a\u061f \u0645\u062b\u0644\u0627\u064b: {names}. "
           "\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u06cc\u062f \u0646\u0627\u0645\u0647 \u0631\u0627 \u067e\u06cc\u0648\u0633\u062a \u06a9\u0646\u06cc\u062f \u06cc\u0627 \u0646\u0627\u0645 \u0622\u0646 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f.",
           "\u0647\u06cc\u0686 \u0646\u0627\u0645\u0647\u200c\u0627\u06cc \u0628\u0647 \u067e\u0631\u0633\u0634 \u0634\u0645\u0627 \u067e\u06cc\u0648\u0633\u062a \u0646\u0634\u062f\u0647 \u0627\u0633\u062a. "
           "\u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0627\u0632 \u00ab{name}\u00bb \u0627\u0633\u062a\u0641\u0627\u062f\u0647 \u06a9\u0631\u062f\u0645. "
           "\u0627\u06af\u0631 \u0645\u0646\u0638\u0648\u0631\u062a\u0627\u0646 \u0646\u0627\u0645\u0647\u0654 \u062f\u06cc\u06af\u0631\u06cc \u0627\u0633\u062a\u060c "
           "\u0622\u0646 \u0631\u0627 \u067e\u06cc\u0648\u0633\u062a \u06a9\u0646\u06cc\u062f \u06cc\u0627 \u0646\u0627\u0645\u0634 \u0631\u0627 \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f."),
}

# how a list of names is written: the quotes around a name, the comma between names
_QUOTES = {"de": ("\u201e", "\u201c"), "es": ("\u00ab", "\u00bb"), "fr": ("\u00ab\u202f", "\u202f\u00bb"),
           "it": ("\u00ab", "\u00bb"), "ar": ("\u00ab", "\u00bb"), "fa": ("\u00ab", "\u00bb"),
           "zh": ("\u201c", "\u201d"), "ja": ("\u300c", "\u300d")}
_COMMA = {"zh": "\u3001", "ja": "\u3001", "ar": "\u060c ", "fa": "\u060c "}


def enabled() -> bool:
    return os.environ.get("STARKLLM_THIS_LETTER_ASK", "1").strip().lower() not in ("0", "false", "off", "no")


def _texts(code: Optional[str]) -> Tuple[str, str]:
    return TEXTS.get((code or "en").lower().split("-")[0], TEXTS["en"])


def question_text(names: List[str], code: Optional[str]) -> str:
    """The answer by rule: no letter attached, which one is meant, with the candidates."""
    code = (code or "en").lower().split("-")[0]
    left, right = _QUOTES.get(code, ("\u201c", "\u201d"))
    listed = _COMMA.get(code, ", ").join(f"{left}{n}{right}" for n in names[:SHOWN])
    return _texts(code)[0].format(names=listed)


def notice(ct, code: Optional[str]) -> str:
    """The line (with two line breaks after it) in front of an answer that used the one letter that fit best; else ""."""
    name = getattr(ct, "guessed_letter", "")
    return _texts(code)[1].format(name=name) + "\n\n" if name else ""


def _files(results: List[Dict], file_of: Callable[[dict], str]) -> List[str]:
    return list(dict.fromkeys(file_of(r.get("metadata") or {}) for r in results or []))


def ranked(message: str, files: List[str], beginnings: Dict[str, str]) -> Tuple[List[str], bool]:
    """The files, best fit first (then in the search's order), and whether the first one fits clearly best: a subject
    word only it has, LEAD times the next best."""
    score = meant_letter.scores(this_document.subject(message), {f: beginnings.get(f, "") for f in files})
    order = sorted(files, key=lambda f: -score.get(f, 0.0))
    best = score.get(order[0], 0.0) if order else 0.0
    second = score.get(order[1], 0.0) if len(order) > 1 else 0.0
    return order, best >= meant_letter.MIN_SCORE and best >= meant_letter.LEAD * second


def narrow(ct, ws_res: List[Dict], kb_res: List[Dict], heads: Callable[[List[Dict], List[Dict]], Dict[str, str]],
           file_of: Callable[[dict], str]) -> Tuple[List[Dict], List[Dict]]:
    """For an unclear "this letter" (one_letter.prepare): the passages of the one letter that fits clearly best (and
    ct.guessed_letter), or all of them with ct.which_letters, the candidates to ask about. heads(ws, kb): {file: its
    beginning}."""
    ct.which_letters, ct.guessed_letter = [], ""
    if not getattr(ct, "unclear_this", False) or getattr(ct, "focus_kept", None):
        return ws_res, kb_res
    files = _files(list(ws_res or []) + list(kb_res or []), file_of)
    if len(files) < 2:
        return ws_res, kb_res  # one letter only: it is the one
    try:
        beginnings = heads(ws_res, kb_res)
    except Exception as e:  # never blocks the answer
        logger.warning(f"which letter: beginnings not read: {e}")
        beginnings = {}
    order, clear = ranked(ct.req.message or "", files, beginnings)
    if not clear:
        ct.which_letters = order[:SHOWN]
        logger.info(f"\"This letter\" with none attached and {len(files)} documents: the user is asked which one")
        return ws_res, kb_res
    ct.guessed_letter = order[0]
    ct.focus_kept = {order[0]}
    logger.info("\"This letter\" with none attached: the one letter that fits the question is used and named")
    keep = [r for r in ws_res or [] if file_of(r.get("metadata") or {}) == order[0]]
    return keep, [r for r in kb_res or [] if file_of(r.get("metadata") or {}) == order[0]]


def question(ct) -> Optional[Tuple[str, str]]:
    """(the answer by rule, its language code) when the user is to be asked which letter is meant; else None."""
    names = getattr(ct, "which_letters", None)
    if not names:
        return None
    from app.services import answer_persona
    from app.services.chat_pipeline.answer_text import notice_language
    req = ct.req
    code = notice_language(req.message, req.language, answer_persona.fixed_language(ct.current_user),
                           getattr(ct, "_chat_lang", None))
    return question_text(names, code), code
