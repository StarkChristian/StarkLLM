"""The text a chat is writing, shown as it is stored: "Show me the whole speech as it is now", in ten languages.

A speech that was changed eight times has left the prompt of a long chat, and a model asked for it wrote a new one (MSI,
qwen3.8:27b, three languages). The newest full version is still in the chat, so the program shows that message itself, word
for word and without the model. A correction or a change the user asked for that is missing in it is not worked in silently:
one line below the text names it, in the user's own words, and offers to do it.

Only when nothing is in doubt; else the model answers as before:
- the question is nothing but this request (every word of it is in the tables below): "shorter", "in English" are not;
- the chat wrote one text of the kind the user names, in two versions or more;
- a change asked for after the newest version names the text, or its answer does, and no answer since then wrote a part of
  the text anew; and there is no document or scam warning it could be about."""
import logging
import re

from app.services import chat_values as cv
from app.services.about_text import SENTENCE

logger = logging.getLogger(__name__)

MIN_CHARS = 400            # a shorter answer is no text of its own: "here is a sentence for the dog"
SHARED = 0.25              # so much of the wording two versions of a text have in common
SURELY = 0.4               # at least one pair of versions has this much: answers that only talk about a text share less
FULL = 0.6                 # a version shorter than this share of the one before is only a part, unless it was cut on request
PASSAGE = 8                # an answer with so many groups of three words of the version is about its wording
MAX_ASKED, MAX_MESSAGES = 120, 600
MAX_OPEN = 4               # more open changes than this: the text wants a new version, not a list
CJK = ("zh", "ja")
_WORD = re.compile(r"[^\W\d_]+")
_ASKS = re.compile(r"[?\uff1f\u061f]")
_WIDE = re.compile("[\u3040-\u30ff\u4e00-\u9fff]")
_MARKS = re.compile("[\u0640\u064b-\u0655\u0670]")      # the short vowel signs of Arabic and the stretched line: people write them or not
_SHOW = {
    "en": ("show|give|send"),
    "de": ("zeig|zeige|zeigen|gib|geben|schick|schicke"),
    "fr": ("montre|montrez|montrer|donne|donnez|affiche|affichez|envoie"),
    "es": ("muéstrame|muestra|enséñame|dame|envíame|mándame"),
    "it": ("mostrami|mostra|dammi|fammi|vedere|mandami"),
    "pt": ("mostre|mostra|mostrar|dê|mande|manda|envie|passe|passa|ver"),
    "ru": ("покажи|покажите|показать|дай|дайте|пришли|пришлите|отправь|отправьте|выведи|выведите|увидеть|посмотреть"),
    "uk": ("покажи|покажіть|показати|дай|дайте|надішли|надішліть|пришли|пришліть|відправ|відправте|виведи|виведіть|"
           "побачити|подивитися|переглянути"),
    "hi": ("दिखाओ|दिखाएँ|दिखाएं|दिखाइए|दिखा|दो|दें|दीजिए|दे|भेजो|भेजें|भेजिए|भेज|देखना|देखनी|देखूँ|देखूं"),
    "id": ("tunjukkan|tampilkan|perlihatkan|kirim|kirimkan|kirimi|berikan|beri|kasih|lihat|liat|melihat"),
    "tr": ("göster|gösterir|ver|verir|gönder"),
    "zh": ("给我看看|给我看一下|给我看|发给我|给我|显示|看看"),
    "ja": ("見せてください|見せて|表示してください|表示して|出してください|ください"),
    "ar": ("\u0623\u0631\u0646\u064a|\u0623\u0631\u0650\u0646\u064a|\u0627\u0639\u0631\u0636|"
           "\u0623\u0639\u0637\u0646\u064a|\u0623\u0631\u0633\u0644"),
    "fa": ("\u0646\u0634\u0627\u0646|\u0646\u0634\u0627\u0646\u0645|\u0628\u062f\u0647|"
           "\u0628\u062f\u0647\u06cc\u062f|\u0628\u0641\u0631\u0633\u062a|\u0628\u0628\u06cc\u0646\u0645"),
}
_WHOLE = {
    "en": ("whole|full|entire|complete|current|latest|as it is|as it stands"),
    "de": ("ganze|ganzen|ganzes|vollständige|vollständigen|komplette|kompletten|gesamte|gesamten|aktuelle|"
           "aktuellen|wie sie jetzt ist|wie er jetzt ist|wie es jetzt ist|wie sie ist|wie er ist"),
    "fr": ("entier|entière|complet|complète|intégral|intégrale|tout|toute|actuel|actuelle|tel qu'il est|"
           "telle qu'elle est"),
    "es": ("completo|completa|entero|entera|todo|toda|actual|tal como está|tal y como está"),
    "it": ("intero|intera|completo|completa|tutto|tutta|attuale|com'è|così com'è"),
    "pt": ("inteiro|inteira|completo|completa|todo|toda|atual|como está|do jeito que está"),
    "ru": ("целиком|полностью|весь|всю|все|всё|полный|полную|полное|текущий|текущую|текущее|как она есть|как он есть|как оно есть|как есть|в нынешнем виде"),
    "uk": ("повністю|цілком|увесь|весь|всю|усю|все|усе|цілий|цілу|повний|повну|повне|поточний|поточну|поточне|"
           "як є|як вона є|як він є|як воно є|у нинішньому вигляді"),
    "hi": ("पूरा|पूरी|पूरे|संपूर्ण|सारा|सारी|मौजूदा|वर्तमान|जैसा है|जैसी है|जैसा अभी है|जैसी अभी है|ज्यों का त्यों|अभी का|अभी की|अब तक का|अब तक की"),
    "id": ("seluruh|seluruhnya|lengkap|selengkapnya|utuh|keseluruhan|saat ini|terbaru|terkini|terakhir|apa adanya|"
           "seperti sekarang|seperti adanya|yang sekarang"),
    "tr": ("tamamını|tamamı|bütün|bütününü|tüm|tümünü|şu anki|son hali|son halini"),
    "zh": ("整篇|整个|全文|完整|全部"),
    "ja": ("全文|全体|全部|完成した"),
    "ar": ("\u0643\u0627\u0645\u0644|\u0643\u0627\u0645\u0644\u0629|\u0643\u0627\u0645\u0644\u0627|"
           "\u0643\u0627\u0645\u0644\u0627\u064b|\u0627\u0644\u0643\u0627\u0645\u0644|"
           "\u0627\u0644\u0643\u0627\u0645\u0644\u0629|\u0643\u0644\u0647|\u0643\u0644\u0647\u0627|"
           "\u0643\u0645\u0627 \u0647\u0648|\u0643\u0645\u0627 \u0647\u064a"),
    "fa": ("\u06a9\u0644|\u06a9\u0627\u0645\u0644|\u062a\u0645\u0627\u0645|\u0647\u0645\u0647|"
           "\u0647\u0645\u0647\u200c\u06cc|\u0647\u0645\u0627\u0646\u200c\u0637\u0648\u0631 \u06a9\u0647|"
           "\u0647\u0645\u0627\u0646\u0637\u0648\u0631 \u06a9\u0647|"
           "\u0647\u0645\u0627\u0646 \u0637\u0648\u0631 \u06a9\u0647"),
}
_TEXT = {
    "en": ("speech|letter|text|email|e-mail|story|article|poem|application|report|objection|offer|essay|"
           "post|cover letter|contract|toast"),
    "de": ("rede|brief|text|e-mail|email|mail|geschichte|artikel|gedicht|bewerbung|bericht|einspruch|"
           "widerspruch|angebot|aufsatz|vertrag"),
    "fr": ("discours|lettre|texte|e-mail|mail|courriel|histoire|article|poème|candidature|rapport|"
           "contestation|offre|contrat"),
    "es": ("discurso|carta|texto|correo|historia|artículo|poema|solicitud|informe|oferta|contrato|recurso"),
    "it": ("discorso|lettera|testo|e-mail|email|mail|storia|articolo|poesia|candidatura|relazione|offerta|"
           "contratto|ricorso"),
    "pt": ("discurso|carta|texto|e-mail|email|mensagem|história|artigo|poema|poesia|candidatura|relatório|"
           "proposta|contrato|recurso|redação"),
    "ru": ("речь|письмо|текст|имейл|сообщение|рассказ|историю|история|статью|статья|стихотворение|стих|заявление|"
           "отчет|отчёт|предложение|договор|жалобу|жалоба|сочинение|резюме"),
    "uk": ("промову|промова|лист|листа|текст|імейл|повідомлення|оповідання|історію|історія|статтю|стаття|вірш|"
           "заяву|заява|звіт|пропозицію|пропозиція|договір|скаргу|скарга|твір|резюме"),
    "hi": ("भाषण|पत्र|चिट्ठी|टेक्स्ट|पाठ|ईमेल|मेल|संदेश|कहानी|लेख|कविता|आवेदन|रिपोर्ट|प्रस्ताव|अनुबंध|शिकायत|निबंध|रेज़्यूमे|रिज़्यूमे|बायोडाटा"),
    "id": ("pidato|pidatonya|pidatoku|sambutan|sambutannya|sambutanku|surat|suratnya|suratku|teks|teksnya|teksku|naskah|naskahnya|naskahku|email|emailnya|emailku|e-mail|e-mailnya|e-mailku|surel|surelnya|surelku|pesan|pesannya|pesanku|cerita|ceritanya|ceritaku|artikel|artikelnya|artikelku|puisi|puisinya|puisiku|lamaran|lamarannya|lamaranku|laporan|laporannya|laporanku|proposal|proposalnya|proposalku|kontrak|kontraknya|kontrakku|keluhan|keluhannya|keluhanku|pengaduan|pengaduannya|pengaduanku|esai|esainya|esaiku|resume|resumenya|resumeku"),
    "tr": ("konuşma|konuşmayı|konuşmanın|konuşmamı|mektup|mektubu|mektubun|metin|metni|metnin|hikaye|"
           "hikayeyi|hikayenin|yazı|yazıyı|yazının|şiir|şiiri|şiirin|başvuru|başvuruyu|başvurunun|rapor|"
           "raporu|raporun|teklif|teklifi|teklifin"),
    "zh": ("演讲稿|演讲|信|文章|文本|邮件|故事|诗|申请|报告|报价|合同"),
    "ja": ("スピーチ|手紙|文章|メール|物語|詩|申請書|報告書|見積書|契約書"),
    "ar": ("\u0627\u0644\u062e\u0637\u0627\u0628|\u062e\u0637\u0627\u0628|"
           "\u0627\u0644\u0643\u0644\u0645\u0629|\u0627\u0644\u0631\u0633\u0627\u0644\u0629|"
           "\u0631\u0633\u0627\u0644\u0629|\u0627\u0644\u0646\u0635|\u0627\u0644\u0628\u0631\u064a\u062f|"
           "\u0627\u0644\u0642\u0635\u0629|\u0627\u0644\u0645\u0642\u0627\u0644|"
           "\u0627\u0644\u0642\u0635\u064a\u062f\u0629|\u0627\u0644\u0637\u0644\u0628|"
           "\u0627\u0644\u062a\u0642\u0631\u064a\u0631|\u0627\u0644\u0639\u0631\u0636|"
           "\u0627\u0644\u0639\u0642\u062f|\u0627\u0644\u0627\u0639\u062a\u0631\u0627\u0636"),
    "fa": ("\u0633\u062e\u0646\u0631\u0627\u0646\u06cc|"
           "\u0633\u062e\u0646\u0631\u0627\u0646\u06cc\u200c\u0627\u0645|\u0646\u0627\u0645\u0647|"
           "\u0646\u0627\u0645\u0647\u200c\u0627\u0645|\u0645\u062a\u0646|\u0627\u06cc\u0645\u06cc\u0644|"
           "\u062f\u0627\u0633\u062a\u0627\u0646|\u0645\u0642\u0627\u0644\u0647|\u0634\u0639\u0631|"
           "\u062f\u0631\u062e\u0648\u0627\u0633\u062a|\u06af\u0632\u0627\u0631\u0634|"
           "\u0627\u0639\u062a\u0631\u0627\u0636|\u0642\u0631\u0627\u0631\u062f\u0627\u062f|"
           "\u067e\u06cc\u0634\u200c\u0641\u0627\u06a9\u062a\u0648\u0631"),
}
_FILL = {
    "en": ("please|me|us|my|our|the|of|it|now|right|again|once|more|can|could|you|word for word|just|thanks|"
           "ok|okay"),
    "de": ("bitte|mir|uns|mal|die|den|das|der|meine|meinen|mein|unsere|unseren|unser|jetzt|noch|einmal|"
           "nochmal|kannst|könntest|du|wort für wort|so|danke|ok"),
    "fr": ("s'il te plaît|s'il vous plaît|moi|nous|le|la|l'|mon|ma|notre|maintenant|encore|une|fois|peux|"
           "pouvez|tu|vous|me|mot pour mot|merci|ok"),
    "es": ("por favor|me|nos|el|la|mi|nuestro|nuestra|ahora|otra|vez|puedes|podrías|palabra por palabra|"
           "gracias|ok"),
    "it": ("per favore|mi|ci|il|lo|la|l'|mio|mia|nostro|nostra|adesso|ora|ancora|una|volta|puoi|"
           "parola per parola|grazie|ok"),
    "pt": ("por favor|me|nos|o|a|meu|minha|nosso|nossa|agora|de novo|novamente|mais|uma|vez|pode|você|"
           "palavra por palavra|obrigado|obrigada|ok"),
    "ru": ("пожалуйста|мне|нам|его|ее|её|мой|мою|мое|моё|наш|нашу|наше|сейчас|теперь|еще раз|ещё раз|снова|опять|раз|"
           "можешь|можете|вы|ты|слово в слово|спасибо|ок|хорошо|этот|эту|это"),
    "uk": ("будь ласка|мені|нам|його|її|мій|мою|моє|наш|нашу|наше|зараз|тепер|ще раз|знову|раз|можеш|можете|ви|ти|"
           "слово в слово|дякую|ок|добре|цей|цю|це"),
    "hi": ("कृपया|मुझे|हमें|इसे|उसे|मेरा|मेरी|मेरे|हमारा|हमारी|अब|अभी|फिर से|दोबारा|एक बार|बार|क्या|आप|तुम|सकते हैं|सकते हो|हैं|है|हो|"
           "शब्दशः|धन्यवाद|ठीक है|ठीक|ओके|यह|ये|वह|को|का|की|के|ज़रा|जरा|तो|भी"),
    "id": ("tolong|mohon|saya|aku|kami|kita|ke|kepada|pada|itu|ini|tersebut|lagi|sekali lagi|sekali|sekarang|bisa|bisakah|boleh|bolehkah|"
           "dapatkah|dong|ya|deh|coba|dulu|yang|secara|versi|isi|isinya|dari|anda|kamu|kata demi kata|terima kasih|makasih|oke|ok|baik"),
    "tr": ("lütfen|bana|bize|şimdi|bir|daha|haliyle|olduğu gibi|misin|kelimesi kelimesine|teşekkürler|tamam"),
    "zh": ("请|把|现在的样子|现在|我的|我们的|一下|再|一次|的|吧|原样|逐字"),
    "ja": ("今の|今|私の|もう一度|のまま|そのまま|を|の|は|で"),
    "ar": ("\u0645\u0646 \u0641\u0636\u0644\u0643|\u0644\u064a|\u0644\u0646\u0627|\u0627\u0644\u0622\u0646|"
           "\u0645\u0631\u0629|\u0623\u062e\u0631\u0649|\u0647\u0644|\u064a\u0645\u0643\u0646\u0643|"
           "\u0623\u0646|\u0643\u0644\u0645\u0629 \u0628\u0643\u0644\u0645\u0629|\u0634\u0643\u0631\u0627|"
           "\u0634\u0643\u0631\u0627\u064b"),
    "fa": ("\u0644\u0637\u0641\u0627|\u0644\u0637\u0641\u0627\u064b|\u0631\u0627|\u0631\u0648|\u0628\u0647|"
           "\u0645\u0646|\u0645\u0627|\u0627\u0644\u0627\u0646|\u0627\u06a9\u0646\u0648\u0646|"
           "\u062d\u0627\u0644\u0627|\u0647\u0633\u062a|\u0627\u0633\u062a|\u06cc\u06a9 \u0628\u0627\u0631|"
           "\u062f\u06cc\u06af\u0631|\u062f\u0648\u0628\u0627\u0631\u0647|"
           "\u06a9\u0644\u0645\u0647 \u0628\u0647 \u06a9\u0644\u0645\u0647|\u0645\u0645\u0646\u0648\u0646"),
}
_CHANGE = {
    "en": (r"add|insert|put|remove|delete|leave out|change|replace|shorten|rewrite|make|cut|instead"),
    "de": (r"füg\w*|setz\w*|nimm|streich\w*|lösch\w*|lass|änder\w*|ersetz\w*|kürz\w*|mach\w*|bau|baue|statt"),
    "fr": (r"ajout\w*|insèr\w*|mets|mettez|enlèv\w*|supprim\w*|chang\w*|modifi\w*|remplac\w*|raccourci\w*|"
           r"rends"),
    "es": (r"añad\w*|agreg\w*|pon\w*|quit\w*|elimin\w*|cambi\w*|reemplaz\w*|sustitu\w*|acort\w*|haz\w*"),
    "it": (r"aggiung\w*|inseri\w*|metti\w*|togli\w*|elimin\w*|cambi\w*|sostitu\w*|accorci\w*|rendi\w*|"
           r"modific\w*"),
    "pt": (r"adicion\w*|acrescent\w*|coloqu\w*|coloca\w*|insir\w*|tire|tira|tirar|remov\w*|exclu\w*|apag\w*|"
           r"mud\w*|troqu\w*|troca\w*|substitu\w*|encurt\w*|reescrev\w*|faça|faz|em vez"),
    "ru": (r"добав\w*|встав\w*|убер\w*|убра\w*|удал\w*|вычеркн\w*|измен\w*|помен\w*|замен\w*|сократ\w*|перепиш\w*|"
           r"переписа\w*|сдела\w*|вместо"),
    "uk": (r"дода\w*|встав\w*|прибер\w*|прибра\w*|видали\w*|викресли\w*|змін\w*|поміня\w*|замін\w*|скорот\w*|"
           r"перепиш\w*|переписа\w*|зроби\w*|замість"),
    "hi": (r"जोड़[\u0900-\u0963\u0971-\u097f]*|डाल[\u0900-\u0963\u0971-\u097f]*|हटा[\u0900-\u0963\u0971-\u097f]*|निकाल[\u0900-\u0963\u0971-\u097f]*|मिटा[\u0900-\u0963\u0971-\u097f]*|बदल[\u0900-\u0963\u0971-\u097f]*|"
           r"छोट[ाेी]|बना[\u0900-\u0963\u0971-\u097f]*|बजाय|जगह"),
    "id": (r"tambah\w*|menambah\w*|ditambah\w*|sisip\w*|menyisip\w*|disisip\w*|masukkan|hapus\w*|menghapus\w*|dihapus\w*|hilangkan|buang|"
           r"ganti\w*|mengganti\w*|diganti\w*|ubah\w*|mengubah\w*|diubah\w*|persingkat|singkatkan|perpendek|pendekkan|tulis ulang|jadikan|bikin|buatlah|buatkan|alih-alih|sebagai ganti"),
    "tr": (r"ekle\w*|koy\w*|çıkar\w*|sil|değiştir\w*|kısalt\w*|yap"),
    "zh": (r"加上|加入|添加|加一|去掉|删|改|换成|缩短"),
    "ja": (r"追加|入れて|加えて|削除|消して|変えて|直して|短くして"),
    "ar": ("\u0623\u0636\u0641|\u0623\u0636\u064a\u0641\\w*|\u0636\u0639|\u0627\u062d\u0630\u0641|"
           "\u0623\u0632\u0644|\u063a\u064a\u0631\\w*|\u0627\u0633\u062a\u0628\u062f\u0644|"
           "\u0627\u062e\u062a\u0635\u0631|\u0627\u062c\u0639\u0644\\w*"),
    "fa": ("\u0627\u0636\u0627\u0641\u0647|\u0628\u06af\u0630\u0627\u0631|\u0628\u0630\u0627\u0631|"
           "\u062d\u0630\u0641|\u0628\u0631\u062f\u0627\u0631|\u0639\u0648\u0636\\w*|"
           "\u0639\u0648\u0636\u0634|\u062a\u063a\u06cc\u06cc\u0631|"
           "\u062c\u0627\u06cc\u06af\u0632\u06cc\u0646|\u06a9\u0648\u062a\u0627\u0647\\w*|"
           "\u0628\u06cc\u0627\u0648\u0631"),
}
_WISH = {
    "en": ("i want|i would like|i'd like|we want|should be|must be"),
    "de": ("möchte|will|soll|sollte|hätte gern|muss"),
    "fr": ("je veux|je voudrais|j'aimerais|doit|devrait"),
    "es": ("quiero|quisiera|me gustaría|debe|debería"),
    "it": ("voglio|vorrei|mi piacerebbe|deve|dovrebbe"),
    "pt": ("quero|queria|gostaria|deve|deveria|tem que|precisa"),
    "ru": ("я хочу|я хотел бы|я хотела бы|мне хотелось бы|хочу|хотел бы|хотела бы|хотелось бы|должно|должен|должна|нужно|надо"),
    "uk": ("я хочу|я хотів би|я хотіла б|мені хотілося б|хочу|хотів би|хотіла б|хотілося б|має|повинен|повинна|"
           "потрібно|треба"),
    "hi": ("मैं चाहता हूँ|मैं चाहती हूँ|चाहता हूँ|चाहती हूँ|चाहता हूं|चाहती हूं|होना चाहिए|होनी चाहिए|चाहिए|ज़रूरी है|जरूरी है"),
    "id": ("saya ingin|saya mau|aku ingin|aku mau|aku pengin|aku pengen|saya harap|ingin|seharusnya|sebaiknya|harusnya|harus ada|perlu ada"),
    "tr": ("istiyorum|isterim|olsun|olmalı"),
    "zh": ("想要|希望|应该|要"),
    "ja": ("したい|ほしい|欲しい|してください|にして"),
    "ar": ("\u0623\u0631\u064a\u062f|\u0623\u0648\u062f|\u064a\u062c\u0628|\u0623\u0631\u063a\u0628"),
    "fa": ("\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u0645|\u0645\u06cc\u062e\u0648\u0627\u0647\u0645|"
           "\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f|\u0645\u06cc\u062e\u0648\u0627\u0647\u062f|"
           "\u0645\u06cc\u200c\u062e\u0648\u0627\u0645|\u0628\u0627\u0634\u062f|\u0628\u0627\u06cc\u062f"),
}
# the line below the text, and the quotation marks of the language
NOTE = {
    "en": ("Not in this text yet: {}. Shall I work it in?", "“”"),
    "de": ("Noch nicht in diesem Text: {}. Soll ich es einarbeiten?", "„“"),
    "fr": ("Pas encore dans ce texte : {}. Voulez-vous que je l'intègre ?", "«»"),
    "es": ("Todavía no está en este texto: {}. ¿Lo incluyo?", "«»"),
    "it": ("Non ancora in questo testo: {}. Vuole che lo inserisca?", "«»"),
    "pt": ("Ainda não está neste texto: {}. Quer que eu inclua?", "“”"),
    "ru": ("Этого в тексте пока нет: {}. Добавить?", "«»"),
    "uk": ("Цього в тексті ще немає: {}. Додати?", "«»"),
    "hi": ("यह अभी इस टेक्स्ट में नहीं है: {}। क्या इसे जोड़ दूँ?", "“”"),
    "id": ("Ini belum ada dalam teks: {}. Perlu saya tambahkan?", "“”"),
    "tr": ("Henüz bu metinde yok: {}. Ekleyeyim mi?", "“”"),
    "zh": ("还没有写进这篇文字：{}。要我加进去吗？", "“”"),
    "ja": ("この文章にはまだ入っていません：{}。反映しましょうか？", "「」"),
    "ar": ("\u063a\u064a\u0631 \u0645\u0648\u062c\u0648\u062f \u0641\u064a \u0647\u0630\u0627 \u0627\u0644\u0646\u0635 \u0628\u0639\u062f: {}. \u0647\u0644 \u0623\u062f\u0631\u062c\u0647\u061f", "«»"),
    "fa": ("\u0647\u0646\u0648\u0632 \u062f\u0631 \u0627\u06cc\u0646 \u0645\u062a\u0646 \u0646\u06cc\u0633\u062a: {}. \u0622\u0646 \u0631\u0627 \u0648\u0627\u0631\u062f \u06a9\u0646\u0645\u061f", "«»"),
}


