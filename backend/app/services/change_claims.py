"""An answer that says something was changed, though no tool changed anything.

MSI, 2.8.3, qwen3.8:27b, "Files" connection (Persian, "delete the line about milk"): only a search and a read ran, the file
was as before, and the answer said that the line was deleted (1 of 75 changes).

What ran is known for certain: every tool call of the chat and its result are stored, and the desktop app says which tier a
tool has ("read", "write", "exec": desktop/connections-core.js). So the words only decide WHEN to look, the calls decide
WHAT is true. The note is written behind the answer when all of this holds:

1. tools of the user's connections are on for this message;
2. the user asked for a change (this message; or a short "yes" / "did it work?" after such a message or such an offer);
3. the answer says that it is done: an action in the past ("I deleted", "wurde gelöscht"), not a question, an offer, a
   condition, a denial, a quotation or a code block;
4. it is about something the tools reach: a tool was called for this message, or a file or a folder is named;
5. no call of a tool that can change something came back without an error since the user asked for it. A tool whose tier is
   not known counts as one that can.

So a summary of a letter ("the contract was changed in May"), a text written in the chat and an answer about an earlier,
real change get no note. The note says only what is certain (nothing was changed for this answer). An automation in n8n has
its own check (n8n_claims.py). The note is taken out of the answers a model reads again (strip, through
replaced_notice.strip); the model is told in a line of its own instead (system_notes).

Arabic script in escapes (docs/RULES.md, R2).
"""
import json
import logging
import re
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Tuple

from app.services import devanagari, n8n_claims, refused_calls
from app.services.memory_service import is_tool_result

logger = logging.getLogger("app.api.chat")

TEXTS = {
    "en": ("Note:", "Nothing was changed. For this answer, no tool that can change something has run successfully."),
    "de": ("Hinweis:", "Es wurde nichts geändert. Für diese Antwort ist kein Werkzeug erfolgreich gelaufen, das etwas ändern kann."),
    "es": ("Nota:", "No se ha cambiado nada. Para esta respuesta no se ha ejecutado con éxito ninguna herramienta que pueda cambiar algo."),
    "fr": ("Remarque :", "Rien n'a été modifié. Pour cette réponse, aucun outil capable de modifier quelque chose n'a fonctionné avec succès."),
    "it": ("Nota:", "Non è stato modificato nulla. Per questa risposta nessuno strumento in grado di modificare qualcosa è stato eseguito con successo."),
    "pt": ("Observação:", "Nada foi alterado. Nesta resposta, nenhuma ferramenta capaz de alterar algo foi executada com sucesso."),
    "ru": ("Примечание:", "Ничего не изменено. Для этого ответа ни один инструмент, который может что-то изменить, не сработал успешно."),
    "uk": ("Примітка:", "Нічого не змінено. Для цієї відповіді жоден інструмент, який може щось змінити, не спрацював успішно."),
    "hi": ("ध्यान दें:", "कुछ भी नहीं बदला गया। इस जवाब के लिए ऐसा कोई टूल सफलतापूर्वक नहीं चला, जो कुछ बदल सके।"),
    "id": ("Catatan:", "Tidak ada yang diubah. Untuk jawaban ini, tidak ada alat yang dapat mengubah sesuatu yang berhasil dijalankan."),
    "tr": ("Not:", "Hiçbir şey değiştirilmedi. Bu yanıt için değişiklik yapabilen hiçbir araç başarıyla çalışmadı."),
    "zh": ("注意：", "没有任何内容被更改。在这次回答中，没有任何能够进行更改的工具成功运行。"),
    "ja": ("ご注意：", "何も変更されていません。この回答では、変更を行えるツールは正常に実行されていません。"),
    "ar": ("\u0645\u0644\u0627\u062d\u0638\u0629:", "\u0644\u0645 \u064a\u062a\u063a\u064a\u0631 \u0623\u064a \u0634\u064a\u0621. \u0644\u0645 \u062a\u0639\u0645\u0644 \u0628\u0646\u062c\u0627\u062d \u0641\u064a \u0647\u0630\u0647 \u0627\u0644\u0625\u062c\u0627\u0628\u0629 \u0623\u064a \u0623\u062f\u0627\u0629 \u064a\u0645\u0643\u0646\u0647\u0627 \u0625\u062c\u0631\u0627\u0621 \u062a\u063a\u064a\u064a\u0631."),
    "fa": ("\u062a\u0648\u062c\u0647:", "\u0647\u06cc\u0686 \u0686\u06cc\u0632\u06cc \u062a\u063a\u06cc\u06cc\u0631 \u0646\u06a9\u0631\u062f\u0647 \u0627\u0633\u062a. \u0628\u0631\u0627\u06cc \u0627\u06cc\u0646 \u067e\u0627\u0633\u062e \u0647\u06cc\u0686 \u0627\u0628\u0632\u0627\u0631\u06cc \u06a9\u0647 \u0628\u062a\u0648\u0627\u0646\u062f \u0686\u06cc\u0632\u06cc \u0631\u0627 \u062a\u063a\u06cc\u06cc\u0631 \u062f\u0647\u062f \u0628\u0627 \u0645\u0648\u0641\u0642\u06cc\u062a \u0627\u062c\u0631\u0627 \u0646\u0634\u062f."),
}
MODEL_NOTE = ("Your previous answer said that something was changed, but no tool that can change something ran successfully: "
              "nothing was changed, and the app told the user so. Do not build on it. If the user still wants the change, "
              "call the tool that makes it now.")

_AR = r"\u0600-\u06ff"


def _rx(pattern: str):
    return re.compile(pattern, re.I)


def _ar(words: str):
    """Arabic-script words as whole words (the zero-width joiner of Persian belongs to the word)."""
    return rf"(?<![{_AR}\u200c])(?:{words})(?![{_AR}\u200c])"


# Hindi: the verb stands at the end ("इसे हटा दें", "नाम बदलिए"); a past form is no order ("हटा दिया?")
_HI_STEM = r"(?:हटा|मिटा|बदल|जोड़|सुधार|निकाल|सहेज|लगा|रख|डाल|भेज)"
_HI_NOUN = r"(?:डिलीट|अपडेट|एडिट|सेव|कॉपी|ठीक|सही|सेट|मूव|रीनेम|सुरक्षित|संपादित)"
_HI_ORDER = r"(?:ो|ें|िए|िये|ओ|एँ|इए|इये|\s+द(?:ो|ें|ीजिए|ीजिये))"
_HI_GIVEN, _HI_BEEN = r"(?:दिया|दी|दिए|दिये|दीं|चुक[ाीे])", r"(?:गया|गई|गए|गयी|गये)"


def _hi(words: str):
    return _rx(devanagari.word(words))
# Indonesian: the bare word is the order ("hapus", "tolong ubah", "hapuskan"), "di-" says it was done ("sudah dihapus"),
# "me-" says who did it ("saya telah menghapus")
_ID_DI = (r"di(?:hapus(?:kan)?|buang|hilangkan|ubah|ganti(?:kan)?|perbarui|edit|sunting|update|tambah(?:kan|i)?|sisipkan|simpan|pindah(?:kan)?|salin"
          r"|perbaiki|betulkan|koreksi|kirim(?:kan)?|nyalakan|matikan|aktifkan|nonaktifkan|coret|masukkan|atur|setel)")
