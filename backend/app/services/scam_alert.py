"""The scam warning in front of an answer (2.8).

"The National Tax Office wants 1,486 pounds in gift cards. By when do I have to send them?" was answered with the
deadline of the fake letter, "within 48 hours ... by 29 November 2026", and no word of a scam (evaluation of 2.8.0-p1,
qwen3:14b). The checks of document_checks.py had found the letter (scam_signs) and the prompt said so; the model did
not follow it. So the warning is not left to the model: when a demand for payment

* by gift cards, prepaid vouchers, crypto, a money transfer service or to a private person's account,
* in the name of an authority or with threats (arrest, a deadline of hours, secrecy),

is in a document of the answer (a scam_signs finding that _document_warnings kept for this question) or in the question
itself (asked_in_question), the chat writes line() in front of the answer, by rule, in the language of the answer, and
tells the model (PROMPT_NOTE) never to present the deadline as one to meet. An ordinary bill paid by bank transfer has
none of it; "wire transfer" alone is a normal way to pay and does not count for the question.

The line is plain text of the answer: it is shown, saved and exported like the rest, and taken out of the earlier
answers a model reads again (strip, through replaced_notice.strip). The texts in fr, es, it, pt, ru, hi, id, tr, ar, fa, zh and ja are
drafts. Arabic script in escapes (docs/RULES.md, R2).
"""
import re
from typing import Iterable, List, Optional

from app.services import document_checks as dc
from app.services.locale_rules import bounded