def _bare(text) -> str:
    """For comparing only: without the short vowel signs, which stand before or after the alif, or not at all."""
    return _MARKS.sub("", str(text or ""))


def _any(code: str, words: str):
    words = "|".join(sorted(_bare(words).split("|"), key=len, reverse=True))
    if code == "hi":  # a vowel sign is no letter for \w: the edge of a Hindi word is the edge of its script
        return re.compile(rf"(?<![\u0900-\u0963\u0971-\u097f])(?:{words})(?![\u0900-\u0963\u0971-\u097f])")
    return re.compile(words if code in CJK else rf"(?<!\w)(?:{words})(?!\w)", re.IGNORECASE)


_ASKED = {code: tuple(_any(code, t[code]) for t in (_SHOW, _WHOLE, _TEXT)) + (
    _any(code, "|".join(t[code] for t in (_SHOW, _WHOLE, _TEXT, _FILL))),) for code in NOTE}
_CHANGES = [_any(code, words) for code, words in _CHANGE.items()]
_WISHES = [_any(code, words) for code, words in _WISH.items()]


def asked(question: str) -> tuple:
    """(language, kind of text) when the question is only the request to see the whole text as it is, else ()."""
    q = " ".join(_bare(question).replace("\u2019", "'").split())
    if not q or len(q) > MAX_ASKED:
        return ()
    for code, (show, whole, text, known) in _ASKED.items():
        kind = text.search(q)
        if kind and show.search(q) and whole.search(q) and not re.search(r"\w", known.sub(" ", q)):
            return code, kind.group(0).lower()
    return ()


