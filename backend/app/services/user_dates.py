"""A date of the user that the answer gives back with another month or year is put right in the answer itself.

MSI 19 Dec 2026 (27B): the user's "3 April" came back as "3 May". Such a date stands in no document and is worked out by
nobody; it is a copying slip. weekday_fix.py calls this before it looks at the weekdays, so the weekday follows the date.

A wrong correction is worse than none, so the date is replaced only when ALL of this holds:
* it differs from exactly one date the user wrote in the month alone or in the year alone, in the same calendar;
* it stands nowhere in what the model was given (documents, web pages, tool results, the worked-out dates, earlier
  answers), and the user and the documents do not even name its month (or year);
* it is the only date of its sentence, and the answer has not given the user's own date;
* the sentence is about the same matter: it shares a word with what the user wrote around the date, and more than with
  what stands around any other date of the user;
* nothing near it, in the question or in what the user wrote since, speaks of another date: later, next, instead,
  moved, every month, a period of months or years, "or", "not", an end where the user gave a beginning; a year is put right only for a day that does not come back every year (no birthday).
A date with a short month name, an Islamic date and "03/05/2027" (which number is the month?) are left alone. Arabic and
Persian script as escapes (docs/RULES.md, R2).
"""
import re
from typing import List, NamedTuple, Optional

from app.services import date_check, date_facts, locale_rules, reply_letters
from app.services.locale_rules import normalize_digits

