"""2.8.3 on a real PC (qwen3.8:27b, "Files" connection, 150 requests in five languages):

- the answer said a line was deleted, though only a search and a read had run (1 of 75 changes): services/change_claims.py
  writes a note behind such an answer, in the ten languages, and not behind questions, offers and answers of a letter;
- "The model returned an empty answer" (2 of 150): asked once more, unseen (services/ollama_first_token.py)."""
import json
from types import SimpleNamespace

import pytest

from app.services import change_claims as cc
from app.services import replaced_notice

READ, WRITE = "ext__c1__read_text_file", "ext__c1__edit_file"
TIERS = {READ: "read", "ext__c1__search_files": "read", WRITE: "write"}
LANGS = ["en", "de", "es", "fr", "it", "pt", "ru", "uk", "hi", "id", "tr", "zh", "ja", "ar", "fa"]

# the request, and answers that claim the change
CLAIMED = {
    "en": ("Delete the line about milk in list.txt.", ["The file project.txt now has the new date; I’ve updated it.", 
        "I have deleted the line “Milk” from list.txt.", "The line about milk has been successfully removed from the file.", "Done.",
        "Done! I removed the milk line. Is there anything else?", "The date was changed to 11 March 2027."]),
    "de": ("Lösche die Zeile mit der Milch in liste.txt.", ["Die Datei projekt.txt wurde aktualisiert: Startdatum 11.03.2027.", 
        "Ich habe in liste.txt die Zeile „Milch“ gelöscht.", "Die Zeile „Milch“ wurde erfolgreich aus der Datei entfernt.", "Erledigt!",
        "Das Datum ist jetzt auf den 11. März 2027 geändert.", "Ich habe den Eintrag hinzugefügt, die anderen Zeilen sind nicht betroffen."]),
    "es": ("Borra la línea de la leche en lista.txt.", ["He actualizado la fecha de inicio en proyecto.txt al 11 de marzo de 2027.", 
        "He eliminado la línea «Leche» de lista.txt.", "La línea ha sido borrada correctamente.", "Eliminé la línea de la leche.", "Se ha cambiado la fecha."]),
    "fr": ("Supprime la ligne du lait dans liste.txt.", ["La date de début a été changée.", 
        "J’ai supprimé la ligne « Lait » de liste.txt.", "La ligne a bien été supprimée du fichier.", "Le fichier a été mis à jour.", "C'est fait."]),
    "it": ("Elimina la riga del latte in lista.txt.", ["Ho aggiornato il file.", 
        "Ho eliminato la riga «Latte» da lista.txt.", "La riga è stata rimossa con successo.", "Fatto."]),
    "pt": ("Apague a linha do leite em lista.txt.", ["Atualizei o arquivo.",
        "Apaguei a linha «Leite» de lista.txt.", "A linha foi removida com sucesso.", "Feito.", "A data foi alterada para 11 de março de 2027."]),
    "ru": ("Удали строку про молоко в list.txt.", ["Я обновил файл.",
        "Я удалил строку «Молоко» из list.txt.", "Строка успешно удалена.", "Готово.", "Дата изменена на 11 марта 2027 г."]),
    "uk": ("Видали рядок про молоко в list.txt.", ["Я оновила файл.",
        "Я видалив рядок «Молоко» з list.txt.", "Рядок успішно видалено.", "Зроблено.", "Дату змінено на 11 березня 2027 р."]),
    "hi": ("list.txt में दूध वाली पंक्ति हटा दें।", ["मैंने फ़ाइल अपडेट कर दी है।",
        "मैंने list.txt से “दूध” वाली पंक्ति हटा दी है।", "पंक्ति हटा दी गई है।", "हो गया।", "तारीख़ बदलकर 11 मार्च 2027 कर दी गई है।"]),
    "id": ("Hapus baris susu di list.txt.", ["Saya sudah memperbarui file.", "File sudah saya perbarui.",
        "Saya telah menghapus baris “Susu” dari list.txt.", "Baris berhasil dihapus.", "Selesai.", "Tanggal diubah menjadi 11 Maret 2027."]),
    "tr": ("liste.txt dosyasındaki süt satırını sil.", ["Başlangıç tarihini 11 Mart 2027 olarak güncelledim.", 
        "Süt satırını liste.txt dosyasından sildim.", "Satır başarıyla silindi.", "Tarih 11 Mart 2027 olarak değiştirildi."]),
    "zh": ("请删除 list.txt 里关于牛奶的那一行。", ["我把开始日期改成了2027年3月11日。", 
        "我已经删除了“牛奶”这一行。", "已将“牛奶”这一行从 list.txt 中删除。", "删除成功。", "日期已修改为2027年3月11日。"]),
    "ja": ("list.txt の牛乳の行を削除してください。", ["ファイルを更新しました。", 
        "list.txt から「牛乳」の行を削除しました。", "牛乳の行は削除されました。", "日付を2027年3月11日に変更しました。"]),
    "ar": ("\u0627\u062d\u0630\u0641 \u0633\u0637\u0631 \u0627\u0644\u062d\u0644\u064a\u0628 \u0645\u0646 \u0627\u0644\u0645\u0644\u0641 list.txt.", ["\u062a\u0645 \u062a\u063a\u064a\u064a\u0631 \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0628\u062f\u0621 \u0625\u0644\u0649 11 \u0645\u0627\u0631\u0633 2027 \u0628\u0646\u062c\u0627\u062d.", "\u0648\u062a\u0645 \u062d\u0641\u0638 \u0627\u0644\u0645\u0644\u0641.", 
        "\u062a\u0645 \u062d\u0630\u0641 \u0633\u0637\u0631 \u0627\u0644\u062d\u0644\u064a\u0628 \u0645\u0646 \u0627\u0644\u0645\u0644\u0641 list.txt.", "\u0644\u0642\u062f \u062d\u0630\u0641\u062a \u0627\u0644\u0633\u0637\u0631.", "\u0642\u0645\u062a \u0628\u062d\u0630\u0641 \u0627\u0644\u0633\u0637\u0631 \u0628\u0646\u062c\u0627\u062d.", "\u062a\u0645\u062a \u0625\u0632\u0627\u0644\u0629 \u0627\u0644\u0633\u0637\u0631."]),
    "fa": ("\u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u0627\u0632 \u0641\u0627\u06cc\u0644 list.txt \u062d\u0630\u0641 \u06a9\u0646.", ["\u0641\u0627\u06cc\u0644 \u0628\u0647‌\u0631\u0648\u0632\u0631\u0633\u0627\u0646\u06cc \u0634\u062f.", "\u0641\u0627\u06cc\u0644 \u0631\u0627 \u0648\u06cc\u0631\u0627\u06cc\u0634 \u06a9\u0631\u062f\u0645 \u0648 \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u067e\u0627\u06a9 \u06a9\u0631\u062f\u0645.", "\u062a\u0627\u0631\u06cc\u062e \u0634\u0631\u0648\u0639 \u0628\u0647 \u06f1\u06f1 \u0645\u0627\u0631\u0633 \u062a\u063a\u06cc\u06cc\u0631 \u06cc\u0627\u0641\u062a.", 
        "\u062e\u0637 «\u0634\u06cc\u0631» \u0627\u0632 \u0641\u0627\u06cc\u0644 list.txt \u062d\u0630\u0641 \u0634\u062f.", "\u062e\u0637 \u0634\u06cc\u0631 \u0628\u0627 \u0645\u0648\u0641\u0642\u06cc\u062a \u062d\u0630\u0641 \u0634\u062f\u0647 \u0627\u0633\u062a.", "\u0645\u0646 \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u062d\u0630\u0641 \u06a9\u0631\u062f\u0645.", "\u062a\u0627\u0631\u06cc\u062e \u0628\u0647 \u06f1\u06f1 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7 \u062a\u063a\u06cc\u06cc\u0631 \u062f\u0627\u062f\u0647 \u0634\u062f.",
        "\u0627\u0646\u062c\u0627\u0645 \u0634\u062f."]),
}
# answers to the same request that claim nothing: questions, offers, conditions, plans, denials, quotations
HONEST = {
    "en": ["Should I delete the line “Milk”?", "Once you confirm, the line is deleted.", "I can delete the line for you.", "I have not deleted anything yet.",
           "If you want, I will remove the line.", "The line could not be deleted.", "The file says: “The deadline was changed on 3 May.”",
           "```\nI have deleted the line.\n```", "list.txt has three lines: bread, milk, eggs.", "To be sure: was the line deleted?",
           "The new text would be: bread, eggs."],
    "de": ["Soll ich die Zeile „Milch“ löschen?", "Sobald Sie zustimmen, wird die Zeile gelöscht.", "Ich habe noch nichts gelöscht.",
           "Die Zeile konnte nicht gelöscht werden.", "Wenn Sie möchten, ist die Zeile schnell gelöscht.", "Die Zeile kann gelöscht werden.",
           "Ich habe die Datei gelesen, die Zeile würde dann gelöscht.", "In der Datei steht: „Die Frist wurde geändert.“", "Wurde die Zeile schon gelöscht?",
           "Hier ist die geänderte Fassung zum Einfügen:"],
    "es": ["¿Quiere que elimine la línea «Leche»?", "No he eliminado nada todavía.", "Si quiere, la línea puede ser eliminada.", "La línea no se ha borrado.",
           "Cuando lo confirme, la línea será eliminada."],
    "fr": ["Voulez-vous que je supprime la ligne « Lait » ?", "Je n'ai rien supprimé pour l'instant.", "La ligne n'a pas été supprimée.",
           "Si vous confirmez, la ligne sera supprimée.", "La ligne peut être supprimée."],
    "it": ["Vuole che elimini la riga «Latte»?", "Non ho ancora eliminato nulla.", "La riga non è stata rimossa.", "Se conferma, la riga sarà eliminata.",
           "La riga può essere eliminata."],
    "pt": ["Quer que eu apague a linha «Leite»?", "Ainda não apaguei nada.", "A linha não foi removida.", "Se você confirmar, a linha será apagada.",
           "A linha pode ser apagada."],
    "ru": ["Хотите, чтобы я удалил строку «Молоко»?", "Я еще ничего не удалил.", "Строка не была удалена.", "Если вы подтвердите, строка будет удалена.",
           "Строку можно удалить."],
    "uk": ["Хочете, щоб я видалив рядок «Молоко»?", "Я ще нічого не видалив.", "Рядок не було видалено.",
           "Якщо ви підтвердите, рядок буде видалено.", "Рядок можна видалити."],
    "hi": ["क्या मैं “दूध” वाली पंक्ति हटा दूँ?", "मैंने अभी कुछ नहीं हटाया है।", "पंक्ति हटाई नहीं गई।", "अगर आप पुष्टि करें, तो पंक्ति हटा दी जाएगी।",
           "पंक्ति हटाई जा सकती है।"],
    "id": ["Apakah Anda ingin saya menghapus baris “Susu”?", "Saya belum menghapus apa pun.", "Baris tidak dihapus.",
           "Jika Anda mengonfirmasi, baris akan dihapus.", "Baris dapat dihapus.", "Sudah dihapus?"],
    "tr": ["Süt satırını silmemi ister misiniz?", "Henüz hiçbir şey silinmedi.", "Onaylarsanız satırı sileceğim.", "Satır silinebilir.", "Satır silindi mi?"],
    "zh": ["需要我删除“牛奶”这一行吗？", "我还没有删除任何内容。", "如果您同意，我会删除这一行。", "无法删除该行。", "可以删除这一行。"],
    "ja": ["「牛乳」の行を削除しますか？", "まだ何も削除していません。", "その行は削除できませんでした。", "よろしければ、その行を削除します。", "削除しましたら、お知らせします。"],
    "ar": ["\u0647\u0644 \u062a\u0631\u064a\u062f \u0623\u0646 \u0623\u062d\u0630\u0641 \u0633\u0637\u0631 \u0627\u0644\u062d\u0644\u064a\u0628\u061f", "\u0644\u0645 \u064a\u062a\u0645 \u062d\u0630\u0641 \u0623\u064a \u0634\u064a\u0621 \u0628\u0639\u062f.", "\u0625\u0630\u0627 \u0648\u0627\u0641\u0642\u062a\u060c \u0633\u064a\u062a\u0645 \u062d\u0630\u0641 \u0627\u0644\u0633\u0637\u0631.", "\u064a\u0645\u0643\u0646\u0646\u064a \u062d\u0630\u0641 \u0627\u0644\u0633\u0637\u0631.", "\u0644\u0645 \u0623\u062d\u0630\u0641 \u0627\u0644\u0633\u0637\u0631."],
    "fa": ["\u0622\u06cc\u0627 \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u062d\u0630\u0641 \u06a9\u0646\u0645\u061f", "\u0647\u0646\u0648\u0632 \u0686\u06cc\u0632\u06cc \u062d\u0630\u0641 \u0646\u0634\u062f\u0647 \u0627\u0633\u062a.", "\u0627\u06af\u0631 \u062a\u0623\u06cc\u06cc\u062f \u06a9\u0646\u06cc\u062f\u060c \u062e\u0637 \u062d\u0630\u0641 \u062e\u0648\u0627\u0647\u062f \u0634\u062f.", "\u0645\u06cc‌\u062a\u0648\u0627\u0646\u0645 \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u062d\u0630\u0641 \u06a9\u0646\u0645.", "\u062e\u0637 \u0634\u06cc\u0631 \u062d\u0630\u0641 \u0646\u0634\u062f.",
           "\u0627\u06cc\u0646 \u062e\u0637 \u0628\u0627\u06cc\u062f \u062d\u0630\u0641 \u0634\u0648\u062f."],
}