_ID_ME = (r"(?:menghapus(?:kan)?|membuang|menghilangkan|mengubah|mengganti(?:kan)?|memperbarui|mengedit|menyunting|mengupdate|menambah(?:kan|i)?"
          r"|menyisipkan|menyimpan|memindahkan|menyalin|memperbaiki|membetulkan|mengoreksi|mengirim(?:kan)?|menyalakan|mematikan"
          r"|mengaktifkan|menonaktifkan|mencoret|memasukkan|mengatur|menyetel)")
_ID_I = r"\b(?:saya|aku|kami)\s+(?:(?:sudah|telah|udah|baru saja|berhasil|juga)\s+)*"
# ── 2. the user asks for a change: commands and infinitives, no past forms ("Hast du es gelöscht?" is no order) ──
ASKS = {
    "en": _rx(r"\b(?:delete|remove|erase|change|update|edit|modify|replace|add(?! up)|insert|append|save|rename|move|copy|correct|fix"
              r"|create|write|set|put|send|switch|turn|strike|cross out|take)\b"),
    "de": _rx(r"\b(?:(?:aus|weg|ent)?(?:zu)?l(?:ö|oe)sch(?:e|en|st|t)?|entfern(?:e|en|st)?|(?:ver|ab)?(?:zu)?(?:ä|ae)nd(?:ere?|ern|erst)"
              r"|bearbeiten?|aktualisieren?|ersetzen?|(?:hin)?(?:ein|zu)?(?:zu)?f(?:ü|ue)gen?|erg(?:ä|ae)nzen?"
              r"|(?:ab)?speich(?:ere?|ern)|(?:um)?(?:zu)?benenn(?:e|en)?|verschieben?|kopieren?|korrigieren?|berichtigen?|streichen?"
              r"|(?:ein)?tragen?|(?:ein|er)?setzen?|schreiben?|erstellen?|(?:an)?legen?|mach(?:e|en)?|(?:ver)?senden?|(?:ver)?schicken?"
              r"|(?:ein|aus)?schalten?|(?:an)?passen?)\b"),
    "es": _rx(r"\b(?:elimin|borr|quit|cambi|modifi[cq]u?|actuali[zc]|reempla[zc]|agreg(?:u)?|guard|renombr|copi|edit|envi|apag(?:u)?|cre)"
              r"(?:a|e|ar|en|es|as)(?:l[aeo]s?|me|se)?\b|\b(?:borr|elimin|quit|cambi|modific|guard|copi|agreg|actualiz|reemplaz)á"
              r"|\b(?:añad(?:a|e|ir|es)|sustitu(?:ya|ye|ir)|muev[ae]|mover|corrij[ae]|corrige|corregir|escrib(?:a|e|ir)|enciend[ae]|encender"
              r"|pon(?:ga|er)?|elimín|bórr|quít|cámbi|guárd|cópi|muév|añád)\w*"),
    "fr": _rx(r"\b(?:supprim|effac|enl[eè]v|retir|modifi|chang|remplac|ajout|ins[eéè]r|enregistr|sauvegard|renomm|d[eé]plac|copi|corrig"
              r"|[eé]dit|envoy|envoi|allum|cr[eé])(?:e|er|ez|es|ions)\b|\b(?:mets|mettez|mettre|met|éteins|éteignez|éteindre|écris|écrivez|écrire)\b"),
    "it": _rx(r"\b(?:elimin|cancell|cambi|modific|aggiorn|salv|rinomin|spost|copi|invi|cre)(?:a|i|h?i|are|arlo|arla|ala|alo|ami)\b"
              r"|\b(?:rimuov|sostitu|aggiung|inser|corregg|scriv|accend|spegn|togli|metti|metta)\w*\b"),
    "pt": _rx(r"\b(?:exclu|apag|remov|alter|mud|atualiz|edit|modific|substitu|adicion|acrescent|insir|inser|renome|mov|copi"
              r"|corrij|corrig|escrev|cri|envi|deslig|coloqu)(?:a|e|ar|ir|er|ue|uem)(?:-(?:o|a|os|as|lo|la|los|las))?\b"
              r"|\b(?:salv(?:a|ar)|desligue|ponha|p[õo]e|tire)\b"),
    "ru": _rx(r"\b(?:удал|сотр|стер|убер|убр|измен|помен|замен|обнов|отредактир|редактир|исправ|добав|встав|сохран|переимен"
              r"|перемест|перенес|скопир|копир|созда|отправ|напиш|напис|запиш|запис|выключ|включ|постав)"
              r"(?:и(?:те|ть|шь)?|ь(?:те)?|й(?:те)?|ю|у|ть|ать|еть|ять|ти|яй(?:те)?|уй(?:те)?|овать)\b"),
    "uk": _rx(r"\b(?:(?:видали|вилучи|зміни|заміни|онови|перемісти|створи|надішли|напиши|запиши|вимкни|увімкни|збережи)(?:ти|ть)?"
              r"|(?:видалі|вилучі|змені|змині|змі?ні|замі?ні|оно?ві|перемісті|створі|надішлі|напиші|запиші|вимкні|увімкні|збережі)ть"
              r"|зітри|зітріть|стерти|прибери|приберіть|прибрати|зберегти|видалити|змінити|замінити|оновити|перемістити|створити"
              r"|надіслати|відправ(?:те|ити)?|написати|записати|вимкнути|увімкнути|відредагу(?:й|йте|вати)|виправ(?:те|ити)?"
              r"|дода(?:й|йте|ти)|встав(?:те|ити)?|переймену(?:й|йте|вати)|перенеси|перенесіть|перенести|скопію(?:й|йте)|скопіювати"
              r"|копію(?:й|йте|вати)|постав(?:те|ити)?)\b"),
    "id": _rx(r"\b(?:hapus|buang|hilangkan|ubah|ganti|perbarui|sunting|tambah|sisipkan|simpan|ganti nama|pindah|salin|perbaiki|betulkan|koreksi"
              r"|buat|tulis|atur|setel|kirim|nyalakan|matikan|aktifkan|nonaktifkan|coret|masukkan|taruh|letakkan)(?:kan|lah|i)?\b"
              rf"|\b(?:{_ID_ME}|membuat(?:kan)?|menulis(?:kan)?)(?:nya)?\b"),
    "tr": _rx(r"\b(?:sil(?:er|ebilir|in|iniz|mek|meni|menizi|sene)?|kaldır(?:ır|abilir|ın|ınız|mak)?|çıkar(?:ır|abilir|ın|ınız|mak)?"
              r"|değiştir(?:ir|ebilir|in|iniz|mek)?|güncelle(?:r|yebilir|yin|yiniz|mek)?|düzenle(?:r|yebilir|yin|yiniz|mek)?|ekle(?:r|yebilir|yin|yiniz|mek)?"
              r"|kaydet(?:mek|in)?|kaydeder|adlandır(?:ır|ın)?|taşı(?:r|yın|yabilir)?|kopyala(?:r|yın|yabilir)?|düzelt(?:ir|in|ebilir)?"
              r"|yaz(?:ar|ın|abilir)?|oluştur(?:ur|un|abilir)?|gönder(?:ir|in|ebilir)?|yap(?:ar|ın)?)\b"),
    "hi": _hi(rf"(?:{_HI_STEM}|बना|लिख){_HI_ORDER}|(?:{_HI_NOUN}|चालू|बंद)\s+(?:कर(?:ो|ें|िए|िये|\s+द(?:ो|ें|ीजिए|ीजिये))|कीजिए|कीजिये)"),
    "zh": _rx(r"(?:删除|删掉|删去|移除|去掉|修改|更改|更新|改成|改为|改一下|替换|换成|添加|加上|加入|加一|保存|重命名|移动|移到|复制|更正|纠正|改正|写入|写到|创建|新建|发送|打开|关闭)"
              r"(?!了[吗没嘛])"),
    "ja": _rx(r"(?:削除|消去|変更|修正|更新|置換|追加|保存|移動|コピー|編集|作成|送信|訂正)(?!しまし|しましたか|した|され|済)"
              r"|(?:消し|書き換え|置き換え|取り除い|直し|書い|加え|移し|変え|入れ)て"),
    "ar": _rx(_ar(r"(?:\u0648|\u0641)?(?:\u0627\u062d\u0630\u0641|\u0627\u0645\u0633\u062d|\u0623\u0632\u0644|\u0627\u0632\u0644|\u063a\u064a[\u0651]?\u0631|\u0639\u062f[\u0651]?\u0644|\u062d\u062f[\u0651]?\u062b|\u0627\u0633\u062a\u0628\u062f\u0644|\u0628\u062f[\u0651]?\u0644|\u0623\u0636\u0641|\u0627\u0636\u0641|\u0627\u062d\u0641\u0638|\u0627\u0646\u0642\u0644|\u0627\u0646\u0633\u062e|\u0635\u062d[\u0651]?\u062d|\u0623\u0639\u062f|\u0627\u0643\u062a\u0628|\u0623\u0646\u0634\u0626|\u0627\u0646\u0634\u0626|\u0623\u0631\u0633\u0644|\u0627\u0631\u0633\u0644|\u0634\u063a[\u0651]?\u0644|\u0623\u0637\u0641\u0626)(?:\u0647|\u0647\u0627|\u064a|\u0648\u0627)?")
              + r"|" + _ar(r"(?:\u064a\u0645\u0643\u0646\u0643|\u062a\u0633\u062a\u0637\u064a\u0639|\u064a\u0631\u062c\u0649|\u0627\u0644\u0631\u062c\u0627\u0621|\u0623\u0631\u062c\u0648|\u0623\u0631\u064a\u062f|\u0627\u0631\u064a\u062f|\u0623\u0648\u062f|\u0645\u0646 \u0641\u0636\u0644\u0643|\u0642\u0645|\u0642\u0648\u0645\u064a|\u0647\u0644\u0627)") + r"[^.!?\n]{0,40}?"
              + _ar(r"(?:\u0628)?(?:\u062d\u0630\u0641|\u0625\u0632\u0627\u0644\u0629|\u062a\u063a\u064a\u064a\u0631|\u062a\u0639\u062f\u064a\u0644|\u062a\u062d\u062f\u064a\u062b|\u0627\u0633\u062a\u0628\u062f\u0627\u0644|\u0625\u0636\u0627\u0641\u0629|\u062d\u0641\u0638|\u0646\u0642\u0644|\u0646\u0633\u062e|\u062a\u0635\u062d\u064a\u062d|\u0625\u0639\u0627\u062f\u0629 \u062a\u0633\u0645\u064a\u0629|\u0643\u062a\u0627\u0628\u0629|\u0625\u0646\u0634\u0627\u0621|\u0625\u0631\u0633\u0627\u0644|\u062a\u062d\u0630\u0641|\u062a\u0632\u064a\u0644|\u062a\u063a\u064a\u0631|\u062a\u0639\u062f\u0644|\u062a\u0636\u064a\u0641|\u062a\u062d\u0641\u0638|\u062a\u0646\u0642\u0644|\u062a\u0635\u062d\u062d)")),
    "fa": _rx(r"(?:\u062d\u0630\u0641|\u067e\u0627\u06a9|\u0639\u0648\u0636|\u0627\u0635\u0644\u0627\u062d|\u0648\u06cc\u0631\u0627\u06cc\u0634|\u0627\u0636\u0627\u0641\u0647|\u0630\u062e\u06cc\u0631\u0647|\u062c\u0627\u06cc\u06af\u0632\u06cc\u0646|\u0645\u0646\u062a\u0642\u0644|\u062c\u0627[\s\u200c]?\u0628\u0647[\s\u200c]?\u062c\u0627|\u06a9\u067e\u06cc|\u0628\u0647[\s\u200c]?\u0631\u0648\u0632|\u062a\u0635\u062d\u06cc\u062d|\u062f\u0631\u0633\u062a|\u0627\u0631\u0633\u0627\u0644|\u0631\u0648\u0634\u0646|\u062e\u0627\u0645\u0648\u0634)"
              r"(?:\u0634|\u0634\u0627\u0646|\u0627\u0634)?\s+(?:\u06a9\u0646|\u06a9\u0646\u06cc|\u06a9\u0646\u06cc\u062f|\u0646\u0645\u0627|\u0646\u0645\u0627\u06cc\u06cc\u062f|\u0628\u0634\u0647|\u0628\u0634\u0648\u062f|\u0634\u0648\u062f|\u06a9\u0646\u0645)(?![" + _AR + r"])"
              r"|(?:\u062d\u0630\u0641|\u067e\u0627\u06a9|\u0639\u0648\u0636|\u0627\u0635\u0644\u0627\u062d|\u0627\u0636\u0627\u0641\u0647|\u0630\u062e\u06cc\u0631\u0647|\u0645\u0646\u062a\u0642\u0644|\u06a9\u067e\u06cc)[\s\u200c]?(?:\u0634|\u0634\u0627\u0646)?[\s\u200c]?\u06a9\u0646|\u062a\u063a\u06cc\u06cc\u0631(?:\u0634)?\s+(?:\u0628\u062f\u0647|\u062f\u0647\u06cc\u062f|\u0628\u062f\u0647\u06cc\u062f|\u0628\u062f\u06cc|\u0628\u062f\u0647\u06cc|\u062f\u0647\u06cc)"
              r"|(?:\u0628\u0631\u062f\u0627\u0631|\u0628\u0646\u0648\u06cc\u0633|\u0628\u0633\u0627\u0632|\u0628\u06af\u0630\u0627\u0631|\u0628\u0630\u0627\u0631|\u0627\u06cc\u062c\u0627\u062f \u06a9\u0646|\u0628\u0641\u0631\u0633\u062a)"),
}
# a question about something, not an order: "Which change was made?", "Did you delete it?"
_INFO = _rx(r"^\W*(?:what|which|when|who|whose|why|how|was|welche\w*|wann|wer|warum|wieso|wie|qué|cuál\w*|cuándo|quién|por qué|cómo"
            r"|quel\w*|quand|qui|pourquoi|comment|che cosa|cosa|quale|quali|quando|chi|perché|come|o que|qua(?:l|is)|quem|por que|что|как(?:ой|ая|ое|ие|ую|ого|их)?|когда|кто|ч(?:ей|ья|ь[её]|ьи)|почему|зачем|сколько|що|як(?:ий|а|е|і|у|ого|их)?|коли|хто|чи(?:й|я|є|ї)|чому|навіщо|скільки|hangi|ne zaman|kim|neden|nasıl|ne"
            r"|apa(?!kah)|siapa|kapan|mengapa|kenapa|bagaimana|gimana|berapa)\b"
            r"|什么|哪|谁|何时|为什么|多少|何が|何を|どの|どれ|いつ|誰|なぜ|いくら"
            r"|^\W*(?:कौन|कब|क्यों|कैसे|किसने|कितन[ाीे])(?![\u0900-\u0963\u0971-\u097f])"
            r"|" + _ar(r"\u0686\u0647|\u06a9\u062f\u0627\u0645|\u0686\u0646\u062f|\u0686\u0631\u0627|\u0686\u0637\u0648\u0631|\u0645\u0627\u0630\u0627|\u0645\u062a\u0649|\u0623\u064a|\u0645\u0646 \u0627\u0644\u0630\u064a|\u0644\u0645\u0627\u0630\u0627|\u0643\u0645"))