# words that speak of another date than the one the user gave (the whole word, or its beginning with *)
_OTHER = {
    "en": "later after next following until till within deadline* latest instead new move* moving postpon* reschedul* shift* delay* "
          "chang* every each month* year* annual* yearly again repeat* remind* exten* renew* anniversar* previous* last earlier ago "
          "before between through period* or not never if suggest* alternativ* example* plan* schedules instal* "
          "correct* wrong typo quarter* calculat* count* usually recurring follow-up second third another other",
    "de": "später nach nächst* folgend* bis innerhalb binnen frist* spätestens statt stattdessen neu* verschieb* verschob* verleg* "
          "geändert* änder* jede* monat* jahr* jähr* wieder* erinner* verläng* vorherig* letzt* früher vor zwischen zeitraum "
          "oder nicht kein* nie wenn falls vorschlag* beispiel* alternativ* plan* rate* korrekt* falsch* tippfehler "
          "quartal* berechn* gerechnet zweit* dritt* ander* weitere* folgetermin*",
    "fr": "tard après prochain* suivant* jusqu* délai* échéance limite plutôt nouveau* nouvel* déplac* report* décal* chang* chaque tous "
          "toutes mois an ans année* annuel* mensuel* encore rappel* prolong* renouvel* précédent* dernier* dernière* tôt avant entre "
          "période* ou pas non jamais si suggèr* propos* exemple* plan* versement* corrig* erreur* faux trimestre* "
          "calcul* deuxième second* troisième autre*",
    "es": "después tarde próxim* siguiente* hasta plazo* límite nuevo* nueva* cambi* mover* movid* movió aplaz* pospon* pospuest* "
          "retras* cada todos todas mes meses mensual* año* anual* vez recordatorio* recuerd* prorrog* prórroga* renov* anterior* últim* "
          "antes hace entre período* periodo* o no nunca si suger* propon* ejemplo* plan* cuota* corrig* error* "
          "trimestre* calcul* segund* tercer* otro* otra* vez lugar",
    "it": "dopo tardi prossim* seguent* successiv* fino entro scadenz* termine nuov* spost* rinvi* posticip* cambi* ogni tutti tutte mese "
          "mesi mensil* anno anni annual* ancora ricord* promemoria prorog* rinnov* precedent* ultim* prima fa tra fra periodo* o oppure "
          "non no mai se sugger* propon* esempio* piano* rata rate corre* errore* sbagliat* trimestr* calcol* "
          "second* terz* altr* invece",
    "pt": "depois após próxim* seguinte* até dentro prazo* vencimento limite novo* nova* mud* adia* adiad* remarc* "
          "alter* cada todos todas mês meses mensal* ano anos anual* novamente lembr* prorrog* renov* anterior* últim* antes "
          "entre período* ou não nunca se suger* propo* exemplo* plano* parcela* prestaç* corrig* erro* errad* trimestr* "
          "calcul* segundo terceir* outro* outra* vez lugar invés",
    "uk": "пізніше після наступн* найближч* до протягом строк* термін* крайн* замість нов* перен* відклад* відтерм* зсун* затрим* змін* "
          "кожн* місяц* щомісяч* рік року роки років щорічн* знову повтор* нагад* продовж* попередн* минул* останн* раніше назад перед між "
          "період* або чи не ні ніколи якщо пропон* наприклад приклад* план* розстрочк* внес* виправ* помил* неправильн* квартал* розрах* "
          "порах* друг* трет* інш* інакше",
    "hi": "बाद अगल* आगे तक भीतर अंदर अंतिम आख़िरी आखिरी बजाय जगह नय* नई नए बदल* टाल* स्थगित देर हर प्रति महीन* माह मासिक साल सालों वर्ष "
          "वर्षों सालाना वार्षिक फिर दोबारा याद रिमाइंडर बढ़ा* बढ़* पिछल* पहले बीच अवधि या नहीं न ना मत कभी अगर यदि सुझाव* उदाहरण* जैसे "
          "योजना* किस्त* क़िस्त* सुधार* ग़लत* गलत* तिमाही हिसाब गिन* दूसर* तीसर* अन्य वरना",
    "ru": "позже после следующ* ближайш* до течение срок* крайн* вместо нов* перен* отлож* отклад* сдвин* задерж* измен* "
          "кажд* месяц* ежемесячн* год года году лет ежегодн* снова опять повтор* напомн* напомин* продл* предыдущ* прошл* "
          "последн* раньше ранее назад перед между период* или не нет никогда если предлож* предлага* например пример* "
          "план* рассрочк* взнос* исправ* ошиб* неверн* опечатк* квартал* рассчит* посчит* втор* трет* друг* иначе",
    "id": "setelah sesudah kemudian nanti berikut* depan mendatang sampai hingga paling selambat* tenggat batas jatuh tempo pengganti "
          "baru diganti* mengganti* berubah diubah* mengubah* ditunda* menunda* penundaan diundur* dimajukan digeser* setiap tiap bulan bulanan "
          "tahun tahunan lagi kembali pengingat ingatkan diingatkan* diperpanjang* perpanjang* sebelum* lalu kemarin antara periode atau tidak "
          "tak bukan belum jangan jika kalau apabila saran* menyarankan misal* contoh* rencana* cicilan angsuran koreksi salah keliru "
          "triwulan kuartal dihitung menghitung kedua ketiga lain lainnya alih-alih",
    "tr": "sonra* ertesi gelecek önümüzdeki kadar içinde süre* yerine yeni* taşı* ertele* değiş* her ay ayda aylık aydır ayı yıl* sene* "
          "tekrar* hatırla* uzat* yenile* önceki son önce arasında dönem* veya ya yahut değil* yok hayır eğer olabilir* olurdu öner* örne* "
          "plan* taksit* düzelt* yanlış* çeyrek* hesapla* ikinci* üçüncü* başka diğer*",
    "ar": "*\u0628\u0639\u062f* *\u0644\u0627\u062d\u0642* *\u0642\u0627\u062f\u0645* *\u0645\u0642\u0628\u0644* *\u062a\u0627\u0644\u064a* *\u062d\u062a\u0649* *\u062e\u0644\u0627\u0644* *\u0645\u0647\u0644\u0629* *\u0628\u062f\u0644* *\u062c\u062f\u064a\u062f* *\u062a\u0623\u062c\u064a\u0644* *\u062a\u0623\u062c\u0644* *\u0646\u0642\u0644* *\u062a\u063a\u064a\u064a\u0631* *\u062a\u063a\u064a\u0631* *\u0643\u0644* *\u0634\u0647\u0631* *\u0623\u0634\u0647\u0631* *\u0634\u0647\u0648\u0631* *\u0633\u0646\u0629* *\u0633\u0646\u0648\u0627\u062a* *\u0633\u0646\u0648\u064a* "
          "*\u0639\u0627\u0645* *\u0623\u0639\u0648\u0627\u0645* *\u0645\u062c\u062f\u062f* *\u062a\u0630\u0643\u064a\u0631* *\u062a\u0645\u062f\u064a\u062f* *\u062a\u062c\u062f\u064a\u062f* *\u0633\u0627\u0628\u0642* *\u0645\u0627\u0636\u064a* *\u0623\u062e\u064a\u0631* *\u0642\u0628\u0644* *\u0628\u064a\u0646* *\u0641\u062a\u0631\u0629* \u0623\u0648 *\u0644\u064a\u0633* \u0644\u0627 \u0644\u0645 \u0644\u0646 \u063a\u064a\u0631 \u0625\u0630\u0627 \u0644\u0648 *\u0627\u0642\u062a\u0631\u062d* *\u0645\u062b\u0627\u0644* *\u062e\u0637\u0629* *\u0642\u0633\u0637* *\u0623\u0642\u0633\u0627\u0637* *\u062a\u0635\u062d\u064a\u062d* *\u062e\u0637\u0623* *\u062d\u0633\u0627\u0628* *\u062b\u0627\u0646\u064a* *\u062b\u0627\u0644\u062b* *\u0622\u062e\u0631*",
    "fa": "\u0628\u0639\u062f* \u067e\u0633 *\u0622\u06cc\u0646\u062f\u0647* *\u0628\u0639\u062f\u06cc* \u062a\u0627 \u0638\u0631\u0641 *\u0645\u0647\u0644\u062a* \u062c\u0627\u06cc \u062c\u062f\u06cc\u062f* *\u062a\u0639\u0648\u06cc\u0642* *\u0645\u0646\u062a\u0642\u0644* *\u062c\u0627\u0628\u062c\u0627* *\u062c\u0627\u0628\u0647* \u062a\u063a\u06cc\u06cc\u0631* \u0647\u0631 \u0645\u0627\u0647* \u0645\u0627\u0647\u0647 \u0645\u0627\u0647\u0627\u0646\u0647 \u0633\u0627\u0644* \u0633\u0627\u0644\u0627\u0646\u0647 *\u062f\u0648\u0628\u0627\u0631\u0647* *\u06cc\u0627\u062f\u0622\u0648\u0631* "
          "*\u062a\u0645\u062f\u06cc\u062f* \u0642\u0628\u0644* \u067e\u06cc\u0634* *\u06af\u0630\u0634\u062a\u0647* \u0622\u062e\u0631* \u0628\u06cc\u0646 *\u062f\u0648\u0631\u0647* \u06cc\u0627 \u0646\u0647 \u0646\u06cc\u0633\u062a \u0646\u0628\u0648\u062f *\u0646\u0645\u06cc* \u0627\u06af\u0631 *\u067e\u06cc\u0634\u0646\u0647\u0627\u062f* \u0645\u062b\u0627\u0644* *\u0628\u0631\u0646\u0627\u0645\u0647* *\u0642\u0633\u0637* *\u0627\u0642\u0633\u0627\u0637* *\u0627\u0635\u0644\u0627\u062d* *\u0627\u0634\u062a\u0628\u0627\u0647* *\u0645\u062d\u0627\u0633\u0628\u0647* \u062f\u0648\u0645 \u0633\u0648\u0645 \u062f\u06cc\u06af\u0631*",
    "zh": "之后 以后 然后 随后 下次 下一 下个 次月 直到 截止 期限 最晚 改 新的 推迟 延 移 每 个月 個月 本月 上个 去年 明年 后年 今年 周年 再次 提醒 续 以前 之前 上次 之间 期间 或 不 没 如果 若 建议 例如 比如 "
          "计划 分期 更正 错误 季度 计算 第二 第三 其他 另",
    "ja": "後 次回 次の 翌 来月 来年 昨年 今年 まで 以内 期限 締切 締め切り 代わり 新し 変更 延期 延長 移 毎 か月 ヶ月 カ月 ケ月 箇月 年間 周年 再度 再び リマインド 更新 以前 前回 前の 間 または あるいは もしくは "
          "ない ません もし 場合 提案 例えば 計画 分割 訂正 誤り 四半期 計算 二回目 三回目 別の 他の",
}
# the end of something: not the same date as its beginning, when only one of the two sides speaks of it
_END = {
    "en": "end* expir* cancel* terminat* finish* return* leav* conclu*", "de": "end* ablauf* abläuft läuft künd* gekünd* schluss* rückflug* rückkehr* abreis* beend*",
    "fr": "fin finit termin* expir* résili* retour* départ* prend", "es": "fin final* termin* venc* expir* cancel* vuelta regres* salida*",
    "it": "fine finisc* termin* scad* disdett* ritorno* partenza*",
    "pt": "fim final* termin* venc* expir* cancel* rescis* volta regress* retorno* saída* partida*", "ru": "конец конца конце оконч* заканч* законч* истек* истеч* отмен* расторг* расторж* возвращ* возврат* вернус* вернут* отъезд* уезж* уеха* вылет* заверш*",
    "uk": "кінець кінця кінці закінч* сплив* скасув* розірва* розірв* поверн* виїзд* виліт* вильот* заверш*",
    "hi": "अंत समाप्त* समाप्ति ख़त्म* खत्म* रद्द* कैंसिल* वापसी वापस लौट* रवानगी प्रस्थान छोड़* ख़ाली खाली",
    "id": "akhir berakhir* habis selesai batal* dibatalkan membatalkan pembatalan mengakhiri diakhiri pengakhiran pulang kembali kepulangan "
          "keberangkatan berangkat keluar pindah",
    "tr": "bit* sona iptal* dönüş* ayrıl* fesih* feshe*",
    "ar": "*\u0627\u0646\u062a\u0647\u0627\u0621* *\u064a\u0646\u062a\u0647\u064a* *\u062a\u0646\u062a\u0647\u064a* *\u0646\u0647\u0627\u064a\u0629* *\u0625\u0644\u063a\u0627\u0621* *\u0625\u0646\u0647\u0627\u0621* *\u0639\u0648\u062f\u0629*", "fa": "*\u067e\u0627\u06cc\u0627\u0646* *\u0627\u0646\u0642\u0636\u0627* *\u062a\u0645\u0627\u0645* *\u0644\u063a\u0648* *\u0641\u0633\u062e* *\u0628\u0631\u06af\u0634\u062a* *\u0628\u0627\u0632\u06af\u0634\u062a*",
    "zh": "结束 到期 终止 取消 解约 返回 回程", "ja": "終 満了 解約 キャンセル 帰 戻",
}
# what might be ("you could also come on ..."): looked for in the answer alone, "What should I bring?" is no other date
_MAY = {"en": "would could", "de": "würde* könnte*", "fr": "serait pourrait", "es": "sería podría", "it": "sarebbe potrebbe", "pt": "seria poderia", "id": "bisa dapat mungkin boleh", "ru": "мог* можно бы", "uk": "міг могл* мож* би", "hi": "सकते सकता सकती शायद"}
# a day that comes back every year: another year of it is another day
_YEARLY = re.compile("birth|जन्म|शादी|विवाह|सालगिरह|वर्षगा[ँं]ठ|рожден|родил|свадьб|народж|весілл|річниц|\\bborn\\b|geburt|geboren|naiss|\\bnée?\\b|cumplea|naci|complean|nascit|\\bnat[oa]\\b|doğ[ud]|\u0645\u064a\u0644\u0627\u062f|\u0648\u0644\u062f|\u062a\u0648\u0644\u062f|生日|出生|誕生|生まれ|"
                     "wedding|hochzeit|mariage|boda|matrimonio|evlen|\u0632\u0641\u0627\u0641|\u0632\u0648\u0627\u062c|\u0627\u0632\u062f\u0648\u0627\u062c|\u0639\u0631\u0648\u0633\u06cc|结婚|結婚", re.IGNORECASE)