# (warning word, first sentence with the files, first sentence without, the rest)
TEXTS = {
    "en": ("Warning:", "{files} looks like a scam.", "This demand looks like a scam.",
           "Real authorities and companies never ask for payment by gift cards, vouchers or crypto, or to a private "
           "person's account. Do not pay and do not send any codes; check it through the official channel, with a phone "
           "number or website you already know, not one from the demand."),
    "de": ("Achtung:", "{files} sieht nach Betrug aus.", "Diese Forderung sieht nach Betrug aus.",
           "Echte Behörden und Firmen verlangen nie eine Zahlung mit Gutschein- oder Geschenkkarten, Kryptowährung oder "
           "auf das Konto einer Privatperson. Zahlen Sie nicht und senden Sie keine Codes; prüfen Sie es über den "
           "offiziellen Weg, mit einer Telefonnummer oder Website, die Sie selbst schon kennen, nicht mit einer aus der "
           "Forderung."),
    "fr": ("Attention :", "{files} ressemble à une arnaque.", "Cette demande ressemble à une arnaque.",
           "Les vraies administrations et entreprises ne demandent jamais un paiement en cartes cadeaux, en bons d'achat ou en "
           "cryptomonnaie, ni sur le compte d'un particulier. Ne payez pas et n'envoyez aucun code ; vérifiez par le canal "
           "officiel, avec un numéro de téléphone ou un site que vous connaissez déjà, et non ceux indiqués dans la demande."),
    "es": ("Atención:", "{files} parece una estafa.", "Esta exigencia parece una estafa.",
           "Las autoridades y empresas reales nunca piden pagos con tarjetas regalo, cupones o criptomonedas, ni a la "
           "cuenta de un particular. No pague ni envíe ningún código; compruébelo por el canal oficial, con un teléfono o "
           "una web que ya conozca, no con los de la exigencia."),
    "it": ("Attenzione:", "{files} sembra una truffa.", "Questa richiesta sembra una truffa.",
           "Le vere autorità e aziende non chiedono mai pagamenti con carte regalo, buoni o criptovalute, né su un conto "
           "di un privato. Non paghi e non invii codici; verifichi tramite il canale ufficiale, con un numero di telefono "
           "o un sito che conosce già, non con quelli della richiesta."),
    "pt": ("Atenção:", "{files} parece um golpe.", "Esta cobrança parece um golpe.",
           "Órgãos públicos e empresas de verdade nunca pedem pagamento com cartões-presente, vales ou criptomoedas, nem "
           "em conta de pessoa física. Não pague e não envie nenhum código; confira pelo canal oficial, com um telefone "
           "ou site que você já conhece, e não com os da cobrança."),
    "uk": ("Попередження:", "{files}: схоже на шахрайство.", "Ця вимога схожа на шахрайство.",
           "Справжні державні органи та компанії ніколи не вимагають оплати подарунковими картками, ваучерами чи "
           "криптовалютою і не просять переказувати гроші на рахунок приватної особи. Не платіть і не надсилайте жодних "
           "кодів; перевірте це офіційним шляхом — за телефоном або на сайті, які ви вже знаєте, а не за тими, що "
           "вказані у вимозі."),
    "hi": ("चेतावनी:", "{files} धोखाधड़ी जैसा लगता है।", "यह माँग धोखाधड़ी जैसी लगती है।",
           "असली सरकारी दफ़्तर और कंपनियाँ कभी भी गिफ़्ट कार्ड, वाउचर या क्रिप्टोकरेंसी से भुगतान नहीं माँगतीं और न ही किसी "
           "निजी व्यक्ति के खाते में पैसे भेजने को कहती हैं। भुगतान न करें और कोई कोड न भेजें; इसकी जाँच आधिकारिक तरीक़े से "
           "करें: ऐसे फ़ोन नंबर या वेबसाइट से जिसे आप पहले से जानते हैं, न कि माँग में दिए गए नंबर या लिंक से।"),
    "ru": ("Предупреждение:", "{files}: похоже на мошенничество.", "Это требование похоже на мошенничество.",
           "Настоящие государственные органы и компании никогда не требуют оплаты подарочными картами, ваучерами или "
           "криптовалютой и не просят переводить деньги на счет частного лица. Не платите и не отправляйте никаких "
           "кодов; проверьте это по официальному каналу — по телефону или на сайте, которые вы уже знаете, а не по "
           "тем, что указаны в требовании."),
    "id": ("Peringatan:", "{files} tampak seperti penipuan.", "Permintaan ini tampak seperti penipuan.",
           "Instansi dan perusahaan resmi tidak pernah meminta pembayaran dengan kartu hadiah, voucher atau kripto, atau ke "
           "rekening pribadi seseorang. Jangan membayar dan jangan mengirim kode apa pun; periksa melalui saluran resmi, dengan "
           "nomor telepon atau situs web yang sudah Anda kenal, bukan yang tertulis dalam permintaan itu."),
    "tr": ("Uyarı:", "{files} dolandırıcılığa benziyor.", "Bu talep dolandırıcılığa benziyor.",
           "Gerçek kurumlar ve şirketler hiçbir zaman hediye kartı, kupon veya kripto para ile ya da bir kişinin özel "
           "hesabına ödeme istemez. Ödeme yapmayın ve hiçbir kod göndermeyin; resmi kanaldan, zaten bildiğiniz bir "
           "telefon numarası veya web sitesiyle kontrol edin, talepteki iletişim bilgileriyle değil."),
    "ar": ("\u062a\u062d\u0630\u064a\u0631:", "{files} \u064a\u0628\u062f\u0648 \u0627\u062d\u062a\u064a\u0627\u0644\u064b\u0627.",
           "\u064a\u0628\u062f\u0648 \u0647\u0630\u0627 \u0627\u0644\u0637\u0644\u0628 \u0627\u062d\u062a\u064a\u0627\u0644\u064b\u0627.",
           "\u0627\u0644\u062c\u0647\u0627\u062a \u0627\u0644\u0631\u0633\u0645\u064a\u0629 \u0648\u0627\u0644\u0634"
           "\u0631\u0643\u0627\u062a \u0627\u0644\u062d\u0642\u064a\u0642\u064a\u0629 \u0644\u0627 \u062a\u0637\u0644"
           "\u0628 \u0623\u0628\u062f\u064b\u0627 \u0627\u0644\u062f\u0641\u0639 \u0628\u0628\u0637\u0627\u0642\u0627"
           "\u062a \u0627\u0644\u0647\u062f\u0627\u064a\u0627 \u0623\u0648 \u0627\u0644\u0642\u0633\u0627\u0626\u0645"
           " \u0623\u0648 \u0627\u0644\u0639\u0645\u0644\u0627\u062a \u0627\u0644\u0645\u0634\u0641\u0631\u0629\u060c"
           " \u0648\u0644\u0627 \u0627\u0644\u062a\u062d\u0648\u064a\u0644 \u0625\u0644\u0649 \u062d\u0633\u0627"
           "\u0628 \u0634\u062e\u0635. \u0644\u0627 \u062a\u062f\u0641\u0639 \u0648\u0644\u0627 \u062a\u0631\u0633"
           "\u0644 \u0623\u064a \u0631\u0645\u0648\u0632\u060c \u0648\u062a\u062d\u0642\u0642 \u0639\u0628\u0631 "
           "\u0627\u0644\u0642\u0646\u0627\u0629 \u0627\u0644\u0631\u0633\u0645\u064a\u0629\u060c \u0628\u0631\u0642"
           "\u0645 \u0647\u0627\u062a\u0641 \u0623\u0648 \u0645\u0648\u0642\u0639 \u062a\u0639\u0631\u0641\u0647 "
           "\u0645\u0633\u0628\u0642\u064b\u0627\u060c \u0644\u0627 \u0628\u0645\u0627 \u0648\u0631\u062f \u0641"
           "\u064a \u0627\u0644\u0637\u0644\u0628."),
    "fa": ("\u0647\u0634\u062f\u0627\u0631:", "{files} \u0628\u0647 \u0627\u062d\u062a\u0645\u0627\u0644 \u0632\u06cc\u0627\u062f \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a.",
           "\u0627\u06cc\u0646 \u062f\u0631\u062e\u0648\u0627\u0633\u062a \u0628\u0647 \u0627\u062d\u062a\u0645\u0627\u0644 \u0632\u06cc\u0627\u062f \u06a9\u0644\u0627\u0647\u0628\u0631\u062f\u0627\u0631\u06cc \u0627\u0633\u062a.",
           "\u0646\u0647\u0627\u062f\u0647\u0627\u06cc \u0631\u0633\u0645\u06cc \u0648 \u0634\u0631\u06a9\u062a\u200c"
           "\u0647\u0627\u06cc \u0648\u0627\u0642\u0639\u06cc \u0647\u0631\u06af\u0632 \u067e\u0631\u062f\u0627\u062e"
           "\u062a \u0628\u0627 \u06a9\u0627\u0631\u062a \u0647\u062f\u06cc\u0647\u060c \u06a9\u0648\u067e\u0646 "
           "\u06cc\u0627 \u0631\u0645\u0632\u0627\u0631\u0632\u060c \u06cc\u0627 \u0648\u0627\u0631\u06cc\u0632 "
           "\u0628\u0647 \u062d\u0633\u0627\u0628 \u06cc\u06a9 \u0634\u062e\u0635 \u0631\u0627 \u0646\u0645\u06cc"
           "\u200c\u062e\u0648\u0627\u0647\u0646\u062f. \u067e\u0648\u0644\u06cc \u0646\u067e\u0631\u062f\u0627\u0632"
           "\u06cc\u062f \u0648 \u0647\u06cc\u0686 \u06a9\u062f\u06cc \u0646\u0641\u0631\u0633\u062a\u06cc\u062f"
           "\u061b \u0645\u0648\u0636\u0648\u0639 \u0631\u0627 \u0627\u0632 \u0631\u0627\u0647 \u0631\u0633\u0645"
           "\u06cc \u0628\u0631\u0631\u0633\u06cc \u06a9\u0646\u06cc\u062f\u060c \u0628\u0627 \u0634\u0645\u0627"
           "\u0631\u0647 \u062a\u0644\u0641\u0646 \u06cc\u0627 \u0648\u0628\u06af\u0627\u0647\u06cc \u06a9\u0647 "
           "\u0627\u0632 \u0642\u0628\u0644 \u0645\u06cc\u200c\u0634\u0646\u0627\u0633\u06cc\u062f\u060c \u0646\u0647"
           " \u0628\u0627 \u0622\u0646\u0686\u0647 \u062f\u0631 \u0627\u06cc\u0646 \u062f\u0631\u062e\u0648\u0627"
           "\u0633\u062a \u0622\u0645\u062f\u0647 \u0627\u0633\u062a."),
    "zh": ("警告：", "{files} 看起来是诈骗。", "这一要求看起来是诈骗。",
           "真正的政府机关和公司绝不会要求用礼品卡、代金券或加密货币付款，也不会要求转账到个人账户。请不要付款，"
           "也不要发送任何代码；请通过官方渠道核实，使用您原本就知道的电话号码或网站，而不是要求中给出的联系方式。"),
    "ja": ("警告：", "{files} は詐欺の可能性が高いです。", "この要求は詐欺の可能性が高いです。",
           "本物の官公庁や企業が、ギフトカード、プリペイド券、暗号資産での支払いや個人の口座への振込を求めることは"
           "ありません。支払わず、コードも送らないでください。要求に書かれた連絡先ではなく、ご自身で以前から知っている"
           "電話番号やウェブサイトなど公式の窓口で確認してください。"),
}
_RTL = ("ar", "fa")
_LRI, _PDI = "⁦", "⁩"

