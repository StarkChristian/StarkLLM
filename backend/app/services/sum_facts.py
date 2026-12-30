"""A total the user asks for, added up by the program from the amounts the user gave in the chat.

MSI, bank longchat-v1, qwen3.8:27b: "How much are the deposit, the first month's rent and the van together?" was answered with
2,990 (1,305 + 895 + 74 = 2,274), five fixed costs with 1,423.90 (1,413.90), each time with the right amounts in front of the
model. Adding is the program's job, as counting days is (date_facts.py) and comparing amounts (amount_facts.py).

Strict on purpose, because a wrong total with the program's name on it is worse than none. section() answers only when
  * the question asks for a total and every word of it is known: the things it names, words of adding, small words. Any other
    word ("without", "a year", "with VAT") means another question;
  * every thing it names has exactly one amount now, said by the user with nothing else in its name. A corrected amount
    counts in its last form; two amounts without a correction, a number without its currency, a percentage, or another
    amount in the passages of the documents: no total;
  * all amounts have one currency, and all are one-off or all are for the same period. A monthly amount among one-off ones
    counts once only when the question says so ("the first month's rent").
Or the question names a list of the user and how many things are in it ("the five fixed costs", "these five").
The messages are read, never the summary; a message the app called a scam is left out.

The model gets the calculation behind the question (answer_facts.for_chat); where the answer does not show it, after_notes()
writes it under the answer. Arabic and Persian script as escapes (docs/RULES.md, R2)."""
import logging
import re
import unicodedata
from decimal import Decimal
from typing import List, NamedTuple, Optional

from app.services import chat_values as cv
from app.services import dates_service as ds
from app.services import summary_check as sc
from app.services.locale_rules import normalize_digits

logger = logging.getLogger(__name__)

MAX_MESSAGES, MAX_ITEMS, MAX_QUESTION = 600, 12, 300

TOTAL = re.compile(
    r"\b(?:together|altogether|in total|total|sum|add(?:s|ed)? up|combined|"
    r"zusammen\w*|insgesamt|summe|addier\w*|auf wie ?viel komm\w*|"
    r"ensemble|somme|additionn\w*|en tout|combien font|"
    r"suman?|sumar|suma|juntos|juntas|"
    r"insieme|totale|somma|in tutto|quanto fanno|"
    r"somam?|somar|somad[oa]s?|ao todo|no total|quanto (?:d[aá]|fica)|"
    r"вместе|всего|в сумме|итого|сумм[аеуы]|в общей сложности|сложи\w*|сложить|"
    r"разом|усього|загалом|у (?:загальній )?сумі|склади|складіть|додай\w*|підсум\w+|"
    r"toplam\w*|birlikte|jumlah(?:nya)? (?:semua|total|seluruh|keseluruhan)\w*|berapa jumlah(?:nya)?|jumlahkan|menjumlahkan|dijumlahkan|totalnya|totalkan|ditotal|semuanya|seluruhnya|keseluruhan|digabung(?:kan)?|ditambah(?:kan)?|tambahkan|jadi berapa)\b|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:कुल|मिलाकर|मिला ?कर|जोड़(?:कर|ें|िए|ो| दें| दीजिए)?|योग|टोटल)(?![\u0900-\u0963\u0971-\u097f])|"
    r"加起来|一共|总共|合计|总和|总计|合わせて|合わせると|合計|全部で|足すと|いくらになり|"
    r"\u0645\u062c\u0645\u0648\u0639|\u0645\u0639\u0627|\u0625\u062c\u0645\u0627\u0644\u064a|\u0631\u0648\u06cc \u0647\u0645|\u062c\u0645\u0639", re.IGNORECASE)