def _wording(text: str) -> set:
    words = [w.lower() for w in _WORD.findall(text)]
    if len(_WIDE.findall(text)) > len(text) / 4:       # Chinese and Japanese: no spaces
        words = _WIDE.findall(text)
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def _shared(a: set, b: set) -> float:
    return len(a & b) / max(1, min(len(a), len(b)))


def _without_note(text: str) -> str:
    """A text shown before by this module, without the line below it."""
    for start in (line.split("{}")[0] for line, _ in NOTE.values()):
        text = text.split(f"\n\n---\n\n{start}")[0]
    return text


def _chains(rows: list) -> list:
    """The texts of the chat: for each the list of its versions, (index, wording, length)."""
    chains = []
    for i, r in enumerate(rows):
        text = _without_note(str(r.content or ""))
        if r.role != "assistant" or len(text) < MIN_CHARS:
            continue
        mine = _wording(text)
        home = next((c for c in reversed(chains) if any(_shared(mine, w) >= SHARED for _, w, _ in c[-3:])), None)
        if home is None:
            chains.append(home := [])
        home.append((i, mine, len(text)))
    return [c for c in chains if any(_shared(a[1], b[1]) >= SURELY for a, b in zip(c, c[1:]))]


def _stem(kind: str) -> str:
    return re.sub("^\u0627\u0644", "", kind)[:5]