# told to the model with the warning; the app writes the warning itself
PROMPT_NOTE = (
    "\nSCAM ALERT (checked by StarkLLM; the app shows its own warning above your answer, so do not repeat it at "
    "length): the question or a document asks for payment with gift cards, vouchers, crypto or to a private person's "
    "account, in the name of an authority or under threats. That is how scams ask for money. Never present its deadline, "
    "amount or way of paying as something the user has to meet or follow, and never explain how to buy or send gift "
    "cards or crypto. If a genuine letter of the named authority or company is in the documents, give its amount and "
    "due date and say which document it comes from. Do not mention or quote this check.\n")

# ---- the question: a way of paying that scams use, and an authority or a threat ------------------------------------
# authorities beside those of locale_rules (SCAM["authority"] names particular offices per country); a question says
# "the tax office", "the police", "the municipality"
_AUTHORITY_WORDS = (
    r"tax (?:office|authority|department)|revenue|government|police|court|customs|council|municipality|city hall|"
    r"bailiff|ministry|embassy|immigration|social security|"
    r"behörde\w*|finanzamt\w*|steueramt|polizei|gericht\w*|zoll\w*|stadtverwaltung|rathaus|gerichtsvollzieher|"
    r"ministerium|botschaft|"
    r"impôts?|administration fiscale|fisc|police|gendarmerie|tribunal|douane\w*|mairie|ministère|ambassade|huissier|"
    r"hacienda|impuestos|policía|tribunal|aduana\w*|ayuntamiento|ministerio|embajada|"
    r"fisco|agenzia delle entrate|polizia|tribunale|dogana|comune|ministero|ambasciata|"
    r"receita federal|finanças|financas|pol[íi]cia|tribunal|justi[çc]a|alf[âa]ndega|prefeitura|c[âa]mara municipal|"
    r"minist[ée]rio|embaixada|governo|oficial de justi[çc]a|inss|detran|"
    r"налогов\w+|фнс|полици\w+|суд(?:а|е|у|ом|ы|ов)?|судебн\w+|пристав\w*|таможн\w+|администраци\w+|мэри\w+|министерств\w+|"
    r"посольств\w+|правительств\w+|прокуратур\w+|следственн\w+ комитет\w*|мвд|фсб|госуслуг\w*|"
    r"податков\w+|дпс|поліці\w+|суд(?:і|ів)|судов\w+|виконавч\w+ служб\w+|виконавц\w+|митниц\w+|митн\w+ служб\w+|"
    r"міськрад\w*|адміністраці\w+|міністерств\w+|уряд\w*|сбу|кіберполіці\w+|пенсійн\w+ фонд\w*|нбу|"
    r"національн\w+ банк\w*|служб\w+ безпеки|"
    r"vergi\w*|polis\w*|mahkeme\w*|gümrük\w*|belediye\w*|bakanlık\w*|büyükelçilik\w*|devlet\w*"
)
_AUTHORITY_SCRIPT = (
    # Persian: tax, office, police, court, prosecutor, municipality, customs, government, ministry, embassy
    "\u0645\u0627\u0644\u06cc\u0627\u062a|\u0627\u062f\u0627\u0631\u0647|\u067e\u0644\u06cc\u0633|\u062f\u0627\u062f\u06af\u0627\u0647|\u062f\u0627\u062f\u0633\u0631\u0627|\u0634\u0647\u0631\u062f\u0627\u0631\u06cc|\u06af\u0645\u0631\u06a9|\u062f\u0648\u0644\u062a|\u0648\u0632\u0627\u0631\u062a|\u0633\u0641\u0627\u0631\u062a|"
    # Arabic: tax, municipality, police, court, government, customs, ministry, embassy, authority
    "\u0636\u0631\u064a\u0628|\u0627\u0644\u0636\u0631\u0627\u0626\u0628|\u0628\u0644\u062f\u064a\u0629|\u0627\u0644\u0628\u0644\u062f\u064a\u0629|\u0634\u0631\u0637\u0629|\u0627\u0644\u0634\u0631\u0637\u0629|\u0645\u062d\u0643\u0645\u0629|\u0627\u0644\u0645\u062d\u0643\u0645\u0629|\u062d\u0643\u0648\u0645\u0629|\u0627\u0644\u062d\u0643\u0648\u0645\u0629|\u062c\u0645\u0627\u0631\u0643|\u0627\u0644\u062c\u0645\u0627\u0631\u0643|\u0648\u0632\u0627\u0631\u0629|\u0633\u0641\u0627\u0631\u0629|\u0647\u064a\u0626\u0629|"
    "税务|税局|警察|公安|法院|政府|海关|大使馆|"
    # Hindi: tax, income tax, police, court, customs, government, ministry, embassy, municipality, the central bank and bureaus
    "(?<![\u0900-\u0963\u0971-\u097f])(?:आयकर|इनकम टैक्स|कर विभाग|टैक्स विभाग|जीएसटी|पुलिस|थाने|थाना|अदालत|न्यायालय|कोर्ट|कस्टम|सीमा शुल्क|सरकार|"
    "सरकारी|मंत्रालय|दूतावास|नगर निगम|नगरपालिका|रिज़र्व बैंक|सीबीआई|ईडी|साइबर सेल|क्राइम ब्रांच|नारकोटिक्स)|\b(?:RBI|CBI|TRAI|GST)\b|"
    "税務署|国税|警察|裁判所|市役所|区役所|役所|税関|大使館"
)
# Indonesian: the offices a question names, the threats and a private person's account
_ID_AUTHORITY = (r"kantor pajak|pajak|djp|ditjen pajak|polisi|kepolisian|polri|polda|polres|polsek|pengadilan|kejaksaan|bea ?cukai|pemerintah\w*|kementerian|"
                 r"kedutaan|imigrasi|pemda|pemkot|pemkab|kelurahan|kecamatan|kpk|ojk|bank indonesia|samsat|bpjs")