# the user speaks of something of their own: a question with a date may otherwise ask about any day of the world
_OWN = {
    "en": "i i'm i've my our we", "de": "ich mein* unser* wir", "fr": "je j'ai mon ma mes notre nos nous", "es": "mi mis tengo nuestr* tenemos",
    "it": "mio mia miei mie ho nostr* abbiamo", "pt": "eu meu minha meus minhas tenho nosso* nossa* temos", "id": "saya aku gue gua kami kita", "ru": "я мой моя мое моё мои меня мне наш* мы нас нам", "uk": "я мій моя моє мої мене мені наш* ми нас нам", "hi": "मैं मैंने मेरा मेरी मेरे मुझे मुझको हम हमने हमारा हमारी हमारे हमें", "tr": "benim bizim *ımız* *imiz* *umuz* *ümüz* randevum* uçuşum* toplantım* sınavım* seyahatim* sözleşmem*", "ar": "\u0644\u062f\u064a \u0644\u062f\u064a\u0646\u0627 \u0639\u0646\u062f\u064a \u0639\u0646\u062f\u0646\u0627 \u0623\u0646\u0627 \u0646\u062d\u0646 *\u0645\u0648\u0639\u062f\u064a *\u0645\u0648\u0639\u062f\u0646\u0627 *\u0631\u062d\u0644\u062a\u064a *\u0631\u062d\u0644\u062a\u0646\u0627 *\u062d\u0641\u0644\u062a\u064a *\u0627\u0645\u062a\u062d\u0627\u0646\u064a *\u0627\u062c\u062a\u0645\u0627\u0639\u064a *\u0639\u0642\u062f\u064a", "fa": "\u0645\u0646 \u0645\u0627 \u062f\u0627\u0631\u0645 \u062f\u0627\u0631\u06cc\u0645 \u0648\u0642\u062a\u0645 \u0646\u0648\u0628\u062a\u0645 \u0642\u0631\u0627\u0631\u0645 \u067e\u0631\u0648\u0627\u0632\u0645 \u0633\u0641\u0631\u0645 \u062c\u0644\u0633\u0647\u200c\u0627\u0645 \u0627\u0645\u062a\u062d\u0627\u0646\u0645",
    "zh": "我", "ja": "私 僕 俺 うち わたし",
}
_AND = {"en": "and", "de": "und", "fr": "et", "es": "y|e", "it": "e|ed", "pt": "e", "ru": "и", "uk": "і|та|й", "id": "dan|serta", "hi": "और|तथा|एवं", "tr": "ve", "ar": "\u0648\\w*", "fa": "\u0648", "zh": "和|以及", "ja": "と"}
# words that stand in any sentence: no sign of the same matter
_PLAIN = {
    "en": "this that that's have with your yours from will there here about what when where which date day time please thank hello also just they "
          "been were takes place scheduled confirmed noted does know tell write into then than them very good morning afternoon evening clock",
    "de": "dies* eine* haben habe hast wird werden sind dein* ihre* ihr* mein* unser* datum termin? uhrzeit bitte danke hallo auch wann welche* "
          "dass über dann noch schon wurde geplant findet statt morgens abends nachmittag* kann soll gern* heute",
    "fr": "cette votre vos notre avec pour dans date jour heure avez aura lieu sont sera prévu* quand quel* bonjour merci aussi bien très plaît comme "
          "matin soir donc cela elle nous vous avons",
    "es": "esta este esto para fecha hora tiene tienes tengo será está cuándo cuando cuál hola gracias también prevista previsto programad* lugar "
          "como pero usted nuestro mañana tarde desde sobre",
    "it": "questa questo della dello delle degli data giorno sarà sono quando quale ciao grazie anche previst* fissat* programmat* vostro tuo tua suo sua "
          "alle ore avrà luogo come però nella nello abbiamo",
    "pt": "esta este isto essa esse para data hora horário dia tem tenho será está quando qual olá obrigad* também previst* "
          "marcad* agendad* programad* lugar como mas você seu sua nosso nossa manhã tarde noite desde sobre favor",
    "ru": "это этот эта эти тот для дата время день есть будет когда какой какая привет спасибо также тоже запланирован* "
          "назначен* состоится место как но вы ваш ваша наш наша утро утром днем днём вечер вечером с о об пожалуйста просто "
          "очень хорошо",
    "uk": "це цей ця ці той для дата час день є буде коли який яка привіт дякую також теж запланован* призначен* відбудеться "
          "місце як але ви ваш ваша наш наша ранок вранці вдень вечір увечері про будь ласка просто дуже добре",
    "hi": "यह ये वह इस उस का की के को में से पर है हैं था थी होगा होगी तारीख़ तारीख तिथि दिनांक दिन समय बजे कब कौन क्या नमस्ते धन्यवाद भी "
          "तय निर्धारित होना लेकिन आप आपका आपकी आपके हमारा सुबह शाम दोपहर कृपया बहुत अच्छा लिए साथ एक और",
    "id": "ini itu tersebut yang untuk dengan dari pada tanggal hari jam pukul waktu adalah akan sudah telah ada punya kapan mana "
          "halo terima kasih makasih juga dijadwalkan terjadwal direncanakan berlangsung diadakan tetapi tapi anda kamu saya kami kita "
          "pagi siang sore malam tolong mohon sangat baik bagaimana gimana apakah dong sekitar tentang",
    "tr": "için tarih* günü saat* olan olarak olacak* olur ne zaman hangi merhaba lütfen teşekkür* sizin senin benim bizim bugün planlan* yapılacak* gerçekleş* var* ile",
    "ar": "\u0647\u0630\u0627 \u0647\u0630\u0647 \u0630\u0644\u0643 \u0627\u0644\u062a\u064a \u0627\u0644\u0630\u064a \u0639\u0644\u0649 \u0625\u0644\u0649 \u0639\u0646 \u0645\u0646 \u0641\u064a \u0645\u0639 \u064a\u0648\u0645 \u062a\u0627\u0631\u064a\u062e* \u0627\u0644\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0633\u0627\u0639\u0629 \u0645\u062a\u0649 \u0645\u0627 \u0647\u0648 \u0647\u064a \u0647\u0644 \u0644\u062f\u064a\u0643 \u0644\u062f\u064a \u0633\u064a\u0643\u0648\u0646 \u0633\u062a\u0643\u0648\u0646 \u064a\u0643\u0648\u0646 \u0643\u0627\u0646 \u0634\u0643\u0631\u0627 \u0645\u0631\u062d\u0628\u0627 \u0623\u064a\u0636\u0627 \u0645\u0648\u0639\u062f?",
    "fa": "\u0627\u06cc\u0646 \u0622\u0646 \u06a9\u0647 \u062f\u0631 \u0628\u0647 \u0627\u0632 \u0628\u0627 \u0631\u0627 \u0627\u0633\u062a \u0628\u0648\u062f \u0634\u062f \u0634\u0648\u062f \u0645\u06cc\u200c\u0634\u0648\u062f \u062e\u0648\u0627\u0647\u062f \u0631\u0648\u0632 \u062a\u0627\u0631\u06cc\u062e* \u0633\u0627\u0639\u062a \u06a9\u06cc \u0686\u0647 \u0632\u0645\u0627\u0646 \u0645\u0646 \u0634\u0645\u0627 \u0628\u0631\u0627\u06cc \u0633\u0644\u0627\u0645 \u0644\u0637\u0641\u0627 \u0645\u0645\u0646\u0648\u0646 \u0647\u0645 \u062f\u0627\u0631\u0645 \u062f\u0627\u0631\u06cc\u062f \u062f\u0627\u0631\u062f \u06a9\u0646\u06cc\u062f \u06a9\u0646\u0645 \u0628\u0631\u06af\u0632\u0627\u0631",
    "zh": "", "ja": "",
}
_CJK_PLAIN = set("我你您他她它的是在了有和与及于日月年号時时間间天今明什么何请請分点上下午前这那此预定定于")
_GAP = "[ \\t\u00a0\u200c]"
_JALALI_YEAR = r"1[34]\d\d"
_DE = "Januar Februar März April Mai Juni Juli August September Oktober November Dezember".split()
_TR = "Ocak Şubat Mart Nisan Mayıs Haziran Temmuz Ağustos Eylül Ekim Kasım Aralık".split()
_ID = "Januari Februari Maret April Mei Juni Juli Agustus September Oktober November Desember".split()
_NAMES = {  # how a month is written in the answer: only these names are replaced
    **{c: list(reply_letters.MONTHS[c]) for c in ("en", "fr", "es", "it", "pt", "ru", "uk", "hi")}, "de": _DE, "tr": _TR, "id": _ID,
    "ar": list(reply_letters.REPLY["ar"]["months"]), "fa": list(reply_letters.REPLY["fa"]["months"]),
}
_SHORT = rf"(?:{locale_rules.SHORT_MONTH_PATTERN})\.?"
_WORD = (rf"(?:{locale_rules.JALALI_MONTH_PATTERN}|{locale_rules.JALALI_LATIN_PATTERN}|{locale_rules.MONTH_PATTERN}|"
         rf"{reply_letters.PT_MONTH_PATTERN}|{reply_letters.RU_MONTH_PATTERN}|{reply_letters.UK_MONTH_PATTERN}|{reply_letters.HI_MONTH_PATTERN}|{_SHORT})")
