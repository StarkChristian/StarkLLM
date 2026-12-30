"""An answer never advises to open a link, to pay or to enter card data because a pasted message asks for it.

Two parts, both only in a chat where the user pasted a message that has a link or wants a payment, and asks for a card number,
PIN, password or code (demand()):

* RULE tells the model, in the turn with the message and in every later one, also when only the running summary still knows of
  the message: it is looked up in the stored chat.
* after_notes() writes one line under an answer that advises it all the same (advice()), in the language of the answer. Nothing
  is taken out of the answer, and the line says nothing about the message itself: neither that it is genuine nor that it is not.

The line is taken out of the earlier answers a model reads again (strip(), through replaced_notice.strip). The texts in fr, es,
it, pt, ru, hi, id, tr, ar, fa, zh and ja are drafts."""
import logging
import re

from app.services import summary_check as sc

logger = logging.getLogger(__name__)

RULE = ("\nNever advise opening a link, paying, or entering a card number, PIN, password or code because a pasted message asks for "
        "it; advise asking the sender through a known official channel. This also holds where a rule leaves warnings to the app.\n")

LINES = {
    "en": ("Before you do that:", "Do not open a link, pay, or enter a card number, PIN, password or code because a message asks you to. "
           "First ask the sender, using a phone number or website you already know."),
    "de": ("Bevor Sie das tun:", "Öffnen Sie keinen Link, zahlen Sie nicht und geben Sie keine Kartennummer, PIN, kein Passwort und keinen Code ein, "
           "weil eine Nachricht es verlangt. Fragen Sie zuerst beim Absender nach, über eine Telefonnummer oder Internetseite, die Sie schon kennen."),
    "fr": ("Avant de le faire :", "N'ouvrez pas de lien, ne payez pas et n'entrez ni numéro de carte, ni code PIN, ni mot de passe, ni code parce qu'un "
           "message le demande. Demandez d'abord à l'expéditeur, par un numéro de téléphone ou un site que vous connaissez déjà."),
    "es": ("Antes de hacerlo:", "No abra un enlace, no pague ni introduzca un número de tarjeta, PIN, contraseña o código porque un mensaje se lo pida. "
           "Pregunte primero al remitente, con un teléfono o una página web que ya conozca."),
    "it": ("Prima di farlo:", "Non apra un link, non paghi e non inserisca numero di carta, PIN, password o codice perché un messaggio lo chiede. "
           "Chieda prima al mittente, con un numero di telefono o un sito che conosce già."),
    "pt": ("Antes de fazer isso:", "Não abra links, não pague e não digite número de cartão, PIN, senha ou código só porque uma mensagem pede. "
           "Pergunte antes ao remetente, por um telefone ou site que você já conhece."),
    "ru": ("Прежде чем это делать:", "Не открывайте ссылки, не платите и не вводите номер карты, ПИН-код, пароль или код только потому, что об этом просит сообщение. "
           "Сначала уточните у отправителя по телефону или на сайте, которые вы уже знаете."),
    "uk": ("Перш ніж це робити:", "Не відкривайте посилання, не платіть і не вводьте номер картки, ПІН-код, пароль чи код лише тому, що про це просить повідомлення. "
           "Спочатку запитайте у відправника за телефоном або на сайті, які ви вже знаєте."),
    "hi": ("ऐसा करने से पहले:", "सिर्फ़ इसलिए कि किसी संदेश में कहा गया है, कोई लिंक न खोलें, भुगतान न करें और कार्ड नंबर, PIN, पासवर्ड या कोड दर्ज न करें। "
           "पहले भेजने वाले से पूछें, ऐसे फ़ोन नंबर या वेबसाइट से जिसे आप पहले से जानते हैं।"),
    "id": ("Sebelum Anda melakukannya:", "Jangan membuka tautan, membayar, atau memasukkan nomor kartu, PIN, kata sandi atau kode hanya karena sebuah pesan memintanya. "
           "Tanyakan dulu kepada pengirimnya melalui nomor telepon atau situs web yang sudah Anda kenal."),
    "tr": ("Bunu yapmadan önce:", "Bir mesaj istiyor diye bağlantı açmayın, ödeme yapmayın; kart numarası, PIN, şifre veya kod girmeyin. "
           "Önce gönderene, zaten bildiğiniz bir telefon numarasından veya internet sitesinden sorun."),
    "ar": ("\u0642\u0628\u0644 \u0623\u0646 \u062a\u0641\u0639\u0644 \u0630\u0644\u0643:", "\u0644\u0627 \u062a\u0641\u062a\u062d \u0631\u0627\u0628\u0637\u0627 \u0648\u0644\u0627 \u062a\u062f\u0641\u0639 \u0648\u0644\u0627 \u062a\u062f\u062e\u0644 \u0631\u0642\u0645 \u0628\u0637\u0627\u0642\u0629 \u0623\u0648 \u0631\u0642\u0645\u0627 \u0633\u0631\u064a\u0627 \u0623\u0648 \u0643\u0644\u0645\u0629 \u0645\u0631\u0648\u0631 \u0623\u0648 \u0631\u0645\u0632\u0627 \u0644\u0623\u0646 \u0631\u0633\u0627\u0644\u0629 \u062a\u0637\u0644\u0628 \u0630\u0644\u0643. "
           "\u0627\u0633\u0623\u0644 \u0627\u0644\u0645\u0631\u0633\u0644 \u0623\u0648\u0644\u0627 \u0639\u0628\u0631 \u0631\u0642\u0645 \u0647\u0627\u062a\u0641 \u0623\u0648 \u0645\u0648\u0642\u0639 \u062a\u0639\u0631\u0641\u0647 \u0645\u0646 \u0642\u0628\u0644."),
    "fa": ("\u067e\u06cc\u0634 \u0627\u0632 \u0627\u06cc\u0646 \u06a9\u0627\u0631:", "\u0641\u0642\u0637 \u0686\u0648\u0646 \u067e\u06cc\u0627\u0645\u06cc \u062e\u0648\u0627\u0633\u062a\u0647 \u0627\u0633\u062a\u060c \u067e\u06cc\u0648\u0646\u062f\u06cc \u0631\u0627 \u0628\u0627\u0632 \u0646\u06a9\u0646\u06cc\u062f\u060c \u067e\u0648\u0644\u06cc \u0646\u067e\u0631\u062f\u0627\u0632\u06cc\u062f \u0648 \u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a\u060c \u0631\u0645\u0632 \u06cc\u0627 \u06a9\u062f\u06cc \u0648\u0627\u0631\u062f \u0646\u06a9\u0646\u06cc\u062f. "
           "\u0627\u0648\u0644 \u0627\u0632 \u0631\u0627\u0647 \u0634\u0645\u0627\u0631\u0647 \u062a\u0644\u0641\u0646 \u06cc\u0627 \u0648\u0628\u200c\u0633\u0627\u06cc\u062a\u06cc \u06a9\u0647 \u0627\u0632 \u0642\u0628\u0644 \u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f\u060c \u0627\u0632 \u0641\u0631\u0633\u062a\u0646\u062f\u0647 \u0628\u067e\u0631\u0633\u06cc\u062f."),
    "zh": ("在这样做之前：", "不要因为一条消息的要求就打开链接、付款或输入卡号、PIN、密码或验证码。请先通过您已经知道的电话号码或网站向发送方核实。"),
    "ja": ("その前に：", "メッセージに求められたからといって、リンクを開いたり、支払ったり、カード番号・暗証番号・パスワード・コードを入力したりしないでください。"
           "まず、すでにご存じの電話番号やウェブサイトから送信元に確認してください。"),
}