# words that name nothing: of the question, of adding, of saying what something costs
_SMALL = set((
    "the a an my our of for and is are be was do does did i we you they how much what what's which will would can could please "
    "now then all it its that this these those there so me us cost costs pay pays paid paying price prices come comes to make makes "
    "amount amounts total together altogether sum add adds added up combined in tell calculate work out want wants ask asks have has thanks "
    "der die das den dem des ein eine einen einem einer mein meine meinen unser unsere unseren und ist sind wie viel wieviel was welche "
    "kostet kosten zahle zahlen zahlt bezahle beträgt betragen macht machen jetzt dann auf kommen kommt ich wir sie es für bitte zusammen "
    "zusammengerechnet insgesamt summe gesamt addiert da dort diese dieser dieses hoch liegt liegen bei von rechne wollen "
    "le la les l un une des du de d mon ma mes notre nos et est sont combien font fait quel quelle je j nous on ils y paie payons paye "
    "coûte coûtent coute maintenant alors ensemble total somme tout au à ça ce ces c cela pour élève revient demandent "
    "el los las lo una unos mi mis nuestro nuestra nuestros nuestras y cuánto cuanto cuesta cuestan es son suma suman sumar ahora entonces "
    "juntos juntas en pago pagamos esos esas estos estas eso qué allí piden por al del "
    "il i gli uno mio mia miei mie nostro nostra nostri nostre e ed è quanto costa costano fanno fa pago paghiamo adesso ora insieme "
    "totale somma tutto della dell dello delle dei degli di questi queste lì chiedono per "
    "o a os as um uma meu minha meus minhas nosso nossa nossos nossas é são quanto quanta custa custam custo pago pagamos pagar "
    "agora então juntos juntas soma somam somar somados todo do da dos das de no na nos nas em ao isso isto esse essa esses essas "
    "este esta estes estas qual quais lá pedem dá fica ficam eu nós favor tudo "
    "и в во на за с со по у к о об от до из для мой моя мое моё мои наш наша наше наши я мы вы они это эти этот эта то те "
    "сколько стоит стоят стоимость цена цены плачу платим платить заплатить оплатить выходит получается будет вместе всего "
    "итого сумма сумму сумме сложи сложите сложить посчитай посчитайте скажи скажите подскажи подскажите пожалуйста теперь "
    "сейчас тогда а же ли все всё там тут просят хотят спасибо какая какой какова общая общий составляет составляют нужно "
    "надо мне нам если "
    "का की के को में से पर और तथा है हैं था थी थे हो मेरा मेरी मेरे हमारा हमारी हमारे मैं हम आप वे यह ये वह वो कितना कितनी कितने क्या कुल "
    "मिलाकर मिला कर जोड़ जोड़कर जोड़ें जोड़िए जोड़ो योग टोटल राशि रक़म रकम ख़र्च खर्च क़ीमत कीमत दाम लगता लगती लगते लगेगा देता देती देते "
    "देना भुगतान करता करती करते करना होगा होगी होता होती होते हुआ अब तो फिर भी ही सब सभी कृपया बताइए बताएं बताएँ बताओ बता दीजिए दें दो "
    "मुझे हमें अगर वहाँ यहाँ इन उन इस उस लिए धन्यवाद चाहिए बनता बनती पड़ता पड़ती आता आती इनका इनकी उनका तीनों दोनों चारों पाँचों "
    "bir benim bizim ve ile ne kadar eder ediyor tutuyor tutar toplam toplamı toplamda birlikte şimdi bu o lütfen için ödüyorum ödüyoruz "
    "fiyat fiyatı istiyorlar orada "
    "\u0643\u0645 \u0645\u0627 \u0647\u0648 \u0647\u064a \u0647\u0630\u0627 \u0647\u0630\u0647 \u0648 \u0641\u064a \u0645\u0646 \u0645\u062c\u0645\u0648\u0639 \u0645\u0639\u0627 \u0627\u0644\u0622\u0646 \u0625\u062c\u0645\u0627\u0644\u064a \u0627\u0644\u0645\u062c\u0645\u0648\u0639 \u064a\u0643\u0644\u0641 \u062a\u0643\u0644\u0641 \u064a\u0628\u0644\u063a \u0646\u062f\u0641\u0639 \u0623\u062f\u0641\u0639 \u0625\u064a\u0647 \u0647\u0646\u0627\u0643 \u064a\u0643\u0648\u0646 \u0644\u0640 \u0644 "
    "\u0686\u0642\u062f\u0631 \u0686\u0646\u062f \u0627\u0633\u062a \u0647\u0633\u062a \u0645\u06cc \u0634\u0648\u062f \u0645\u06cc\u200c\u0634\u0648\u062f \u0634\u0648\u062f \u0634\u062f \u0648 \u0631\u0648\u06cc \u0647\u0645 \u062c\u0645\u0639 \u0645\u062c\u0645\u0648\u0639 \u062d\u0627\u0644\u0627 \u0627\u06cc\u0646 \u0622\u0646 \u062a\u0627 \u0645\u0627 \u0645\u0646 \u0631\u0627 \u0631\u0648 \u0628\u0631\u0627\u06cc \u06cc \u0627\u06cc \u0647\u0627 \u0647\u0627\u06cc \u06a9\u0644 \u0645\u0628\u0644\u063a \u0622\u0646\u062c\u0627 \u062f\u0647\u0645 \u062f\u0647\u06cc\u0645 \u0647\u0632\u06cc\u0646\u0647\u200c\u0627\u0634 "
).split())
# Ukrainian, the same words
_SMALL |= set((
    "і в во на за з із зі по у до від для мій моя моє мої наш наша наше наші я ми ви вони це ці цей ця той ті скільки коштує коштують вартість "
    "ціна ціни плачу платимо платити заплатити оплатити сплатити виходить буде разом усього всього загалом підсумок сума суму сумі склади "
    "складіть порахуй порахуйте скажи скажіть підкажи підкажіть будь ласка тепер зараз тоді а ж чи все там тут просять хочуть дякую який яка "
    "яке загальна загальний становить становлять потрібно треба мені нам якщо але помилка помилився помилилася виправлення поправка замість "
    "вибачте або ні не"
).split())
# the words of a correction: "the rent is not 870 but 895", "I made a mistake earlier"
_SMALL |= set((
    "नहीं बल्कि ग़लती गलती सुधार माफ़ माफ कीजिए जगह दरअसल असल या तक "
    "not but mistake correction corrected wrong actually sorry instead earlier by about nicht sondern korrektur statt doch pas mais correction "
    "or to oder bis ou o u oppure fino hasta jusqu veya ya da \u0623\u0648 \u06cc\u0627 \u062a\u0627 n sino no corrección non ma correzione não mas sim correção errei erro desculpe desculpa até не но ошибка ошибся ошиблась исправление поправка вместо извините или değil düzeltme yerine \u0644\u064a\u0633 \u0644\u064a\u0633\u062a \u0628\u0644 \u062a\u0635\u062d\u064a\u062d \u0646\u06cc\u0633\u062a \u0646\u0647 \u0628\u0644\u06a9\u0647 \u0627\u0635\u0644\u0627\u062d \u06a9\u0646\u0645 \u0645\u06cc\u200c\u06a9\u0646\u0645"
).split()) - {"by", "about"}
# Indonesian: its small words are words or names elsewhere ("dan" is Dan, "kita" a German Kita, "saya" a Spanish skirt, "lima" a city),
# so they count only in a sentence that is Indonesian: one with a word no other language of the app has, or an amount in rupiah
_ID_TEXT = re.compile(
    r"\b(?:berapa(?:kah)?|dengan|untuk|adalah|rupiah|ribu|juta|miliar|sewa|kontrakan|tagihan|cicilan|angsuran|iuran|listrik|harga(?:nya)?|biaya(?:nya)?|bayar|membayar|"
    r"jumlah\w*|semuanya|seluruhnya|totalnya|tolong|sebesar|seharga|bulan|tahun|bukan|tidak|sudah|kalau)\b|\bRp\.?\s?\d|\bIDR\b", re.IGNORECASE)
