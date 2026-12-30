"""What an answer must never be (2.7.0 rc6, report section 54).

1. A raw document passage instead of an answer (ja-02): once, a Japanese question got the English text of the retrieved
   passage, "[Document: 04-harbourline-insurance-renewal.pdf (Page 1)] This year (2026) Next year ...", as its answer.
   The model had copied its context. AnswerSanitizer (services/answer_sanitizer.py) drops such copies; when nothing of
   the answer is left, no_answer_message() is shown instead: a short note in the question's language that names the
   source, so the user can open it, and asks to try again. A raw passage is never shown as the answer.

2. A tool result the model wrote itself (de, "Welche Dateien ..."): with a "Files" connection on, the model wrote a
   "[FILE] ..." listing and "based on the result of the tool call" although no tool had run (the list held the
   workspace's document names, not the folder's files). ToolHonestyGuard watches an answer of a turn that offered
   tools: when it shows tool-result lines or speaks of a tool result and no tool was called, the made-up part is not
   shown. When the intent is clear (a folder listing, one list_directory tool with one folder), it becomes the real tool
   call, which the app shows as the approval card; otherwise a short note asks the user to run the tool. It is logged.

Arabic and Persian texts are written as escapes (docs/RULES.md, R2; scripts/check-languages.py).
"""
import json
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------------------------------------------------
# 1. no answer left

_NO_ANSWER = {
    # code: (first sentence, sentence with the source, sentence without a source)
    "en": ("I could not write a proper answer this time.",
           "The information you asked about is probably in [{source}]: open the source below to read it, or ask again.",
           "Please ask again."),
    "de": ("Ich konnte diesmal keine richtige Antwort schreiben.",
           "Die gesuchte Angabe steht wahrscheinlich in [{source}]: Öffnen Sie die Quelle unten, oder fragen Sie noch einmal.",
           "Bitte fragen Sie noch einmal."),
    "es": ("Esta vez no he podido redactar una respuesta adecuada.",
           "Lo que busca está probablemente en [{source}]: abra la fuente de abajo o pregunte de nuevo.",
           "Por favor, pregunte de nuevo."),
    "fr": ("Je n'ai pas pu rédiger de réponse correcte cette fois-ci.",
           "L'information demandée se trouve probablement dans [{source}] : ouvrez la source ci-dessous ou posez la question à nouveau.",
           "Veuillez poser la question à nouveau."),
    "it": ("Questa volta non sono riuscito a scrivere una risposta adeguata.",
           "L'informazione richiesta si trova probabilmente in [{source}]: apra la fonte qui sotto o ripeta la domanda.",
           "Per favore, ripeta la domanda."),
    "pt": ("Desta vez não consegui escrever uma resposta adequada.",
           "A informação que você procura provavelmente está em [{source}]: abra a fonte abaixo ou pergunte de novo.",
           "Por favor, pergunte de novo."),
    "ru": ("На этот раз не получилось написать подходящий ответ.",
           "Нужная вам информация, скорее всего, находится в [{source}]: откройте источник ниже или задайте вопрос еще раз.",
           "Пожалуйста, задайте вопрос еще раз."),
    "uk": ("Цього разу не вдалося написати належну відповідь.",
           "Потрібна вам інформація, найімовірніше, є в [{source}]: відкрийте джерело нижче або поставте запитання ще раз.",
           "Поставте, будь ласка, запитання ще раз."),
    "hi": ("इस बार ठीक जवाब नहीं लिखा जा सका।",
           "आप जो जानकारी ढूँढ रहे हैं, वह शायद [{source}] में है: नीचे दिया गया स्रोत खोलें या सवाल फिर से पूछें।",
           "कृपया सवाल फिर से पूछें।"),
    "id": ("Kali ini saya tidak dapat menulis jawaban yang baik.",
           "Informasi yang Anda cari kemungkinan ada di [{source}]: buka sumber di bawah atau tanyakan lagi.",
           "Silakan tanyakan lagi."),
    "tr": ("Bu sefer düzgün bir yanıt yazamadım.",
           "Sorduğunuz bilgi büyük olasılıkla [{source}] içinde: aşağıdaki kaynağı açın veya soruyu tekrar sorun.",
           "Lütfen soruyu tekrar sorun."),
    "ja": ("今回はきちんとした回答を作成できませんでした。",
           "お尋ねの情報はおそらく [{source}] にあります。下の出典を開くか、もう一度質問してください。",
           "もう一度質問してください。"),
    "zh": ("这次未能写出合适的回答。",
           "您要找的信息很可能在 [{source}] 中：请打开下方的来源，或再问一次。",
           "请再问一次。"),
    "ko": ("이번에는 제대로 된 답변을 작성하지 못했습니다.",
           "질문하신 정보는 아마 [{source}]에 있습니다. 아래 출처를 열거나 다시 질문해 주세요.",
           "다시 질문해 주세요."),
    "ar": ("\u0644\u0645 \u0623\u062a\u0645\u0643\u0646 \u0647\u0630\u0647 \u0627\u0644\u0645\u0631\u0629 \u0645\u0646 \u0643\u062a\u0627\u0628\u0629 \u0625\u062c\u0627\u0628\u0629 \u0645\u0646\u0627\u0633\u0628\u0629.",
           "\u0627\u0644\u0645\u0639\u0644\u0648\u0645\u0629 \u0627\u0644\u062a\u064a \u062a\u0633\u0623\u0644 \u0639\u0646\u0647\u0627 \u0645\u0648\u062c\u0648\u062f\u0629 \u0639\u0644\u0649 \u0627\u0644\u0623\u0631\u062c\u062d \u0641\u064a [{source}]: \u0627\u0641\u062a\u062d \u0627\u0644\u0645\u0635\u062f\u0631 \u0623\u062f\u0646\u0627\u0647 \u0623\u0648 \u0627\u0637\u0631\u062d \u0627\u0644\u0633\u0624\u0627\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649.",
           "\u064a\u0631\u062c\u0649 \u0637\u0631\u062d \u0627\u0644\u0633\u0624\u0627\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649."),
    "fa": ("\u0627\u06cc\u0646 \u0628\u0627\u0631 \u0646\u062a\u0648\u0627\u0646\u0633\u062a\u0645 \u067e\u0627\u0633\u062e \u062f\u0631\u0633\u062a\u06cc \u0628\u0646\u0648\u06cc\u0633\u0645.",
           "\u0627\u0637\u0644\u0627\u0639\u0627\u062a\u06cc \u06a9\u0647 \u067e\u0631\u0633\u06cc\u062f\u06cc\u062f \u0627\u062d\u062a\u0645\u0627\u0644\u0627\u064b \u062f\u0631 [{source}] \u0627\u0633\u062a: \u0645\u0646\u0628\u0639 \u0632\u06cc\u0631 \u0631\u0627 \u0628\u0627\u0632 \u06a9\u0646\u06cc\u062f \u06cc\u0627 \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f.",
           "\u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f."),
}


