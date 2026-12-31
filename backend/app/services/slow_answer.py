"""An answer that took too long on this computer: what the chat says, and how long a slow computer may read.

Small PC (8 GB, no graphics card, qwen3:4b-instruct and gemma3:4b), December 2026: hard questions ended without any
answer (8 of 20 date questions in German, 5 of 20 in Persian). What the user got was an English sentence about seconds
and a second try, the words "Response timed out", or the advice to start Ollama, and no hint what to do.

The rule stays: only silence is limited, never the length of an answer (ollama_first_token.py). A model that goes on
writing is never cut. New here:
- a model that falls silent in the middle of its answer ends the answer, it is no error: what it wrote stays and is
  saved, with the note CUT under it (silence(), lines(); the note goes the way of endless_answer.note);
- no word at all: the note NONE, in the language of the chat (engine_error.note);
- both name what helps: a shorter or simpler question, or a faster model in the Model Hub. The page gets the status
  TOO_SLOW and shows the button that opens the Model Hub (frontend ChatArea.jsx);
- the wait for the first word follows the computer: Ollama says with every answer how fast it read the prompt
  (prompt_eval_count, prompt_eval_duration). The slowest reading of a model is remembered (note_read) and
  first_word_limit() gives a prompt the time this computer needs for it, up to LONGEST_FIRST_WORD. A measurement can
  only make the wait longer, never shorter: Ollama counts a prompt it still had in memory as read in no time.
"""
import threading
from typing import Iterable, Iterator, Optional

import requests

SLOW = "slow"          # why the answer ended (the "endless" field of the stream stats and of Ollama's last line)
TOO_SLOW = "too_slow"  # the status note for the page
NONE, CUT = "none", "cut"

