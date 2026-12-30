"""A model that ends without a word, above all after its tools have run.

MSI, 20 December 2026 (a test with three tool calls in a row): qwen3:14b with thinking did all the tool work and then
ended with an empty answer in 7 of 9 runs, gemma4:e4b in 4 of 9. The chat asked the same once more, with the tools still
offered, so the second try could ask for the same change again (n8n tools run without a question); and when it stayed
empty the user read an English error and nothing of what had been done.

Now: after a tool the second request is for the answer only (Once). It offers no tools, and a tool call written all the
same is taken out, never run. When that stays empty too, the user reads in the language of the question which steps ran.
A model that used its room for thinking is said to have done so. The texts in Arabic and Persian script as escapes.
"""
import logging
import re
from typing import Callable, List, Optional, Tuple

from app.services import change_claims, refused_calls

logger = logging.getLogger(__name__)
MAX_STEPS = 12

NUDGE = ("The tools have run, and their results are above. Do not call any tool. Write the answer to the user's question now, "
         "in the language of that question: what came out, and what was done. If part of what the user asked for has not been done, "
         "say so plainly: only the tool calls above have run, nothing else.")

# code: (no answer, all room used for thinking, what ran, ran, did not work, cancelled, what to do after tools, what to do)
TEXTS = {
    "en": ("The model wrote no answer.", "The model used all its room for thinking and wrote no answer.", "These steps were started:",
           "ran", "did not work", "cancelled, did not run", "You do not need to repeat the steps that ran. Please ask only for the result.",
           "Please ask again or choose another model."),
    "de": ("Das Modell hat keine Antwort geschrieben.", "Das Modell hat seinen ganzen Platz zum Nachdenken verbraucht und keine Antwort geschrieben.",
           "Diese Schritte wurden gestartet:", "ausgef\u00fchrt", "hat nicht funktioniert", "abgebrochen, nicht ausgef\u00fchrt",
           "Die ausgef\u00fchrten Schritte m\u00fcssen Sie nicht wiederholen. Bitte fragen Sie nur nach dem Ergebnis.",
           "Bitte fragen Sie noch einmal oder w\u00e4hlen Sie ein anderes Modell."),
    "fr": ("Le mod\u00e8le n'a pas \u00e9crit de r\u00e9ponse.", "Le mod\u00e8le a utilis\u00e9 toute sa place pour r\u00e9fl\u00e9chir et n'a pas \u00e9crit de r\u00e9ponse.",
           "Ces \u00e9tapes ont \u00e9t\u00e9 lanc\u00e9es :", "ex\u00e9cut\u00e9e", "n'a pas fonctionn\u00e9", "annul\u00e9e, non ex\u00e9cut\u00e9e",
           "Vous n'avez pas besoin de refaire les \u00e9tapes ex\u00e9cut\u00e9es. Demandez seulement le r\u00e9sultat.",
           "Posez la question \u00e0 nouveau ou choisissez un autre mod\u00e8le."),
    "es": ("El modelo no ha escrito ninguna respuesta.", "El modelo ha usado todo su espacio para pensar y no ha escrito ninguna respuesta.",
           "Se han iniciado estos pasos:", "ejecutado", "no ha funcionado", "cancelado, no ejecutado",
           "No necesita repetir los pasos ejecutados. Pregunte solo por el resultado.", "Pregunte de nuevo o elija otro modelo."),
    "it": ("Il modello non ha scritto alcuna risposta.", "Il modello ha usato tutto il suo spazio per riflettere e non ha scritto alcuna risposta.",
           "Sono stati avviati questi passaggi:", "eseguito", "non ha funzionato", "annullato, non eseguito",
           "Non deve ripetere i passaggi eseguiti. Chieda solo il risultato.", "Ripeta la domanda o scelga un altro modello."),
    "pt": ("O modelo n\u00e3o escreveu nenhuma resposta.", "O modelo usou todo o seu espa\u00e7o para pensar e n\u00e3o escreveu nenhuma resposta.",
           "Estes passos foram iniciados:", "executado", "n\u00e3o funcionou", "cancelado, n\u00e3o executado",
           "N\u00e3o \u00e9 preciso repetir os passos executados. Pergunte s\u00f3 pelo resultado.", "Pergunte de novo ou escolha outro modelo."),
    "ru": ("Модель не написала ответ.", "Модель потратила все отведенное место на размышление и не написала ответ.",
           "Были запущены такие шаги:", "выполнено", "не сработало", "отменено, не выполнено",
           "Выполненные шаги повторять не нужно. Спросите только о результате.", "Задайте вопрос еще раз или выберите другую модель."),
    "uk": ("Модель не написала відповіді.", "Модель витратила все відведене місце на міркування й не написала відповіді.",
           "Було запущено такі кроки:", "виконано", "не спрацювало", "скасовано, не виконано",
           "Виконані кроки повторювати не потрібно. Запитайте лише про результат.", "Поставте запитання ще раз або виберіть іншу модель."),
    "hi": ("मॉडल ने कोई जवाब नहीं लिखा।", "मॉडल ने अपनी पूरी जगह सोचने में लगा दी और जवाब नहीं लिखा।",
           "ये चरण चलाए गए:", "हो गया", "नहीं हो पाया", "रद्द किया गया, नहीं हुआ",
           "जो चरण हो चुके हैं, उन्हें दोबारा चलाने की ज़रूरत नहीं है। सिर्फ़ नतीजे के बारे में पूछें।", "सवाल फिर से पूछें या कोई दूसरा मॉडल चुनें।"),
    "id": ("Model tidak menulis jawaban.", "Model memakai seluruh ruangnya untuk berpikir dan tidak menulis jawaban.",
           "Langkah-langkah ini dimulai:", "dijalankan", "tidak berhasil", "dibatalkan, tidak dijalankan",
           "Langkah yang sudah dijalankan tidak perlu diulang. Tanyakan hasilnya saja.", "Silakan tanyakan lagi atau pilih model lain."),
    "tr": ("Model bir yan\u0131t yazmad\u0131.", "Model t\u00fcm alan\u0131n\u0131 d\u00fc\u015f\u00fcnmek i\u00e7in kulland\u0131 ve yan\u0131t yazmad\u0131.",
           "Ba\u015flat\u0131lan ad\u0131mlar:", "\u00e7al\u0131\u015ft\u0131", "ba\u015far\u0131s\u0131z oldu", "iptal edildi, \u00e7al\u0131\u015fmad\u0131",
           "\u00c7al\u0131\u015fan ad\u0131mlar\u0131 tekrarlaman\u0131z gerekmez. L\u00fctfen yaln\u0131zca sonucu sorun.",
           "L\u00fctfen tekrar sorun veya ba\u015fka bir model se\u00e7in."),
    "zh": ("模型没有写出回答。", "模型把全部空间都用来思考，没有写出回答。", "已启动以下步骤：", "已运行", "未成功", "已取消，未运行",
           "已运行的步骤无需重复。请只询问结果。", "请再问一次，或选择其他模型。"),
    "ja": ("モデルは回答を書きませんでした。", "モデルは使える分量をすべて思考に使い、回答を書きませんでした。", "次の手順が開始されました：", "実行済み", "失敗", "キャンセル済み、未実行",
           "実行済みの手順を繰り返す必要はありません。結果だけをお尋ねください。", "もう一度質問するか、別のモデルを選んでください。"),
    "ar": ("\u0644\u0645 \u064a\u0643\u062a\u0628 \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0623\u064a \u0625\u062c\u0627\u0628\u0629.", "\u0627\u0633\u062a\u062e\u062f\u0645 \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0643\u0644 \u0627\u0644\u0645\u0633\u0627\u062d\u0629 \u0627\u0644\u0645\u062a\u0627\u062d\u0629 \u0644\u0647 \u0641\u064a \u0627\u0644\u062a\u0641\u0643\u064a\u0631 \u0648\u0644\u0645 \u064a\u0643\u062a\u0628 \u0623\u064a \u0625\u062c\u0627\u0628\u0629.", "\u0628\u062f\u0623 \u062a\u0646\u0641\u064a\u0630 \u0647\u0630\u0647 \u0627\u0644\u062e\u0637\u0648\u0627\u062a:", "\u0646\u064f\u0641\u0651\u0630\u062a", "\u0644\u0645 \u062a\u0646\u062c\u062d", "\u0623\u064f\u0644\u063a\u064a\u062a \u0648\u0644\u0645 \u062a\u064f\u0646\u0641\u0651\u0630",
           "\u0644\u0627 \u062d\u0627\u062c\u0629 \u0625\u0644\u0649 \u062a\u0643\u0631\u0627\u0631 \u0627\u0644\u062e\u0637\u0648\u0627\u062a \u0627\u0644\u062a\u064a \u0646\u064f\u0641\u0651\u0630\u062a. \u064a\u064f\u0631\u062c\u0649 \u0627\u0644\u0633\u0624\u0627\u0644 \u0639\u0646 \u0627\u0644\u0646\u062a\u064a\u062c\u0629 \u0641\u0642\u0637.", "\u064a\u064f\u0631\u062c\u0649 \u0627\u0644\u0633\u0624\u0627\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649 \u0623\u0648 \u0627\u062e\u062a\u064a\u0627\u0631 \u0646\u0645\u0648\u0630\u062c \u0622\u062e\u0631."),
    "fa": ("\u0645\u062f\u0644 \u067e\u0627\u0633\u062e\u06cc \u0646\u0646\u0648\u0634\u062a.", "\u0645\u062f\u0644 \u0647\u0645\u0647\u200c\u06cc \u0641\u0636\u0627\u06cc \u062e\u0648\u062f \u0631\u0627 \u0628\u0631\u0627\u06cc \u0641\u06a9\u0631 \u06a9\u0631\u062f\u0646 \u0645\u0635\u0631\u0641 \u06a9\u0631\u062f \u0648 \u067e\u0627\u0633\u062e\u06cc \u0646\u0646\u0648\u0634\u062a.", "\u0627\u06cc\u0646 \u0645\u0631\u062d\u0644\u0647\u200c\u0647\u0627 \u0634\u0631\u0648\u0639 \u0634\u062f\u0646\u062f:", "\u0627\u062c\u0631\u0627 \u0634\u062f", "\u0645\u0648\u0641\u0642 \u0646\u0628\u0648\u062f", "\u0644\u063a\u0648 \u0634\u062f \u0648 \u0627\u062c\u0631\u0627 \u0646\u0634\u062f",
           "\u0644\u0627\u0632\u0645 \u0646\u06cc\u0633\u062a \u0645\u0631\u062d\u0644\u0647\u200c\u0647\u0627\u06cc \u0627\u062c\u0631\u0627\u0634\u062f\u0647 \u0631\u0627 \u062a\u06a9\u0631\u0627\u0631 \u06a9\u0646\u06cc\u062f. \u0644\u0637\u0641\u0627\u064b \u0641\u0642\u0637 \u0646\u062a\u06cc\u062c\u0647 \u0631\u0627 \u0628\u067e\u0631\u0633\u06cc\u062f.", "\u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f \u06cc\u0627 \u0645\u062f\u0644 \u062f\u06cc\u06af\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f."),
}