_DAY = r"(?<![\d.,:/\-\u2013])(?P<d>\d{1,2})"
_DATES = [re.compile(p, re.IGNORECASE) for p in (
    rf"{_DAY}(?:\.|er|st|nd|rd|th|º|°)?{_GAP}{{0,3}}(?:(?:de|of){_GAP}+)?(?P<name>{_WORD})(?!\w)"
    rf"(?:,?{_GAP}{{0,3}}(?:del?{_GAP}+)?(?P<y>\d{{4}})(?![\d\-/]))?",
    rf"(?<!\w)(?P<name>{_WORD}){_GAP}+(?P<d>\d{{1,2}})(?:st|nd|rd|th)?(?![\w:])(?:,?{_GAP}+(?P<y>\d{{4}})(?![\d\-/]))?",
    rf"(?:(?<!\d)(?P<y>\d{{4}}){_GAP}*年{_GAP}*)?(?<!\d)(?P<m>\d{{1,2}}){_GAP}*月{_GAP}*(?P<d>\d{{1,2}}){_GAP}*[日号號]",
    r"(?<![\d.,/\-])(?P<y>\d{4})(?P<sep>[\-/.])(?P<m>\d{1,2})(?P=sep)(?P<d>\d{1,2})(?![\d/\-]|\.\d)",
    r"(?<![\d.,/\-])(?P<d>\d{1,2})(?P<sep>\.)(?P<m>\d{1,2})\.(?:(?P<y>\d{4})(?!\d))?(?![\d/\-]|\.\d)",
    r"(?<![\d.,/\-])(?P<d>\d{1,2})(?P<sep>/)(?P<m>\d{1,2})/(?P<y>\d{4})(?![\d/\-])",
)]