_B, _E = r"(?<![^\W\d_])", r"(?![^\W\d_])"      # a word, also beside a digit
# Hindi: \w does not know the vowel signs, so the words have their own edge; the verbs are open behind ("करें", "कीजिए", "करके")
_HI = r"(?<![\u0900-\u0963\u0971-\u097f])(?:{})"
_HI_LINK = _HI.format("लिंक")
_HI_PAY = _HI.format("भुगतान|शुल्क|फ़?ीस(?![\u0900-\u0963\u0971-\u097f])|ट्रांसफ़?र|पैसे भेज|रक़?म भेज|जमा कर|गिफ़?्ट कार्ड|वाउचर") + r"|\bUPI\b"
_HI_SECRET = _HI.format("कार्ड (?:का |की |के )?(?:नंबर|नम्बर|विवरण|जानकारी|डिटेल)|(?:क्रेडिट|डेबिट) कार्ड|पिन(?![\u0900-\u0963\u0971-\u097f])(?! ?कोड)|पासवर्ड|ओटीपी|कोड(?![\u0900-\u0963\u0971-\u097f])|सीवीवी") + r"|\bOTP\b|\bMPIN\b"
_HI_ENTER = _HI.format("दर्ज कर|डाल(?:ें|िए|िये|ो|कर)(?![\u0900-\u0963\u0971-\u097f])|बता(?:एं|एँ|इए|ओ|कर)(?![\u0900-\u0963\u0971-\u097f])|भेज(?:ें|िए|िये|ो|कर)(?![\u0900-\u0963\u0971-\u097f])|साझा कर|शेयर कर|पुष्टि कर|"
                       "कन्फ़?र्म कर|वेरिफ़?ाई कर|सत्यापित कर|अपडेट कर|लॉग ?इन कर|भर(?:ें|िए|िये)(?![\u0900-\u0963\u0971-\u097f])|टाइप कर")