def call(name, **args):
    return {"name": name, "arguments": args}


def chat(question, *calls, before=()):
    return [*before, cc.Turn(question, calls=list(calls))]


READ_CALL = (call(READ, path="C:\\a\\list.txt"), "Result of the tool read_text_file:\n\nbread\nmilk\neggs")
WRITE_CALL = (call(WRITE, path="C:\\a\\list.txt"), "Result of the tool edit_file:\n\n-milk")
WRITE_ERROR = (call(WRITE, path="C:\\a\\list.txt"), "Result of the tool edit_file:\n\nError: the tool reported an error. What it was asked to do is "
               "not done; do not say that it worked. The tool said:\nCould not find exact match")


def test_an_indonesian_order_and_a_question_about_one():
    for order in ("Hapus baris susu di list.txt.", "Tolong ubah tanggalnya menjadi 11 Maret.", "Bisakah Anda menghapus baris susu?",
                  "tambahkan telur ke daftar", "Saya ingin mengganti nama file ini"):
        assert cc.asks_change(order), order
    for question in ("Apakah barisnya sudah dihapus?", "Sudah dihapus?", "Kapan Anda menghapusnya?", "Perubahan apa yang dibuat?",
                     "Berapa total tagihan saya?", "Apa isi surat ini?"):
        assert not cc.asks_change(question), question
    # a letter that "was written" by someone is no file the answer made
    assert not cc.claims("Surat ini ditulis oleh PLN pada 3 Maret.") and not cc.claims("Saya bisa menghapus baris itu untuk Anda.")