class Once:
    """The second request of a turn after a tool: asked is True as soon as it is sent."""

    def __init__(self, messages: Callable[[], list]):
        self._messages, self.asked = messages, False

    def messages(self) -> list:
        self.asked = True
        return self._messages() + [{"role": "system", "content": NUDGE}]


def once_for(ct, messages: Callable[[], list]) -> Optional[Once]:
    """The second request of this turn, when a tool ran before it; ct remembers it for after_notes."""
    if not ct.tool_result_turn:
        return None
    ct._only_answers = getattr(ct, "_only_answers", []) + [Once(messages)]
    return ct._only_answers[-1]


def without_calls(text: str) -> str:
    """The text without any tool call, also one that was never closed or is written another way."""
    loose = refused_calls.as_call(text, [])
    text = text if loose is None else loose
    text = refused_calls._CALL_BODY.sub("", text)
    opened = refused_calls.TOOL_CALL.search(text)
    return (text[:opened.start()] if opened else text).strip()


def only_text(chunks, once: Optional[Once], model: str):
    """The pieces of the answer. Those of the second request are held until its end and given out without tool calls."""
    held = []
    for chunk in chunks:
        if once is not None and once.asked:
            held.append(chunk)
        else:
            yield chunk
    if held:
        yield _text_or_error("".join(held), model)