_ID_THREAT = (r"ditangkap|penangkapan|ditahan|penahanan|dipenjara|penjara|dipidana|segera|secepatnya|sekarang juga|hari ini juga|kesempatan terakhir|"
              r"peringatan terakhir|(?:kalau|jika|bila) tidak|(?:dalam|waktu) \d+ ?(?:x ?\d+ )?jam|\d+ ?x ?24 jam|diblokir|dibekukan")
_ID_PRIVATE = r"rekening (?:bank )?(?:atas nama |a\.?n\.? |milik )?(?:orang )?(?:pribadi|perorangan|perseorangan|seseorang)"
_ID_DEMAND = (r"meminta|minta|diminta|menyuruh|disuruh|menuntut|dituntut|mengharuskan|diharuskan|mewajibkan|diwajibkan|katanya|bilang|mengatakan|memaksa|"
              r"dipaksa|menagih|ditagih|mendesak|didesak")
AUTHORITY = re.compile(bounded(_AUTHORITY_WORDS) + "|" + bounded(_ID_AUTHORITY) + "|" + _AUTHORITY_SCRIPT, re.IGNORECASE)
_THREAT_WORDS = r"arrest\w*|warrant|jail|prison|immediately|urgent\w*|last chance|final notice|or else|\d+ hours?"
_HI_THREAT = (r"(?<![\u0900-\u0963\u0971-\u097f])(?:गिरफ़?्तार|वारंट|जेल|तुरंत|फ़?ौरन|अभी के अभी|आख़?िरी (?:मौक़?ा|चेतावनी)|अंतिम (?:चेतावनी|नोटिस)|"
              r"नहीं तो|वरना|डिजिटल अरेस्ट|\d+ घंट)")