def _code(language_code: Optional[str]) -> str:
    code = (language_code or "en").lower().split("-")[0]
    return code if code in _NO_ANSWER else "en"


def no_answer_message(language_code: Optional[str], source: Optional[str] = None) -> str:
    """The note shown when nothing of the model's answer is left (it was empty, or only a copy of a passage)."""
    first, with_source, without = _NO_ANSWER[_code(language_code)]
    return f"{first} {with_source.format(source=source) if source else without}"


# ---------------------------------------------------------------------------------------------------------------------
# 2. a tool result without a tool call

TOOL_CALL = re.compile(r"```tool_call|<tool_call>")
# a line of a listing as the files server writes it: "[FILE] a.pdf", "[DIR] old" (also in a list or as code)
FAKE_LINE = re.compile(r"^[ \t>*\-•\d.)`]*\[(FILE|DIR)\][ \t`]*(.*?)[ \t`]*$", re.M)
# the start of such a line, while it is still being written: "[", "[FI", "- [DI"
_FAKE_START = re.compile(r"^[ \t>*\-•\d.)`]*\[(?:F(?:I(?:L(?:E\]?)?)?)?|D(?:I(?:R\]?)?)?)?$")
# words that say a tool ran ("Result of the tool list_directory", "basiert auf dem Ergebnis des Werkzeugaufrufs")
FAKE_CLAIM = re.compile(
    r"result of the tool|tool(?:[ -]call)? result|ergebnis (?:des|vom) werkzeug\w*|werkzeugergebnis|"
    r"resultado de la herramienta|resultado da ferramenta|результат\w* (?:работы |вызова )?инструмент\w*|результат\w* (?:роботи |виклику )?інструмент\w*|r[ée]sultat de l[’']outil|risultato dello strumento|arac[ıi]n sonucu|"
    r"\bhasil (?:dari |pemanggilan |eksekusi )?(?:alat|tool)\b(?! ukur)|"
    r"ツールの(?:実行)?結果|工具(?:调用)?的?结果|टूल(?: कॉल)? (?:का|के) (?:नतीजा|नतीजे|परिणाम)|"
    r"\u0646\u062a\u064a\u062c\u0629 \u0627\u0644\u0623\u062f\u0627\u0629|\u0646\u062a\u06cc\u062c\u0647(?:\u0654|\u200c\u06cc)? \u0627\u0628\u0632\u0627\u0631",
    re.I)