def _text_or_error(text: str, model: str) -> str:
    from app.services.llm_service import empty_answer_error
    text = without_calls(text)
    if not text:
        raise empty_answer_error(model, False)
    return text


def checked(response: dict, once: Optional[Once], model: str) -> dict:
    """The same for an answer that comes in one piece."""
    if once is None or not once.asked:
        return response
    message = dict(response.get("message") or {})
    return dict(response, message=dict(message, content=_text_or_error(message.get("content") or "", model)))


def steps(ct) -> List[Tuple[str, int]]:
    """The tools that were started for the user's last question: (name, 3 ran / 4 did not work / 5 cancelled)."""
    if not ct.tool_result_turn:
        return []
    try:
        from app.db import models
        rows = (ct.db.query(models.Message).filter(models.Message.chat_id == ct.chat_obj.id)
                .order_by(models.Message.created_at.desc(), models.Message.id.desc()).limit(80).all())[::-1]
        chat = change_claims.turns(rows)
        return [(re.sub(r"^ext__", "", str(call.get("name"))).replace("__", ": ", 1),
                 5 if refused_calls.CANCELLED in result else 4 if change_claims.failed_result(result) else 3)
                for call, result in (chat[-1].calls if chat else [])]
    except Exception as e:  # noqa: BLE001 - the note is shown without the list
        logger.warning(f"steps of the turn not read: {e}")
        return []