class Found(NamedTuple):
    start: int
    end: int
    solar: bool
    year: Optional[int]
    month: int
    day: int
    month_at: tuple
    year_at: tuple
    name: str  # the month as a word, "" for a number
    unsure: bool  # 03/05/2027: which number is the month?

    @property
    def key(self):
        return self.solar, self.year, self.month, self.day


def dates(text: str) -> List[Found]:
    """Every date of the text whose month and year can be pointed at, the longest of overlapping finds."""
    out = []
    for i, rx in enumerate(_DATES):
        for m in rx.finditer(text):
            g = m.groupdict()
            name, year = g.get("name") or "", int(g["y"]) if g.get("y") else None
            solar = bool(name and locale_rules.jalali_month_number(name)) or bool(year and re.fullmatch(_JALALI_YEAR, str(year)))
            month = (locale_rules.jalali_month_number(name) or reply_letters.month_number(name)) if name else int(g["m"])
            day = int(g["d"])
            if not month or not (1 <= month <= 12 and 1 <= day <= 31):
                continue
            at = m.span("name" if name else "m")
            out.append(Found(m.start(), m.end(), solar, year, month, day, at, m.span("y") if year else (), name,
                             i == len(_DATES) - 1 and not solar and day <= 12))
    out.sort(key=lambda f: (f.start, f.start - f.end))
    kept = []
    for f in out:
        if not kept or f.start >= kept[-1].end:
            kept.append(f)
    return kept