TEXTS = {
    "en": {NONE: "The answer took too long on this computer. Please ask a shorter or simpler question, or choose a faster model in the Model Hub.",
           CUT: "The answer took too long on this computer and stops here. It is not complete. Please ask a shorter or simpler question, or choose a faster model in the Model Hub."},
    "de": {NONE: "Die Antwort hat auf diesem Computer zu lange gedauert. Bitte stellen Sie eine kürzere oder einfachere Frage oder wählen Sie in der Modellverwaltung ein schnelleres Modell.",
           CUT: "Die Antwort hat auf diesem Computer zu lange gedauert und hört hier auf. Sie ist nicht vollständig. Bitte stellen Sie eine kürzere oder einfachere Frage oder wählen Sie in der Modellverwaltung ein schnelleres Modell."},
    "es": {NONE: "La respuesta tardó demasiado en este ordenador. Haga una pregunta más corta o más sencilla, o elija un modelo más rápido en el centro de modelos.",
           CUT: "La respuesta tardó demasiado en este ordenador y termina aquí. No está completa. Haga una pregunta más corta o más sencilla, o elija un modelo más rápido en el centro de modelos."},
    "fr": {NONE: "La réponse a pris trop de temps sur cet ordinateur. Posez une question plus courte ou plus simple, ou choisissez un modèle plus rapide dans le hub de modèles.",
           CUT: "La réponse a pris trop de temps sur cet ordinateur et s'arrête ici. Elle n'est pas complète. Posez une question plus courte ou plus simple, ou choisissez un modèle plus rapide dans le hub de modèles."},
    "it": {NONE: "La risposta ha richiesto troppo tempo su questo computer. Faccia una domanda più breve o più semplice, oppure scelga un modello più veloce nell'hub dei modelli.",
           CUT: "La risposta ha richiesto troppo tempo su questo computer e si ferma qui. Non è completa. Faccia una domanda più breve o più semplice, oppure scelga un modello più veloce nell'hub dei modelli."},
    "pt": {NONE: "A resposta demorou demais neste computador. Faça uma pergunta mais curta ou mais simples, ou escolha um modelo mais rápido na Central de modelos.",
           CUT: "A resposta demorou demais neste computador e para aqui. Ela não está completa. Faça uma pergunta mais curta ou mais simples, ou escolha um modelo mais rápido na Central de modelos."},
    "hi": {NONE: "इस कंप्यूटर पर जवाब में बहुत ज़्यादा समय लगा। कृपया छोटा या आसान सवाल पूछें, या मॉडल हब में कोई तेज़ मॉडल चुनें।",
           CUT: "इस कंप्यूटर पर जवाब में बहुत ज़्यादा समय लगा और यह यहीं रुक गया है। जवाब पूरा नहीं है। कृपया छोटा या आसान सवाल पूछें, या मॉडल हब में कोई तेज़ मॉडल चुनें।"},
    "id": {NONE: "Jawaban terlalu lama di komputer ini. Silakan ajukan pertanyaan yang lebih pendek atau lebih sederhana, atau pilih model yang lebih cepat di Pusat Model.",
           CUT: "Jawaban terlalu lama di komputer ini dan berhenti di sini. Jawaban ini belum lengkap. Silakan ajukan pertanyaan yang lebih pendek atau lebih sederhana, atau pilih model yang lebih cepat di Pusat Model."},
    "ru": {NONE: "Ответ на этом компьютере занял слишком много времени. Задайте вопрос короче или проще либо выберите более быструю модель в каталоге моделей.",
           CUT: "Ответ на этом компьютере занял слишком много времени и на этом обрывается. Он неполный. Задайте вопрос короче или проще либо выберите более быструю модель в каталоге моделей."},
    "uk": {NONE: "Відповідь на цьому комп’ютері тривала надто довго. Поставте коротше чи простіше запитання або виберіть швидшу модель у Центрі моделей.",
           CUT: "Відповідь на цьому комп’ютері тривала надто довго й тут обривається. Вона неповна. Поставте коротше чи простіше запитання або виберіть швидшу модель у Центрі моделей."},
    "tr": {NONE: "Yanıt bu bilgisayarda çok uzun sürdü. Lütfen daha kısa veya daha basit bir soru sorun ya da Model Merkezi'nde daha hızlı bir model seçin.",
           CUT: "Yanıt bu bilgisayarda çok uzun sürdü ve burada bitiyor. Tam değil. Lütfen daha kısa veya daha basit bir soru sorun ya da Model Merkezi'nde daha hızlı bir model seçin."},
    "zh": {NONE: "在这台电脑上，回答用的时间太长了。 请问一个更短或更简单的问题，或在模型中心选择一个更快的模型。",
           CUT: "在这台电脑上，回答用的时间太长了，到这里就停了。回答不完整。 请问一个更短或更简单的问题，或在模型中心选择一个更快的模型。"},
    "ja": {NONE: "このパソコンでは、回答に時間がかかりすぎました。 もっと短い質問か簡単な質問をするか、モデルハブでもっと速いモデルを選んでください。",
           CUT: "このパソコンでは回答に時間がかかりすぎたため、ここで止まりました。回答は途中までです。 もっと短い質問か簡単な質問をするか、モデルハブでもっと速いモデルを選んでください。"},
    "ar": {NONE: "\u0627\u0633\u062a\u063a\u0631\u0642\u062a \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0648\u0642\u062a\u064b\u0627 \u0637\u0648\u064a\u0644\u064b\u0627 \u062c\u062f\u064b\u0627 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631. \u064a\u064f\u0631\u062c\u0649 \u0637\u0631\u062d \u0633\u0624\u0627\u0644 \u0623\u0642\u0635\u0631 \u0623\u0648 \u0623\u0628\u0633\u0637\u060c \u0623\u0648 \u0627\u062e\u062a\u064a\u0627\u0631 \u0646\u0645\u0648\u0630\u062c \u0623\u0633\u0631\u0639 \u0641\u064a \u0645\u0631\u0643\u0632 \u0627\u0644\u0646\u0645\u0627\u0630\u062c.",
           CUT: "\u0627\u0633\u062a\u063a\u0631\u0642\u062a \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0648\u0642\u062a\u064b\u0627 \u0637\u0648\u064a\u0644\u064b\u0627 \u062c\u062f\u064b\u0627 \u0639\u0644\u0649 \u0647\u0630\u0627 \u0627\u0644\u0643\u0645\u0628\u064a\u0648\u062a\u0631 \u0648\u062a\u0648\u0642\u0641\u062a \u0647\u0646\u0627. \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u063a\u064a\u0631 \u0643\u0627\u0645\u0644\u0629. \u064a\u064f\u0631\u062c\u0649 \u0637\u0631\u062d \u0633\u0624\u0627\u0644 \u0623\u0642\u0635\u0631 \u0623\u0648 \u0623\u0628\u0633\u0637\u060c \u0623\u0648 \u0627\u062e\u062a\u064a\u0627\u0631 \u0646\u0645\u0648\u0630\u062c \u0623\u0633\u0631\u0639 \u0641\u064a \u0645\u0631\u0643\u0632 \u0627\u0644\u0646\u0645\u0627\u0630\u062c."},
    "fa": {NONE: "\u067e\u0627\u0633\u062e \u0631\u0648\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u0628\u06cc\u0634 \u0627\u0632 \u062d\u062f \u0637\u0648\u0644 \u06a9\u0634\u06cc\u062f. \u0644\u0637\u0641\u0627\u064b \u067e\u0631\u0633\u0634 \u06a9\u0648\u062a\u0627\u0647\u200c\u062a\u0631 \u06cc\u0627 \u0633\u0627\u062f\u0647\u200c\u062a\u0631\u06cc \u0628\u067e\u0631\u0633\u06cc\u062f\u060c \u06cc\u0627 \u062f\u0631 \u0645\u0631\u06a9\u0632 \u0645\u062f\u0644\u200c\u0647\u0627 \u0645\u062f\u0644 \u0633\u0631\u06cc\u0639\u200c\u062a\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f.",
           CUT: "\u067e\u0627\u0633\u062e \u0631\u0648\u06cc \u0627\u06cc\u0646 \u0631\u0627\u06cc\u0627\u0646\u0647 \u0628\u06cc\u0634 \u0627\u0632 \u062d\u062f \u0637\u0648\u0644 \u06a9\u0634\u06cc\u062f \u0648 \u0647\u0645\u06cc\u0646\u200c\u062c\u0627 \u0645\u062a\u0648\u0642\u0641 \u0634\u062f. \u067e\u0627\u0633\u062e \u06a9\u0627\u0645\u0644 \u0646\u06cc\u0633\u062a. \u0644\u0637\u0641\u0627\u064b \u067e\u0631\u0633\u0634 \u06a9\u0648\u062a\u0627\u0647\u200c\u062a\u0631 \u06cc\u0627 \u0633\u0627\u062f\u0647\u200c\u062a\u0631\u06cc \u0628\u067e\u0631\u0633\u06cc\u062f\u060c \u06cc\u0627 \u062f\u0631 \u0645\u0631\u06a9\u0632 \u0645\u062f\u0644\u200c\u0647\u0627 \u0645\u062f\u0644 \u0633\u0631\u06cc\u0639\u200c\u062a\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f."},
}


