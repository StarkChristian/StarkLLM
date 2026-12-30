"""The image of the question before is not among the documents (2.8, Topol with the final 2.8.0).

A picture added to a question with the image button goes to a vision model of this PC for that question only
(api/chat.py, image_question): it is not stored and not indexed. The chat keeps the question as "<question>\n\n🖼 <name>".
The next question ("Is this letter a scam?") is searched in the documents of the workspace, where the picture is not:
the app said "No passage in your documents answers this well" and the red box named another letter of the workspace.
Now the notice says what happened, in the language of the question, and the model is told the same. The picture itself
stays with the next question when the user keeps it (App.jsx, image follow-up); this note is for a question asked
without it.

Arabic script in escapes (docs/RULES.md, R2).
"""
from typing import Optional

FSI, PDI = "⁨", "⁩"

TEXTS = {
    "en": ("The image {name} of your question before was only shown to the image model, for that question. It is not "
           "among your documents, so StarkLLM could not read it for this question. Add the image again with the image "
           "button and ask about it, or add it to your documents."),
    "de": ("Das Bild {name} Ihrer vorigen Frage wurde nur dem Bildmodell gezeigt, für diese eine Frage. Es gehört nicht "
           "zu Ihren Dokumenten, deshalb konnte StarkLLM es für diese Frage nicht lesen. Fügen Sie das Bild mit dem "
           "Bild-Knopf erneut hinzu und fragen Sie danach, oder fügen Sie es Ihren Dokumenten hinzu."),
    "fr": ("L'image {name} de votre question précédente n'a été montrée qu'au modèle d'images, pour cette question-là. "
           "Elle ne fait pas partie de vos documents : StarkLLM n'a donc pas pu la lire pour cette question. Ajoutez "
           "l'image à nouveau avec le bouton image et posez votre question, ou ajoutez-la à vos documents."),
    "es": ("La imagen {name} de su pregunta anterior solo se mostró al modelo de imágenes, para esa pregunta. No está "
           "entre sus documentos, así que StarkLLM no pudo leerla para esta pregunta. Añada la imagen de nuevo con el "
           "botón de imagen y pregunte por ella, o añádala a sus documentos."),
    "it": ("L'immagine {name} della domanda precedente è stata mostrata solo al modello per immagini, per quella "
           "domanda. Non è tra i suoi documenti, quindi StarkLLM non ha potuto leggerla per questa domanda. Aggiunga di "
           "nuovo l'immagine con il pulsante immagine e chieda, oppure la aggiunga ai suoi documenti."),
    "pt": ("A imagem {name} da sua pergunta anterior foi mostrada só ao modelo de imagens, para aquela pergunta. Ela "
           "não está entre os seus documentos, por isso o StarkLLM não conseguiu lê-la para esta pergunta. Adicione a "
           "imagem de novo com o botão de imagem e pergunte sobre ela, ou adicione-a aos seus documentos."),
    "ru": ("Изображение {name} из вашего прошлого вопроса было показано только модели для изображений и только для "
           "того вопроса. Его нет среди ваших документов, поэтому StarkLLM не смог прочитать его для этого вопроса. "
           "Добавьте изображение еще раз кнопкой изображения и задайте вопрос о нем или добавьте его в свои документы."),
    "uk": ("Зображення {name} з вашого попереднього запитання було показано лише моделі для зображень і лише для "
           "того запитання. Його немає серед ваших документів, тому StarkLLM не зміг прочитати його для цього запитання. "
           "Додайте зображення ще раз кнопкою зображення й запитайте про нього або додайте його до своїх документів."),
    "hi": ("आपके पिछले सवाल की इमेज {name} सिर्फ़ इमेज मॉडल को और सिर्फ़ उसी सवाल के लिए दिखाई गई थी। वह आपके दस्तावेज़ों "
           "में नहीं है, इसलिए StarkLLM इस सवाल के लिए उसे नहीं पढ़ सका। इमेज बटन से इमेज फिर से जोड़ें और उसके बारे में "
           "पूछें, या उसे अपने दस्तावेज़ों में जोड़ें।"),
    "id": ("Gambar {name} dari pertanyaan Anda sebelumnya hanya ditunjukkan kepada model gambar, untuk pertanyaan itu "
           "saja. Gambar itu tidak ada di antara dokumen Anda, jadi StarkLLM tidak dapat membacanya untuk pertanyaan "
           "ini. Tambahkan gambar itu lagi dengan tombol gambar lalu tanyakan, atau tambahkan ke dokumen Anda."),
    "tr": ("Önceki sorunuzdaki {name} görseli yalnızca o soru için görsel modeline gösterildi. Belgeleriniz arasında "
           "değil, bu yüzden StarkLLM bu soru için onu okuyamadı. Görseli görsel düğmesiyle yeniden ekleyip sorun ya da "
           "belgelerinize ekleyin."),
    "zh": ("您上一个问题中的图片 {name} 只为那个问题交给了图像模型。它不在您的文档中，所以 StarkLLM 无法为这个问题读取它。"
           "请用图片按钮再次添加这张图片后提问，或将它添加到您的文档中。"),
    "ja": ("前の質問の画像 {name} は、その質問のためだけに画像モデルに渡されました。ドキュメントには含まれていないため、"
           "StarkLLM はこの質問のためにそれを読めませんでした。画像ボタンでもう一度画像を追加して質問するか、ドキュメントに追加してください。"),
    "fa": ("\u062a\u0635\u0648\u06cc\u0631 {name} \u062f\u0631 \u067e\u0631\u0633\u0634 \u0642\u0628\u0644\u06cc \u0634\u0645\u0627 \u0641\u0642\u0637 \u0628\u0631\u0627\u06cc \u0647\u0645\u0627\u0646 \u067e\u0631\u0633\u0634 \u0628\u0647 \u0645\u062f\u0644 \u062a\u0635\u0648\u06cc\u0631 \u0646\u0634\u0627\u0646 \u062f\u0627\u062f\u0647 \u0634\u062f. \u0627\u06cc\u0646 \u062a\u0635\u0648\u06cc\u0631 \u062c\u0632\u0648 \u0627\u0633\u0646\u0627\u062f \u0634\u0645\u0627 \u0646\u06cc\u0633\u062a\u060c "
           "\u0628\u0647 \u0647\u0645\u06cc\u0646 \u062f\u0644\u06cc\u0644 StarkLLM \u0646\u062a\u0648\u0627\u0646\u0633\u062a \u0622\u0646 \u0631\u0627 \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u067e\u0631\u0633\u0634 \u0628\u062e\u0648\u0627\u0646\u062f. \u062a\u0635\u0648\u06cc\u0631 \u0631\u0627 \u0628\u0627 \u062f\u06a9\u0645\u0647\u0654 \u062a\u0635\u0648\u06cc\u0631 \u062f\u0648\u0628\u0627\u0631\u0647 \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646\u06cc\u062f \u0648 \u0628\u067e\u0631\u0633\u06cc\u062f\u060c "
           "\u06cc\u0627 \u0622\u0646 \u0631\u0627 \u0628\u0647 \u0627\u0633\u0646\u0627\u062f \u062e\u0648\u062f \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646\u06cc\u062f."),
    "ar": ("\u0627\u0644\u0635\u0648\u0631\u0629 {name} \u0641\u064a \u0633\u0624\u0627\u0644\u0643 \u0627\u0644\u0633\u0627\u0628\u0642 \u0639\u064f\u0631\u0636\u062a \u0639\u0644\u0649 \u0646\u0645\u0648\u0630\u062c \u0627\u0644\u0635\u0648\u0631 \u0644\u0630\u0644\u0643 \u0627\u0644\u0633\u0624\u0627\u0644 \u0641\u0642\u0637. \u0648\u0647\u064a \u0644\u064a\u0633\u062a \u0645\u0646 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643\u060c \u0644\u0630\u0644\u0643 \u0644\u0645 \u064a\u062a\u0645\u0643\u0646 "
           "StarkLLM \u0645\u0646 \u0642\u0631\u0627\u0621\u062a\u0647\u0627 \u0644\u0647\u0630\u0627 \u0627\u0644\u0633\u0624\u0627\u0644. \u0623\u0636\u0641 \u0627\u0644\u0635\u0648\u0631\u0629 \u0645\u0631\u0629 \u0623\u062e\u0631\u0649 \u0628\u0632\u0631 \u0627\u0644\u0635\u0648\u0631\u0629 \u0648\u0627\u0633\u0623\u0644 \u0639\u0646\u0647\u0627\u060c \u0623\u0648 \u0623\u0636\u0641\u0647\u0627 \u0625\u0644\u0649 \u0645\u0633\u062a\u0646\u062f\u0627\u062a\u0643."),
}

PROMPT_NOTE = (
    "\nIMAGE NOT AVAILABLE (checked by StarkLLM): the question before was asked about an image ({name}) that only an "
    "image model saw for that question; it is not among the documents and you cannot see it. If this question is about "
    "that image or letter, say in one sentence that you cannot see it now (the app tells the user how to ask about it). "
    "Do not invent its content and do not repeat earlier questions. Do not mention or quote this check.\n")


def text(language_code: Optional[str], name: str) -> str:
    """The notice in the language of the question (English for a code without a text); the file name is isolated, so
    it keeps its direction inside Persian and Arabic text."""
    template = TEXTS.get((language_code or "").lower().split("-")[0], TEXTS["en"])
    return template.replace("{name}", f"{FSI}{name}{PDI}")