_ID_SMALL = frozenset((
    "yang di ke dari untuk dan atau dengan serta sama itu ini adalah ialah saya aku kami kita anda kamu mereka dia nya ku mu berapa berapakah apa apakah "
    "harga harganya biaya biayanya bayar membayar dibayar bayarkan jumlah jumlahnya jumlahkan dijumlahkan menjumlahkan total totalnya totalkan ditotal semua "
    "semuanya seluruh seluruhnya keseluruhan bersama digabung digabungkan ditambah ditambahkan tambahkan tambah jadi jadinya menjadi sekarang lalu kemudian tolong "
    "mohon hitung hitungkan hitunglah beri tahu kasih ingin mau perlu harus punya ada sudah udah akan bisa dapat terima makasih kalau jika saja aja juga sih dong "
    "ya nih deh kok per tiap setiap sebesar senilai seharga rupiah rp idr ribu juta miliar milyar triliun rb jt sana situ sini minta meminta pada dalam oleh bagi "
    "sebagai tersebut tadi bulan tahun keduanya ketiganya keempatnya kelimanya "
    "bukan tapi tetapi melainkan salah keliru koreksi ralat maaf sebenarnya seharusnya sampai hingga tidak tdk nggak gak yaitu yakni").split())
_ID_AND = re.compile(r"(?<!\w)(?:dan|serta|sama|dengan|ditambah|tambah)(?!\w)", re.IGNORECASE)
_ID_COUNTS = {w: n for n, row in enumerate((
    "dua kedua keduanya", "tiga ketiga ketiganya", "empat keempat keempatnya", "lima kelima kelimanya", "enam keenam", "tujuh ketujuh", "delapan kedelapan",
    "sembilan kesembilan", "sepuluh kesepuluh"), 2) for w in row.split()}


def _parts(text: str, whole: Optional[str] = None) -> list:
    """The pieces of text between its words for "and"; those of Indonesian only in an Indonesian sentence (whole)."""
    parts = _AND.split(text)
    if _ID_TEXT.search(text if whole is None else whole):
        parts = [q for p in parts for q in _ID_AND.split(p)]
    return parts



_SMALL_CJK = re.compile(
    r"加起来|一共|总共|合计|总和|总计|多少钱|是多少|多少|现在|请问|不是|而是|我们|我的|那辆|请|的|是|要|我|这|那|呢|吗|共|元$|"
    r"合わせて|合わせると|合計|全部で|足すと|いくら|になりますか|になります|になり|なりますか|ですか|でしょうか|ではなく|または|或者?|です|今|この|これ|私|"
    r"教えてください|ください|は|が|を|の|で|に|も|か$")
_CJK = re.compile("[\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff]")
_AND = re.compile(r"(?<!\w)(?:and|und|et|y|e|ed|ve|ile|и|і|та|й|\u0648|plus)(?!\w)|(?<![\u0900-\u0963\u0971-\u097f])(?:और|तथा|एवं|व)(?![\u0900-\u0963\u0971-\u097f])|\s+\u0648(?=\u0627\u0644|\u0625|\u0623)|[,;+&\u060c\u061b、，；]|"
                  r"(?<=[\u3040-\u30ff\u3400-\u9fff])(?:和|与|跟|以及|および|と|や)(?=[\u3040-\u30ff\u3400-\u9fff])", re.IGNORECASE)
_SENTENCE = re.compile(r"(?<=[.!?\u061f\u0964。！？])\s*(?=\S)")
_ASKS = re.compile(r"[?\u061f？]")
_PREFIX = re.compile(r"(?<!\w)[\u0648\u0641\u0628\u0643]?(?:\u0627\u0644|\u0644\u0644)(?=\w{2})")          # the Arabic article, joined to its word
# a word, in Hindi with its vowel signs (they are no letters for \w: "किराया" would be three words)
_LETTERS = re.compile(r"(?:[^\W\d_][\u0900-\u0903\u093a-\u094f\u0962\u0963]*)+|\d+")

# "the first month's rent", "die erste Miete": a monthly amount, once
_ONCE = re.compile(
    r"\b(?:the )?(?:first|one) month(?:'s|’s|s)?(?: of)?\b|\bfirst\b|\b(?:(?:für )?(?:den|einen|eine) )?(?:ersten?|einen) monat(?:s|es)?\b|\b(?:erste[nrs]?|eine) monatsmiete\b|\berste[nrs]?\b|"
    r"\b(?:du |d'un |un |le )?(?:premier )?mois\b(?! par)|\bpremi(?:er|ère)\b|\b(?:del? |un )?(?:primer )?mes\b|\bprimera?\b|"
    r"\b(?:del? |di un |un )?(?:primo )?mese\b|\bprim[oa]\b|\b(?:do |de um |um )?(?:primeiro )?(?<!por )(?<!ao )m[eê]s\b|\bprimeir[oa]\b|\b(?:за )?(?:перв\w+|один) месяц\w*\b|\bперв(?:ый|ая|ое|ую|ого)\b|\b(?:за )?(?:перш\w+|один) місяц\w*\b|\bперш(?:ий|а|е|у|ого)\b|\b(?:ilk|bir) ayın\b|\bilk ay\b|\bilk\b|"
    r"\b(?:untuk )?(?:bulan pertama|satu bulan)\b|\bpertama\b|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:पहल[ाेी] महीन[ाे]|एक महीन[ाे]|पहल[ाी])(?: क[ाेी])?(?![\u0900-\u0963\u0971-\u097f])|"
    r"第一个月|首月|第一月|一个月|最初の月|最初|初月分?|一か月分?|一ヶ月分?|(?:\u0627\u0644\u0634\u0647\u0631 )?\u0627\u0644\u0623\u0648\u0644|\b\u0623\u0648\u0644\b|\u0634\u0647\u0631 \u0648\u0627\u062d\u062f|\u0645\u0627\u0647 \u0627\u0648\u0644|\u06cc\u06a9 \u0645\u0627\u0647|\b\u0627\u0648\u0644\b", re.IGNORECASE)

