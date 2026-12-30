"""An answer that would never end: the model writes the same piece again and again, or far more than the window holds.

qwen3:8b, 20 December 2026: asked in Persian which languages it speaks, it wrote the same eleven languages for 31 minutes,
until the window had moved past the question; another answer had not ended after 70 minutes. Only silence is limited
(ollama_first_token.py), Ollama gets no limit of its own from StarkLLM, and a model that writes is never silent.

Two checks on the text as it comes; what was written stays, with a line under it:
- REPEATS: the end of the answer is one piece, letter by letter the same, TIMES times or more and over LENGTH characters.
  A counted list, a table with values or a song with a chorus never does that. MORE times as much is let through where
  the same again may be wanted: the question names a number of 20 or more ("write 200 rows"), the piece is in a code
  block, it is rows of a table or a CSV file, or it has no letters (the zeros of a matrix, lines to fill in). Every provider: a loop of a cloud model
  costs money too.
- LONG (Ollama): more pieces (about a token each) than the window has, and at least SMALLEST, some 12,000 words. By then the
  question itself has fallen out of the window. Not when the request has a limit of its own (num_predict).

An answer stopped for REPEATS stays in the chat as it was written, but the model never reads the loop again (strip(),
through replaced_notice.strip and the summary): gemma3:4b, Arabic long chat on Topol, 24 Dec 2026: four answers looped
(about 1,300 tokens each) and stayed whole in the prompt. Each one grew it by about 1,300 tokens, filled the conversation
memory to 82-89 % (one summary after the other) and showed the model a loop to copy: the next one came a few turns later,
the fourth at turn 39, right before the summary for turn 40. The repeated piece is read once, without the line under it.
"""
import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)

REPEATS, LONG = "repeats", "long"
LENGTH, TIMES, MORE, EVERY, SMALLEST = 2500, 8, 10, 200, 16384
KEPT = 8 * LENGTH * MORE  # characters of the end of the answer that are looked at: a repeated piece of up to 2500
_MANY = re.compile(r"(?<!\d)(?:[2-9]\d|\d{3,})(?!\d)|hundred|thousand|dozen|hundert|tausend|dutzend|\bcent(?:aine)?s?\b|\bmill?e?s?\b"
                   r"|\bcien(?:to)?s?\b|\bcento\b|\bcem\b|\bcentenas?\b|\bd[uú]zias?\b|\bсто\b|\bсот(?:ня|ни|ен|ню)\b|\bтысяч\w*|\bдюжин\w*|\bсотень\b|\bтисяч\w*|\byüz\b|\bbin\b|\b(?:se)?(?:ratus|ribu|lusin)(?:an)?\b|[百千]|(?<![\u0900-\u0963\u0971-\u097f])(?:सौ|सैकड़ों|हज़ारों?|हजारों?|दर्जन(?:ों)?)(?![\u0900-\u0963\u0971-\u097f])|\u0645\u0626\u0629|\u0645\u0627\u0626\u0629|\u0623\u0644\u0641|\b\u0635\u062f\b|\u0647\u0632\u0627\u0631", re.I)