def note(language: Optional[str], cut: bool = False) -> str:
    """What the chat says, in its language: NONE when there is no word of the answer, CUT under what was written."""
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    return (TEXTS.get(code) or TEXTS["en"])[CUT if cut else NONE]


def silence(e: BaseException) -> bool:
    """Whether the engine said nothing for too long. In the middle of a stream requests reports the read timeout as a
    ConnectionError around urllib3's ReadTimeoutError, which read like "Ollama is not running"."""
    if isinstance(e, requests.exceptions.Timeout):
        return not isinstance(e, requests.exceptions.ConnectTimeout)  # no connection at all is not a slow model
    from urllib3.exceptions import ReadTimeoutError
    return isinstance(e, requests.exceptions.ConnectionError) and any(isinstance(a, ReadTimeoutError) for a in e.args)


class Lines:
    """The lines of one streamed answer; when the engine falls silent they end, and `silent` says so."""

    def __init__(self, lines: Iterable):
        self._lines, self.silent = lines, False

    def __iter__(self) -> Iterator:
        try:
            yield from self._lines
        except requests.exceptions.RequestException as e:
            if not silence(e):
                raise
            self.silent = True


def error(model: str, seconds: float):
    """No word of the answer, and then silence."""
    from app.services.llm_service import LLMBackendError
    e = LLMBackendError(f"Model '{model}' wrote nothing for {int(seconds)} seconds. This computer may be too slow for it. "
                        f"Ask a shorter or simpler question, or choose a smaller model.", "timeout", 504)
    e.slow = True
    return e


# ---- how fast this computer reads a prompt
MIN_TOKENS, MIN_SECONDS = 200, 3.0   # a short prompt, or one Ollama still had in memory, measures nothing
SLOWEST = 1.0                        # tokens a second: nothing is believed to read slower
SPARE = 1.5                          # the estimate of the prompt's length and the speed are both rough
_lock = threading.Lock()
_read: dict = {}


def note_read(model: Optional[str], tokens, nanoseconds) -> None:
    """Ollama's last line of an answer: prompt_eval_count tokens were read in prompt_eval_duration."""
    try:
        tokens, seconds = int(tokens or 0), float(nanoseconds or 0) / 1e9
    except (TypeError, ValueError):
        return
    if not model or tokens < MIN_TOKENS or seconds < MIN_SECONDS:
        return
    speed = max(SLOWEST, tokens / seconds)
    with _lock:
        _read[model] = min(speed, _read.get(model, speed))


def read_seconds(model: Optional[str], tokens: float) -> float:
    """Seconds this computer needs to read a prompt of that many tokens with this model; 0 when nothing is measured."""
    with _lock:
        speed = _read.get(model)
    return SPARE * max(0.0, tokens) / speed if speed else 0.0