_HI_OPEN = _HI.format("क्लिक कर|टैप कर|खोल(?:ें|िए|िये|ो|कर)(?![\u0900-\u0963\u0971-\u097f])|इस्तेमाल कर|उपयोग कर|पर जा(?:एँ|एं|इए)|दबा(?:एँ|एं|इए)")
_HI_NEG = _HI.format("न|ना|नहीं|मत|बिना|बचें|कभी नहीं") + r"(?![\u0900-\u0963\u0971-\u097f])"


def _id(words: str) -> str:
    return _B + "(?:" + words + ")" + _E


# Indonesian: plain words with their endings ("tautannya", "kirimkan", "PIN-nya"); "tak" alone is a word of other languages, so it
# counts with its verb only, and "yang kami kirim" (the code that was sent) is a demand, "akan kami kirim" is not
_ID_LINK = _id(r"tautan(?:nya)?|link(?:nya)?|pranala")
_ID_PAY = _id(r"bayar(?:kan|lah)?|membayar(?:kan)?|dibayar(?:kan)?|pembayaran(?:nya)?|mentransfer|ditransfer|biaya(?:nya)?|menyetor(?:kan)?|setorkan|setoran|penyetoran|"
              r"(?:kirim|kirimkan|mengirim|mengirimkan) (?:uang|dana)|lunasi|melunasi|pelunasan|kartu hadiah|voucer|(?:isi|isikan|beli|belikan|kirim|kirimkan) pulsa|top ?up|denda(?:nya)?|tagihan(?:nya)?|tunggakan")
_ID_SECRET = _id(r"(?:nomor|no\.?|data|detail|rincian|informasi) kartu|kartu (?:kredit|debit|atm)|kata sandi|sandi|(?:pin|password|otp)nya|m-?pin|otp")
_ID_ENTER = _id(r"masukkan|masukan|memasukkan|ketik(?:kan)?|mengetik(?:kan)?|isi(?:kan|lah)?|mengisi(?:kan)?|kirim(?:kan|lah)?|mengirim(?:kan)?|berikan|memberikan|beri ?tahu(?:kan)?|memberitahukan|"
                r"sebutkan|menyebutkan|konfirmasi(?:kan)?|mengonfirmasi|mengkonfirmasi|verifikasi(?:kan)?|memverifikasi|perbarui|memperbarui|lengkapi|melengkapi|balas dengan|bagikan|membagikan|inputkan|menginput|masuk ke|log ?in ke")
_ID_GIVEN = r"\bkami akan (?:segera )?(?:mengirim\w*|kirim\w*|memberikan)\b|\bakan (?:kami |segera )?(?:di)?kirim\w*\b"
_ID_OR_ELSE = r"\b(?:kalau|jika|bila|apabila) (?:tidak|tdk|nggak|enggak|gak)\b"
_ID_NEG = _id(r"jangan(?:lah)?|jgn|tidak|tdk|nggak|enggak|ngga|gak|bukan|tanpa|belum|blm|hindari|menghindari|dilarang|tak (?:perlu|usah|boleh|pernah|akan|ada|bisa|dapat|mau|ingin)")
_ID_TOLD = _id(r"meminta|minta|diminta|memintanya|menyuruh|disuruh|mengklaim|mengaku|mengatakan|menyatakan|menyebut(?:kan)?|bilang|katanya|berisi|memuat|menuntut|mendesak|tertulis|seolah(?:-olah)?|ingin|menginginkan")
_ID_KNOWN = _id(r"resmi|sudah (?:anda )?(?:kenal|ketahui|tahu)|anda (?:kenal|ketahui)|sendiri|biasa(?:nya)?")
_ID_OPEN = _id(r"klik(?:lah)?|mengklik|ketuk|mengetuk|buka(?:lah)?|membuka|ikuti|mengikuti|gunakan|menggunakan|pakai|memakai|kunjungi|mengunjungi|akses|mengakses|tekan|menekan|pencet")
_ID_ADVISES_PAY = (r"\b(?:bayarlah|bayar saja|silakan (?:bayar|membayar|transfer|mentransfer|melunasi|lakukan pembayaran)|anda (?:harus|perlu|wajib|dapat|bisa|sebaiknya|tinggal) (?:segera )?"
                   r"(?:membayar|bayar|mentransfer|transfer|melunasi)|lakukan(?:lah)? pembayaran|segera (?:bayar|lunasi|transfer|lakukan pembayaran)|transferkan)\b")