# under the answer, in its language. The texts in fr, es, it, pt, ru, tr, ar, fa, zh and ja are drafts.
TEXTS = {
    "en": {REPEATS: "StarkLLM stopped this answer because the model kept repeating itself. Please ask again, or choose another model.",
           LONG: "StarkLLM stopped this answer because it became too long for the model. Please ask for a part of it, or write \"continue\"."},
    "de": {REPEATS: "StarkLLM hat diese Antwort beendet, weil das Modell sich immer wiederholt hat. Bitte fragen Sie noch einmal oder wählen Sie ein anderes Modell.",
           LONG: "StarkLLM hat diese Antwort beendet, weil sie für das Modell zu lang wurde. Bitte fragen Sie nach einem Teil davon oder schreiben Sie „weiter“."},
    "fr": {REPEATS: "StarkLLM a arrêté cette réponse parce que le modèle se répétait sans fin. Veuillez poser la question à nouveau ou choisir un autre modèle.",
           LONG: "StarkLLM a arrêté cette réponse parce qu'elle devenait trop longue pour le modèle. Veuillez en demander une partie ou écrire « continue »."},
    "es": {REPEATS: "StarkLLM ha detenido esta respuesta porque el modelo se repetía sin parar. Vuelva a preguntar o elija otro modelo.",
           LONG: "StarkLLM ha detenido esta respuesta porque era demasiado larga para el modelo. Pida solo una parte o escriba «continúa»."},
    "it": {REPEATS: "StarkLLM ha interrotto questa risposta perché il modello continuava a ripetersi. Ripeta la domanda o scelga un altro modello.",
           LONG: "StarkLLM ha interrotto questa risposta perché era diventata troppo lunga per il modello. Ne chieda una parte o scriva «continua»."},
    "pt": {REPEATS: "O StarkLLM parou esta resposta porque o modelo ficou se repetindo. Pergunte de novo ou escolha outro modelo.",
           LONG: "O StarkLLM parou esta resposta porque ela ficou longa demais para o modelo. Peça só uma parte dela ou escreva \"continue\"."},
    "ru": {REPEATS: "StarkLLM остановил этот ответ, потому что модель начала повторяться. Задайте вопрос еще раз или выберите другую модель.",
           LONG: "StarkLLM остановил этот ответ, потому что он стал слишком длинным для модели. Попросите только часть ответа или напишите «продолжайте»."},
    "uk": {REPEATS: "StarkLLM зупинив цю відповідь, тому що модель почала повторюватися. Поставте запитання ще раз або виберіть іншу модель.",
           LONG: "StarkLLM зупинив цю відповідь, тому що вона стала задовгою для моделі. Попросіть лише частину відповіді або напишіть «продовжуйте»."},
    "hi": {REPEATS: "StarkLLM ने यह जवाब रोक दिया, क्योंकि मॉडल एक ही बात दोहराने लगा था। सवाल फिर से पूछें या कोई दूसरा मॉडल चुनें।",
           LONG: "StarkLLM ने यह जवाब रोक दिया, क्योंकि यह मॉडल के लिए बहुत लंबा हो गया था। जवाब का सिर्फ़ एक हिस्सा माँगें या “जारी रखें” लिखें।"},
    "id": {REPEATS: "StarkLLM menghentikan jawaban ini karena model terus mengulang hal yang sama. Silakan tanyakan lagi atau pilih model lain.",
           LONG: "StarkLLM menghentikan jawaban ini karena terlalu panjang untuk model. Minta sebagian saja atau tulis “lanjutkan”."},
    "tr": {REPEATS: "Model sürekli kendini tekrarladığı için StarkLLM bu yanıtı durdurdu. Lütfen yeniden sorun veya başka bir model seçin.",
           LONG: "Yanıt model için çok uzun olduğundan StarkLLM bu yanıtı durdurdu. Lütfen bir bölümünü isteyin veya “devam et” yazın."},
    "zh": {REPEATS: "模型一直在重复相同的内容，因此 StarkLLM 停止了这个回答。请重新提问，或选择其他模型。",
           LONG: "这个回答对模型来说太长了，因此 StarkLLM 停止了它。请只询问其中一部分，或输入“继续”。"},
    "ja": {REPEATS: "モデルが同じ内容を繰り返し続けたため、StarkLLM はこの回答を停止しました。もう一度質問するか、別のモデルを選んでください。",
           LONG: "回答がモデルにとって長くなりすぎたため、StarkLLM はこの回答を停止しました。一部だけを質問するか、「続けて」と入力してください。"},
    "ar": {REPEATS: "\u0623\u0648\u0642\u0641 \u2068StarkLLM\u2069 \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0644\u0623\u0646 \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0638\u0644 \u064a\u0643\u0631\u0631 \u0627\u0644\u0643\u0644\u0627\u0645 \u0646\u0641\u0633\u0647. \u064a\u064f\u0631\u062c\u0649 \u0637\u0631\u062d \u0627\u0644\u0633\u0624\u0627\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649 \u0623\u0648 \u0627\u062e\u062a\u064a\u0627\u0631 \u0646\u0645\u0648\u0630\u062c \u0622\u062e\u0631.",
           LONG: "\u0623\u0648\u0642\u0641 \u2068StarkLLM\u2069 \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0644\u0623\u0646\u0647\u0627 \u0623\u0635\u0628\u062d\u062a \u0623\u0637\u0648\u0644 \u0645\u0645\u0627 \u064a\u062d\u062a\u0645\u0644\u0647 \u0627\u0644\u0646\u0645\u0648\u0630\u062c. \u064a\u064f\u0631\u062c\u0649 \u0637\u0644\u0628 \u062c\u0632\u0621 \u0645\u0646\u0647\u0627 \u0623\u0648 \u0643\u062a\u0627\u0628\u0629 «\u062a\u0627\u0628\u0639»."},
    "fa": {REPEATS: "\u2068StarkLLM\u2069 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0631\u0627 \u0645\u062a\u0648\u0642\u0641 \u06a9\u0631\u062f\u060c \u0686\u0648\u0646 \u0645\u062f\u0644 \u067e\u06cc\u0648\u0633\u062a\u0647 \u062d\u0631\u0641 \u062e\u0648\u062f \u0631\u0627 \u062a\u06a9\u0631\u0627\u0631 \u0645\u06cc\u200c\u06a9\u0631\u062f. \u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f \u06cc\u0627 \u0645\u062f\u0644 \u062f\u06cc\u06af\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f.",
           LONG: "\u2068StarkLLM\u2069 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0631\u0627 \u0645\u062a\u0648\u0642\u0641 \u06a9\u0631\u062f\u060c \u0686\u0648\u0646 \u0628\u0631\u0627\u06cc \u0645\u062f\u0644 \u0628\u06cc\u0634 \u0627\u0632 \u062d\u062f \u0637\u0648\u0644\u0627\u0646\u06cc \u0634\u062f\u0647 \u0628\u0648\u062f. \u0644\u0637\u0641\u0627\u064b \u0641\u0642\u0637 \u0628\u062e\u0634\u06cc \u0627\u0632 \u0622\u0646 \u0631\u0627 \u0628\u062e\u0648\u0627\u0647\u06cc\u062f \u06cc\u0627 \u0628\u0646\u0648\u06cc\u0633\u06cc\u062f «\u0627\u062f\u0627\u0645\u0647 \u0628\u062f\u0647»."},
}