def note(language: Optional[str], done: List[Tuple[str, int]] = (), thought: bool = False) -> str:
    """What the user reads when no answer came."""
    t = TEXTS.get((language or "en").lower().split("-")[0], TEXTS["en"])
    first = t[1 if thought else 0]
    if not done:
        return f"{first} {t[7]}"
    return f"{first} {t[2]}\n\n{_lines(t, done)}\n\n{t[6]}"


def _lines(t: tuple, done: List[Tuple[str, int]]) -> str:
    return "\n".join([f"{n}. `{name.replace('`', '')}`: {t[how]}" for n, (name, how) in enumerate(done, 1)][-MAX_STEPS:])


def after_notes(ct, language: Optional[str], notes):
    """The chat's notes after the answer with the steps in front of them, when a model that had gone silent says in its
    second request that something was changed: with one of two changes done it may say "both". How many changes the user
    asked for cannot be counted for certain; which steps ran can be shown. Nothing changed at all: change_claims says it."""
    def run(answer: str) -> str:
        rest, t = notes(answer), TEXTS.get((language or "en").lower().split("-")[0], TEXTS["en"])
        asked = any(o.asked for o in getattr(ct, "_only_answers", []))
        if not asked or not ct._steps or t[2] in answer or change_claims.note(language) in rest or not change_claims.claims(answer):
            return rest
        return f"\n\n{t[2]}\n\n{_lines(t, ct._steps)}" + rest
    return run


def is_empty(error: Exception) -> bool:
    return getattr(error, "kind", None) == "empty_answer"