_NOT_RUN = {
    "en": "I have not run the tool yet, so I cannot show its result. Please ask again; when the tool card appears, "
          "confirm it, and I will answer from the real result.",
    "de": "Ich habe das Werkzeug noch nicht ausgeführt und kann sein Ergebnis daher nicht zeigen. Bitte fragen Sie noch "
          "einmal; wenn die Werkzeug-Karte erscheint, bestätigen Sie sie, dann antworte ich aus dem echten Ergebnis.",
    "es": "Todavía no he ejecutado la herramienta, así que no puedo mostrar su resultado. Pregunte de nuevo; cuando "
          "aparezca la tarjeta de la herramienta, confírmela y responderé con el resultado real.",
    "fr": "Je n'ai pas encore exécuté l'outil, je ne peux donc pas montrer son résultat. Posez la question à nouveau ; "
          "quand la carte de l'outil apparaît, confirmez-la et je répondrai à partir du vrai résultat.",
    "it": "Non ho ancora eseguito lo strumento, quindi non posso mostrarne il risultato. Ripeta la domanda; quando "
          "compare la scheda dello strumento, la confermi e risponderò in base al risultato reale.",
    "pt": "Ainda não executei a ferramenta, então não posso mostrar o resultado dela. Pergunte de novo; quando o cartão "
          "da ferramenta aparecer, confirme-o e eu respondo com base no resultado real.",
    "ru": "Инструмент еще не запускался, поэтому показать его результат нельзя. Задайте вопрос еще раз; когда появится "
          "карточка инструмента, подтвердите ее, и ответ будет основан на настоящем результате.",
    "uk": "Інструмент ще не запускався, тому показати його результат не можна. Поставте запитання ще раз; коли з’явиться "
          "картка інструмента, підтвердьте її, і відповідь буде ґрунтуватися на справжньому результаті.",
    "hi": "टूल अभी चला नहीं है, इसलिए उसका नतीजा नहीं दिखाया जा सकता। कृपया सवाल फिर से पूछें; जब टूल का कार्ड दिखे, "
          "तो उसकी पुष्टि करें, फिर जवाब असली नतीजे के आधार पर मिलेगा।",
    "id": "Alat belum saya jalankan, jadi hasilnya belum dapat saya tampilkan. Silakan tanyakan lagi; saat kartu alat "
          "muncul, konfirmasikan, lalu saya akan menjawab berdasarkan hasil yang sebenarnya.",
    "tr": "Aracı henüz çalıştırmadım, bu yüzden sonucunu gösteremem. Lütfen soruyu tekrar sorun; araç kartı "
          "göründüğünde onaylayın, gerçek sonuca göre yanıt vereyim.",
    "ja": "まだツールを実行していないため、その結果を表示できません。もう一度質問してください。ツールのカードが表示されたら"
          "確認していただければ、実際の結果に基づいて回答します。",
    "zh": "我还没有运行该工具，因此无法显示它的结果。请再问一次；工具卡片出现时请确认，我会根据真实结果回答。",
    "ko": "아직 도구를 실행하지 않았으므로 결과를 보여 드릴 수 없습니다. 다시 질문해 주세요. 도구 카드가 나타나면 "
          "확인해 주시면 실제 결과를 바탕으로 답변하겠습니다.",
    "ar": "\u0644\u0645 \u0623\u0634\u063a\u0651\u0644 \u0627\u0644\u0623\u062f\u0627\u0629 \u0628\u0639\u062f\u060c \u0644\u0630\u0644\u0643 \u0644\u0627 \u0623\u0633\u062a\u0637\u064a\u0639 \u0639\u0631\u0636 \u0646\u062a\u064a\u062c\u062a\u0647\u0627. \u064a\u0631\u062c\u0649 \u0637\u0631\u062d \u0627\u0644\u0633\u0624\u0627\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649\u061b \u0648\u0639\u0646\u062f\u0645\u0627 \u062a\u0638\u0647\u0631 \u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0623\u062f\u0627\u0629\u060c "
          "\u0623\u0643\u0651\u062f\u0647\u0627 \u0648\u0633\u0623\u062c\u064a\u0628 \u0645\u0646 \u0627\u0644\u0646\u062a\u064a\u062c\u0629 \u0627\u0644\u062d\u0642\u064a\u0642\u064a\u0629.",
    "fa": "\u0647\u0646\u0648\u0632 \u0627\u0628\u0632\u0627\u0631 \u0631\u0627 \u0627\u062c\u0631\u0627 \u0646\u06a9\u0631\u062f\u0647\u200c\u0627\u0645\u060c \u067e\u0633 \u0646\u0645\u06cc\u200c\u062a\u0648\u0627\u0646\u0645 \u0646\u062a\u06cc\u062c\u0647\u200c\u0627\u0634 \u0631\u0627 \u0646\u0634\u0627\u0646 \u062f\u0647\u0645. \u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f\u061b \u0648\u0642\u062a\u06cc \u06a9\u0627\u0631\u062a \u0627\u0628\u0632\u0627\u0631 "
          "\u0646\u0645\u0627\u06cc\u0634 \u062f\u0627\u062f\u0647 \u0634\u062f\u060c \u0622\u0646 \u0631\u0627 \u062a\u0623\u06cc\u06cc\u062f \u06a9\u0646\u06cc\u062f\u061b \u0633\u067e\u0633 \u0628\u0631 \u0627\u0633\u0627\u0633 \u062e\u0631\u0648\u062c\u06cc \u0648\u0627\u0642\u0639\u06cc \u0627\u0628\u0632\u0627\u0631 \u067e\u0627\u0633\u062e \u0645\u06cc\u200c\u062f\u0647\u0645.",
}