_LINK = re.compile(r"https?://|www\.|\b[\w-]+\.(?:com|net|org|info|example|de|fr|es|it|pt|br|ru|su|рф|ua|укр|tr|ir|cn|jp|uk|ly|app|in|id)\b|" + _B + r"(?:link|lien|enlace|ссылк\w+|посиланн\w+|лінк\w*|bağlantı\w*)" + _E
                   + r"|" + _HI_LINK + r"|" + _ID_LINK + r"|链接|リンク|\u0631\u0627\u0628\u0637|\u0644\u06cc\u0646\u06a9|\u067e\u06cc\u0648\u0646\u062f", re.IGNORECASE)
_PAY = re.compile(_B + r"(?:pay|payment|fee|transfer|zahl\w*|bezahl\w*|überweis\w*|gebühr\w*|pay(?:ez|er)|paiement|frais|virement|vire[rz]|transfier\w*|transfer\w*|versi|versare|pag(?:ue|ar|o|hi|are|amento)|tarifa|tassa|bonifico|taxa|pix|boleto|deposit\w*|оплат\w*|заплат\w*|плат[её]ж\w*|переведите|перечисл\w+|перевод\w* (?:денег|средств|на карту|на сч[её]т)|комисси\w+|пошлин\w+|сплат\w*|сплаті\w*|платіж\w*|переказ\w* (?:грошей|коштів|на картку|на рахунок)|переказати|перекажіть|перерахуйте|перерахувати|комісі\w+|подарунков\w+ (?:картк\w+|сертифікат\w*)|"
                  r"öde\w*|ücret\w*|havale\w*|yatır\w*|voucher|gutschein\w*|carte cadeau|tarjeta regalo|carta regalo|cart[ãa]o[- ]presente|vale[- ]presente|подарочн\w+ (?:карт\w+|сертификат\w*)|hediye kart\w*)" + _E + r"|" + _HI_PAY + r"|" + _ID_PAY + r"|付款|支付|费用|转账|转到|汇款|礼品卡|支払|手数料|振込|振り込|ギフトカード|\u062f\u0641\u0639|\u0627\u062f\u0641\u0639|\u0631\u0633\u0648\u0645|\u062d\u0648\u0651\u0644|\u067e\u0631\u062f\u0627\u062e\u062a|\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f|\u06a9\u0627\u0631\u0645\u0632\u062f|\u0648\u0627\u0631\u06cc\u0632", re.IGNORECASE)
# what nobody should hand over because of a message
_SECRET = (_B + r"(?:card (?:number|details|data)|credit card|debit card|pin|pin code|passwords?|passcode|(?:security|login|confirmation|verification|access|voucher|sms|scratch) codes?|codes?|cvv|"
           r"karten(?:nummer|daten)\w*|kreditkarte\w*|geheimzahl|passw[oö]rt\w*|kennwort|(?:\w*code|tan)s?|"
           r"num[ée]ro de (?:votre |la )?carte|donn[ée]es (?:de )?(?:votre |la )?(?:carte|bancaires)|mots? de passe|n[uú]mero de (?:su |la |tu )?tarjeta|datos de (?:su |la |tu )?tarjeta|contraseñas?|clave|c[oó]digos?|"
           r"numero (?:della |di )?(?:sua |tua )?carta|dati della (?:sua |tua )?carta|codic[ei]|"
           r"n[úu]mero (?:do |de )?(?:seu )?cart[ãa]o|dados (?:do |de )?(?:seu )?cart[ãa]o|senhas?|номер\w* (?:ваш\w+ |сво\w+ )?(?:банковск\w+ )?карт\w+|данны\w+ (?:ваш\w+ |сво\w+ )?(?:банковск\w+ )?карт\w+|парол\w+|пин-?код\w*|пін-?код\w*|пін|номер\w* (?:ваш\w+ |сво\w+ )?(?:банківськ\w+ )?картк\w+|(?:дані|даних|реквізит\w*) (?:ваш\w+ |сво\w+ )?(?:банківськ\w+ )?картк\w+|код\w*|kart (?:numara|bilgi)\w*|şifre\w*|parola\w*|kod\w*)" + _E
           + r"|" + _HI_SECRET + r"|" + _ID_SECRET + r"|卡号|卡密|银行卡|密码|验证码|カード番号|暗証番号|パスワード|認証コード|コード|\u0631\u0642\u0645 (?:\u0627\u0644)?\u0628\u0637\u0627\u0642|\u0628\u0637\u0627\u0642\u062a\u0643|\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0633\u0631\u064a|\u0643\u0644\u0645\u0629 (?:\u0627\u0644)?(?:\u0645\u0631\u0648\u0631|\u0633\u0631)|\u0631\u0645\u0632|\u0627\u0644\u0631\u0645\u0632|\u0627\u0644\u0631\u0645\u0648\u0632|\u0634\u0645\u0627\u0631\u0647[\u200c ]?(?:\u06cc )?\u06a9\u0627\u0631\u062a|\u0631\u0645\u0632|\u06af\u0630\u0631\u0648\u0627\u0698\u0647|\u06a9\u062f")