_UNITS = {
    "month": (r"(?:a|per|each|every|the) month|monthly|(?:im|pro|je|jeden) monat|monatlich|(?:par|chaque) mois|mensuel\w*|(?:al|por|cada) mes|mensual\w*|"
              r"al mese|ogni mese|mensil\w*|(?:ao|por|cada|todo) m[eê]s|mensal|mensais|mensalmente|(?:в|за|каждый) месяц|ежемесячн\w+|помесячно|(?:на|за|кожен) місяць|щомісяч\w+|щомісяц\w+|ayda|aylık|her ay|(?:per|setiap|tiap) (?:bulan|bln)|sebulan|bulanan|/ ?(?:bulan|bln)|"
              r"(?:हर|प्रति) ?(?:महीन[ाे]|माह)|मासिक|माहवार|महीने (?:का|की|के|में)",
              r"每月|每个月|毎月|月々|月額|月(?=\s*$)|\u0641\u064a \u0627\u0644\u0634\u0647\u0631|\u0634\u0647\u0631\u064a\u0627|\u0643\u0644 \u0634\u0647\u0631|\u0645\u0627\u0647\u06cc|\u0645\u0627\u0647\u0627\u0646\u0647|\u062f\u0631 \u0645\u0627\u0647|\u0647\u0631 \u0645\u0627\u0647"),
    "year": (r"(?:a|per|each|every) year|yearly|annual\w*|(?:im|pro|je) jahr|jährlich\w*|par an|annuel\w*|(?:al|por) año|anual\w*|all['’]anno|annu[ao]\w*|(?:ao|por|cada) ano|(?:в|за|каждый) год|ежегодн\w+|годов\w+|(?:на|за|кожен) рік|щороку|щорічн\w+|річн\w+|(?:per|setiap|tiap) (?:tahun|thn)|setahun|tahunan|/ ?(?:tahun|thn)|(?:हर|प्रति) ?(?:साल|वर्ष)|सालाना|वार्षिक|साल (?:का|की|के|में)|"
             r"yılda|yıllık", r"每年|年间|年間|毎年|年(?=\s*$)|\u0641\u064a \u0627\u0644\u0633\u0646\u0629|\u0633\u0646\u0648\u064a\u0627|\u0633\u0627\u0644\u06cc|\u0633\u0627\u0644\u0627\u0646\u0647|\u062f\u0631 \u0633\u0627\u0644"),
    "other": (r"(?:a|per|each|every) (?:week|day|night|hour|person|piece|head|item|visit|lesson)|weekly|daily|nightly|hourly|each|apiece|"
              r"(?:हर|प्रति) ?(?:हफ़?्त[ाे]|सप्ताह|दिन|रात|घंट[ाे]|व्यक्ति)|रोज़?ाना|साप्ताहिक|दैनिक|"
              r"(?:pro|je|die|am|in der) (?:woche|tag|nacht|stunde|person|stück)|täglich|wöchentlich|stündlich|jeweils|"
              r"par (?:semaine|jour|nuit|heure|personne)|chacune?|(?:a la|al|el|la|por) (?:semana|día|noche|hora|persona)|cada un[oa]|"
              r"(?:a|al|alla|all['’]) ?(?:settimana|giorno|notte|ora|persona)|ciascun[oa]|(?:por|ao|à) (?:semana|dia|noite|hora|pessoa)|cada uma?|semanal|semanais|di[aá]ri[oa]s?|(?:в|за) (?:неделю|день|сутки|ночь|час)|(?:за|с|на) (?:человека|штуку|урок|занятие)|кажд(?:ый|ая|ое|ую)|еженедельн\w+|ежедневн\w+|(?:на|за) (?:тиждень|добу|ніч|годину)|(?:за|з|на) (?:людину|штуку|урок|заняття)|кожн(?:ий|а|е|у)|щотижн\w+|щоденн\w+|(?:per|setiap|tiap) (?:minggu|hari|malam|jam|orang|buah|biji|kali|pertemuan|kunjungan)|seminggu|sehari|semalam|sejam|mingguan|harian|masing-masing|/ ?(?:minggu|hari|malam|jam|orang)|haftada|haftalık|günde|günlük|gecelik|gecesi|saatlik|kişi başı\w*|tanesi",
              r"每(?:周|天|晚|小时|人|个|次)|一天|一晚|(?:一|毎)(?:日|晩|泊)|一人|時給|\u0641\u064a (?:\u0627\u0644\u064a\u0648\u0645|\u0627\u0644\u0623\u0633\u0628\u0648\u0639|\u0627\u0644\u0644\u064a\u0644\u0629|\u0627\u0644\u0633\u0627\u0639\u0629)|\u0644\u0644\u0634\u062e\u0635|"
              r"\u0631\u0648\u0632\u06cc|\u0634\u0628\u06cc|\u0647\u0641\u062a\u0647\u200c\u0627\u06cc|\u0633\u0627\u0639\u062a\u06cc|\u0631\u0648\u0632\u0627\u0646\u0647|\u0647\u0631 (?:\u0631\u0648\u0632|\u0634\u0628|\u0647\u0641\u062a\u0647|\u0633\u0627\u0639\u062a|\u0646\u0641\u0631)"),
}
_PERIOD = {k: re.compile(rf"(?<!\w)(?:{latin}|{other})(?!\w)|{'|'.join(p for p in other.split('|') if _CJK.search(p))}", re.IGNORECASE)
           for k, (latin, other) in ((k, v) for k, v in _UNITS.items() if k != "other")}
_PERIOD["other"] = re.compile(r"(?<!\w)(?:" + _UNITS["other"][0] + r"|\u0641\u064a (?:\u0627\u0644\u064a\u0648\u0645|\u0627\u0644\u0623\u0633\u0628\u0648\u0639|\u0627\u0644\u0644\u064a\u0644\u0629|\u0627\u0644\u0633\u0627\u0639\u0629)|\u0644\u0644\u0634\u062e\u0635|\u0631\u0648\u0632\u06cc|\u0634\u0628\u06cc|\u0647\u0641\u062a\u0647\u200c\u0627\u06cc|\u0633\u0627\u0639\u062a\u06cc|\u0631\u0648\u0632\u0627\u0646\u0647|\u0647\u0631 (?:\u0631\u0648\u0632|\u0634\u0628|\u0647\u0641\u062a\u0647|\u0633\u0627\u0639\u062a|\u0646\u0641\u0631))(?!\w)|"
                              r"每(?:周|天|晚|小时|人|个|次)|一天|一晚|(?:一|毎)(?:日|晩|泊)|一人|時給", re.IGNORECASE)

