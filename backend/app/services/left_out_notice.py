"""Documents left out of an answer for lack of room: the user is told which (2.10).

Topol, 2.9.0 (Line R, 27 Dec 2026): a chat with a context size chosen in Settings got a workspace read whole that was
sized for the engine's largest window; context_budget.trim_documents then left out passages until the prompt fitted the
chosen window, and only the engine log said so. retrieval_plan now plans for the chat's real window, the trim leaves out
the search's lowest ranked passages first, and when passages still have to go, the model is told (MODEL_NOTE, written
after the documents) and the answer ends with this notice in the language of the answer, naming the files when they fit
in one short line. Arabic script in escapes (docs/RULES.md, R2).
"""
from typing import Iterable, List, Optional

FSI, PDI = "\u2068", "\u2069"
NAMES_MAX = 120   # the names in one short line, else their number

# (with the names, with their number), in every language of the app (answer_text.APP_LANGUAGES)
TEXTS = {
    "en": ("Not all of your documents fitted into this answer, so these were left out: {names}. Ask about them separately, or choose a larger context size in Settings > Answers and AI model.",
           "Not all of your documents fitted into this answer, so {n} were left out. Ask about them separately, or choose a larger context size in Settings > Answers and AI model."),
    "de": ("Nicht alle Ihre Dokumente passten in diese Antwort, deshalb wurden weggelassen: {names}. Fragen Sie einzeln danach oder wählen Sie eine größere Kontextgröße unter Einstellungen > Antworten und KI-Modell.",
           "Nicht alle Ihre Dokumente passten in diese Antwort, deshalb wurden {n} weggelassen. Fragen Sie einzeln danach oder wählen Sie eine größere Kontextgröße unter Einstellungen > Antworten und KI-Modell."),
    "fr": ("Tous vos documents n'ont pas tenu dans cette réponse ; ceux-ci ont été laissés de côté : {names}. Posez vos questions sur eux séparément, ou choisissez une taille du contexte plus grande dans Paramètres > Réponses et modèle d'IA.",
           "Tous vos documents n'ont pas tenu dans cette réponse ; {n} ont été laissés de côté. Posez vos questions sur eux séparément, ou choisissez une taille du contexte plus grande dans Paramètres > Réponses et modèle d'IA."),
    "es": ("No todos sus documentos cupieron en esta respuesta; se dejaron fuera: {names}. Pregunte por ellos por separado o elija un tamaño de contexto mayor en Ajustes > Respuestas y modelo de IA.",
           "No todos sus documentos cupieron en esta respuesta; se dejaron fuera {n}. Pregunte por ellos por separado o elija un tamaño de contexto mayor en Ajustes > Respuestas y modelo de IA."),
    "it": ("Non tutti i suoi documenti sono entrati in questa risposta; sono stati lasciati fuori: {names}. Chieda di loro separatamente o scelga una dimensione del contesto più grande in Impostazioni > Risposte e modello di IA.",
           "Non tutti i suoi documenti sono entrati in questa risposta; ne sono stati lasciati fuori {n}. Chieda di loro separatamente o scelga una dimensione del contesto più grande in Impostazioni > Risposte e modello di IA."),
    "pt": ("Nem todos os seus documentos couberam nesta resposta; estes ficaram de fora: {names}. Pergunte sobre eles separadamente ou escolha um tamanho do contexto maior em Configurações > Respostas e modelo de IA.",
           "Nem todos os seus documentos couberam nesta resposta; {n} ficaram de fora. Pergunte sobre eles separadamente ou escolha um tamanho do contexto maior em Configurações > Respostas e modelo de IA."),
    "ru": ("Не все ваши документы поместились в этот ответ, поэтому пропущены эти документы: {names}. Спросите о них отдельно или выберите больший размер контекста в разделе Настройки > Ответы и модель ИИ.",
           "Не все ваши документы поместились в этот ответ, поэтому пропущено документов: {n}. Спросите о них отдельно или выберите больший размер контекста в разделе Настройки > Ответы и модель ИИ."),
    "uk": ("Не всі ваші документи вмістилися в цю відповідь, тому пропущено такі документи: {names}. Запитайте про них окремо або виберіть більший розмір контексту в розділі Налаштування > Відповіді та модель ШІ.",
           "Не всі ваші документи вмістилися в цю відповідь, тому пропущено документів: {n}. Запитайте про них окремо або виберіть більший розмір контексту в розділі Налаштування > Відповіді та модель ШІ."),
    "hi": ("आपके सभी दस्तावेज़ इस जवाब में नहीं आ सके, इसलिए ये छोड़ दिए गए: {names}। इनके बारे में अलग से पूछें, या सेटिंग्स > जवाब और AI मॉडल में बड़ा कॉन्टेक्स्ट साइज़ चुनें।",
           "आपके सभी दस्तावेज़ इस जवाब में नहीं आ सके, इसलिए {n} दस्तावेज़ छोड़ दिए गए। इनके बारे में अलग से पूछें, या सेटिंग्स > जवाब और AI मॉडल में बड़ा कॉन्टेक्स्ट साइज़ चुनें।"),
    "id": ("Tidak semua dokumen Anda muat dalam jawaban ini, jadi dokumen berikut tidak disertakan: {names}. Tanyakan tentang dokumen itu secara terpisah, atau pilih ukuran konteks yang lebih besar di Pengaturan > Jawaban dan model AI.",
           "Tidak semua dokumen Anda muat dalam jawaban ini, jadi {n} dokumen tidak disertakan. Tanyakan tentang dokumen itu secara terpisah, atau pilih ukuran konteks yang lebih besar di Pengaturan > Jawaban dan model AI."),
    "tr": ("Belgelerinizin hepsi bu yanıta sığmadı; şunlar dışarıda kaldı: {names}. Onları ayrıca sorun veya Ayarlar > Yanıtlar ve yapay zekâ modeli bölümünde daha büyük bir bağlam boyutu seçin.",
           "Belgelerinizin hepsi bu yanıta sığmadı; {n} belge dışarıda kaldı. Onları ayrıca sorun veya Ayarlar > Yanıtlar ve yapay zekâ modeli bölümünde daha büyük bir bağlam boyutu seçin."),
    "zh": ("您的文档没有全部放进这次回答，以下文档被略去：{names}。请单独询问它们，或在 设置 > 回答和 AI 模型 中选择更大的上下文长度。",
           "您的文档没有全部放进这次回答，有 {n} 个文档被略去。请单独询问它们，或在 设置 > 回答和 AI 模型 中选择更大的上下文长度。"),
    "ja": ("一部のドキュメントがこの回答に収まらなかったため、次のドキュメントを省きました：{names}。個別に質問するか、設定 > 回答と AI モデル でより大きなコンテキストサイズを選んでください。",
           "一部のドキュメントがこの回答に収まらなかったため、{n} 件のドキュメントを省きました。個別に質問するか、設定 > 回答と AI モデル でより大きなコンテキストサイズを選んでください。"),
    "fa": ("\u0647\u0645\u0647\u0654 \u0627\u0633\u0646\u0627\u062f \u0634\u0645\u0627 \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u062c\u0627 \u0646\u0634\u062f \u0648 \u0627\u06cc\u0646\u200c\u0647\u0627 \u06a9\u0646\u0627\u0631 \u06af\u0630\u0627\u0634\u062a\u0647 \u0634\u062f\u0646\u062f: {names}. \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0622\u0646\u200c\u0647\u0627 \u062c\u062f\u0627\u06af\u0627\u0646\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f \u06cc\u0627 \u062f\u0631 \u062a\u0646\u0638\u06cc\u0645\u0627\u062a > \u067e\u0627\u0633\u062e\u200c\u0647\u0627 \u0648 \u0645\u062f\u0644 \u0647\u0648\u0634 \u0645\u0635\u0646\u0648\u0639\u06cc \u0627\u0646\u062f\u0627\u0632\u0647\u0654 \u0632\u0645\u06cc\u0646\u0647\u0654 \u0628\u0632\u0631\u06af\u200c\u062a\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f.",
           "\u0647\u0645\u0647\u0654 \u0627\u0633\u0646\u0627\u062f \u0634\u0645\u0627 \u062f\u0631 \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u062c\u0627 \u0646\u0634\u062f \u0648 {n} \u0633\u0646\u062f \u06a9\u0646\u0627\u0631 \u06af\u0630\u0627\u0634\u062a\u0647 \u0634\u062f. \u062f\u0631\u0628\u0627\u0631\u0647\u0654 \u0622\u0646\u200c\u0647\u0627 \u062c\u062f\u0627\u06af\u0627\u0646\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f \u06cc\u0627 \u062f\u0631 \u062a\u0646\u0638\u06cc\u0645\u0627\u062a > \u067e\u0627\u0633\u062e\u200c\u0647\u0627 \u0648 \u0645\u062f\u0644 \u0647\u0648\u0634 \u0645\u0635\u0646\u0648\u0639\u06cc \u0627\u0646\u062f\u0627\u0632\u0647\u0654 \u0632\u0645\u06cc\u0646\u0647\u0654 \u0628\u0632\u0631\u06af\u200c\u062a\u0631\u06cc \u0627\u0646\u062a\u062e\u0627\u0628 \u06a9\u0646\u06cc\u062f."),
    "ar": ("\u0644\u0645 \u062a\u062a\u0633\u0639 \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0644\u0643\u0644 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643\u060c \u0641\u062a\u064f\u0631\u0643\u062a \u0647\u0630\u0647: {names}. \u0627\u0633\u0623\u0644 \u0639\u0646\u0647\u0627 \u0643\u0644\u064b\u0651\u0627 \u0639\u0644\u0649 \u062d\u062f\u0629\u060c \u0623\u0648 \u0627\u062e\u062a\u0631 \u062d\u062c\u0645 \u0633\u064a\u0627\u0642 \u0623\u0643\u0628\u0631 \u0641\u064a \u0627\u0644\u0625\u0639\u062f\u0627\u062f\u0627\u062a > \u0627\u0644\u0625\u062c\u0627\u0628\u0627\u062a \u0648\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a.",
           "\u0644\u0645 \u062a\u062a\u0633\u0639 \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0644\u0643\u0644 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643\u060c \u0641\u062a\u064f\u0631\u0643 {n} \u0645\u0646\u0647\u0627. \u0627\u0633\u0623\u0644 \u0639\u0646\u0647\u0627 \u0643\u0644\u064b\u0651\u0627 \u0639\u0644\u0649 \u062d\u062f\u0629\u060c \u0623\u0648 \u0627\u062e\u062a\u0631 \u062d\u062c\u0645 \u0633\u064a\u0627\u0642 \u0623\u0643\u0628\u0631 \u0641\u064a \u0627\u0644\u0625\u0639\u062f\u0627\u062f\u0627\u062a > \u0627\u0644\u0625\u062c\u0627\u0628\u0627\u062a \u0648\u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0630\u0643\u0627\u0621 \u0627\u0644\u0627\u0635\u0637\u0646\u0627\u0639\u064a."),
}