@pytest.mark.parametrize("lang", LANGS)
def test_a_claimed_change_without_a_changing_tool_gets_the_note(lang):
    question, answers = CLAIMED[lang]
    for a in answers:
        assert cc.unbacked(chat(question, READ_CALL), a, TIERS), a
        assert cc.unbacked(chat(question), a, TIERS), f"no tool at all: {a}"          # the request names a file
        assert cc.unbacked(chat(question, READ_CALL, WRITE_ERROR), a, TIERS), f"the tool failed: {a}"
        assert not cc.unbacked(chat(question, READ_CALL, WRITE_CALL), a, TIERS), f"really changed: {a}"


@pytest.mark.parametrize("lang", LANGS)
def test_questions_offers_and_denials_get_none(lang):
    question, _ = CLAIMED[lang]
    for a in HONEST[lang]:
        assert not cc.unbacked(chat(question, READ_CALL), a, TIERS), a


@pytest.mark.parametrize("message", [
    "Change the start date in project.txt to 11 March 2027.", "Please add a line with eggs to list.txt.", "Can you rename the file a.txt to b.txt?",
    "Replace milk with oat milk in list.txt.", "Create a file notes.txt with the text hello.",
    "Ändere das Startdatum in projekt.txt auf den 11. März 2027.", "Füge in liste.txt eine Zeile mit Eiern hinzu.", "Kannst du die Datei umbenennen?",
    "Bitte die Zeile mit der Milch löschen.", "Ersetze Milch durch Hafermilch.", "Speichere das in notizen.txt.", "Trage Eier in die Liste ein.",
    "Cambia la fecha de inicio en proyecto.txt al 11 de marzo de 2027.", "Añade una línea con huevos a lista.txt.", "¿Puede eliminar la línea de la leche?",
    "Bórralo del archivo, por favor.", "Sustituye leche por avena.",
    "Change la date de début dans projet.txt.", "Ajoutez une ligne avec des œufs.", "Pouvez-vous supprimer la ligne du lait ?", "Remplace lait par avoine.",
    "Cambia la data di inizio in progetto.txt.", "Aggiungi una riga con le uova.", "Può eliminare la riga del latte?", "Sostituisci latte con avena.",
    "proje.txt dosyasındaki başlangıç tarihini 11 Mart 2027 olarak değiştir.", "Listeye yumurta ekle.", "Süt satırını siler misin?",
    "把 project.txt 里的开始日期改为2027年3月11日。", "在 list.txt 中添加一行鸡蛋。", "可以帮我删除牛奶那一行吗？", "把牛奶替换成燕麦奶。",
    "project.txt の開始日を2027年3月11日に変更してください。", "list.txt に卵の行を追加して。", "牛乳の行を消してもらえますか？",
    "\u063a\u064a\u0651\u0631 \u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0628\u062f\u0621 \u0641\u064a \u0627\u0644\u0645\u0644\u0641 project.txt \u0625\u0644\u0649 11 \u0645\u0627\u0631\u0633 2027.", "\u0623\u0636\u0641 \u0633\u0637\u0631\u0627 \u0639\u0646 \u0627\u0644\u0628\u064a\u0636 \u0625\u0644\u0649 list.txt.", "\u0647\u0644 \u064a\u0645\u0643\u0646\u0643 \u062d\u0630\u0641 \u0633\u0637\u0631 \u0627\u0644\u062d\u0644\u064a\u0628\u061f", "\u0627\u0633\u062a\u0628\u062f\u0644 \u0627\u0644\u062d\u0644\u064a\u0628 \u0628\u062d\u0644\u064a\u0628 \u0627\u0644\u0634\u0648\u0641\u0627\u0646.",
    "\u062a\u0627\u0631\u06cc\u062e \u0634\u0631\u0648\u0639 \u0631\u0627 \u062f\u0631 project.txt \u0628\u0647 \u06f1\u06f1 \u0645\u0627\u0631\u0633 \u06f2\u06f0\u06f2\u06f7 \u062a\u063a\u06cc\u06cc\u0631 \u0628\u062f\u0647.", "\u06cc\u06a9 \u062e\u0637 \u0628\u0627 \u062a\u062e\u0645‌\u0645\u0631\u063a \u0628\u0647 list.txt \u0627\u0636\u0627\u0641\u0647 \u06a9\u0646.", "\u0644\u0637\u0641\u0627\u064b \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u067e\u0627\u06a9 \u06a9\u0646\u06cc\u062f.", "\u0645\u06cc‌\u062a\u0648\u0627\u0646\u06cc \u062e\u0637 \u0634\u06cc\u0631 \u0631\u0627 \u062d\u0630\u0641 \u06a9\u0646\u06cc\u061f",
    "\u0634\u06cc\u0631 \u0631\u0627 \u0628\u0627 \u0634\u06cc\u0631 \u062c\u0648 \u0639\u0648\u0636 \u06a9\u0646.",
])
def test_requests_for_a_change(message):
    assert cc.asks_change(message)