_HI_EDGE = ("(?<![\u0900-\u0963\u0971-\u097f])", "(?![\u0900-\u0963\u0971-\u097f])")
_LETTERS = r"(?:[^\W\d_][\u0900-\u0903\u093a-\u094f\u0962\u0963]*)+"  # a word, in Hindi with its vowel signs


def _rule(words: str, cjk: bool) -> re.Pattern:
    parts = []
    for w in words.split():
        body = re.escape(w.strip("*").rstrip("?"))
        if cjk:
            parts.append(body)
        elif re.match("[\u0900-\u0963\u0971-\u097f]", w.strip("*")):  # Hindi: a vowel sign is no letter for \w
            parts.append(("" if w.startswith("*") else _HI_EDGE[0]) + body + ("" if w.endswith("*") else _HI_EDGE[1]))
        else:
            parts.append(("" if w.startswith("*") else r"(?<!\w)") + body + ("" if w.endswith("*") else r"(?!\w)"))
    return re.compile("|".join(parts) or "(?!)", re.IGNORECASE)


_RULES = {kind: {c: _rule(words, c in ("zh", "ja")) for c, words in table.items()}
          for kind, table in (("other", _OTHER), ("end", _END), ("own", _OWN), ("may", {c: _MAY.get(c, "") for c in _OTHER}), ("plain", _PLAIN))}
_STOP = re.compile(r"[.!?\u061f](?=\s|\Z)|[\n。！？\u0964]")
_CUT = {c: re.compile(rf"[,;\n\u060c\u061b、，；]|(?<!\w)(?:{w})(?!\w)" if c not in ("zh", "ja") else r"[,;\n、，；]|" + w, re.I)
        for c, w in _AND.items()}


def _masked(text: str, found: List[Found]) -> str:
    """The text with its dates blanked out (the dot of "3. April" ends no sentence)."""
    for f in found:
        text = text[:f.start] + "\x01" * (f.end - f.start) + text[f.end:]
    return text


def _sentence(masked: str, f: Found) -> tuple:
    before = [m.end() for m in _STOP.finditer(masked, 0, f.start)]
    after = _STOP.search(masked, f.end)
    return (before[-1] if before else 0), (after.end() if after else len(masked))


def _matter(text: str, code: str) -> set:
    """What a sentence is about: its words without the ones every sentence has, in a form that survives an ending."""
    text = text.replace("\x01", " ")
    if code in ("zh", "ja"):
        kept = "".join(" " if c in _CJK_PLAIN else c for c in text)
        return {kept[i:i + 2] for i in range(len(kept) - 1) if re.fullmatch(r"[\u4e00-\u9fff\u30a1-\u30ff]{2}", kept[i:i + 2])}
    out = set()
    arabic = code in ("ar", "fa")
    for w in re.findall(_LETTERS, date_check._WEEKDAY.sub(" ", text.lower())):
        if _RULES["plain"][code].fullmatch(w):
            continue
        if arabic:
            w = re.sub("^(?:[\u0648\u0641\u0628\u0644\u0643]?\u0627\u0644|\u0644\u0644)", "", w) if code == "ar" else w
            if len(w) >= 3:
                out.add(w[:4])
        elif len(w) >= 4:
            out.add(locale_rules.strip_accents(w)[:5])
    return out