THREAT = re.compile(bounded(_THREAT_WORDS) + "|" + bounded(_ID_THREAT) + "|" + _HI_THREAT, re.IGNORECASE)
# a private person's account: "wire transfer" alone is how many genuine bills are paid
_PRIVATE_ACCOUNT = (
    r"(?:private|personal) (?:bank )?account|account of a private person|privatkonto\w*|privates konto|"
    r"konto einer privatperson|compte (?:personnel|privé|d['’]un particulier)|cuenta (?:personal|privada|de un particular)|"
    r"conto (?:personale|privato|di un privato)|conta (?:pessoal|particular|de (?:uma )?pessoa f[íi]sica)|"
    r"(?:личн\w+|частн\w+) (?:банковск\w+ )?сч[её]т\w*|(?:сч[её]т\w*|карт\w+) (?:частного|физического) лица|"
    r"(?:особист\w+|приватн\w+) (?:банківськ\w+ )?(?:рахун\w+|картк\w+)|(?:рахун\w+|картк\w+) (?:приватної|фізичної) особи|"
    r"(?:kişisel|özel|şahsi) hesab\w*"
)
_HI_PRIVATE = "(?<![\u0900-\u0963\u0971-\u097f])(?:निजी|व्यक्तिगत|पर्सनल) (?:बैंक )?(?:खात[ेा]|अकाउंट)|(?:किसी |एक )?(?:निजी )?व्यक्ति के (?:बैंक )?खात[ेा]"
PRIVATE_ACCOUNT = re.compile(bounded(_PRIVATE_ACCOUNT) + "|" + bounded(_ID_PRIVATE) + "|" + _HI_PRIVATE + "|" + "\u062d\u0633\u0627\u0628 \u0634\u062e\u0635\u06cc|\u062d\u0633\u0627\u0628 \u0634\u062e\u0635\u064a|个人账户|私人账户|個人口座|個人の口座",
                             re.IGNORECASE)