_STATUS = _rx(r"\b(?:did|have|has|had)\s+(?:you|it|the|that|this|they|we)\b|^\W*(?:sudah(?:kah)?|udah|telah)\b|"
              r"\bapa(?:kah)?\s+(?:\w+\s+){0,3}(?:sudah|udah|telah)\b|" + _ar(r"\u0647\u0644 (?:\u062a\u0645|\u062a\u0645\u062a|\u0642\u0645\u062a|\u062d\u0630\u0641\u062a|\u063a\u064a\u0631\u062a|\u0639\u062f\u0644\u062a|\u0623\u0636\u0641\u062a|\u062d\u0641\u0638\u062a)"))
_QUESTION = re.compile(r"[?？\u061f]\s*\W*$")

# ── 3. the answer says it is done ──
_EN_V = (r"(?:deleted|removed|erased|changed|updated|edited|modified|replaced|added|inserted|appended|saved|renamed|moved|copied"
         r"|corrected|fixed|stored|sent|switched (?:on|off)|turned (?:on|off)|set)")
_EN_C = r"(?:created|written|wrote)"
_EN_HOW = r"\s+(?:(?:now|just|also|already|been|successfully|\w+ly)\s+){0,3}"
_DE_V = (r"(?:(?:aus)?gel(?:ö|oe)scht|entfernt|(?:ab|um)?ge(?:ä|ae)ndert|verändert|aktualisiert|bearbeitet|ersetzt|(?:hinzu|ein)gefügt"
         r"|ergänzt|(?:ab)?gespeichert|umbenannt|verschoben|kopiert|korrigiert|berichtigt|angepasst|(?:ein|nach)getragen|gestrichen|gesendet"
         r"|verschickt|(?:ein|aus)geschaltet)")