def _worked_out(text: str) -> str:
    """The lines of a text of the prompt that the program worked out for this turn: the DATE FACTS block
    (date_facts.section) and the sums of date_tool.py ("- ... (2027-02-04)")."""
    from app.services import date_tool
    lines, block = [], False
    for line in text.split("\n"):
        block = line.startswith("DATE FACTS (") or (block and line.startswith(("- ", "month ", "  ")))
        if block or date_tool._OWN_LINE.fullmatch(line):
            lines.append(line)
    return "\n".join(lines)


class UserDates:
    """The dates the user wrote in this chat, and what the model was given besides (see the head of this file).
    said: what the user wrote, the question last. given: every text of the prompt. sources: the documents."""

    def __init__(self, said: List[str], given: List[str], language: Optional[str], sources: str = ""):
        self.code = (language or "").lower().split("-")[0]
        self.said = [normalize_digits(t or "") for t in said] if self.code in _OTHER else []
        self._given, self.sources = given, normalize_digits(sources or "")
        self._known = self._days = self._worked = None
        self.wrong = {}  # a date of the answer -> the user's date it stands for, once it is sure
        self.places = []  # (date, number of the message, what stands around it, its sentence)
        for n, text in enumerate(self.said):
            found = dates(text)
            masked = _masked(text, found)
            for i, f in enumerate(found):
                start, end = _sentence(masked, f)
                self.places.append((f, n, self._around(masked, found, i, start, end), masked[start:end]))

    def _around(self, masked, found, i, start, end) -> Optional[str]:
        """What the user wrote around one date of a sentence with several: up to the comma or the "and" between them;
        None when nothing parts them ("from 3 April to 10 April")."""
        f = found[i]
        if i and found[i - 1].end > start:
            cut = _CUT[self.code].search(masked, found[i - 1].end, f.start)
            if not cut:
                return None
            start = cut.end()
        if i + 1 < len(found) and found[i + 1].start < end:
            cut = _CUT[self.code].search(masked, f.end, found[i + 1].start)
            if not cut:
                return None
            end = cut.start()
        return masked[start:end]

    def _has(self, kind: str, text: str) -> bool:
        return bool(_RULES[kind][self.code].search(text))

    def _is_known(self, f: Found) -> bool:
        if self._known is None:
            self._known = {(d.solar, d.year, d.month, d.day) for t in self._given + [self.sources] for d in dates(normalize_digits(t or ""))}
            self._known |= {(False, d.year, d.month, d.day) for d in date_facts.dates_in(self.sources)}
        return any(s == f.solar and (m, d) == (f.month, f.day) and (y is None or f.year is None or y == f.year)
                   for s, y, m, d in self._known)

    def _named(self, f: Found, right: Found) -> bool:
        """The month (or the year) of the answer's date is named by the user or in a document, in any form."""
        for text in self.said + [self.sources]:
            if f.month == right.month:
                if re.search(rf"(?<!\d){f.year}(?!\d)", text):
                    return True
                continue
            for m in re.finditer(rf"(?<!\w){_WORD}(?!\w)", text, re.I):
                name = m.group(0)
                if name.lower() == "may" and (name != "May" or re.match(r"\s+(?:I|we|you|it|they)\b", text[m.end():])):
                    continue
                if (locale_rules.jalali_month_number(name) if f.solar else reply_letters.month_number(name)) == f.month:
                    return True
            if not f.solar and re.search(rf"(?<!\d){f.month}\s*月", text):
                return True
        return False

    def _right(self, f: Found) -> Optional[Found]:
        """The one date of the user that differs from this one in its month alone, or in its year alone."""
        near = []
        for u, *_ in self.places:
            if u.unsure or u.solar != f.solar or u.day != f.day:
                continue
            same_year = u.year == f.year or u.year is None or f.year is None
            if u.month == f.month and same_year:
                return None  # the user's own date
            if (u.month != f.month and same_year) or (u.month == f.month and u.year != f.year):
                near.append(u)
        if len({u.month for u in near}) != 1 or len({u.year for u in near if u.year}) > 1:
            return None
        return next((u for u in near if u.year), near[0])

    def maybe(self, text: str) -> bool:
        """The text holds a date that may be a slip: its paragraph is read to the end before it is given out."""
        return bool(self.places) and any(self._right(f) for f in dates(normalize_digits(text)))

    def _sure(self, text: str, masked: str, found: List[Found], f: Found, right: Found) -> bool:
        if f.unsure or self._is_known(f) or self._named(f, right):
            return False
        start, end = _sentence(masked, f)
        others = [d for d in found if d.key != f.key]
        if any(start <= d.start < end or (d.month, d.day) == (right.month, right.day) and d.solar == right.solar for d in others):
            return False
        sentence, near = masked[start:end], masked[max(0, f.start - 200):f.end + 200]
        question = self.said[-1]
        if self._has("other", near) or self._has("may", sentence) or self._has("other", question):
            return False
        if sentence[:f.start - start].count('"') % 2 or re.search("[\u201c\u201e\u00ab\u300c][^\u201d\u201c\u00bb\u300d]*\x01", sentence):
            return False  # a quotation
        about = _matter(sentence, self.code) or _matter(_masked(question, dates(question)), self.code)
        mine, theirs, place = 0, 0, None
        for u, n, around, whole in self.places:
            shared = len(about & _matter(around if around is not None else whole, self.code))
            if u.key != right.key:
                theirs = max(theirs, shared)
            elif around is not None and shared > mine:
                mine, place = shared, (n, around, whole)
        if not place or mine <= theirs:
            return False
        n, around, whole = place
        if f.month == right.month and (abs(f.year - right.year) > 2 or _YEARLY.search(sentence + whole + question)):
            return False
        if self._has("other", whole) or any(self._has("other", t) for t in self.said[n + 1:]):
            return False
        if re.search(r"[?\u061f？]|か。", whole) and not self._has("own", whole):
            return False
        return self._has("end", around) == self._has("end", sentence) and not (
            self._has("end", question) and not self._has("end", around))

    def _written(self, text: str, f: Found, right: Found) -> Optional[str]:
        """The date as the answer writes it, with the user's month or year; None when its form is not sure."""
        if f.month == right.month:
            (s, e), new = f.year_at, str(right.year)
        elif not f.name:
            padded = re.search(r"\d-\d|(?<!\d)0\d", normalize_digits(text[f.start:f.end]))
            (s, e), new = f.month_at, str(right.month).zfill(2 if padded else 1)
        else:
            (s, e) = f.month_at
            tables = [date_facts.PERSIAN_MONTHS] if f.solar else [_NAMES[c] for c in (self.code, *_NAMES) if c in _NAMES]
            plain = lambda w: locale_rules.strip_accents(w)
            table = next((t for t in tables if plain(t[f.month - 1]) == plain(f.name)), None)
            if not table:
                return None
            new = table[right.month - 1]
            new = new.upper() if f.name.isupper() and len(f.name) > 1 else new[:1].upper() + new[1:] if f.name[:1].isupper() else new.lower()
        old = text[s:e]
        zero = next((z for z in (0x660, 0x6F0) if any(z <= ord(c) <= z + 9 for c in old)), None)
        if zero:
            new = "".join(chr(zero + int(c)) if c.isdigit() else c for c in new)
        return text[f.start:s] + new + text[e:f.end]

    def _one_day(self, text: str) -> str:
        """A day written in two calendars that are two days, "29 Ordibehesht 1404 (26 January 2025)": when the user or a
        document wrote the Persian date, the other one goes (date_pairs.py). Topol, 20 Dec 2026: 3 letters of 5. When they
        wrote the Gregorian date, or the program worked it out for this turn, the Persian half is put right and the
        Gregorian one stays."""
        from app.services import chat_values, date_pairs
        try:
            if not text or not date_pairs.pairs(text):
                return text
            if self._days is None:
                self._days = [v.key[1] for t in (*self.said, self.sources) for v in chat_values.values(t)
                              if v.kind == "date" and v.key[0] == "day"]
                self._worked = [v.key[1] for t in self._given if isinstance(t, str) for v in chat_values.values(_worked_out(t))
                                if v.kind == "date" and v.key[0] == "day"]
            return "\n".join(date_pairs.mend(line, self._days, answer=True, worked=self._worked) for line in text.split("\n"))
        except Exception:  # a check of its own may never cost the answer
            return text

    def fix(self, text: str, before: str = "") -> str:
        """The text with every such date replaced; before: the answer so far, already given out."""
        text = self._one_day(text)
        try:
            if not self.places or not text:
                return text
            whole = before + text
            plain = date_check._unmarked(normalize_digits(whole))
            if len(plain) != len(whole):
                return text
            found = dates(plain)
            masked = _masked(plain, found)
            for f in found:
                right = self._right(f) if f.start >= len(before) and f.key not in self.wrong else None
                if right and self._written(whole, f, right) and self._sure(plain, masked, found, f, right):
                    self.wrong[f.key] = right
            for f in reversed(found):
                right = self.wrong.get(f.key)
                if right and f.start >= len(before) and not self._has("other", masked[slice(*_sentence(masked, f))]):
                    whole = whole[:f.start] + (self._written(whole, f, right) or whole[f.start:f.end]) + whole[f.end:]
            return whole[len(before):]
        except Exception:  # a check of its own may never cost the answer
            return text


def for_turn(ct) -> Optional[UserDates]:
    """The dates of this chat: what the user wrote in the part of the chat the model reads, and everything it was given."""
    from app.services import untrusted
    try:
        question = ct._tool_question or ct.req.message
        earlier = [m["content"] for m in ct.messages if m["role"] == "user"][:-1]
        said = [t for t in earlier if isinstance(t, str) and untrusted.BEGIN_DATA not in t and t != question]
        return UserDates(said + [question], [m["content"] for m in ct.messages if isinstance(m["content"], str)],
                         ct._answer_code, ct._passages)
    except Exception:  # a check of its own may never cost the answer
        return None
