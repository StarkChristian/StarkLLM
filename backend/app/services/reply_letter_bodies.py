"""The bodies of the reply letters (reply_letters.py), per kind and language: moved out of reply_letters.py to keep it
within its size budget (scripts/check-architecture.py). Fixed text, no code."""

# the bracketed parts are for the user to fill in
BODIES = {
    "cancel": {
        "de": "hiermit kündige ich den oben genannten Vertrag fristgerecht zum nächstmöglichen Zeitpunkt.\n\n"
              "Bitte bestätigen Sie mir die Kündigung und das Datum, zu dem der Vertrag endet, schriftlich.",
        "en": "I hereby give notice to cancel the contract referred to above at the earliest possible date.\n\n"
              "Please confirm the cancellation and the date on which the contract ends in writing.",
        "fr": "Par la présente, je vous informe de ma décision de résilier le contrat mentionné en objet à la "
              "première date possible.\n\nJe vous remercie de bien vouloir me confirmer par écrit cette résiliation "
              "ainsi que la date de fin du contrat.",
        "es": "Por medio de la presente les comunico mi decisión de dar de baja el contrato arriba indicado en la "
              "fecha más próxima posible.\n\nLes ruego que me confirmen por escrito la baja y la fecha en que "
              "finaliza el contrato.",
        "it": "con la presente comunico la disdetta del contratto sopra indicato alla prima data utile.\n\n"
              "Vi prego di confermarmi per iscritto la disdetta e la data di cessazione del contratto.",
        "pt": "Venho, por meio desta, solicitar o cancelamento do contrato acima referido na data mais próxima "
              "possível.\n\nSolicito que me confirmem por escrito o cancelamento e a data de término do contrato.",
        "ru": "Настоящим уведомляю о расторжении указанного выше договора в ближайший возможный срок.\n\n"
              "Прошу письменно подтвердить расторжение и дату окончания договора.",
        "uk": "Цим повідомляю про розірвання зазначеного вище договору в найближчий можливий строк.\n\n"
              "Прошу письмово підтвердити розірвання та дату закінчення договору.",
        # Hindi: no verb in the first person, whose ending would name the writer a man or a woman
        "hi": "कृपया ऊपर बताए गए अनुबंध को जल्द से जल्द संभव तारीख़ से समाप्त करें। यह पत्र अनुबंध समाप्त करने की मेरी सूचना है।\n\n"
              "कृपया अनुबंध की समाप्ति और समाप्ति की तारीख़ की लिखित पुष्टि भेजें।",
        "id": "Dengan surat ini saya memberitahukan pengakhiran kontrak tersebut di atas pada tanggal paling awal yang "
              "dimungkinkan.\n\nMohon konfirmasikan secara tertulis pengakhiran ini dan tanggal berakhirnya kontrak.",
        "tr": "Yukarıda belirtilen sözleşmemi mümkün olan en erken tarih itibarıyla feshettiğimi bildiririm.\n\n"
              "Fesih işleminin ve sözleşmenin sona erdiği tarihin tarafıma yazılı olarak onaylanmasını rica ederim.",
    },
    "objection": {
        "de": "gegen {noun_acc}{of_date}{amount} lege ich hiermit {objection_word} ein.\n\n"
              "Begründung: [Bitte tragen Sie hier Ihre Gründe ein.]\n\n"
              "Bitte bestätigen Sie mir den Eingang dieses Schreibens.",
        "en": "I hereby object to {noun}{of_date}{amount}.\n\n"
              "My reasons: [Please enter your reasons here.]\n\n"
              "Please confirm that you have received this letter.",
        "fr": "Par la présente, je conteste {noun}{of_date}{amount}.\n\n"
              "Motifs : [Veuillez indiquer ici vos motifs.]\n\n"
              "Je vous remercie de bien vouloir m'accuser réception de ce courrier.",
        "es": "Por medio de la presente presento reclamación contra {noun}{of_date}{amount}.\n\n"
              "Motivos: [Indique aquí sus motivos.]\n\n"
              "Les ruego que me confirmen la recepción de este escrito.",
        "it": "con la presente contesto formalmente {noun}{of_date}{amount}.\n\n"
              "Motivi: [Indichi qui i Suoi motivi.]\n\n"
              "Vi prego di confermarmi il ricevimento della presente.",
        "pt": "Venho, por meio desta, contestar a {noun}{of_date}{amount}.\n\n"
              "Motivos: [Informe aqui os seus motivos.]\n\n"
              "Solicito que me confirmem o recebimento desta carta.",
        "ru": "Настоящим оспариваю {noun}{of_date}{amount}.\n\n"
              "Мои доводы: [Укажите здесь свои доводы.]\n\n"
              "Прошу подтвердить получение этого письма.",
        "uk": "Цим заперечую {noun}{of_date}{amount}.\n\n"
              "Мої доводи: [Вкажіть тут свої доводи.]\n\n"
              "Прошу підтвердити отримання цього листа.",
        "hi": "{of_date}{amount}{noun} पर यह मेरी आपत्ति है।\n\n"
              "कारण: [कृपया अपने कारण यहाँ लिखें।]\n\n"
              "कृपया इस पत्र की प्राप्ति की पुष्टि करें।",
        "id": "Dengan surat ini saya mengajukan keberatan atas {noun}{of_date}{amount}.\n\n"
              "Alasan saya: [Mohon tuliskan alasan Anda di sini.]\n\n"
              "Mohon konfirmasikan bahwa surat ini telah Anda terima.",
        "tr": "{of_date}{amount}{noun_dat} itiraz ediyorum.\n\n"
              "Gerekçe: [Lütfen gerekçelerinizi buraya yazınız.]\n\n"
              "Bu yazının tarafınıza ulaştığını onaylamanızı rica ederim.",
    },
    "deferral": {
        "de": "zu {noun_dat}{of_date}: Den geforderten Betrag{amount} kann ich derzeit nicht in einer Summe zahlen.\n\n"
              "Ich bitte Sie daher um eine Stundung bis zum [Datum] oder um eine Ratenzahlung in monatlichen Raten "
              "von je [Betrag].\n\nGrund: [Bitte tragen Sie hier Ihren Grund ein.]\n\n"
              "Bitte bestätigen Sie mir die Vereinbarung schriftlich.",
        "en": "With reference to {noun}{of_date}: I am currently unable to pay the amount due{amount} in one sum.\n\n"
              "I therefore ask you to allow me to pay by [date], or in monthly instalments of [amount].\n\n"
              "Reason: [Please enter your reason here.]\n\nPlease confirm the arrangement in writing.",
        "fr": "Suite à {noun}{of_date}, je ne suis actuellement pas en mesure de régler en une seule fois la somme "
              "due{amount}.\n\nJe vous demande donc de m'accorder un délai de paiement jusqu'au [date] ou un "
              "échelonnement en mensualités de [montant].\n\nMotif : [Veuillez indiquer ici votre motif.]\n\n"
              "Je vous remercie de bien vouloir me confirmer cet accord par écrit.",
        "es": "En relación con {noun}{of_date}, actualmente no me es posible abonar en un solo pago el importe "
              "adeudado{amount}.\n\nPor ello les solicito un aplazamiento del pago hasta el [fecha] o el pago en "
              "cuotas mensuales de [importe].\n\nMotivo: [Indique aquí su motivo.]\n\n"
              "Les ruego que me confirmen el acuerdo por escrito.",
        "it": "in riferimento {noun_rif}{of_date}, al momento non sono in grado di pagare in un'unica soluzione "
              "l'importo dovuto{amount}.\n\nVi chiedo pertanto una dilazione del pagamento fino al [data] oppure un "
              "pagamento in rate mensili di [importo].\n\nMotivo: [Indichi qui il Suo motivo.]\n\n"
              "Vi prego di confermarmi l'accordo per iscritto.",
        "pt": "Com referência à {noun}{of_date}, no momento não tenho condições de pagar de uma só vez o valor "
              "devido{amount}.\n\nPor isso, solicito a prorrogação do pagamento até [data] ou o parcelamento em "
              "prestações mensais de [valor].\n\nMotivo: [Informe aqui o seu motivo.]\n\n"
              "Solicito que me confirmem o acordo por escrito.",
        "ru": "Отвечаю на {noun}{of_date}: сейчас у меня нет возможности оплатить причитающуюся сумму{amount} одним "
              "платежом.\n\nПоэтому прошу разрешить мне оплату до [дата] или ежемесячными платежами по [сумма].\n\n"
              "Причина: [Укажите здесь причину.]\n\nПрошу письменно подтвердить договоренность.",
        "uk": "У відповідь на {noun}{of_date}: зараз я не маю змоги сплатити належну суму{amount} одним платежем.\n\n"
              "Тому прошу дозволити мені сплатити її до [дата] або щомісячними платежами по [сума].\n\n"
              "Причина: [Вкажіть тут причину.]\n\nПрошу письмово підтвердити домовленість.",
        "hi": "{of_date}{noun} के संदर्भ में: फ़िलहाल मेरे लिए बकाया राशि{amount} एक साथ चुकाना संभव नहीं है।\n\n"
              "इसलिए अनुरोध है कि मुझे [तारीख़] तक भुगतान करने या [राशि] की मासिक क़िस्तों में भुगतान करने की अनुमति दें।\n\n"
              "कारण: [कृपया अपना कारण यहाँ लिखें।]\n\nकृपया इस व्यवस्था की लिखित पुष्टि भेजें।",
        "id": "Sehubungan dengan {noun}{of_date}: saat ini saya tidak mampu membayar jumlah yang terutang{amount} "
              "sekaligus.\n\nOleh karena itu, saya mohon diizinkan membayar paling lambat [tanggal] atau dengan cicilan "
              "bulanan sebesar [jumlah].\n\nAlasan: [Mohon tuliskan alasan Anda di sini.]\n\n"
              "Mohon konfirmasikan kesepakatan ini secara tertulis.",
        "tr": "{of_date}{noun_dat} ilişkin olarak{amount} borcu şu anda tek seferde ödeyemiyorum.\n\n"
              "Bu nedenle ödemenin [tarih] tarihine kadar ertelenmesini veya aylık [tutar] taksitlerle ödenmesini "
              "rica ediyorum.\n\nGerekçe: [Lütfen gerekçenizi buraya yazınız.]\n\n"
              "Varılan anlaşmayı yazılı olarak onaylamanızı rica ederim.",
    },
    "correction": {
        "de": "in {bill_dat}{of_date}{amount} ist mir ein Fehler aufgefallen: [Bitte beschreiben Sie hier, was nicht "
              "stimmt.]\n\nBitte prüfen Sie die Rechnung und senden Sie mir eine berichtigte Rechnung zu.",
        "en": "I have found an error in {bill}{of_date}{amount}: [Please describe here what is wrong.]\n\n"
              "Please check the invoice and send me a corrected invoice.",
        "fr": "J'ai constaté une erreur dans {bill}{of_date}{amount} : [Veuillez décrire ici ce qui est inexact.]\n\n"
              "Je vous remercie de bien vouloir vérifier cette facture et de m'adresser une facture rectifiée.",
        "es": "He detectado un error en {bill}{of_date}{amount}: [Describa aquí lo que no es correcto.]\n\n"
              "Les ruego que revisen la factura y me envíen una factura rectificada.",
        "it": "ho riscontrato un errore nella Vostra fattura{of_date}{amount}: [Descriva qui che cosa non è corretto.]\n\n"
              "Vi prego di verificare la fattura e di inviarmi una fattura rettificata.",
        "pt": "Constatei um erro na {bill}{of_date}{amount}: [Descreva aqui o que não está correto.]\n\n"
              "Solicito que verifiquem a fatura e me enviem uma fatura corrigida.",
        "ru": "{bill}{of_date}{amount} содержит ошибку: [Опишите здесь, что неверно.]\n\n"
              "Прошу проверить счет и прислать мне исправленный счет.",
        "uk": "{bill}{of_date}{amount} містить помилку: [Опишіть тут, що неправильно.]\n\n"
              "Прошу перевірити рахунок і надіслати мені виправлений рахунок.",
        "hi": "{of_date}{amount}{bill} में एक ग़लती है: [कृपया यहाँ लिखें कि क्या ग़लत है।]\n\n"
              "कृपया बिल की जाँच करें और मुझे सही किया हुआ बिल भेजें।",
        "id": "Saya menemukan kesalahan pada {bill}{of_date}{amount}: [Mohon jelaskan di sini apa yang salah.]\n\n"
              "Mohon periksa tagihan tersebut dan kirimkan tagihan yang sudah diperbaiki kepada saya.",
        "tr": "{of_date}{amount}faturanızda bir hata tespit ettim: [Lütfen neyin yanlış olduğunu buraya "
              "yazınız.]\n\nFaturayı kontrol ederek tarafıma düzeltilmiş bir fatura göndermenizi rica ederim.",
    },
    "refuse_consent": {
        "de": "zu {noun_dat}{of_date}{amount}: Der verlangten Mieterhöhung stimme ich nicht zu.\n\n"
              "Begründung: [Bitte tragen Sie hier Ihre Gründe ein.]\n\n"
              "Bitte bestätigen Sie mir den Eingang dieses Schreibens.",
        "en": "With reference to {noun}{of_date}{amount}: I do not consent to the rent increase you have asked for.\n\n"
              "My reasons: [Please enter your reasons here.]\n\n"
              "Please confirm that you have received this letter.",
        "fr": "Suite à {noun}{of_date}{amount}, je vous informe que je n'accepte pas l'augmentation de loyer "
              "demandée.\n\nMotifs : [Veuillez indiquer ici vos motifs.]\n\n"
              "Je vous remercie de bien vouloir m'accuser réception de ce courrier.",
        "es": "En relación con {noun}{of_date}{amount}, les comunico que no doy mi conformidad al aumento del alquiler "
              "solicitado.\n\nMotivos: [Indique aquí sus motivos.]\n\n"
              "Les ruego que me confirmen la recepción de este escrito.",
        "it": "in riferimento {noun_rif}{of_date}{amount}, comunico che non presto il mio consenso all'aumento del "
              "canone richiesto.\n\nMotivi: [Indichi qui i Suoi motivi.]\n\n"
              "Vi prego di confermarmi il ricevimento della presente.",
        "pt": "Com referência à {noun}{of_date}{amount}, informo que não concordo com o reajuste do aluguel "
              "solicitado.\n\nMotivos: [Informe aqui os seus motivos.]\n\n"
              "Solicito que me confirmem o recebimento desta carta.",
        "ru": "Отвечаю на {noun}{of_date}{amount}: я не даю согласия на требуемое повышение арендной платы.\n\n"
              "Мои доводы: [Укажите здесь свои доводы.]\n\n"
              "Прошу подтвердить получение этого письма.",
        "uk": "У відповідь на {noun}{of_date}{amount}: я не даю згоди на підвищення орендної плати, якого ви вимагаєте.\n\n"
              "Мої доводи: [Вкажіть тут свої доводи.]\n\n"
              "Прошу підтвердити отримання цього листа.",
        "hi": "{of_date}{amount}{noun} के संदर्भ में: आपने किराये में जो बढ़ोतरी माँगी है, उसके लिए मेरी सहमति नहीं है।\n\n"
              "कारण: [कृपया अपने कारण यहाँ लिखें।]\n\n"
              "कृपया इस पत्र की प्राप्ति की पुष्टि करें।",
        "id": "Sehubungan dengan {noun}{of_date}{amount}: saya tidak menyetujui kenaikan sewa yang Anda minta.\n\n"
              "Alasan saya: [Mohon tuliskan alasan Anda di sini.]\n\n"
              "Mohon konfirmasikan bahwa surat ini telah Anda terima.",
        "tr": "{of_date}{amount}{noun_dat} ilişkin olarak talep edilen kira artışını kabul etmiyorum.\n\n"
              "Gerekçe: [Lütfen gerekçelerinizi buraya yazınız.]\n\n"
              "Bu yazının tarafınıza ulaştığını onaylamanızı rica ederim.",
    },
    "sepa_revoke": {
        "de": "hiermit widerrufe ich das Ihnen erteilte SEPA-Lastschriftmandat{mandate} mit sofortiger Wirkung.\n\n"
              "Bitte ziehen Sie keine Beträge mehr von meinem Konto ein und bestätigen Sie mir den Widerruf "
              "schriftlich.",
        "en": "I hereby revoke the SEPA direct debit mandate{mandate} that I gave you, with immediate effect.\n\n"
              "Please do not collect any further amounts from my account, and confirm the revocation in writing.",
        "fr": "Par la présente, je révoque avec effet immédiat le mandat de prélèvement SEPA{mandate} que je vous "
              "avais accordé.\n\nJe vous remercie de ne plus effectuer de prélèvement sur mon compte et de me "
              "confirmer cette révocation par écrit.",
        "es": "Por medio de la presente revoco con efecto inmediato la orden de domiciliación SEPA{mandate} que les "
              "había otorgado.\n\nLes ruego que no realicen más cargos en mi cuenta y que me confirmen la revocación "
              "por escrito.",
        "it": "con la presente revoco con effetto immediato il mandato di addebito diretto SEPA{mandate} a Voi "
              "conferito.\n\nVi prego di non effettuare più addebiti sul mio conto e di confermarmi la revoca per "
              "iscritto.",
        "pt": "Venho, por meio desta, revogar com efeito imediato a autorização de débito direto SEPA{mandate} que "
              "concedi a V. Sas.\n\nSolicito que não efetuem mais débitos na minha conta e que me confirmem a "
              "revogação por escrito.",
        "ru": "Настоящим отзываю выданный вам мандат на прямое дебетование SEPA{mandate}; отзыв действует немедленно.\n\n"
              "Прошу больше не списывать средства с моего счета и письменно подтвердить отзыв.",
        "uk": "Цим відкликаю наданий вам мандат на пряме дебетування SEPA{mandate}; відкликання діє негайно.\n\n"
              "Прошу більше не списувати кошти з мого рахунку та письмово підтвердити відкликання.",
        "hi": "आपको दिया गया मेरा SEPA डायरेक्ट डेबिट मैंडेट{mandate} तुरंत प्रभाव से रद्द माना जाए।\n\n"
              "कृपया मेरे खाते से आगे कोई राशि न काटें और मैंडेट रद्द होने की लिखित पुष्टि भेजें।",
        "id": "Dengan surat ini saya mencabut mandat debit langsung SEPA{mandate} yang saya berikan kepada Anda, berlaku "
              "segera.\n\nMohon tidak lagi menarik dana dari rekening saya dan konfirmasikan pencabutan ini secara tertulis.",
        "tr": "Tarafınıza vermiş olduğum SEPA otomatik ödeme talimatını{mandate} derhal geçerli olmak üzere iptal "
              "ediyorum.\n\nHesabımdan başka tahsilat yapmamanızı ve iptali yazılı olarak onaylamanızı rica ederim.",
    },
}