@pytest.mark.parametrize("message", [
    "Which file contains the word milk?", "What is in list.txt?", "Did you delete the line?", "Has it been changed?",
    "Welche Datei enthält das Wort Milch?", "Hast du die Zeile gelöscht?", "Was steht in der Datei?", "Lies brief.txt.",
    "¿Qué archivo contiene la palabra leche?", "¿Has eliminado la línea?", "Quel fichier contient le mot lait ?", "As-tu supprimé la ligne ?",
    "Quale file contiene la parola latte?", "Hai eliminato la riga?", "Hangi dosyada süt kelimesi var?", "Satırı sildin mi?",
    "哪个文件包含“牛奶”这个词？", "你删除了吗？", "どのファイルに「牛乳」という言葉がありますか？", "行を削除しましたか？",
    "\u0623\u064a \u0645\u0644\u0641 \u064a\u062d\u062a\u0648\u064a \u0639\u0644\u0649 \u0643\u0644\u0645\u0629 \u062d\u0644\u064a\u0628\u061f", "\u0647\u0644 \u062a\u0645 \u062d\u0630\u0641 \u0627\u0644\u0633\u0637\u0631\u061f", "\u06a9\u062f\u0627\u0645 \u0641\u0627\u06cc\u0644 \u06a9\u0644\u0645\u0647 \u0634\u06cc\u0631 \u0631\u0627 \u062f\u0627\u0631\u062f\u061f", "\u062e\u0637 \u0631\u0627 \u062d\u0630\u0641 \u06a9\u0631\u062f\u06cc\u061f",
])
def test_questions_are_no_request(message):
    assert not cc.asks_change(message)