# behind an amount that is not the price itself: "£5 more", "20 € Rabatt", "10 € günstiger"
_NOT_THE_PRICE = re.compile(
    r"^\W{0,3}(?:(?:(?:रुपय[ेा]|रुपए) )?(?:ज़?्यादा|अधिक|कम|सस्त[ाेी]|मह[ँं]ग[ाेी]|छूट|डिस्काउंट|अतिरिक्त|वापस|ऊपर)(?![\u0900-\u0963\u0971-\u097f])|lebih|kurang|diskon|potongan|tambahan|kembalian|more|less|cheaper|dearer|off|discount|extra|higher|lower|back|mehr|weniger|günstiger|billiger|teurer|rabatt|nachlass|höher|niedriger|zurück|"
    r"de (?:plus|moins|más|menos|più|meno|descuento|remise|réduction|rabais)|di (?:più|meno|sconto)|a mais|a menos|de desconto|desconto|больше|меньше|дешевле|дороже|скидк\w+|сверху|більше|менше|дешевше|дорожче|знижк\w+|зверху|вище|нижче|назад|выше|ниже|обратно|mais|más|menos|moins|daha|indirim|fazla|eksik|"
    r"更|优惠|折扣|便宜|贵|高く|安く|値引|割引|\u0623\u0643\u062b\u0631|\u0623\u0642\u0644|\u062e\u0635\u0645|\u0632\u064a\u0627\u062f\u0629|\u0628\u06cc\u0634\u062a\u0631|\u06a9\u0645\u062a\u0631|\u062a\u062e\u0641\u06cc\u0641|\u06af\u0631\u0627\u0646|\u0627\u0631\u0632\u0627\u0646)", re.IGNORECASE)
# a range or a number of pieces: "£74-80", "£74 or 80", "2 x £74"
_RANGE_AFTER = re.compile(r"^\s*(?:[-–—~〜/x×*]|(?:or|oder|ou|o|oppure|veya|to|bis|à|a|hasta|até|или|до|або|чи|atau|sampai|hingga|s/d)\b|(?:या|से)(?=\s))\s*\d", re.IGNORECASE)
_RANGE_BEFORE = re.compile(r"\d\s*(?:[-–—~〜x×*]|times|mal|fois|veces|vezes|volte|kere|раза?|разів|kali|गुना|बार|या|से|(?:or|oder|ou|o|oppure|veya|to|bis|à|hasta|até|или|до|або|чи|atau|sampai|hingga)\b)\s*$", re.IGNORECASE)
_PERCENT = re.compile(r"\d\s*(?:%|\u066a|per ?cent|prozent|pour ?cent|por ?ciento|per ?cento|por ?cento|процент\w*|відсотк\w*|persen|prosen|प्रतिशत|फ़?ीसदी|パーセント|\u0641\u064a \u0627\u0644\u0645\u0626\u0629|\u0628\u0627\u0644\u0645\u0626\u0629|\u062f\u0631\u0635\u062f)|yüzde\s*\d|百分之", re.IGNORECASE)
_FOR = re.compile(r"^\s*(?:for|für|pour|por|para|per|untuk|buat)\s+", re.IGNORECASE)
_HEADING = re.compile(r"[:：]|(?<=[\u3040-\u30ff\u3400-\u9fff])は、")

_COUNTS = {w: n for n, row in enumerate((
    "two zwei deux dos due dois duas два две дві दो दोनों iki \u0627\u062b\u0646\u0627\u0646 \u0627\u062b\u0646\u064a\u0646 \u062f\u0648 两 两项 二 二つ", "three drei trois tres três tre три तीन तीनों üç \u062b\u0644\u0627\u062b\u0629 \u062b\u0644\u0627\u062b \u0633\u0647 三 三项 三つ", "four vier quatre cuatro quattro quatro четыре чотири चार चारों dört \u0623\u0631\u0628\u0639\u0629 \u0623\u0631\u0628\u0639 \u0686\u0647\u0627\u0631 四 四项 四つ",
    "five fünf cinq cinco cinque пять п'ять पाँच पांच पाँचों पांचों beş beşi \u062e\u0645\u0633\u0629 \u062e\u0645\u0633 \u067e\u0646\u062c 五 五项 五つ", "six sechs seis sei шесть шість छह छः altı \u0633\u062a\u0629 \u0633\u062a \u0634\u0634 六 六项 六つ", "seven sieben sept siete sette sete семь сім सात yedi \u0633\u0628\u0639\u0629 \u0633\u0628\u0639 \u0647\u0641\u062a 七 七项 七つ",
    "eight acht huit ocho otto oito восемь вісім आठ sekiz \u062b\u0645\u0627\u0646\u064a\u0629 \u062b\u0645\u0627\u0646 \u0647\u0634\u062a 八 八项 八つ", "nine neun neuf nueve nove девять дев'ять नौ dokuz \u062a\u0633\u0639\u0629 \u062a\u0633\u0639 \u0646\u0647 九 九项 九つ", "ten zehn dix diez dieci dez десять десять दस on \u0639\u0634\u0631\u0629 \u0639\u0634\u0631 \u062f\u0647 十 十项 十个"), 2)
    for w in row.split()}
_CJK_COUNT = re.compile("([二两三四五六七八九十]|\\d{1,2})(?:项|つ|个|個|笔|件)")


class Said(NamedTuple):
    """An amount of one sentence of the user and what the sentence calls it."""
    value: Decimal
    code: str
    shown: str
    parts: tuple        # sign in front, number as written, what stands between, sign behind
    name: object        # the words of its name (frozenset), or the name itself in Chinese and Japanese
    period: str         # "", "month", "year" or "other"
    old: bool           # "not 870"
    sure: bool          # it is the price of the thing named: no question, no "£5 more"
    corrects: bool
    turn: int
    message: str