def newest(rows: list, kind: str):
    """(index of the newest full version, the indexes of all versions) of the one text of this kind, or None."""
    stem = _stem(kind)
    chains = [c for c in _chains(rows) if any(stem in _bare(r.content).lower() for i, _, _ in c for r in rows[max(0, i - 1):i + 1])]
    if len(chains) != 1:
        return None
    best = chains[0]
    at = best[-1][0]
    if len(best) > 2 and best[-1][2] < FULL * best[-2][2] and _shared(best[-1][1], best[-2][1]) < 2 * SHARED:
        at = best[-2][0]
    return at, [i for i, _, _ in best]


def _corrections(rows: list, versions: list) -> list:
    """(index, the new value, the user's sentence) where the user puts another value for one that stood in a version:
    "33 years, not 31". By the values alone, so it holds in every language."""
    out = []
    for i, r in enumerate(rows):
        before = [v for v in versions if v < i]
        if r.role != "user" or not before or len(str(r.content or "")) > 2 * MAX_ASKED:
            continue
        stood = [v for b in before for v in cv.values(rows[b].content)] + [v for _, v, _ in out]
        for sentence in SENTENCE.split(str(r.content)):
            found = cv.values(sentence or "")
            old = [v for v in found if cv.find(v, stood)]
            new = [v for v in found if not cv.find(v, stood)]
            if len(old) == len(new) == 1 and old[0].kind == new[0].kind:
                out.append((i, new[0], sentence.strip().rstrip(".\u3002\u06d4\u0964")))
    return out