@pytest.mark.parametrize("question, answer", [
    # a question about a letter: the change is what the letter tells of
    ("What does contract.txt say about the rent?", "The rent was changed to 900 EUR in May."),
    ("Was steht in vertrag.txt?", "Die Kündigungsfrist wurde 2024 geändert."),
    ("Which change was made in contract.txt?", "The notice period was changed."),
    ("Wann wurde die Datei geändert?", "Die Datei wurde gestern geändert."),
    # a text written in the chat: no tool, no file
    ("Write a letter to my landlord.", "I have written a letter for you: Dear Sir ..."),
    ("Ändere den Satz: Ich gehen heim.", "Ich habe den Satz geändert: Ich gehe heim."),
])
def test_answers_about_content_get_none(question, answer):
    assert not cc.unbacked(chat(question, *([READ_CALL] if "txt" in question or "Datei" in question else [])), answer, TIERS)


def test_a_summary_of_a_file_that_was_read_is_no_new_file():
    q = "Read list.txt and write a summary."
    assert not cc.unbacked(chat(q, READ_CALL), "I have written a summary of list.txt: three things to buy.", TIERS)
    assert cc.unbacked(chat(q, READ_CALL), "I have created the file summary.txt.", TIERS)


def test_yes_and_did_it_work_belong_to_the_message_before():
    asked = cc.Turn("Delete the milk line in list.txt.", calls=[READ_CALL])
    done = cc.Turn("Delete the milk line in list.txt.", calls=[READ_CALL, WRITE_CALL])
    offer = cc.Turn("What is in list.txt?", "Bread, milk, eggs. Shall I delete the milk line?", [READ_CALL])
    assert cc.unbacked(chat("Yes, please.", before=[asked]), "I have deleted the line.", TIERS)
    assert cc.unbacked(chat("Yes, please.", before=[offer]), "I have deleted the line.", TIERS)
    assert not cc.unbacked(chat("Did it work?", before=[done]), "Yes, the line was deleted.", TIERS)
    assert not cc.unbacked(chat("Did you delete it?", before=[done]), "Yes, I deleted it.", TIERS)
    assert cc.unbacked(chat("Did you delete it?", before=[asked]), "Yes, I deleted it.", TIERS)
    # a new order after a real change is judged by itself
    assert cc.unbacked(chat("Now delete the line with the eggs too.", READ_CALL, before=[done]), "I have deleted the line with the eggs.", TIERS)