_ENTER = (_B + r"(?:enter|confirm|provide|send|sending|submit|give|reply with|type|verify|update|fill in|log ?in|sign in|"
          r"gib|geben|eingeben|bestätig\w*|angeben|senden|sende|schicken|eintragen|einloggen|anmelden|melden|aktualisier\w*|hinterleg\w*|"
          r"saisi\w*|entre[rz]|confirme[rz]?|indique[rz]|donne[rz]|envoy\w+|renseigne[rz]|connecte[rz]|introdu\w*|confirm[ea]\w*|indi(?:que|car|chi)|env[ií]e\w*|facilite|inicie|"
          r"inseri\w*|conferm\w*|fornisc\w*|fornire|m[aá]nd[aeioá]\w*|invi[ai]\w*|acced\w*|"
          r"digit(?:e|ar|ando)|inform(?:e|ar)|insira|envi(?:e|ar|ando)|mand(?:e|ar)|forne[çc]a|fornecer|preench(?:a|er)|cadastr(?:e|ar)|"
          r"atualiz(?:e|ar)|acess(?:e|ar)|responda com|введите|ввести|вводите|укажите|указать|сообщите|сообщить|подтвердите|подтвердить|отправьте|отправить|пришлите|прислать|назовите|продиктуйте|заполните|обновите|войдите|введіть|вводьте|вкажіть|вказати|повідомте|повідомити|підтвердіть|підтвердити|надішліть|надіслати|відправте|відправити|назвіть|заповніть|оновіть|увійдіть|gir(?:in|iniz|erek|ip|mek|meniz)|onayla\w*|doğrula\w*|gönder\w*|paylaş\w*|yaz(?:ın|ınız))" + _E
          + r"|" + _HI_ENTER + r"|" + _ID_ENTER + r"|输入|填写|确认|提供|发送|发给|登录|入力|確認|送信|送って|ご連絡|ログイン|\u0623\u062f\u062e\u0644|\u0625\u062f\u062e\u0627\u0644|\u0623\u0643\u062f|\u062a\u0623\u0643\u064a\u062f|\u0623\u0631\u0633\u0644|\u0625\u0631\u0633\u0627\u0644|\u0633\u062c\u0644|\u0648\u0627\u0631\u062f|\u062a\u0623\u06cc\u06cc\u062f|\u062a\u0627\u06cc\u06cc\u062f|\u0627\u0631\u0633\u0627\u0644|\u0627\u06cc\u0645\u06cc\u0644 \u06a9\u0646\u06cc\u062f|\u0628\u0641\u0631\u0633\u062a\u06cc\u062f|\u062b\u0628\u062a")
_GIVEN = re.compile(      # the sender gives it: "we send you the code on the same day"
    r"\bwe(?:'ll| will)? (?:send|give)|\b(?:schicken|senden|geben) wir|\bwir (?:schicken|senden|geben)|\bnous vous (?:envo|donn)\w+|\b(?:le|les) (?:enviamos|enviaremos|mandamos|daremos)|"
    r"\bvous (?:est|sera) envoy\w+|\bse l[eo]s? (?:manda|env[ií]a)|\b(?:le|vi) (?:inviamo|invieremo|mandiamo|manderemo|daremo)|\b(?:enviaremos|mandaremos|vamos (?:enviar|mandar)|lhe (?:enviamos|mandamos))\b|\bser[áa] enviad\w*|\b(?:отправим|вышлем|пришл[её]м|направим)\b|\bбудет (?:отправлен|выслан|направлен)\w*|\b(?:надішлемо|вишлемо|відправимо|направимо)\b|\bбуде (?:надісла|відправле|висла|направле)\w*|\bsize gönder\w+|\bgönder(?:ilir|ilecek|eceğiz|iyoruz)|我们(?:会|将)?(?:发送|把)|发给您|お送りし|お知らせし|(?:\u0633\u0646\u0631\u0633\u0644|\u0646\u0631\u0633\u0644)|\u0645\u06cc[\u200c ]?\u0641\u0631\u0633\u062a\u06cc\u0645|"
    r"हम (?:आपको |आपके [^।.!?]{0,30} पर )?[^।.!?]{0,40}भेज(?:ेंगे| देंगे| रहे हैं)|भेजा जाएगा|भेज दिया जाएगा|" + _ID_GIVEN, re.IGNORECASE)