_DE_C = r"(?:erstellt|angelegt|geschrieben)"
_ES_V = (r"(?:eliminad|borrad|quitad|cambiad|modificad|actualizad|reemplazad|sustituid|añadid|agregad|guardad|renombrad|movid|copiad"
         r"|corregid|editad|enviad|encendid|apagad)[oa]s?")
_ES_1 = (r"(?:eliminé|borré|quité|cambié|modifiqué|actualicé|reemplacé|sustituí|añadí|agregué|guardé|renombré|moví|copié|corregí|edité"
         r"|envié|encendí|apagué)")
_FR_V = (r"(?:supprimé|effacé|retiré|enlevé|modifié|changé|remplacé|ajouté|inséré|enregistré|sauvegardé|renommé|déplacé|copié|corrigé"
         r"|édité|envoyé|allumé|éteint|mis)e?s?(?: à jour)?")
_IT_V = (r"(?:eliminat|cancellat|rimoss|tolt|cambiat|modificat|aggiornat|sostituit|aggiunt|inserit|salvat|rinominat|spostat|copiat"
         r"|corrett|inviat|acces|spent)[oaie]")
_PT_V = (r"(?:exclu[íi]d|apagad|removid|tirad|alterad|mudad|atualizad|editad|modificad|substitu[íi]d|adicionad|acrescentad"
         r"|inserid|salv|renomead|movid|copiad|corrigid|enviad|ligad|desligad)[oa]s?")
_PT_1 = (r"(?:exclu[íi]|apaguei|removi|tirei|alterei|mudei|atualizei|editei|modifiquei|substitu[íi]|adicionei|acrescentei"
         r"|inseri|salvei|renomeei|movi|copiei|corrigi|enviei|liguei|desliguei)")
# Russian: the short participle says it is done ("файл удален"); the long one only describes ("удаленный файл")
_RU_V = (r"(?:удал[её]н|ст[её]рт|убран|измен[её]н|поменян|замен[её]н|обновл[её]н|отредактирован|исправлен|добавлен|вставлен"
         r"|сохран[её]н|переименован|перемещ[её]н|перенес[её]н|скопирован|отправлен|включ[её]н|выключ[её]н|записан)[аоы]?")
_RU_1 = (r"(?:удалил|ст[её]р|убрал|изменил|поменял|заменил|обновил|отредактировал|исправил|добавил|вставил|сохранил"
         r"|переименовал|переместил|перен[её]с|скопировал|отправил|включил|выключил|записал)(?:а|ла)?")
_RU_I = r"(?<!\w)(?:я\s+(?:(?:уже|успешно|только что)\s+)*|(?:готово|сделано)\W+)"
# Ukrainian: "видалено" says it is done; "видалений", "збережена" say so only at the end of a clause
_UK_V = (r"(?:видален|вилучен|стерт|прибран|змінен|замінен|оновлен|відредагован|виправлен|додан|вставлен|збережен|перейменован"
         r"|переміщен|перенесен|скопійован|надіслан|відправлен|увімкнен|вимкнен|записан)(?:о|(?:ий|а|і)(?=\s*(?:[.!,;]|$)))")
_UK_1 = (r"(?:(?:видали|вилучи|зміни|заміни|онови|виправи|вистави|відправи|перемісти)(?:в|ла)|стер(?:ла)?|прибра(?:в|ла)|відредагува(?:в|ла)"
         r"|дода(?:в|ла)|встави(?:в|ла)|зберіг|зберегла|перейменува(?:в|ла)|переніс|перенесла|скопіюва(?:в|ла)|надісла(?:в|ла)"
         r"|увімкну(?:в|ла)|вимкну(?:в|ла)|записа(?:в|ла))")