def _open_request(rows: list, i: int, stem: str) -> str:
    """The message of the user when it asks to change the text ("add a sentence about her dog"), None when it may be about
    something else, "" when it asks for no change."""
    said = " ".join(str(rows[i].content or "").split())
    bare = _bare(said)
    change = any(rx.search(bare) for rx in _CHANGES)
    names = stem in bare.lower()
    if not change and not (names and any(rx.search(bare) for rx in _WISHES) and not _ASKS.search(said)):
        return ""
    reply = str(rows[i + 1].content or "") if i + 1 < len(rows) and rows[i + 1].role == "assistant" else ""
    if len(said) > MAX_ASKED or _ASKS.search(said) or not (names or stem in _bare(reply).lower()):
        return None
    return said.rstrip(".!\u3002\u06d4\uff01\u0964")


def look_up(rows: list, question: str, code: str) -> str:
    """The stored text, with the line about what is missing in it in the language `code`, or "" when the model answers."""
    from app.services import summary_check
    request = asked(question)
    found = request and newest(rows, request[1])
    if not found or any(r.role == "assistant" and summary_check.app_warnings(r) for r in rows):
        return ""
    at, versions = found
    text = _without_note(str(rows[at].content)).strip()
    corrections = _corrections(rows, versions)
    known, wording = {i for i, _, _ in corrections}, _wording(text)
    asked_for = {}
    for i in range(at + 1, len(rows)):
        said = str(rows[i].content or "")
        if rows[i].role == "user" and i not in known:
            change = _open_request(rows, i, _stem(request[1]))
            if change is None:
                return ""
            if change:
                asked_for[change] = i
        if rows[i].role == "assistant" and i - 1 not in known and _without_note(said).strip() != text and len(_wording(said) & wording) >= PASSAGE:
            return ""
    here = cv.values(text)
    last = {}                   # a value corrected twice: the last word counts
    for _, new, sentence in corrections:
        last = {s: v for s, v in last.items() if not cv.find(v, cv.values(sentence))}
        last[sentence] = new
    missing = {s: i for i, v, s in corrections if s in last and not cv.find(v, here)} | asked_for
    if len(missing) > MAX_OPEN:
        return ""
    if not missing:
        return text
    line, (left, right) = NOTE.get(code, NOTE["en"])[0], NOTE.get(code, NOTE["en"])[1]
    return f"{text}\n\n---\n\n" + line.format("; ".join(f"{left}{s}{right}" for s in sorted(missing, key=missing.get)))


def answer(ct) -> tuple:
    """(the text to show, its language) for this turn, or (). Never raises."""
    from app.db import models
    from app.services.chat_pipeline.answer_text import notice_language
    req, db = ct.req, ct.db
    try:
        if ct.tool_result_turn or ct.ext_tools or req.compare or not req.chat_id or req.page is not None or req.use_knowledge_base:
            return ()
        request = asked(req.message)
        if not request or db.query(models.Document.id).filter(models.Document.workspace_id == req.workspace_id).first():
            return ()
        rows = (db.query(models.Message).filter(models.Message.chat_id == ct.chat_obj.id, models.Message.id < ct.question_id)
                .order_by(models.Message.id.desc()).limit(MAX_MESSAGES).all())[::-1]
        code = notice_language(req.message, request[0])
        text = look_up(rows, req.message, code)
        return (text, code) if text else ()
    except Exception as e:
        logger.warning(f"the text of this chat not looked up: {type(e).__name__}")
        return ()