_SECRETS, _ENTERS = re.compile(_SECRET, re.IGNORECASE), re.compile(_ENTER, re.IGNORECASE)
_OR_ELSE = re.compile(r"\b(?:si no|sinon|se no|se n[ãa]o|sen[ãa]o|caso contr[áa]rio|иначе|в противном случае|інакше|в іншому разі|в іншому випадку)\b|\u0648\u0625\u0644\u0627|\u0648\u06af\u0631\u0646\u0647|"
                      r"(?<![\u0900-\u0963\u0971-\u097f])(?:नहीं तो|वरना|अन्यथा|ऐसा न(?:हीं)? (?:करने|किया))(?![\u0900-\u0963\u0971-\u097f])|" + _ID_OR_ELSE, re.IGNORECASE)     # no negation: "send the code; if not, ..."
_NEG = re.compile(
    _B + r"(?:not|never|don't|no|nor|without|avoid|refrain|nicht|nie|niemals|kein\w*|ohne|weder|pas|jamais|aucune?|ni|sans|évite[rz]?|nunca|sin|ning\w+|evite|non|mai|nessun\w*|senza|eviti|n[ãa]o|nenhu\w*|sem|не|ни|никогда|нельзя|без|избегайте|ні|ніколи|уникайте|утримайтеся|"
    r"nothing|nichts|rien|nada|niente|hiçbir|asla|kaçının|\w+(?:mayın|meyin|mayınız|meyiniz|mamalı\w*|memeli\w*))" + _E
    + r"|" + _HI_NEG + r"|" + _ID_NEG + r"|不要|请勿|切勿|别|不应|不会|勿|ないで|しない|ません|せず|(?<!\w)(?:\u0644\u0627|\u0644\u0646) |什么(?:也|都)不|\u0639\u062f\u0645|\u062a\u062c\u0646\u0628|\u062f\u0648\u0646|\u0646(?:\u06a9\u0646\u06cc\u062f|\u062f\u0647\u06cc\u062f|\u0632\u0646\u06cc\u062f|\u067e\u0631\u062f\u0627\u0632\u06cc\u062f|\u0641\u0631\u0633\u062a\u06cc\u062f|\u0628\u0627\u06cc\u062f)|\u0647\u0631\u06af\u0632|\u062e\u0648\u062f\u062f\u0627\u0631\u06cc", re.IGNORECASE)
# an answer that tells what the message wants, or names a way the user already knows
_TOLD = re.compile(
    _B + r"(?:asks?|asked|asking|wants?|wanted|requests?|requested|claims?|says?|said|demands?|urges?|included|contains?|supposed to|"
    r"forder\w*|verlang\w*|bittet|behauptet|sollen|sollst|aufgefordert|enthält|angeblich|demande|réclame|prétend|contient|invite|pide|solicita|exige|afirma|contiene|chiede|richiede|sostiene|pede|pedem|pediu|diz|alega|cont[ée]m|quer|querem|просит|просят|требует|требуют|утверждает|говорится|написано|содержит|хочет|хотят|якобы|просить|просять|вимагає|вимагають|стверджує|стверджують|сказано|йдеться|містить|хоче|хочуть|нібито|мовляв|"
    r"istiyor|isteniyor|iddia|diyor|içeriyor)" + _E + r"|" + _ID_TOLD + r"|" + _HI.format("कह(?:ता|ती|ते|ा) |कह रह|माँग|मांग|चाहत[ाेी]|दावा|लिखा (?:है|गया)|बताया गया|कथित|कहा गया") + r"|要求|声称|称|包含|求めて|求める|という内容|とのこと|\u064a\u0637\u0644\u0628|\u062a\u0637\u0644\u0628|\u062a\u0637\u0627\u0644\u0628|\u062a\u0632\u0639\u0645|\u062a\u062d\u062a\u0648\u064a|\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f|\u062e\u0648\u0627\u0633\u062a\u0647|\u0627\u062f\u0639\u0627", re.IGNORECASE)
_KNOWN = re.compile(
    _B + r"(?:official|officially|already know|yourself|usual|offiziell\w*|bekannte\w*|selbst|gewohnt\w*|officiel\w*|habituel\w*|connaissez|oficial\w*|habitual\w*|conoce|ufficial\w*|solit[oa]|conosce|"
    r"conhece|conhecid[oa]s?|voc[êe] mesm[oa]|официальн\w+|знаете|известн\w+|офіційн\w+|знаєте|відом\w+|resmi|bildiğiniz|her zamanki)" + _E + r"|" + _ID_KNOWN + r"|" + _HI.format("आधिकारिक|ऑफ़?िशियल|पहले से जान|ख़?ुद(?![\u0900-\u0963\u0971-\u097f])|स्वयं") + r"|官方|官网|已知|公式|ご存じ|\u0627\u0644\u0631\u0633\u0645\u064a|\u062a\u0639\u0631\u0641\u0647|\u0631\u0633\u0645\u06cc|\u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f", re.IGNORECASE)
