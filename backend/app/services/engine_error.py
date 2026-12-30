"""What the chat says when the model's engine (Ollama) stopped with an error, in the language of the chat.

The engine's own words ("Jinja Exception: System message must be at the beginning", a stack trace, HTTP codes) mean
nothing to the user; they go to the engine log (llm_service.explain_ollama_error), and the chat says in plain words what
happened and what to do (21 Dec 2026: the raw template error was shown in the chat).
"""
from typing import Optional

TEXTS = {
    "server_error": {
        "en": 'The model stopped with an error and gave no answer. Please try again, or choose another model.',
        "de": 'Das Modell hat mit einem Fehler aufgehört und keine Antwort gegeben. Bitte versuchen Sie es noch einmal oder wählen Sie ein anderes Modell.',
        "es": 'El modelo se detuvo con un error y no dio ninguna respuesta. Inténtelo de nuevo o elija otro modelo.',
        "fr": "Le modèle s'est arrêté sur une erreur et n'a pas donné de réponse. Veuillez réessayer ou choisir un autre modèle.",
        "it": 'Il modello si è fermato con un errore e non ha dato nessuna risposta. Riprovi oppure scelga un altro modello.',
        "pt": 'O modelo parou com um erro e não deu nenhuma resposta. Tente de novo ou escolha outro modelo.',
        "hi": 'मॉडल एक गड़बड़ी के कारण रुक गया और उसने कोई जवाब नहीं दिया। कृपया फिर कोशिश करें, या कोई और मॉडल चुनें।',
        "id": 'Model berhenti karena kesalahan dan tidak memberikan jawaban. Silakan coba lagi, atau pilih model lain.',
        "ru": 'Модель остановилась из-за ошибки и не дала ответа. Попробуйте еще раз или выберите другую модель.',
        "uk": 'Модель зупинилася через помилку й не дала відповіді. Спробуйте ще раз або виберіть іншу модель.',
        "tr": 'Model bir hatayla durdu ve yanıt vermedi. Lütfen tekrar deneyin veya başka bir model seçin.',
        "zh": '模型出错停止了，没有给出回答。请再试一次，或选择另一个模型。',
        "ja": 'モデルがエラーで止まり、回答がありませんでした。もう一度試すか、別のモデルを選んでください。',
        "ar": "\u062a\u0648\u0642\u0641 \u0627\u0644\u0646\u0645\u0648\u0630\u062c \u0628\u0633\u0628\u0628 \u062e\u0637\u0623 \u0648\u0644\u0645 \u064a\u0642\u062f\u0651\u0645 \u0623\u064a \u0625\u062c\u0627\u0628\u0629. \u064a\u064f\u0631\u062c\u0649 \u0627\u0644\u0645\u062d\u0627\u0648\u0644\u0629 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649 \u0623\u0648 \u0627\u062e\u062a\u064a\u0627\u0631 \u0646\u0645\u0648\u0630\u062c \u0622\u062e\u0631.",
        "fa": "\u0645\u062f\u0644 \u0628\u0627 \u06cc\u06a9 \u062e\u0637\u0627 \u0645\u062a\u0648\u0642\u0641 \u0634\u062f \u0648 \u067e\u0627\u0633\u062e\u06cc \u0646\u062f\u0627\u062f. \u0644\u0637\u0641\u0627\u064b \u062f\u0648\u0628\u0627\u0631\u0647 \u0627\u0645\u062a\u062d\u0627\u0646 \u06a9\u0646\u06cc\u062f \u06cc\u0627 \u0645\u062f\u0644 \u062f\u06cc\u06af\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f.",
    },
    "out_of_memory": {
        "en": 'There is not enough free memory for this model. Close other programs or choose a smaller model, then try again.',
        "de": 'Für dieses Modell ist nicht genug freier Speicher da. Schließen Sie andere Programme oder wählen Sie ein kleineres Modell und versuchen Sie es dann noch einmal.',
        "es": 'No hay suficiente memoria libre para este modelo. Cierre otros programas o elija un modelo más pequeño y vuelva a intentarlo.',
        "fr": "Il n'y a pas assez de mémoire libre pour ce modèle. Fermez d'autres programmes ou choisissez un modèle plus petit, puis réessayez.",
        "it": "Non c'è abbastanza memoria libera per questo modello. Chiuda altri programmi o scelga un modello più piccolo, poi riprovi.",
        "pt": 'Não há memória livre suficiente para este modelo. Feche outros programas ou escolha um modelo menor e tente de novo.',
        "hi": 'इस मॉडल के लिए पर्याप्त खाली मेमोरी नहीं है। दूसरे प्रोग्राम बंद करें या कोई छोटा मॉडल चुनें, फिर दोबारा कोशिश करें।',
        "id": 'Memori kosong tidak cukup untuk model ini. Tutup program lain atau pilih model yang lebih kecil, lalu coba lagi.',
        "ru": 'Для этой модели не хватает свободной памяти. Закройте другие программы или выберите модель поменьше и попробуйте еще раз.',
        "uk": 'Для цієї моделі бракує вільної пам’яті. Закрийте інші програми або виберіть меншу модель і спробуйте ще раз.',
        "tr": 'Bu model için yeterli boş bellek yok. Başka programları kapatın veya daha küçük bir model seçin, sonra tekrar deneyin.',
        "zh": '可用内存不足，无法运行这个模型。请关闭其他程序或选择一个更小的模型，然后再试一次。',
        "ja": 'このモデルを動かすための空きメモリが足りません。ほかのプログラムを閉じるか、もっと小さいモデルを選んでから、もう一度試してください。',
        "ar": "\u0644\u0627 \u062a\u0648\u062c\u062f \u0630\u0627\u0643\u0631\u0629 \u062d\u0631\u0629 \u0643\u0627\u0641\u064a\u0629 \u0644\u0647\u0630\u0627 \u0627\u0644\u0646\u0645\u0648\u0630\u062c. \u0623\u063a\u0644\u0642 \u0627\u0644\u0628\u0631\u0627\u0645\u062c \u0627\u0644\u0623\u062e\u0631\u0649 \u0623\u0648 \u0627\u062e\u062a\u0631 \u0646\u0645\u0648\u0630\u062c\u064b\u0627 \u0623\u0635\u063a\u0631\u060c \u062b\u0645 \u062d\u0627\u0648\u0644 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649.",
        "fa": "\u062d\u0627\u0641\u0638\u0647\u0654 \u0622\u0632\u0627\u062f \u06a9\u0627\u0641\u06cc \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u0645\u062f\u0644 \u0648\u062c\u0648\u062f \u0646\u062f\u0627\u0631\u062f. \u0628\u0631\u0646\u0627\u0645\u0647\u200c\u0647\u0627\u06cc \u062f\u06cc\u06af\u0631 \u0631\u0627 \u0628\u0628\u0646\u062f\u06cc\u062f \u06cc\u0627 \u0645\u062f\u0644 \u06a9\u0648\u0686\u06a9\u200c\u062a\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f \u0648 \u0633\u067e\u0633 \u062f\u0648\u0628\u0627\u0631\u0647 \u0627\u0645\u062a\u062d\u0627\u0646 \u06a9\u0646\u06cc\u062f.",
    },
}


def note(e: BaseException, language: Optional[str]) -> Optional[str]:
    """The plain message for an engine error (LLMBackendError of kind server_error or out_of_memory, or an answer
    that took too long on this computer: slow_answer.py); None otherwise."""
    if getattr(e, "slow", False):
        from app.services import slow_answer
        return slow_answer.note(language)
    texts = TEXTS.get(getattr(e, "kind", None))
    if texts is None:
        return None
    code = str(language or "").strip().lower().replace("_", "-").split("-")[0]
    return texts.get(code) or texts["en"]