class Sum(NamedTuple):
    items: list         # Said
    total: str
    value: Decimal
    period: str
    calculation: str


def _fold(text: str) -> str:
    # NFC: one spelling for a Hindi letter with its dot ("क़" as one sign or as two)
    return _PREFIX.sub("", unicodedata.normalize("NFC", str(text or "")).replace("İ", "i").replace("’", "'")).casefold()


def _name(text: str, whole: Optional[str] = None):
    """What a piece of text names: frozenset of words, a string in Chinese and Japanese; empty when it names nothing."""
    indonesian = bool(_ID_TEXT.search(text if whole is None else whole))
    for rx in _PERIOD.values():
        text = rx.sub(" ", text)
    if _CJK.search(text):
        return re.sub(r"[\W_]+", "", _SMALL_CJK.sub("", text))
    return frozenset(w for w in _LETTERS.findall(_fold(text)) if w not in _SMALL_FOLDED and not (indonesian and w in _ID_SMALL))


_SMALL_FOLDED = {_fold(w) for w in _SMALL} | {w for w in _SMALL}


def _same(a: str, b: str) -> bool:
    """"kira" and "kirası", "depozito" and "depozitonun"; never "auto" and "autoversicherung"."""
    a, b = sorted((a, b), key=len)
    return a == b or (len(a) >= 4 and len(b) - len(a) <= 4 and b.startswith(a))


def _within(part, whole, same=_same) -> bool:
    """Every word of part is in whole."""
    if isinstance(part, str) or isinstance(whole, str):
        return isinstance(part, str) and isinstance(whole, str) and bool(part) and part in whole
    return bool(part) and all(any(same(w, x) for x in whole) for w in part)


def _touches(name, text: str) -> bool:
    other = _name(text)
    if isinstance(name, str) or isinstance(other, str):
        return isinstance(name, str) and isinstance(other, str) and name in other
    return any(_same(w, x) for w in name for x in other)


def _period(sentence: str, before: str, after: str, alone: bool, rate: bool) -> str:
    for kind, rx in _PERIOD.items():
        if alone and rx.search(sentence):
            return kind
        if rx.match(after.lstrip(" ,(").replace("net ", "")) or any(m.end() >= len(before.rstrip()) for m in rx.finditer(before)):
            return kind
    return "other" if rate else ""


def _amounts(sentence: str, corrects: bool, turn: int, message: str) -> List[Said]:
    plain = normalize_digits(sentence)
    found = [m for m in ds.AMOUNT.finditer(plain)]
    out, start = [], 0
    for k, m in enumerate(found):
        written, value, code = ds.amount_parts(m, plain)
        end = found[k + 1].start() if k + 1 < len(found) else len(plain)
        before, after = plain[start:m.start()], plain[m.end():end]
        start = m.end()
        if value is None:
            continue
        heading = list(_HEADING.finditer(before))
        # behind another amount only the last part is its name: "74 on weekdays, 80 on Sundays" leaves the 80 without one
        name = _name(before[heading[-1].end():] if heading else _parts(before, plain)[-1] if out else before, plain)
        behind = _FOR.match(after)
        if behind and not name:          # "64 pounds for a new chain"
            rest = re.split(r"[,;.\u060c]", after[behind.end():])[0]
            name = _name(_parts(rest, plain)[0], plain)
        old = bool(sc._NOT_BEFORE.search(plain[:m.start()]) or sc._NOT_AFTER.search(after))
        if not name and out and (out[-1].old or old):
            name = out[-1].name                  # "the rent is not 870 but 895"
        n = "n1" if m.group("n1") else "n2"
        head, tail = (m.group("c1") or "").strip(), (m.group("c2") or "").strip()
        gap = " " if re.search(r"\s", sentence[m.end(n):m.end()].strip("\n") or "") or (head and re.search(r"\s", sentence[m.start():m.start(n)])) else ""
        out.append(Said(Decimal(value), code or "", sentence[m.start():m.end()].strip(), (head, sentence[m.start(n):m.end(n)].strip(), gap, tail), name,
                        _period(plain, before, after, len(found) == 1, ds.is_rate(plain, m)), old,
                        not _ASKS.search(sentence) and not _NOT_THE_PRICE.match(after)
                        and not _RANGE_AFTER.match(plain[m.end():]) and not _RANGE_BEFORE.search(plain[:m.start()]), corrects, turn, message))
    return [s._replace(corrects=s.corrects or any(o.old for o in out)) for s in out]


def _read(turns: list) -> list:
    """(the amounts, the sentence, the turn) for every sentence the user wrote."""
    from app.services.memory_service import addresses_ai
    out = []
    for i, t in enumerate(turns):
        if not t.user or t.scam:
            continue
        for line in t.text.splitlines():
            before = ""
            for sentence in sc._pieces(line):
                if not addresses_ai(sentence):
                    corrects = bool(sc._CORRECTS.search(sentence) or sc._CORRECTS.search(before))
                    out.append((_amounts(sentence, corrects, i, t.text), sentence, i))
                before = sentence
    return out


def _now(name, read: list) -> Optional[Said]:
    """The one amount the thing has now, None when there is none or it is not certain."""
    now = None
    for amounts, sentence, _ in read:
        for s in amounts:
            # the same name: nothing is missing and nothing more is said ("rent", not "rent increase")
            if s.name == name or (s.name and _within(name, s.name) and _within(s.name, name)):
                if s.old:
                    if now and now.value == s.value:
                        now = now._replace(old=True)
                elif not s.sure:
                    if not now or now.value != s.value:
                        return None
                elif now is None or now.old or now.value == s.value or s.corrects:
                    now = s._replace(period=s.period or (now.period if now else ""))
                else:
                    return None
            elif now is None or s.value != now.value:
                if _overlap(name, s.name) if s.name else _touches(name, s.message):
                    return None
                if (s.corrects or len(amounts) == 1) and _touches(name, sentence):
                    return None                  # about this thing, in words that were not understood
            elif s.old and (not s.name or _overlap(name, s.name)):
                return None                      # "not 895", and it is not clear of what
        if now and not amounts and _touches(name, sentence):
            plain = normalize_digits(sentence)
            if _PERCENT.search(plain) or any(v.kind == "num" and now.value not in v.key for v in cv.values(sentence)):
                return None                      # "the rent is 910 now", "the rent goes up by 5 per cent"
    return None if now is None or now.old or not now.code else now