MODEL_NOTE = ("\n[Checked by StarkLLM, not part of any document: for lack of room these documents could not be given to "
              "you in full this time: {names}. If the answer may be in them, say that they could not be read in full now; "
              "never say that the documents do not contain it. Do not quote this note.]\n")


def files_of(labels: Iterable[str], order: dict) -> List[str]:
    """The files of the passages left out (labels as in "[Document: <label>]"), each once, in their first order."""
    out = []
    for label in labels:
        name = (order.get(label) or (None, None))[1] or label
        if name not in out:
            out.append(name)
    return out


def model_note(files: List[str]) -> str:
    return MODEL_NOTE.replace("{names}", ", ".join(files)) if files else ""


def text(language_code: Optional[str], files: List[str]) -> str:
    """The notice in the language of the answer (English for a code without a text); file names isolated, so they keep
    their direction inside Persian and Arabic text."""
    named, counted = TEXTS.get((language_code or "").lower().split("-")[0], TEXTS["en"])
    names = ", ".join(files)
    if len(names) <= NAMES_MAX:
        return named.replace("{names}", ", ".join(f"{FSI}{f}{PDI}" for f in files))
    return counted.replace("{n}", str(len(files)))


def after_notes(ct, language: Optional[str], notes):
    """The chat's notes after the answer, with this notice at their end when documents were left out of the prompt
    (chat_compaction.fit records them on the chat: _left_out)."""
    def run(answer: str) -> str:
        rest = notes(answer)
        files = list(getattr(getattr(ct, "chat_obj", None), "_left_out", None) or [])
        return rest + (f"\n\n{text(language, files)}" if files else "")
    return run