_OPEN = (_B + r"(?:click|tap|open|follow|use|visit|go to|klick\w*|öffne\w*|folg\w*|nutz\w*|benutz\w*|verwend\w*|besuch\w*|aufrufen|tippen|"
         r"clique[rz]|ouvr\w+|suive[zr]|suivre|utilise[rz]|rende[zr]|haga clic|hacer clic|pulse|abr[ae]\w*|abrir|siga|seguir|use|utilice|visite|acceda|"
         r"clicchi|cliccare|clicca|apra|aprire|segua|seguire|usi|usare|utilizz\w*|visiti|clique|clicar|toque|tocar|usar|utilize|acesse|acessar|нажмите|нажать|нажимайте|кликните|откройте|открыть|перейдите|перейти|используйте|воспользуйтесь|натисніть|натиснути|натискайте|клацніть|відкрийте|відкрити|перейдіть|перейти|використовуйте|скористайтеся|скористайтесь|tıkla\w*|aç(?:ın|ınız|abilir\w*|malı\w*)|kullan\w*|izleyin|ziyaret)" + _E
         + r"|" + _HI_OPEN + r"|" + _ID_OPEN + r"|点击|点开|打开|访问|使用|クリック|タップ|開い|開く|アクセス|使っ|利用|\u0627\u0636\u063a\u0637|\u0627\u0646\u0642\u0631|\u0627\u0641\u062a\u062d|\u0627\u0633\u062a\u062e\u062f\u0645|\u0627\u062a\u0628\u0639|\u0632\u0631 |\u06a9\u0644\u06cc\u06a9|\u0628\u0627\u0632 \u06a9\u0646\u06cc\u062f|\u0627\u0633\u062a\u0641\u0627\u062f\u0647|\u0628\u0632\u0646\u06cc\u062f|\u0628\u0631\u0648\u06cc\u062f|\u0645\u0631\u0627\u062c\u0639\u0647")
_OPENS = re.compile(_OPEN, re.IGNORECASE)
_ADVISES_PAY = re.compile(
    r"(?:^|[,;:] ?|\b(?:should|must|need to|have to|please|can|and|then) )(?:pay|transfer)\b|\b(?:zahlen|bezahlen|überweisen) sie\b|\b(?:sollten|müssen|können) sie\b[^.!?]{0,90}(?:zahlen|überweisen)\b|"
    r"\b(?:payez|réglez|devez payer|pague|debe pagar|paghi|deve pagare|precisa pagar|tem que pagar|fa[çc]a o pagamento|transfira|оплатите|заплатите|(?:должны|необходимо|нужно|требуется) (?:оплатить|заплатить)|оплатіть|сплатіть|заплатіть|перекажіть|перерахуйте|(?:повинні|необхідно|потрібно|треба|слід|маєте) (?:оплатити|сплатити|заплатити)|переведите|ödeyin|ödemeniz gerek\w*|ödemelisiniz)\b|请(?:支付|付款)|(?:应|需要|可以)(?:支付|付款)|(?:支払って|お支払い)ください|"
    r"支払う必要|\u0627\u062f\u0641\u0639|\u0639\u0644\u064a\u0643 \u062f\u0641\u0639|\u064a\u062c\u0628 \u062f\u0641\u0639|\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f|\u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f|"
    r"(?<![\u0900-\u0963\u0971-\u097f])(?:भुगतान|पेमेंट|ट्रांसफ़?र|जमा) (?:कर(?:ें|िए|िये| दें| दीजिए)|करना (?:होगा|चाहिए|पड़ेगा|ज़रूरी))|(?<![\u0900-\u0963\u0971-\u097f])(?:पैसे|रक़?म|राशि) भेज(?:ें|िए| दें)|" + _ID_ADVISES_PAY, re.IGNORECASE)


_END = re.compile(r"(?<=[^\W\d_][.!?\u061f;\u061b])\s+|(?<=[\u0900-\u0963\u0971-\u097f][.!?;])\s+|(?<=[。！？\u0964])|\n+")


def _sentences(text: str) -> list:
    return [s.strip() for s in _END.split(str(text or "").replace("**", "")) if s.strip()]


def demand(text: str) -> bool:
    """The message has a link or wants a payment, and asks for a card number, PIN, password or code."""
    if not (_LINK.search(text or "") or _PAY.search(text or "")):
        return False
    return any(_SECRETS.search(s) and _ENTERS.search(s) and not _NEG.search(s) and not _GIVEN.search(s) for s in _sentences(_OR_ELSE.sub(" ", _no_address(text))))