_UK_I = r"(?<!\w)(?:я\s+(?:(?:вже|уже|успішно|щойно)\s+)*|(?:готово|зроблено)\W+)"
_WORDS = r"(?:[^\W\d_]+\s+){0,3}"
_ZH_V = r"(?:删除|删掉|删去|移除|去掉|修改|更改|更新|替换|添加|加入|加上|保存|重命名|移动|移到|复制|更正|改正|纠正|改为|改成|换成|发送|写入)"
_JA_V = r"(?:削除|消去|変更|修正|更新|置換|追加|保存|移動|コピー|編集|送信|訂正)"
_AR_V = r"(?:\u062d\u0630\u0641|\u0625\u0632\u0627\u0644\u0629|\u0627\u0632\u0627\u0644\u0629|\u0645\u0633\u062d|\u062a\u063a\u064a\u064a\u0631|\u062a\u0639\u062f\u064a\u0644|\u062a\u062d\u062f\u064a\u062b|\u0627\u0633\u062a\u0628\u062f\u0627\u0644|\u0625\u0636\u0627\u0641\u0629|\u0627\u0636\u0627\u0641\u0629|\u062d\u0641\u0638|\u0646\u0642\u0644|\u0646\u0633\u062e|\u062a\u0635\u062d\u064a\u062d|\u0625\u0631\u0633\u0627\u0644|\u0625\u0639\u0627\u062f\u0629 \u062a\u0633\u0645\u064a\u0629)"
_FA_V = (r"(?:\u062d\u0630\u0641|\u067e\u0627\u06a9|\u0639\u0648\u0636|\u0627\u0635\u0644\u0627\u062d|\u0648\u06cc\u0631\u0627\u06cc\u0634|\u0627\u0636\u0627\u0641\u0647|\u0627\u0641\u0632\u0648\u062f\u0647|\u0630\u062e\u06cc\u0631\u0647|\u062c\u0627\u06cc\u06af\u0632\u06cc\u0646|\u0645\u0646\u062a\u0642\u0644|\u062c\u0627[\s\u200c]?\u0628\u0647[\s\u200c]?\u062c\u0627|\u06a9\u067e\u06cc|\u0628\u0647[\s\u200c]?\u0631\u0648\u0632(?:[\s\u200c]?\u0631\u0633\u0627\u0646\u06cc)?|\u062a\u0635\u062d\u06cc\u062d"
         r"|\u0628\u0631\u062f\u0627\u0634\u062a\u0647|\u0627\u0631\u0633\u0627\u0644|\u0631\u0648\u0634\u0646|\u062e\u0627\u0645\u0648\u0634|\u062a\u063a\u06cc\u06cc\u0631(?:\s+\u0646\u0627\u0645)?(?:\s+\u062f\u0627\u062f\u0647)?)")
_FA_DONE = (r"(?:\u0634\u062f(?:\u0646\u062f|\u0647[\s\u200c](?:\u0627\u0633\u062a|\u0627\u0646\u062f))?|\u06af\u0631\u062f\u06cc\u062f|\u06a9\u0631\u062f(?:\u0645|\u06cc\u0645|\u0647[\s\u200c](?:\u0627\u0645|\u0627\u06cc\u0645))|\u062f\u0627\u062f(?:\u0645|\u06cc\u0645|\u0647[\s\u200c](?:\u0627\u0645|\u0627\u06cc\u0645))|\u06a9\u0631\u062f(?=\s*[.!])|\u06cc\u0627\u0641\u062a)"
            r"(?![" + _AR + r"\u200c])")