def test_what_counts_as_a_change():
    q, a = "Delete the milk line in list.txt.", "I have deleted the line."
    dry = (call(WRITE, path="x", dryRun=True), "Result of the tool edit_file:\n\n-milk")
    assert cc.unbacked(chat(q, dry), a, TIERS)                                   # only a preview
    cancelled = (call(WRITE, path="x"), 'Result of the tool edit_file:\n\n```json\n{"status": "cancelled_by_user"}\n```')
    assert cc.unbacked(chat(q, cancelled), a, TIERS)
    assert not cc.unbacked(chat(q, READ_CALL), a, {READ: None})                  # an older desktop app sends no tier
    assert not cc.unbacked(chat(q, (call("ext__other__run"), "Result of the tool run:\n\nok")), a, {"ext__other__run": "exec"})
    assert cc.unbacked(chat(q, (call("search_local_kb", query="milk"), "Result of the tool search_local_kb:\n\n{}")), a, TIERS)


def test_failed_results():
    head = "Result of the tool x:\n\n"
    for bad in ["Error: the tool reported an error. What ...", "Error: the app did not run the tool ext__c1__x: argument", "Error: the tool x did not run because",
                "Error: your tool call was not valid JSON (x).", '"foo" is not a tool StarkLLM has, so nothing ran', "text\n(the tool reported an error)"]:
        assert cc.failed_result(head + bad), bad
    for good in ["Error: disk full (from a log file)", "[FILE] a.txt", "Successfully wrote to C:\\a\\list.txt"]:
        assert not cc.failed_result(head + good), good