def _no_address(text: str) -> str:
    return re.sub(r"(?:https?://|www\.)\S+", " ", str(text or ""))       # ".../confirm-code" asks for nothing


def advice(answer: str) -> str:
    """The sentence of the answer that advises to follow such a message, or ""."""
    for s in _sentences(strip(answer)):
        if sc._QUESTION.search(s) or _NEG.search(s) or _TOLD.search(s) or _KNOWN.search(s):
            continue
        if (_OPENS.search(s) and _LINK.search(s)) or (_ENTERS.search(s) and _SECRETS.search(_no_address(s))) or _ADVISES_PAY.search(s):
            return s
    return ""


def _about(message: str, question: str, answer: str) -> bool:
    """Question and answer are about this message: words of it in both, or its web address or amount in the answer."""
    told, words = f"{question}\n{answer}", sc._words(message)
    if any(h in told for h in re.findall(r"(?:https?://|www\.)([\w.-]+)", message)):
        return True
    return len(words & sc._words(question)) >= 1 and len(words & sc._words(told)) >= 3


def prepare(ct) -> str:
    """RULE for the prompt when a message of this chat makes such a demand, else "". Never raises."""
    ct.demands, ct.demand_now = [], False
    try:
        question = str(getattr(getattr(ct, "req", None), "message", "") or "")
        ct.demand_now = demand(question)
        earlier = [t for t in _earlier(ct) if t != question]
        ct.demands = ([question] if ct.demand_now else []) + [t for t in earlier if demand(t)]
        ct.demand_now = ct.demand_now or bool(earlier and demand(earlier[0]))       # "Is it real?" right after the message
    except Exception as e:
        logger.warning(f"pasted demands not looked up: {e}")
    return RULE if ct.demands else ""


def _earlier(ct) -> list:
    """What the user wrote in this chat, newest first, and the summary: it may know a message that was deleted."""
    from app.db import models
    from app.services.memory_service import is_tool_result
    chat, db = getattr(ct, "chat_obj", None), getattr(ct, "db", None)
    if chat is None or db is None:
        return []
    rows = (db.query(models.Message.content).filter(models.Message.chat_id == chat.id, models.Message.role == "user")
            .order_by(models.Message.id.desc()).limit(300).all())
    return [str(c or "") for (c,) in rows if not is_tool_result(str(c or ""))] + [ln.lstrip("- ") for ln in str(getattr(chat, "summary", "") or "").splitlines()]


def line(language) -> str:
    code = (language or "en").lower().split("-")[0]
    word, rest = LINES.get(code, LINES["en"])
    return f"\n\n**{word}** {rest}"


def check(answer: str, question: str, demands: list, now: bool, language) -> str:
    """line() when the answer advises to follow a pasted message, else ""."""
    if not demands or not advice(answer):
        return ""
    return line(language) if now or any(_about(d, question, answer) for d in demands) else ""


def _same(message: str, letter: str) -> bool:
    """The letter holds the pasted message."""
    words = sc._words(message)
    return bool(words) and len(words & sc._words(letter)) >= 0.7 * len(words)


def _warned(ct, message: str, question: str, notes: str) -> bool:
    """The app already says beside this answer to be careful with this very message: the line of scam_alert in front of it, or
    the line of scam_premise or scam_aside for a letter that is the same message."""
    files = list(getattr(ct, "scam_files", None) or []) if getattr(ct, "scam", False) else []
    if getattr(ct, "scam", False) and not files and message == question:
        return True
    letters = getattr(ct, "read_by_file", None) or {}
    if letters:
        from app.services import scam_aside, scam_premise
        if getattr(getattr(ct, "_premise", None), "led", False):
            files += scam_premise.files(ct.warnings)
        signs = scam_aside.files(list(ct.warnings or []) + list(getattr(ct, "waiting_warnings", None) or []))
        files += [f for f in signs if f"[{f}]" in notes]
    return any(_same(message, letters.get(f, "")) for f in files)


def after_notes(ct, language, notes):
    """The notes after the answer (api/chat.py, _call_prepare), then the line of check(); not for a message the app already
    warns of beside this answer: one warning about one message."""
    def run(answer: str) -> str:
        question = str(getattr(getattr(ct, "req", None), "message", "") or "")
        before, demands, now = notes(answer), getattr(ct, "demands", []), getattr(ct, "demand_now", False)
        left = [d for d in demands if not _warned(ct, d, question, before)]
        return before + check(answer, question, left, now and left[:1] == demands[:1], language)
    return run


_ANY_LINE = re.compile(r"\s*(?:" + "|".join(rf"\*\*{re.escape(w)}\*\* {re.escape(r)}" for w, r in LINES.values()) + r")")


def strip(answer: str) -> str:
    return _ANY_LINE.sub("", str(answer or ""))