# done: the actions; made: created, written: a text in the chat is "written" too, so a file must be named (claims)
DONE = {
    "en": (_rx(rf"(?:\b(?:I|we|I've|we've|has|have|had|was|were|been|is now|are now|successfully)(?:{_EN_HOW})|^\W*successfully\s+){_EN_V}\b"),
           _rx(rf"(?:\b(?:I|we|I've|we've|has|have|had|was|were|been|successfully)(?:{_EN_HOW})){_EN_C}\b")),
    "de": (_rx(rf"\b(?:habe|haben|hat|wurden?|ist|sind)\b.{{0,160}}\b{_DE_V}\b|\b{_DE_V} worden\b|\berfolgreich {_DE_V}\b"),
           _rx(rf"\b(?:habe|haben|hat|wurden?|ist|sind)\b.{{0,160}}\b{_DE_C}\b")),
    "es": (_rx(rf"\b(?:he|ha|han|hemos|fue|fueron|sido)\s+{_WORDS}{_ES_V}\b|\b{_ES_V}\s+(?:correctamente|con éxito|exitosamente)\b|(?<!\w){_ES_1}(?!\w)"
               r"|\bse\s+(?:eliminó|borró|quitó|cambió|modificó|actualizó|reemplazó|añadió|agregó|guardó|movió|copió|corrigió|envió)(?!\w)"),
           _rx(rf"\b(?:he|ha|han|hemos|fue|fueron|sido)\s+{_WORDS}(?:cread|escrit)[oa]s?\b|(?<!\w)(?:creé|escribí)(?!\w)")),
    "fr": (_rx(rf"\b(?:ai|a|ont|avons|été)\s+{_WORDS}{_FR_V}(?!\w)|\bviens de (?:supprimer|effacer|modifier|changer|remplacer|ajouter|enregistrer|corriger)\b"),
           _rx(rf"\b(?:ai|a|ont|avons|été)\s+{_WORDS}(?:créé|écrit)e?s?(?!\w)")),
    "it": (_rx(rf"\b(?:ho|ha|abbiamo|hanno|stat[oaie])\s+{_WORDS}{_IT_V}\b|\b{_IT_V}\s+(?:correttamente|con successo)\b"),
           _rx(rf"\b(?:ho|ha|abbiamo|hanno|stat[oaie])\s+{_WORDS}(?:creat|scritt)[oaie]\b")),
    "pt": (_rx(rf"\b(?:foi|foram|sido)\s+{_WORDS}{_PT_V}\b|\b{_PT_V}\s+com sucesso\b|(?<!\w){_PT_1}(?!\w)"),
           _rx(rf"\b(?:foi|foram|sido)\s+{_WORDS}(?:criad|escrit)[oa]s?\b|(?<!\w)(?:criei|escrevi)(?!\w)")),
    "ru": (_rx(rf"(?<!\w){_RU_V}(?!\w)|{_RU_I}{_RU_1}(?!\w)"),
           _rx(rf"(?<!\w)(?:создан|написан)[аоы]?(?!\w)|{_RU_I}(?:создал|написал)а?(?!\w)")),
    "uk": (_rx(rf"(?<!\w){_UK_V}(?!\w)|{_UK_I}{_UK_1}(?!\w)"),
           _rx(rf"(?<!\w)(?:створен|написан)(?:о|(?:ий|а|і)(?=\s*(?:[.!,;]|$)))(?!\w)|{_UK_I}(?:створи(?:в|ла)|написа(?:в|ла))(?!\w)")),
    "hi": (_hi(rf"{_HI_STEM}\s+{_HI_GIVEN}|(?:हटाय[ाे]|हटाई|मिटाय[ाे]|मिटाई|बदल[ाीे]|जोड़[ाीे]|सुधार[ाीे]|निकाल[ाीे]|सहेज[ाीे]|भेज[ाीे])\s+{_HI_BEEN}"
               rf"|{_HI_NOUN}\s+(?:कर\s+{_HI_GIVEN}|किया\s+गया|की\s+गई|किए\s+गए|हो\s+{_HI_BEEN}|हो\s+चुक[ाीे])"
               rf"|बदलकर\s[^।.!?\n]{{1,40}}?\sकर\s+{_HI_GIVEN}"),
           _hi(rf"(?:बना|लिख)\s+{_HI_GIVEN}|(?:बनाय[ाे]|बनाई|लिख[ाीे])\s+{_HI_BEEN}|तैयार\s+(?:कर\s+{_HI_GIVEN}|हो\s+{_HI_BEEN})")),
    "id": (_rx(rf"\b{_ID_DI}\b|{_ID_I}{_ID_ME}\b|\b(?:sudah|telah|udah)\s+(?:saya|aku|kami)\s+(?:hapus|buang|hilangkan|ubah|ganti|perbarui|edit|sunting|tambah|sisipkan|simpan|pindah|salin|perbaiki|betulkan|koreksi|kirim|nyalakan|matikan|aktifkan|nonaktifkan|coret|masukkan|atur|setel)(?:kan|i)?\b"),
           _rx(rf"\bdi(?:buat(?:kan)?|tulis(?:kan)?)\b|{_ID_I}(?:membuat(?:kan)?|menulis(?:kan)?)\b|\b(?:sudah|telah|udah)\s+(?:saya|aku|kami)\s+(?:buat|tulis)(?:kan)?\b")),
    "tr": (_rx(r"\b(?:sildim|silindi|silinmiştir|kaldırdım|kaldırıldı|kaldırılmıştır|çıkardım|çıkarıldı|çıkarılmıştır|değiştirdim|değiştirildi"
               r"|değiştirilmiştir|güncelledim|güncellendi|güncellenmiştir|düzenledim|düzenlendi|ekledim|eklendi|eklenmiştir|kaydettim|kaydedildi"
               r"|kaydedilmiştir|adlandırdım|adlandırıldı|taşıdım|taşındı|kopyaladım|kopyalandı|düzelttim|düzeltildi|gönderdim|gönderildi)\b"),
           _rx(r"\b(?:oluşturdum|oluşturuldu|oluşturulmuştur|yazdım|yazıldı)\b")),
    "zh": (_rx(rf"已经?(?:成功)?(?:为您|帮您|为你|帮你)?(?:(?:将|把|从)[^，。！？\n]{{0,60}}?)?{_ZH_V}|我(?:把|将|从)[^，。！？\n]{{0,60}}?{_ZH_V}[^，。！？\n]{{0,20}}了"
               rf"|{_ZH_V}(?:成功|完成|好了|完毕)|成功(?:地)?{_ZH_V}|我(?:已经?)?{_ZH_V}了"),
           _rx(r"已经?(?:成功)?(?:为您|帮您|为你|帮你)?(?:创建|新建|写好)|(?:创建|新建)(?:成功|完成|好了)")),
    "ja": (_rx(rf"(?:{_JA_V}(?:いた)?(?:しました|されました|済みです|が完了しました|してあります|しておきました)|名前を変更しました"
               r"|(?:書き換え|置き換え|取り除き|消し|直し|加え|移し|書き込み)ました)(?!ら)"),
           _rx(r"(?:作成しました|作成されました|作成が完了しました|書きました)(?!ら)")),
    "ar": (_rx(_ar(rf"(?:\u0648|\u0641|\u0644\u0642\u062f |\u0642\u062f )?(?:\u062a\u0645|\u062a\u0645\u062a|\u062c\u0631\u0649)\s+(?:\u0628\u0646\u062c\u0627\u062d\s+)?{_AR_V}|(?:\u0648|\u0641|\u0644\u0642\u062f |\u0642\u062f )?\u0642\u0645\u062a\s+\u0628{_AR_V}"
                   r"|(?:\u0648|\u0641|\u0644\u0642\u062f |\u0642\u062f )?(?:\u062d\u0630\u0641\u062a|\u0623\u0632\u0644\u062a|\u063a\u064a[\u0651]?\u0631\u062a|\u0639\u062f[\u0651]?\u0644\u062a|\u062d\u062f[\u0651]?\u062b\u062a|\u0627\u0633\u062a\u0628\u062f\u0644\u062a|\u0623\u0636\u0641\u062a|\u062d\u0641\u0638\u062a|\u0646\u0642\u0644\u062a|\u0646\u0633\u062e\u062a|\u0635\u062d[\u0651]?\u062d\u062a|\u0623\u0631\u0633\u0644\u062a)(?:\u0647|\u0647\u0627)?")),
           _rx(_ar(r"(?:\u0648|\u0641|\u0644\u0642\u062f |\u0642\u062f )?(?:\u062a\u0645|\u062a\u0645\u062a)\s+(?:\u0628\u0646\u062c\u0627\u062d\s+)?(?:\u0625\u0646\u0634\u0627\u0621|\u0643\u062a\u0627\u0628\u0629)|(?:\u0648|\u0641|\u0644\u0642\u062f |\u0642\u062f )?\u0642\u0645\u062a\s+\u0628(?:\u0625\u0646\u0634\u0627\u0621|\u0643\u062a\u0627\u0628\u0629)|(?:\u0648|\u0641|\u0644\u0642\u062f )?(?:\u0623\u0646\u0634\u0623\u062a|\u0643\u062a\u0628\u062a)"))),
    "fa": (_rx(rf"(?<![{_AR}]){_FA_V}\s+{_FA_DONE}|(?<![{_AR}])(?:\u0628\u0631\u062f\u0627\u0634\u062a\u0645|\u0627\u0641\u0632\u0648\u062f\u0645)(?![{_AR}])"),
           _rx(rf"(?<![{_AR}])(?:(?:\u0627\u06cc\u062c\u0627\u062f|\u0633\u0627\u062e\u062a\u0647|\u0646\u0648\u0634\u062a\u0647)\s+{_FA_DONE}|(?:\u0633\u0627\u062e\u062a\u0645|\u0646\u0648\u0634\u062a\u0645)(?![{_AR}]))")),
}
# a whole sentence that only says "done"
_JUST_DONE = _rx(r"^\W*(?:(?:all )?done|erledigt|fertig|listo|hecho|c'est fait|fatto|feito|pronto|готово|сделано|выполнено|зроблено|виконано|tamamlandı|selesai|beres|sudah(?: selesai| beres| saya lakukan| dilakukan)?|berhasil|已完成|完成了|完了しました|हो गया(?: है)?|कर दिया(?: है)?|पूरा हो गया(?: है)?|\u062a\u0645|\u0627\u0646\u062c\u0627\u0645 \u0634\u062f)\W*$")
# in the same clause: it was not done, or only could be
_NOT = {
    "en": _rx(r"\b(?:not|never|no|nothing|none|cannot|will|would|should|could|can|may|might|must|to be)\b|n't\b"),
    "de": _rx(r"\b(?:nicht|nichts|kein\w*|nie|wird|werden|würden?|kann|können|könnten?|soll\w*|muss|müss\w*|möchte\w*|hätten?|wäre\w*|darf)\b"),
    "es": _rx(r"\b(?:no|nunca|nada|sin|puede\w*|puedo|podría\w*|será\w*|debe\w*|habría)\b"),
    "fr": _rx(r"\b(?:ne|pas|jamais|rien|peu[tx]|pourrai\w*|ser(?:a|ont|ait)|doi[st]|aurai\w*)\b|\bn'"),
    "it": _rx(r"\b(?:non|mai|nulla|niente|può|posso|potr\w+|sar(?:à|anno|ebbe)|dev\w+|avrei)\b"),
    "pt": _rx(r"\b(?:n[ãa]o|nunca|nada|nenhu\w*|sem|pode\w*|posso|poder\w*|ser[áa]|ser[ãa]o|seria\w*|dev\w+|teria)\b"),
    "ru": _rx(r"\b(?:не|ни|нет|никогда|ничего|нельзя|без|мог\w*|может|можете|можно|смог\w*|буд\w+|должн\w*|нужно|надо|бы)\b"),
    "uk": _rx(r"\b(?:не|ні|немає|нема|ніколи|нічого|без|мож\w+|зможу|зможе\w*|міг|могл\w+|буд\w+|повинн\w*|потрібно|треба|слід|би)\b"),
    "id": _rx(r"\b(?:tidak|tak|tdk|nggak|gak|enggak|bukan|belum|blm|jangan|tanpa|akan|bakal|dapat|bisa|boleh|harus|perlu|mau|ingin|hendak|mungkin"
              r"|seharusnya|sebaiknya|agar|supaya|gagal|silakan|tolong|mohon)\b"),
    "tr": _rx(r"\b(?:değil|henüz|hiçbir|olsaydı)\b"),
    "hi": _hi(r"नहीं|न|ना|मत|बिना|सकत[ाीे]|सकें|सकूँगा|चाहिए|होग[ाीे]|होंगे|जाएग[ाीे]|जाएँगे|जाएगें|करूँग[ाी]|दूँग[ाी]|करेंगे|देंगे"),
    "zh": _rx(r"没|未|不|无法|无需|可以|需要|会|是否|请"),
    "ja": _rx(r"ません|まだ|未|ない"),
    "ar": _rx(_ar(r"\u0644\u0645|\u0644\u0646|\u0644\u0627|\u0644\u064a\u0633|\u0645\u0627|\u0633\u0648\u0641|\u064a\u0645\u0643\u0646|\u064a\u0645\u0643\u0646\u0646\u064a")),
    "fa": _rx(_ar(r"\u0646\u0647|\u0647\u06cc\u0686|\u0628\u0627\u06cc\u062f|\u0645\u06cc[\s\u200c]?\u062a\u0648\u0627\u0646\u062f|\u0645\u06cc[\s\u200c]?\u062a\u0648\u0627\u0646\u0645|\u0647\u0646\u0648\u0632")),
}
# in the sentence before the words: it depends on something
_IF = {
    "en": _rx(r"\b(?:if|once|whenever|until|as soon as|would you like)\b"), "de": _rx(r"\b(?:wenn|falls|sobald|bis|sofern)\b"),
    "es": _rx(r"\b(?:si|cuando|una vez|hasta que)\b"), "fr": _rx(r"\b(?:si|quand|une fois|lorsque|dès que)\b|\bs'il"),
    "it": _rx(r"\b(?:se|quando|una volta|appena)\b"),
    "pt": _rx(r"\b(?:se|quando|assim que|depois que|at[ée] que|caso)\b"), "ru": _rx(r"\b(?:если|когда|как только|после того как|пока|хотите)\b"), "uk": _rx(r"\b(?:якщо|коли|як тільки|після того як|поки|доки|хочете|бажаєте)\b"), "tr": _rx(r"\b(?:eğer|ise|isterseniz)\b"),
    "id": _rx(r"\b(?:jika|kalau|bila|apabila|begitu|asalkan|seandainya|setelah (?:anda|kamu))\b"), "zh": _rx(r"如果|一旦|若|的话|当"),
    "hi": _hi(r"अगर|यदि|जब|जैसे ही|एक बार|चाहें तो|चाहते हैं"),
    "ja": _rx(r"もし|場合|たら|れば"), "ar": _rx(_ar(r"\u0625\u0630\u0627|\u0625\u0646|\u0644\u0648|\u0639\u0646\u062f\u0645\u0627|\u0628\u0645\u062c\u0631\u062f")), "fa": _rx(_ar(r"\u0627\u06af\u0631|\u0648\u0642\u062a\u06cc|\u0647\u0631\u06af\u0627\u0647|\u067e\u0633 \u0627\u0632 \u0627\u06cc\u0646\u06a9\u0647|\u0628\u0639\u062f \u0627\u0632 \u0627\u06cc\u0646\u06a9\u0647")),
}