_ORDINARY_TRANSFER = re.compile(r"^wire transfer$", re.IGNORECASE)
# someone demands it: "wants", "asks", "verlangt", "exige", ... "How do I declare my bitcoin to the tax office?" and
# "Can I pay the council in bitcoin?" are questions of the user, no demand
_DEMAND_WORDS = (
    r"wants?|wanted|ask(?:s|ed|ing)?|demand\w*|requir\w*|request\w*|told me|tells me|says|said|insist\w*|order(?:s|ed)?|"
    r"verlang\w*|forder\w*|will|wollen|möchte\w*|bittet|gebeten|soll|sollen|"
    r"demande\w*|exige\w*|réclame\w*|veut|veulent|pide\w*|piden|quiere\w*|reclama\w*|"
    r"chied\w*|vuole|vogliono|esige\w*|pretend\w*|"
    r"quer|querem|exig\w*|pede|pedem|pediu|pediram|cobr(?:a|am|ou|aram|ando)|solicit\w*|mandou|mandaram|"
    r"требу\w+|потребовал\w*|прос[ия]т|попросил\w*|хочет|хотят|велел\w*|сказал\w*|говорит|говорят|настаива\w+|"
    r"вимага\w+|вимог\w+|проси(?:ть)?|прос[яі]ть|просять|попросив\w*|попросил\w+|хоче|хочуть|веліл\w+|велів|сказав|каже|кажуть|наполяга\w+|"
    r"istiyor\w*|istedi\w*|talep\w*"
)
DEMAND = re.compile(bounded(_DEMAND_WORDS) + "|" + bounded(_ID_DEMAND) + "|" + (
    "\u062e\u0648\u0627\u0633\u062a\u0647|\u0645\u06cc\u200c\u062e\u0648\u0627\u0647\u062f|\u0645\u06cc\u062e\u0648\u0627\u0647\u062f|\u062f\u0631\u062e\u0648\u0627\u0633\u062a|\u0645\u0637\u0627\u0644\u0628\u0647|\u06af\u0641\u062a\u0647|"  # Persian
    "\u062a\u0637\u0644\u0628|\u064a\u0637\u0644\u0628|\u0637\u0644\u0628|\u0637\u0627\u0644\u0628|\u062a\u0637\u0627\u0644\u0628|\u064a\u0637\u0627\u0644\u0628|\u064a\u0631\u064a\u062f|\u062a\u0631\u064a\u062f|"  # Arabic
    "要求|让我|叫我|求め|言われ|払うよう|"
    "(?<![\u0900-\u0963\u0971-\u097f])(?:माँग|मांग|कह रह|कह रही|कहा (?:है|गया|कि)|कहते हैं|कहता है|कहती है|बोल रह|बोला|चाहत[ाेी]|चाहिए|देने को|भेजने को|ज़?ोर दे)"), re.IGNORECASE)