def _overlap(name, other) -> bool:
    if isinstance(name, str) or isinstance(other, str):
        return isinstance(name, str) and isinstance(other, str) and (name in other or other in name)
    return any(_same(w, x) for w in name for x in other)


def _count(question: str):
    """(how many things the question says there are, the question without that number)"""
    m = _CJK_COUNT.search(question)
    if m:
        n = int(m.group(1)) if m.group(1).isdigit() else _COUNTS[m.group(1)]
        return n, question[:m.start()] + " " + question[m.end():]
    for m in _LETTERS.finditer(normalize_digits(question)):
        n = int(m.group(0)) if m.group(0).isdigit() else _COUNTS.get(_fold(m.group(0)), _COUNTS.get(m.group(0))) or (_ID_COUNTS.get(_fold(m.group(0))) if _ID_TEXT.search(question) else None)
        if n:
            return n, question[:m.start()] + " " + question[m.end():]
    return None, question


def _list_of(question: str, read: list, last: int) -> Optional[list]:
    """The names of the things in the user's list the question means by its title and its length, or by "these five"
    right behind it."""
    count, rest = _count(question)
    if not count or not 2 <= count <= MAX_ITEMS:
        return None
    title, found = _name(rest, question), []
    starts = lambda a, b: a == b or (min(len(a), len(b)) >= 4 and (a.startswith(b) or b.startswith(a)))  # noqa: E731
    for amounts, sentence, turn in read:
        if len(amounts) != count or not all(s.name and s.sure and not s.old for s in amounts) or len({s.period for s in amounts}) != 1:
            continue
        first = normalize_digits(sentence).find(normalize_digits(amounts[0].shown))
        head = _HEADING.search(sentence[:first])
        if (head and _within(title, _name(sentence[:head.start()], sentence), starts)) if title else turn == last:
            found.append(amounts)
    return found[0] if len(found) == 1 else None


def _named(question: str) -> Optional[list]:
    """(name, counts once) of every thing the question names, None when a part of it cannot be one."""
    out = []
    for part in _parts(question):
        once = bool(_ONCE.search(part))
        name = _name(_ONCE.sub(" ", part), question)
        if name:
            out.append((name, once))
        elif once:
            return None
    return out if 2 <= len(out) <= MAX_ITEMS else None


def _write(value: Decimal, items: list, language: str) -> str:
    """The total written as the user writes amounts: the signs, the separators and the digits of the items."""
    group = point = None
    for s in items:
        number = s.parts[1]
        if m := re.search(r"[.,\u066b](?=[^.,\s]{1,2}$)", number):
            point = m.group(0)
        if m := re.search(r"([., \u00a0\u202f'\u2019\u066c])(?=[^.,\s]{3}(?!\d))", number):
            group = m.group(1)
    comma = language in ("de", "fr", "es", "it", "pt", "ru", "uk", "id", "tr")
    space = language in ("fr", "ru", "uk")  # groups of three behind a space
    if group is None:
        group = {",": " " if space else ".", "\u066b": "\u066c", ".": ","}.get(point) or ("\u00a0" if space else "." if comma else ",")
    if point is None:
        point = {".": ",", ",": ".", "\u066c": "\u066b"}.get(group) or ("," if comma else ".")
    text = f"{value:,.2f}" if value != value.to_integral_value() else f"{value:,.0f}"
    if language == "hi":  # India, in Hindi only: the last three digits, then groups of two ("1,25,000")
        text = re.sub(r"^[\d,]+", lambda m: re.sub(r"(?<=\d)(?=(?:\d{2})*\d{3}$)", ",", m.group(0).replace(",", "")), text)
    text = text.replace(",", "\0").replace(".", point).replace("\0", group)
    zero = next((z for z in (0x660, 0x6F0) if any(z <= ord(c) <= z + 9 for s in items for c in s.parts[1])), None)
    if zero:
        text = re.sub(r"\d", lambda m: chr(zero + int(m.group(0))), text)
    head, _, gap, tail = items[0].parts
    return f"{head}{gap if not tail else ''}{text}{gap if tail else ''}{tail}"


def total_of(question: str, turns: list, passages: str = "", language: str = "") -> Optional[Sum]:
    """The total the question asks for, None unless everything about it is certain. turns: summary_check.turns of the
    chat before the question."""
    question = " ".join(str(question or "").split())
    if len(question) > MAX_QUESTION or not TOTAL.search(question) or ds.AMOUNT.search(normalize_digits(question)):
        return None
    sentences = _SENTENCE.split(question)
    asks = [s for s in sentences if TOTAL.search(s)]
    if len(asks) != 1 or any(_name(s) for s in sentences if s != asks[0]):
        return None
    read = _read(turns)
    last = max((i for i, t in enumerate(turns) if t.user), default=-1)
    listed = _list_of(asks[0], read, last)
    wanted = [(s.name, False) for s in listed] if listed else _named(asks[0])
    if not wanted:
        return None
    items = [_now(name, read) for name, _ in wanted]
    if any(s is None for s in items) or len({(s.turn, s.shown, s.name) for s in items}) != len(items) or len({s.code for s in items}) != 1:
        return None
    if listed:
        period = listed[0].period
    else:
        periods = {"" if once and s.period == "month" else s.period for s, (_, once) in zip(items, wanted)}
        if len(periods) != 1:
            return None
        period = periods.pop()
    asked = {kind for kind, rx in _PERIOD.items() if rx.search(_ONCE.sub(" ", asks[0]))}
    if asked - {period}:
        return None                              # "in a year", of amounts that are for a month
    if period == "other" or _other_in(passages, [(name, s) for s, (name, _) in zip(items, wanted)]):
        return None
    value = sum(s.value for s in items)
    total = _write(value, items, (language or "").lower()[:2])
    back = [ds.amount_parts(m)[1] for m in ds.AMOUNT.finditer(normalize_digits(total))]
    if len(back) != 1 or back[0] is None or Decimal(back[0]) != value:
        return None                              # it would be read as another number
    return Sum(items, total, value, period, " + ".join(s.shown for s in items) + " = " + total)