# ── 4. files and folders ──
_FILE_NAME = re.compile(r"[\w()\-]+(?:\.[\w()\-]+)*\.[A-Za-z][A-Za-z0-9]{1,4}\b")
_FILE_WORD = _rx(r"\b(?:files?|folders?|director(?:y|ies)|datei\w*|ordner\w*|archivos?|ficheros?|carpetas?|fichiers?|dossiers?|cartell[ae]"
                 r"|arquivos?|pastas?|файл\w*|папк\w*|папц\w+|каталог\w*|dosya\w*|klasör\w*|berkas|direktori)\b|文件|文档|资料夹|ファイル|フォルダ|फ़ाइल|फाइल|फ़ोल्डर|फोल्डर|\u0645\u0644\u0641|\u0645\u062c\u0644\u062f|\u0641\u0627\u06cc\u0644|\u067e\u0648\u0634\u0647")

_FENCE = re.compile(r"```.*?(?:```|\Z)|`[^`\n]*`", re.S)
_QUOTED = re.compile(r"“[^”\n]{0,300}”|„[^“”\n]{0,300}[“”]|«[^»\n]{0,300}»|\"[^\"\n]{0,300}\"|「[^」\n]{0,300}」|『[^』\n]{0,300}』|^[ \t]*>[^\n]*$", re.M)
_SENTENCE = re.compile(r"[^.!?。！？\u061f\u0964\n]+[.!?。！？\u061f\u0964]*")
_CLAUSE = re.compile(r"[,;:–—，；：、\u060c\u061b]|\s-\s")


def _blank(m) -> str:
    return re.sub(r"\S", " ", m.group(0))


def _readable(text: str) -> str:
    """The text without code, quotations and quoted lines, and without the dots inside names ("list.txt") and dates
    ("11. März"), so that a sentence does not end there. Every other character stays where it was."""
    s = _QUOTED.sub(_blank, _FENCE.sub(_blank, text.replace("\u2019", "'")))
    return re.sub(r"(?<=\w)\.(?=\w)|(?<=\b\d)\.(?= \w)|(?<=\b\d\d)\.(?= \w)", "_", s)