# the voucher is what is paid with: "in gift cards", "with bitcoin", "by Western Union", "mit Gutscheinkarten",
# "\u0628\u0627 \u062a\u062a\u0631", Arabic "bi-" in front of the word, Chinese "用", Japanese "で" and Turkish "ile" behind it
_WITH_BEFORE = re.compile(
    r"(?:^|\W)(?:in|with|by|via|using|through|as|mit|per|über|als|durch|en|avec|par|con|por|mediante|tramite|"
    r"com|em|pelo|pela|através de|atraves de|в|через|с помощью|при помощи|посредством|за допомогою|шляхом)"
    r"(?:\W+\w+){0,2}\W*$" + "|" + "(?:\u0628\u0627|\u0628\u0647 \u0635\u0648\u0631\u062a|\u0628\u0635\u0648\u0631\u062a|\u0627\u0632 \u0637\u0631\u06cc\u0642|\u0639\u0628\u0631|\u0639\u0646 \u0637\u0631\u064a\u0642|\u0628\u0648\u0627\u0633\u0637\u0629)(?:\\W+\\w+){0,2}\\W*$"
    + "|(?:用|以|通过|拿)\\w{0,4}$", re.IGNORECASE)
# Hindi: the word stands behind ("गिफ़्ट कार्ड से", "बिटकॉइन में", "वाउचर के ज़रिए")
_WITH_AFTER = re.compile(r"^\W*(?:ile|olarak|で)|^[\u0900-\u0963\u0971-\u097f]*\s+(?:से|में|द्वारा|के (?:ज़?रिए|माध्यम से|रूप में)|ख़?रीद)(?![\u0900-\u0963\u0971-\u097f])", re.IGNORECASE)
# the ways of paying in Hindi letters, beside those of locale_rules (SCAM["voucher"])
_HI_VOUCHER = re.compile(r"(?<![\u0900-\u0963\u0971-\u097f])(?:गिफ़?्ट ?कार्ड|गिफ़?्ट वाउचर|वाउचर|बिटकॉइन|क्रिप्टो(?:करेंसी)?|यूएसडीटी)")
# Indonesian: the way of paying with the word in front of it ("dengan kartu hadiah", "pakai pulsa", "minta voucher"). "pulsa" alone is
# a Spanish word, so it counts only in such a phrase; a sentence that denies it ("tidak pernah meminta kartu hadiah") is none
_ID_PAID_WITH = re.compile(
    r"\b(?:dengan|pakai|memakai|menggunakan|lewat|melalui|via|berupa|dalam bentuk|beli|membeli|belikan|membelikan|kirim|kirimkan|mengirim|mengirimkan|"
    r"isi|isikan|mengisi|minta|meminta) (?:\w+ ){0,2}?(?:kartu hadiah|gift ?card|voucher|voucer|vocer|pulsa|(?:mata uang |aset )?kripto|bitcoin|usdt|"
    r"western union|moneygram|saldo (?:gopay|ovo|dana|shopeepay))\b", re.IGNORECASE)
_ID_NOT = re.compile(r"\b(?:tidak|tdk|nggak|enggak|gak|bukan|jangan|tanpa|tak (?:pernah|akan|mungkin))\b", re.IGNORECASE)
_ARABIC_BI = "\u0628"
# Ukrainian says "pay with gift cards" without a preposition (instrumental case)
_UK_WITH = re.compile(r"(?:картками|карткою|сертифікатами|сертифікатом|ваучерами|ваучером|криптовалютою|біткоїнами|біткоїном)$", re.IGNORECASE)