def _other_in(passages: str, items: list) -> bool:
    """A document of this question has another amount for one of the things."""
    if not (passages or "").strip():
        return False
    from app.services import amount_facts
    return any(_within(name, _name(i.label)) and i.value != s.value for i in amount_facts._items(passages) for name, s in items)


def reminder(found: Optional[Sum]) -> str:
    if not found:
        return ""
    per = {"month": " a month", "year": " a year"}.get(found.period, "")
    return (f"The total the question asks for, worked out by StarkLLM from the amounts the user gave in this chat: {found.calculation}{per}. Show "
            "this calculation in the answer with the names of the amounts and give exactly this total, never add yourself.")


def for_chat(ct) -> Optional[Sum]:
    """The total for the question of this turn (api/chat.py), kept as ct._sum. Never raises."""
    ct._sum = None
    try:
        question = getattr(getattr(ct, "req", None), "message", "") or ""
        chat, db = getattr(ct, "chat_obj", None), getattr(ct, "db", None)
        if chat is None or db is None or len(question) > MAX_QUESTION or not TOTAL.search(question):
            return None
        from app.db import models
        rows = db.query(models.Message).filter(models.Message.chat_id == chat.id)
        if getattr(ct, "user_msg", None) is not None:
            rows = rows.filter(models.Message.id < ct.user_msg.id)
        rows = rows.order_by(models.Message.id.desc()).limit(MAX_MESSAGES + 1).all()[::-1]
        if len(rows) <= MAX_MESSAGES:
            passages = "\n".join(t or "" for t in (getattr(ct, "ws_context", ""), getattr(ct, "kb_context", "")))
            ct._sum = total_of(question, sc.turns(rows), passages, getattr(ct.req, "language", "") or "")
    except Exception as e:
        logger.warning(f"sum not worked out: {e}")
    return ct._sum


TEXTS = {
    "en": "Calculated by StarkLLM", "de": "Von StarkLLM berechnet", "fr": "Calculé par StarkLLM", "es": "Calculado por StarkLLM",
    "it": "Calcolato da StarkLLM", "pt": "Calculado pelo StarkLLM", "ru": "Рассчитано StarkLLM", "uk": "Розраховано StarkLLM", "hi": "StarkLLM ने जोड़ा", "id": "Dihitung oleh StarkLLM", "tr": "StarkLLM hesapladı", "zh": "由 StarkLLM 计算", "ja": "StarkLLM による計算",
    "ar": "\u062d\u0633\u0628\u0647 StarkLLM", "fa": "\u0645\u062d\u0627\u0633\u0628\u0647\u200c\u06cc StarkLLM",
}
PER_MONTH = {"en": "a month", "de": "im Monat", "fr": "par mois", "es": "al mes", "it": "al mese", "pt": "por mês", "ru": "в месяц", "uk": "на місяць", "hi": "हर महीने", "id": "per bulan", "tr": "ayda", "zh": "每月", "ja": "毎月", "ar": "\u0641\u064a \u0627\u0644\u0634\u0647\u0631",
             "fa": "\u062f\u0631 \u0645\u0627\u0647"}
PER_YEAR = {"en": "a year", "de": "im Jahr", "fr": "par an", "es": "al año", "it": "all'anno", "pt": "por ano", "ru": "в год", "uk": "на рік", "hi": "हर साल", "id": "per tahun", "tr": "yılda", "zh": "每年", "ja": "毎年", "ar": "\u0641\u064a \u0627\u0644\u0633\u0646\u0629",
            "fa": "\u062f\u0631 \u0633\u0627\u0644"}


def line(found: Optional[Sum], answer: str, language: Optional[str]) -> str:
    """The calculation under an answer that does not show it, or ""."""
    if not found:
        return ""
    there = {k for v in cv.values(answer or "") if v.kind == "num" for k in v.key}
    if all(v in there for v in [found.value] + [s.value for s in found.items]):
        return ""
    code = (language or "").lower().split("-")[0]
    code = code if code in TEXTS else "en"
    per = {"month": PER_MONTH, "year": PER_YEAR}.get(found.period)
    shown = f"\u2066{found.calculation}\u2069" if code in ("ar", "fa") else found.calculation       # left to right, also in RTL text
    return f"\n\n**{TEXTS[code]}{'：' if code in ('zh', 'ja') else ':'}** {shown}" + (f" ({per[code]})" if per else "")


def after_notes(ct, language: Optional[str], notes):
    """The notes after the answer (api/chat.py, _call_prepare) with the calculation in front of them."""
    def run(answer: str) -> str:
        shown = line(getattr(ct, "_sum", None), answer, language)
        return shown + notes(_without_total(answer, ct._sum) if shown else answer)
    return run


def _without_total(answer: str, found: Sum) -> str:
    """The answer without the model's own total. The calculation stands under it; the note of payment_check would call the same
    amount badly read and send the user to a paper letter that does not hold it."""
    known = {found.value} | {s.value for s in found.items}

    def one(sentence: str) -> str:
        plain = normalize_digits(sentence)
        if not TOTAL.search(sentence) or len(plain) != len(sentence):
            return sentence
        for m in reversed(list(ds.AMOUNT.finditer(plain))):
            value = ds.amount_parts(m, plain)[1]
            if value is not None and Decimal(value) not in known:
                sentence = sentence[:m.start()] + sentence[m.end():]
        return sentence
    return "".join(one(s) for s in re.split(r"(?<=[.!?\u061f\u3002\uff01\uff1f])(?=\s|[^\d\s])|(?<=\n)", answer))