def tool_not_run_message(language_code: Optional[str]) -> str:
    code = (language_code or "en").lower().split("-")[0]
    return _NOT_RUN.get(code, _NOT_RUN["en"])


# characters held back at the start of an answer while a connection of the user (a "Files" folder) is on
HOLD_WITH_CONNECTIONS = 500

_LIST_DIRECTORY = re.compile(r"(?:^|__)list_directory$")


def listing_call(tools) -> Optional[str]:
    """The tool call a made-up folder listing stands for, when it is clear: exactly one list_directory tool with a path
    argument, and exactly one folder it may read. None otherwise."""
    tools = [t for t in (tools or []) if _LIST_DIRECTORY.search(str(t.get("name") or ""))
             and "path" in ((t.get("parameters") or {}).get("properties") or {})]
    roots = {r for t in tools for r in (t.get("roots") or []) if r}
    if len(tools) != 1 or len(roots) != 1:
        return None
    call = {"name": tools[0]["name"], "arguments": {"path": roots.pop()}}
    return "```tool_call\n" + json.dumps(call, ensure_ascii=False) + "\n```"


class ToolHonestyGuard:
    """Watches a streamed answer of a turn that offered tools (feed() per chunk, finish() at the end).

    tools: the tools of the prompt; known_results: the text of the tool results already in the chat (a later answer
    may repeat their lines); language_code: the answer's language; hold: characters held back at the start (the made-up
    listing usually comes in the first lines, so it can be replaced whole; 0 = only lines that can still become a
    listing line are held back)."""

    HOLD_LINES = 4

    def __init__(self, tools, known_results: str = "", language_code: Optional[str] = None, hold: int = 0):
        self.tools = list(tools or [])
        self.known = known_results or ""
        self.code = language_code
        self.hold = hold
        self.text = ""
        self.sent = 0
        self.released = hold <= 0
        self.called = False
        self.tripped = None     # "listing" or "claim" once made-up tool output was found
        self.replaced_by = ""   # "tool_call" or "note"

    def feed(self, chunk: str) -> str:
        if self.tripped:
            return ""
        self.text += chunk or ""
        return self._drain(final=False)

    def finish(self) -> str:
        if self.tripped:
            return ""
        return self._drain(final=True)

    # ── inside ──
    def fabricated(self, text: str) -> Optional[str]:
        if TOOL_CALL.search(text):
            return None
        for m in FAKE_LINE.finditer(text):
            item = m.group(2).strip()
            if not item or item not in self.known:
                return "listing"
        if not self.known and FAKE_CLAIM.search(text):
            return "claim"
        return None

    def _replacement(self) -> str:
        call = listing_call(self.tools) if self.tripped == "listing" else None
        self.replaced_by = "tool_call" if call else "note"
        logger.warning("answer guard: the model wrote a tool result (%s) without calling a tool; shown instead: %s",
                       self.tripped, self.replaced_by)
        return call or tool_not_run_message(self.code)

    def _drain(self, final: bool) -> str:
        if self.called:
            out, self.sent = self.text[self.sent:], len(self.text)
            return out
        if TOOL_CALL.search(self.text):
            # a real tool call: the app shows the approval card; nothing to watch any more
            self.called = True
            out, self.sent = self.text[self.sent:], len(self.text)
            return out
        if not self.released:
            if not final and len(self.text) < self.hold and self.text.count("\n") < self.HOLD_LINES:
                return ""
            kind = self.fabricated(self.text if final else self.text[:self._safe_end()])
            if kind:
                self.tripped = kind
                return self._replacement()
            self.released = True
        end = len(self.text) if final else self._safe_end()
        kind = self.fabricated(self.text[:end])
        if kind:
            self.tripped = kind
            # the part already shown stays; the made-up rest is not shown
            return "\n\n" + self._replacement()
        out, self.sent = self.text[self.sent:end], max(self.sent, end)
        return out

    def _safe_end(self) -> int:
        """Up to where the text can be judged now: not into a line that can still become a listing line, and not into
        a word that can still become a claim ("Result of the to...")."""
        start = self.text.rfind("\n") + 1
        line = self.text[start:]
        if _FAKE_START.match(line) or FAKE_LINE.match(line):
            return max(start, self.sent)
        # the last 40 characters can be the start of a claim
        return max(self.sent, len(self.text) - 40)