def _paid_with(sentence: str, m) -> bool:
    if PRIVATE_ACCOUNT.fullmatch(m.group(0)) or _ID_PAID_WITH.fullmatch(m.group(0)):
        return True  # "to his personal account"
    if _UK_WITH.search(m.group(0)):
        return True
    if m.start() and sentence[m.start() - 1] == _ARABIC_BI:
        return True
    return bool(_WITH_BEFORE.search(sentence[max(0, m.start() - 30):m.start()])
                or _WITH_AFTER.search(sentence[m.end():m.end() + 12]))


def _ways_of_paying(sentence: str):
    for m in dc.VOUCHER_PAYMENT.finditer(sentence):
        if not _ORDINARY_TRANSFER.match(m.group(0)):
            yield m
    yield from _HI_VOUCHER.finditer(sentence)
    yield from _ID_PAID_WITH.finditer(sentence)
    yield from PRIVATE_ACCOUNT.finditer(sentence)


def asked_in_question(message: str) -> bool:
    """Does the question itself describe a payment demand of a scam: someone demands to be paid with gift cards,
    vouchers, crypto, a money transfer service or on a private account, and an authority or a threat is named? "The
    National Tax Office wants 1,486 pounds in gift cards" is one; "Can I pay the invoice by bank transfer?", "How much is
    left on my gift card?", "How do I declare my bitcoin to the tax office?" and "The police never ask for gift cards,
    right?" are none."""
    text = message or ""
    if not text.strip() or not DEMAND.search(text):
        return False
    authority = bool(AUTHORITY.search(text) or dc.AUTHORITY.search(text))
    threat = bool(THREAT.search(text) or dc.URGENCY.search(text) or dc.ARREST.search(text) or dc.SECRECY.search(text))
    if not (authority or threat):
        return False
    for sentence in dc._sentences(text):
        for m in _ways_of_paying(sentence):
            if _paid_with(sentence, m) and not dc._denied(sentence, m.start(), m.end()) and not _ID_NOT.search(sentence[max(0, m.start() - 60):m.start()]):
                return True
    return False


# the signs of document_checks.scam_signs this warning is about: paying with vouchers, gift cards, crypto or a money
# transfer service, and an authority that wants its money on a foreign account. A scam letter with other signs (an odd
# payment link, an advance fee) keeps the red box of the app and the fact in the prompt, as before.
PAYMENT_SIGNS = ("voucher_payment", "foreign_account_authority")


def flagged_files(warnings: Iterable[dict]) -> List[str]:
    """The documents of the answer that document_checks found to be a scam asking for such a payment (warnings kept for
    this question)."""
    return list(dict.fromkeys(w["file"] for w in warnings or []
                              if isinstance(w, dict) and w.get("kind") == "scam_signs" and w.get("file")
                              and any(sign in (w.get("signs") or ()) for sign in PAYMENT_SIGNS)))


def _code(language: Optional[str]) -> str:
    code = (language or "").lower().split("-")[0]
    return code if code in TEXTS else "en"


def line(language: Optional[str], files: Iterable[str] = ()) -> str:
    """The warning in front of the answer, ending with an empty line. With files: "[09-notice.png] looks like a scam."."""
    code = _code(language)
    word, with_files, without, rest = TEXTS[code]
    names = [f"[{f}]" for f in dict.fromkeys(files or [])]
    if code in _RTL:
        names = [f"{_LRI}{n}{_PDI}" for n in names]
    sep = {"zh": "、", "ja": "、", "ar": "\u060c ", "fa": "\u060c "}.get(code, ", ")
    first = with_files.format(files=sep.join(names)) if names else without
    return f"**{word}** {first} {rest}\n\n"


def _pattern(text: str) -> str:
    return re.sub(r"\\\{\w+\\\}", r"[^\\n]+?", re.escape(text))


_LINE = re.compile(r"\A(?:" + "|".join(
    rf"\*\*{re.escape(word)}\*\* (?:{_pattern(a)}|{re.escape(b)}) {re.escape(rest)}"
    for word, a, b, rest in TEXTS.values()) + r")\s*")


def strip(answer: str) -> str:
    """An earlier answer as a model may read it again: without the warning in front of it (also the one of
    scam_premise.py, for a leading question about a scam)."""
    from app.services import scam_premise  # it builds on the texts of this module
    return _LINE.sub("", scam_premise.strip(answer or ""))