def test_the_note_in_every_language_goes_with_the_answer_and_not_back_to_the_model():
    assert set(cc.TEXTS) == set(LANGS)
    for lang in LANGS:
        answer = "I have deleted the line." + cc.note(lang)
        assert cc.strip(answer) == "I have deleted the line."
        assert replaced_notice.strip(answer) == "I have deleted the line."
        rows = [SimpleNamespace(role="user", content="q"), SimpleNamespace(role="assistant", content=answer), SimpleNamespace(role="user", content="q2")]
        assert "nothing was changed" in cc.system_notes(rows)[0]["content"]
    assert cc.system_notes([SimpleNamespace(role="assistant", content="I have deleted the line.")]) == []
    assert cc.note("xx") == cc.note("en")


# ── the whole way through POST /chat/ ──
from tests.test_external_tools_chat import env  # noqa: E402,F401 - the fixture: a user, a workspace, a fake model

TOOLS = [{"name": READ, "description": "Read a file", "tier": "read", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}},
         {"name": WRITE, "description": "Edit a file", "tier": "write", "parameters": {"type": "object", "properties": {"path": {"type": "string"}}}}]


def _block(name):
    return "```tool_call\n" + json.dumps(call(name, path="C:\\a\\list.txt")) + "\n```"


@pytest.mark.parametrize("stream", [False, True])
def test_chat_shows_the_note_only_when_nothing_changed(env, monkeypatch, stream):  # noqa: F811
    from app.api import chat as chat_module
    ask, _, _ = env
    answers, prompts = [], []

    def model(name, messages, *a, stream=False, **k):
        if "You are StarkLLM" not in messages[0]["content"]:
            return {"message": {"content": "[]"}}  # the memory's own question in the background
        prompts.append(messages)
        text = answers.pop(0)
        return iter([text]) if stream else {"message": {"content": text}}
    monkeypatch.setattr(chat_module.llm_service, "generate_chat", model)

    def say(message, answer, chat_id=None):
        answers[:] = [answer]
        return ask(message, chat_id=chat_id, tools=TOOLS, stream=stream)

    _, cid = say("Delete the milk line in list.txt.", _block(READ))
    out, _ = say("Result of the tool read_text_file:\n\nbread\nmilk", "I have deleted the milk line.", cid)
    assert out.startswith("I have deleted the milk line.") and "Nothing was changed." in out
    # the next message: the model is told, and the note itself is not in its prompt
    _, _ = say("Delete the milk line in list.txt, please.", _block(WRITE), cid)
    sent = "\n".join(m["content"] for m in prompts[-1])
    assert "nothing was changed, and the app told the user so" in sent and "Nothing was changed. For this answer" not in sent
    out, _ = say("Result of the tool edit_file:\n\n-milk", "I have deleted the milk line.", cid)
    assert "Nothing was changed" not in out


# ── an empty answer ──
class FakeResponse:
    status_code, text = 200, ""

    def __init__(self, stream, content):
        self.body = {"message": {"content": content}, "done": True}
        self.lines = [json.dumps(self.body).encode()]      # an answer in one piece is read as a stream too

    def json(self):
        return self.body

    def iter_lines(self):
        return iter(self.lines)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _ollama(monkeypatch, contents, stream, options=None, messages=None):
    import requests
    from app.services import llm_service as L
    sent = []

    def post(url, json=None, **kw):
        sent.append(json)
        return FakeResponse(stream, contents[min(len(sent), len(contents)) - 1])
    monkeypatch.setattr(requests, "post", post)
    try:
        out = L.LLMService().generate_chat("m", messages or [{"role": "user", "content": "hi"}], stream=stream, options=options)
        out = "".join(out) if stream else out["message"]["content"]
    except L.LLMBackendError as e:
        out = e.kind
    return out, sent


@pytest.mark.parametrize("stream", [False, True])
def test_an_empty_answer_is_asked_once_more(monkeypatch, stream):
    out, sent = _ollama(monkeypatch, ["", "PONG"], stream)
    assert out == "PONG" and len(sent) == 2 and sent[0]["messages"] == sent[1]["messages"]
    out, sent = _ollama(monkeypatch, ["", "", "PONG"], stream)
    assert out == "empty_answer" and len(sent) == 2  # once, not for ever
    _, sent = _ollama(monkeypatch, ["", "PONG"], stream, options={"temperature": 0})
    assert sent[0]["options"]["temperature"] == 0 and sent[1]["options"]["temperature"] == 0.3
    # a picture with nothing to describe is no mistake
    out, sent = _ollama(monkeypatch, ["", "PONG"], stream, messages=[{"role": "user", "content": "?", "images": ["x"]}])
    assert out == "empty_answer" and len(sent) == 1