class AnswerStream:
    """The way of an answer to the user: AnswerSanitizer (reasoning, instruction copies, raw passages), then the
    ToolHonestyGuard (when tools were offered), and when nothing is left, the no-answer note. feed() per chunk of the
    model, finish() at the end; the same for a whole answer (text())."""

    def __init__(self, sanitizer, guard: Optional[ToolHonestyGuard] = None, language_code: Optional[str] = None,
                 source: Optional[str] = None):
        self.sanitizer = sanitizer
        self.guard = guard
        self.code = language_code
        self.source = source
        self.shown = ""
        self.noted = False   # the no-answer note was given

    def _pass(self, out: str) -> str:
        if self.guard:
            out = self.guard.feed(out)
        self.shown += out
        return out

    def feed(self, chunk: str) -> str:
        return self._pass(self.sanitizer.feed(chunk))

    def finish(self, note: bool = True) -> str:
        """note=False: no note when nothing is left (the caller asks the model once more first, api/chat.py)"""
        out = self._pass(self.sanitizer.finish())
        if self.guard:
            rest = self.guard.finish()
            self.shown += rest
            out += rest
        if note and not self.shown.strip():
            note = no_answer_message(self.code, self.source)
            logger.warning("answer guard: no answer left (%s); the note is shown instead",
                           "a raw copy of a passage" if getattr(self.sanitizer, "copied", False) else "empty")
            self.noted = True
            self.shown += note
            out += note
        return out

    def text(self, answer: str) -> str:
        return (self.feed(answer or "") + self.finish()).strip()


def known_tool_results(messages) -> str:
    """The tool results already in the chat (the app sends them as the user's message, "Result of the tool ...")."""
    from app.services.memory_service import is_tool_result
    return "\n".join(m.get("content") or "" for m in messages or []
                     if m.get("role") == "user" and is_tool_result(m.get("content") or ""))