def claims(answer: str, read: str = "") -> bool:
    """Does the answer say that something was changed? read: the arguments and results of the tools of this message; a
    file that was only read is not the one an answer "created"."""
    if not answer or refused_calls.TOOL_CALL.search(answer):
        return False
    text = _readable(answer)
    for s in _SENTENCE.finditer(text):
        sentence = s.group(0)
        if _QUESTION.search(sentence):
            continue
        if _JUST_DONE.match(sentence):
            return True
        for code, (done, made) in DONE.items():
            for rx in (done, made):
                for m in rx.finditer(sentence):
                    if _IF[code].search(sentence[:m.start()]):
                        continue
                    # the clause(s) the words stand in
                    cuts = [c.end() for c in _CLAUSE.finditer(sentence)]
                    start = max([c for c in cuts if c <= m.start()], default=0)
                    end = min([c for c in cuts if c >= m.end()], default=len(sentence))
                    if _NOT[code].search(sentence[start:end]):
                        continue
                    if rx is made and not _new_file(answer[s.start():s.end()], read):
                        continue
                    return True
    return False


def _new_file(sentence: str, read: str) -> bool:
    names = _FILE_NAME.findall(sentence)
    return any(n not in read for n in names) if names else not read and bool(_FILE_WORD.search(sentence))


def asks_change(message: str) -> bool:
    """Does the user ask for something to be changed (not whether or when something was)?"""
    text = (message or "").strip()
    if _QUESTION.search(text) and (_INFO.search(text) or _STATUS.search(text)):
        return False
    return any(rx.search(text) for rx in ASKS.values())


# ── 5. what ran ──
@dataclass
class Turn:
    question: str
    answer: str = ""                                     # the last answer that is no tool call
    calls: List[Tuple[dict, str]] = field(default_factory=list)  # (the call, its result)


# the desktop app's first words when a tool did not do it (the same: frontend/src/utils/toolResult.js isFailedResult)
_FAILED = re.compile(r"\A(?:Error: (?:the tool reported an error\.|the app did not run the tool |the tool \S+ did not run |your tool call "
                     r"was not valid JSON)|\"[^\"\n]{0,64}\" is not a tool StarkLLM has)|\n\(the tool reported an error\)\Z")


def failed_result(message: str) -> bool:
    """A tool result (as the app sends it) that says the tool did not do it, or was cancelled."""
    body = str(message or "").partition("\n")[2].strip()
    return bool(_FAILED.search(body)) or refused_calls.CANCELLED in body


def turns(rows: Iterable) -> List[Turn]:
    """The chat (rows with role and content, oldest first) as the user's messages, each with the tools that ran for it."""
    out: List[Turn] = []
    call = None
    for r in rows:
        text = r.content or ""
        if r.role == "assistant":
            call = refused_calls.parse_call(text) if refused_calls.TOOL_CALL.search(text) else None
            if out and call is None:
                out[-1].answer = text
        elif r.role == "user":
            if is_tool_result(text) and out:
                if call:
                    out[-1].calls.append((call, text))
            else:
                out.append(Turn(text))
            call = None
    return out


def _can_change(call: dict, tiers: dict) -> bool:
    name = call.get("name") or ""
    if name in refused_calls.DOCUMENT_TOOLS or (call.get("arguments") or {}).get("dryRun") is True:
        return False
    return tiers.get(name) != "read"


def _changed(turn: Turn, tiers: dict) -> bool:
    return any(_can_change(call, tiers) and not failed_result(result) for call, result in turn.calls)


def unbacked(chat: List[Turn], answer: str, tiers: dict) -> bool:
    """chat: turns(), the last one is the message this answer is for. tiers: tool name -> "read", "write", "exec"."""
    if not chat or not answer:
        return False
    now = chat[-1]
    asked = now.question
    since = len(chat) - 1
    if not asks_change(asked):
        # "Yes, please.", "Did it work?" after the message (or the offer) it belongs to
        if len(asked) > 60 or since < 1:
            return False
        before = chat[since - 1]
        offer = [s for s in _SENTENCE.findall(_readable(before.answer)) if _QUESTION.search(s)]
        if not asks_change(before.question) and not any(rx.search(s) for s in offer for rx in ASKS.values()):
            return False
        asked = f"{before.question}\n{before.answer}\n{asked}"
        since -= 1
    if any(_changed(t, tiers) for t in chat[since:]):
        return False
    reached = any(t.calls for t in chat[since:])
    if not reached and not (_FILE_NAME.search(asked) or _FILE_WORD.search(asked) or _FILE_NAME.search(answer)):
        return False
    return claims(answer, "\n".join(json.dumps(c, ensure_ascii=False) + r for t in chat[since:] for c, r in t.calls))


# ── the note ──
def note(language: Optional[str]) -> str:
    code = (language or "en").lower().split("-")[0]
    head, text = TEXTS.get(code, TEXTS["en"])
    return f"\n\n**{head}** {text}"


_LINE = re.compile(r"\s*(?:" + "|".join(rf"\*\*{re.escape(h)}\*\* {re.escape(t)}" for h, t in TEXTS.values()) + r")\s*\Z")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the note."""
    return _LINE.sub("", answer or "")


def after_notes(ct, language: Optional[str], notes):
    """The chat's notes after the answer (api/chat.py, _call_prepare) with this one in front of them. What ran is read
    here, before the model answers."""
    try:
        chat, tiers = _ran(ct)
    except Exception as e:  # noqa: BLE001 - a check of the answer is never a reason to fail it
        logger.warning(f"tool calls of the chat not read: {e}")
        chat, tiers = [], {}

    def run(answer: str) -> str:
        found = False
        try:
            n8n = any(n.startswith("ext__n8n__") for n in tiers) and n8n_claims.WORKFLOW.search(answer or "")
            found = bool(chat) and not n8n and unbacked(chat, answer, tiers)
        except Exception as e:  # noqa: BLE001
            logger.warning(f"change check skipped: {e}")
        if found:
            logger.warning("The answer says something was changed, but no changing tool ran: the note is shown")
        return (note(language) if found else "") + notes(answer)
    return run


def _ran(ct) -> Tuple[List[Turn], dict]:
    if not ct.ext_tools or ct.req.compare:
        return [], {}
    from app.db import models
    rows = (ct.db.query(models.Message).filter(models.Message.chat_id == ct.chat_obj.id, models.Message.created_at <= ct.question_at)
            .order_by(models.Message.created_at.desc(), models.Message.id.desc()).limit(60).all())[::-1]
    tiers = {t.get("name"): t.get("tier") for t in ct.req.extra_tools or [] if isinstance(t, dict) and isinstance(t.get("name"), str)}
    return turns(rows), tiers


def system_notes(history) -> list:
    """The line for the model on the next message when its last answer carries the note (which strip takes out)."""
    last = next((m.content or "" for m in reversed(history or []) if m.role == "assistant"), "")
    from app.services import date_check, payment_check, scam_aside  # their notes stand after this one
    return [{"role": "system", "content": MODEL_NOTE}] if _LINE.search(date_check.strip(payment_check.strip(scam_aside.strip(last)))) else []