def note(why: Optional[str], language: Optional[str]) -> str:
    """The line under an answer that was stopped, starting with an empty line, or ""."""
    from app.services import slow_answer
    if why == slow_answer.SLOW:  # the model fell silent in the middle of its answer
        return "\n\n" + slow_answer.note(language, cut=True)
    if why not in (REPEATS, LONG):
        return ""
    return "\n\n" + TEXTS.get((language or "en").lower()[:2], TEXTS["en"])[why]


def repeats(text: str, length: int = LENGTH, times: int = TIMES) -> int:
    """The length of the piece the text ends with times times or more, over length characters or more, else 0."""
    if len(text) < length:
        return 0
    # the last characters stand one piece earlier too; every such place gives a piece to try, the shortest first
    probe, at = text[-40:], len(text) - 40
    while True:
        at = text.rfind(probe, 0, at + 39)
        piece = len(text) - 40 - at
        span = max(length, piece * times)
        if at < 0 or span > len(text):
            return 0
        if text.endswith(text[-span:-piece]):
            return piece


FOLD_LENGTH, FOLD_TIMES = LENGTH // 5, 4  # an answer the app already stopped: the loop in it is looked for with less


def strip(answer: str) -> str:
    """An earlier answer as a model reads it again: when it was stopped because it repeated itself, without the line
    under it and with the repeated piece only once. Every other answer as it is."""
    text = str(answer or "")
    body = text.rstrip()
    line = next((t[REPEATS] for t in TEXTS.values() if body.endswith(t[REPEATS])), None)
    if line is None:
        return answer
    return fold(body[:-len(line)].rstrip())


def fold(text: str) -> str:
    """The text with the piece it repeats at its end written only once (a line of the app may stand under the loop)."""
    head, tail = text, ""
    for _ in range(3):
        head = head.rstrip()
        piece = repeats(head, FOLD_LENGTH, FOLD_TIMES)
        if piece:
            at = len(head) - piece
            while at > 0 and head[at - 1] == head[at - 1 + piece]:   # back to where the loop began
                at -= 1
            kept = head[:at + piece]
            end = max(kept.rfind(c, at) for c in ".!?\n\u061f\u06d4\u3002\uff01\uff1f")   # its last whole sentence
            return ((kept[:end + 1] if end > at else kept).rstrip() + tail).strip()
        cut = head.rfind("\n\n")
        if cut <= 0:
            break
        head, tail = head[:cut], head[cut:] + tail
    return text


def _rows(piece: str) -> bool:
    """Whether the piece is rows with columns: lines with two separators or more each."""
    return bool(piece.strip()) and "\n" in piece and all(len(re.findall(r"[,;|\t]", line)) > 1 for line in (piece + piece).split("\n")[1:-1] if line.strip())


class Watch:
    """Reads the pieces of an answer as they come: why() says when it has to end. window: also LONG is watched."""

    def __init__(self, payload: dict, window: bool = True):
        payload = payload or {}
        options = payload.get("options") or {}
        self.most = max(int(options.get("num_ctx") or 0), SMALLEST) if window and options.get("num_predict") is None else None
        asked = next((str(m.get("content") or "") for m in reversed(payload.get("messages") or []) if m.get("role") == "user"), "")
        self.many, self.model = bool(_MANY.search(asked)), payload.get("model")
        self.text, self.new, self.fresh, self.pieces, self.fences = "", [], 0, 0, 0

    def why(self, piece: str) -> Optional[str]:
        """REPEATS or LONG when the answer has to end after this piece, else None. Thinking counts as a piece too."""
        self.pieces += 1
        self.new.append(piece)
        self.fresh += len(piece)
        found = None
        if self.most is not None and self.pieces > self.most:
            found = LONG
        elif self.fresh >= EVERY and self._again():
            found = REPEATS
        if found:
            logger.warning(f"Model '{self.model}' was stopped after {self.pieces} pieces of an answer ({found})")
        return found

    def _again(self) -> bool:
        new = "".join(self.new)
        self.fences += (self.text[-2:] + new).count("```")
        self.text, self.new, self.fresh = (self.text + new)[-KEPT:], [], 0
        piece = repeats(self.text)
        if not piece:
            return False
        same = self.text[-piece:]
        wanted = self.many or self.fences % 2 or _rows(same) or (same.strip() and not any(c.isalpha() for c in same))
        return not wanted or bool(repeats(self.text, LENGTH * MORE, TIMES * MORE))
