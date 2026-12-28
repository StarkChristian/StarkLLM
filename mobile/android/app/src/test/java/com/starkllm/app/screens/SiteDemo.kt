package com.starkllm.app.screens

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.EngineStatus
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Home
import com.starkllm.app.data.Link
import com.starkllm.app.data.RecentDocument
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.DEFAULT_THEME
import com.starkllm.app.ui.Dates
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.LocalNavigate
import com.starkllm.app.ui.Words
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/**
 * Made-up, localized demo data shared by the website pictures ([SiteShotsTest]) and the store pictures
 * ([PlayShotsTest]): every person, company, computer and document is fictional.
 */
internal object SiteDemo {
    /** One language's demo letters; amounts are written as letters in that country write them */
    class Site(
        val language: String,
        val qualifiers: String,
        val pc: String,
        val folder: String,
        val title: String,
        val question: String,
        /** the answer; %s is the due date */
        val answer: String,
        val sources: List<String>,
        val sender: String,
        val amount: String,
        val bill: String,
        val housing: String,
        val insurer: String,
        val insurance: String,
        val scam: String,
        val city: String,
    )

    val sites = listOf(
        Site("en", "en-rUS", "Computer", "Letters", "Electricity bill",
            "How much is the electricity bill and when is it due?",
            "Your bill from **Sampletown Power & Light** is **\$142.37**. Please pay it by **%s**.\n\n" +
                "- Period: November 2026, 512 kWh\n- Customer number: 2048-7731\n- Invoice number: INV-2026-11-4471\n\n" +
                "That is \$11.20 more than last month, mainly because you used more electricity.",
            listOf("Electric-bill-Dec.pdf (Page 1)", "Electric-bill-Dec.pdf (Page 2)", "Electric-bill-Nov.pdf (Page 1)"),
            "Sampletown Power & Light", "\$142.37", "Electric-bill-Dec.pdf",
            "Elm Court Property Management", "Example Mutual Insurance", "\$89.90", "Parcel Express Collections", "Sampletown City Hall"),
        Site("de", "de", "Computer", "Briefe", "Stromrechnung",
            "Wie viel kostet die Stromrechnung und bis wann muss ich zahlen?",
            "Die Rechnung der **Stadtwerke Musterstadt** beträgt **142,37 €**. Bitte überweisen Sie den Betrag bis zum **%s**.\n\n" +
                "- Zeitraum: November 2026, 512 kWh\n- Kundennummer: 2048-7731\n- Verwendungszweck: RE-2026-11-4471\n\n" +
                "Das sind 11,20 € mehr als im Vormonat, vor allem wegen des höheren Verbrauchs.",
            listOf("Strom-Dezember.pdf (Page 1)", "Strom-Dezember.pdf (Page 2)", "Strom-November.pdf (Page 1)"),
            "Stadtwerke Musterstadt", "142,37 €", "Strom-Dezember.pdf",
            "Hausverwaltung Beispielweg", "Musterland Versicherung AG", "89,90 €", "Express-Paketdienst Inkasso", "Finanzamt Musterstadt"),
        Site("es", "es-rES", "Ordenador", "Cartas", "Factura de la luz",
            "¿Cuánto es la factura de la luz y hasta cuándo tengo que pagarla?",
            "La factura de **Energía Villaejemplo** es de **142,37 €**. Debe pagarla antes del **%s**.\n\n" +
                "- Periodo: noviembre de 2026, 512 kWh\n- Número de cliente: 2048-7731\n- Concepto: FAC-2026-11-4471\n\n" +
                "Son 11,20 € más que el mes pasado, sobre todo por un mayor consumo.",
            listOf("Luz-diciembre.pdf (Page 1)", "Luz-diciembre.pdf (Page 2)", "Luz-noviembre.pdf (Page 1)"),
            "Energía Villaejemplo", "142,37 €", "Luz-diciembre.pdf",
            "Comunidad de Propietarios Calle Ejemplo", "Seguros Ejemplo Mutua", "89,90 €", "Envíos Rápidos Cobros", "Ayuntamiento de Villaejemplo"),
        Site("fr", "fr-rFR", "Ordinateur", "Courrier", "Facture d'électricité",
            "Combien coûte la facture d'électricité et avant quelle date dois-je payer ?",
            "La facture d'**Énergie de Villexemple** s'élève à **142,37 €**. Merci de la régler avant le **%s**.\n\n" +
                "- Période : novembre 2026, 512 kWh\n- Numéro client : 2048-7731\n- Référence : FAC-2026-11-4471\n\n" +
                "C'est 11,20 € de plus que le mois dernier, surtout à cause d'une consommation plus élevée.",
            listOf("Electricite-dec.pdf (Page 1)", "Electricite-dec.pdf (Page 2)", "Electricite-nov.pdf (Page 1)"),
            "Énergie de Villexemple", "142,37 €", "Electricite-dec.pdf",
            "Syndic Résidence des Exemples", "Mutuelle Exemple Assurances", "89,90 €", "Colis Express Recouvrement", "Mairie de Villexemple"),
        Site("it", "it-rIT", "Computer", "Posta", "Bolletta della luce",
            "Quanto costa la bolletta della luce e entro quando devo pagarla?",
            "La bolletta di **Luce e Gas Città Esempio** è di **142,37 €**. Va pagata entro il **%s**.\n\n" +
                "- Periodo: novembre 2026, 512 kWh\n- Codice cliente: 2048-7731\n- Causale: FAT-2026-11-4471\n\n" +
                "Sono 11,20 € in più rispetto al mese scorso, soprattutto per i consumi più alti.",
            listOf("Luce-dicembre.pdf (Page 1)", "Luce-dicembre.pdf (Page 2)", "Luce-novembre.pdf (Page 1)"),
            "Luce e Gas Città Esempio", "142,37 €", "Luce-dicembre.pdf",
            "Condominio Via Esempio", "Assicurazioni Esempio SpA", "89,90 €", "Pacchi Veloci Recupero Crediti", "Comune di Città Esempio"),
        Site("tr", "tr-rTR", "Bilgisayar", "Mektuplar", "Elektrik faturası",
            "Elektrik faturası ne kadar ve son ödeme tarihi ne zaman?",
            "**Örnekkent Elektrik A.Ş.** faturası **1.842,37 TL**. Son ödeme tarihi **%s**.\n\n" +
                "- Dönem: Kasım 2026, 512 kWh\n- Abone numarası: 2048-7731\n- Fatura no: FTR-2026-11-4471\n\n" +
                "Bu, geçen aya göre 146,20 TL daha fazla; bunun ana nedeni daha yüksek tüketim.",
            listOf("Elektrik-Aralik.pdf (Page 1)", "Elektrik-Aralik.pdf (Page 2)", "Elektrik-Kasim.pdf (Page 1)"),
            "Örnekkent Elektrik A.Ş.", "1.842,37 TL", "Elektrik-Aralik.pdf",
            "Örnek Sitesi Yönetimi", "Örnek Sigorta A.Ş.", "1.290,00 TL", "Hızlı Kargo Tahsilat", "Örnekkent Belediyesi"),
        Site("zh", "zh-rCN", "电脑", "信件", "电费账单",
            "这张电费账单要交多少钱？最晚什么时候交？",
            "**示例市电力公司**的账单金额为 **386.50 元**，请在 **%s** 之前缴纳。\n\n" +
                "- 计费周期：2026年11月，用电 512 千瓦时\n- 户号：2048-7731\n- 账单编号：DF-2026-11-4471\n\n" +
                "比上个月多了 28.60 元，主要是因为用电量增加。",
            listOf("电费账单-12月.pdf (Page 1)", "电费账单-12月.pdf (Page 2)", "电费账单-11月.pdf (Page 1)"),
            "示例市电力公司", "386.50 元", "电费账单-12月.pdf",
            "示例花园物业", "示例人寿保险", "1,280.00 元", "快递理赔中心", "示例市税务局"),
        Site("ja", "ja-rJP", "パソコン", "郵便物", "電気料金",
            "電気料金はいくらで、いつまでに払えばいいですか？",
            "**サンプル電力株式会社**からの請求額は **12,480円** です。**%s** までにお支払いください。\n\n" +
                "- 対象期間：2026年11月分（512 kWh）\n- お客様番号：2048-7731\n- 請求番号：DK-2026-11-4471\n\n" +
                "先月より960円高く、主な理由は使用量の増加です。",
            listOf("電気料金-12月.pdf (Page 1)", "電気料金-12月.pdf (Page 2)", "電気料金-11月.pdf (Page 1)"),
            "サンプル電力株式会社", "12,480円", "電気料金-12月.pdf",
            "サンプル荘管理センター", "見本損害保険株式会社", "8,900円", "宅配便未払い通知センター", "サンプル市役所"),
        Site("ar", "ar-ldrtl", "الكمبيوتر", "الرسائل", "فاتورة الكهرباء",
            "كم قيمة فاتورة الكهرباء، وما آخر موعد للدفع؟",
            "قيمة فاتورة **شركة كهرباء مدينة المثال** هي **٤٨٦٫٥٠ ريال**. يرجى الدفع قبل **%s**.\n\n" +
                "- الفترة: نوفمبر ٢٠٢٦، الاستهلاك ٥١٢ كيلوواط ساعة\n- رقم الحساب: ٢٠٤٨٧٧٣١\n- رقم الفاتورة: ٤٤٧١٠٩\n\n" +
                "المبلغ أعلى بـ ٣٨٫٢٠ ريال من الشهر الماضي، ويعود ذلك أساسًا إلى زيادة الاستهلاك.",
            listOf("كهرباء-ديسمبر.pdf (Page 1)", "كهرباء-ديسمبر.pdf (Page 2)", "كهرباء-نوفمبر.pdf (Page 1)"),
            "شركة كهرباء مدينة المثال", "٤٨٦٫٥٠ ريال", "كهرباء-ديسمبر.pdf",
            "إدارة عمارة النموذج", "شركة التأمين النموذجية", "٣٥٠٫٠٠ ريال", "خدمة الطرود السريعة للتحصيل", "بلدية مدينة المثال"),
        Site("fa", "fa-ldrtl", "رایانه", "نامه‌ها", "قبض برق",
            "قبض برق چقدر است و تا کی باید پرداخت کنم؟",
            "مبلغ قبض **شرکت برق شهر نمونه** **۴۸۶٬۰۰۰ تومان** است. لطفاً تا **%s** پرداخت کنید.\n\n" +
                "- دوره: آبان ۱۴۰۵، مصرف ۵۱۲ کیلووات‌ساعت\n- شناسه قبض: ۲۰۴۸۷۷۳۱\n- شناسه پرداخت: ۴۴۷۱۰۹\n\n" +
                "این مبلغ ۳۸٬۰۰۰ تومان بیشتر از ماه قبل است، بیشتر به خاطر مصرف بالاتر.",
            listOf("قبض-برق-آذر.pdf (Page 1)", "قبض-برق-آذر.pdf (Page 2)", "قبض-برق-آبان.pdf (Page 1)"),
            "شرکت برق شهر نمونه", "۴۸۶٬۰۰۰ تومان", "قبض-برق-آذر.pdf",
            "مدیریت ساختمان نمونه", "بیمه نمونه", "۲٬۹۰۰٬۰۰۰ تومان", "پیگیری مرسولات پست سریع", "شهرداری شهر نمونه"),
    )

    /** Languages of the store page that the website does not have yet: only in the store pictures ([PlayShotsTest]) */
    val storeOnly = listOf(
        Site("pt", "pt-rBR", "Computador", "Cartas", "Conta de luz",
            "Quanto é a conta de luz e até quando tenho que pagar?",
            "A conta da **Energia Cidade Exemplo** é de **R\$ 342,37**. Pague até **%s**.\n\n" +
                "- Período: novembro de 2026, 512 kWh\n- Número do cliente: 2048-7731\n- Número da fatura: FAT-2026-11-4471\n\n" +
                "São R\$ 27,20 a mais que no mês passado, principalmente porque você usou mais energia.",
            listOf("Luz-dezembro.pdf (Page 1)", "Luz-dezembro.pdf (Page 2)", "Luz-novembro.pdf (Page 1)"),
            "Energia Cidade Exemplo", "R\$ 342,37", "Luz-dezembro.pdf",
            "Condomínio Residencial Exemplo", "Seguradora Exemplo S.A.", "R\$ 89,90", "Entregas Rápidas Cobrança", "Prefeitura de Cidade Exemplo"),
        Site("ru", "ru", "Компьютер", "Письма", "Счёт за электричество",
            "Сколько нужно заплатить по счёту за электричество и до какого числа?",
            "Счёт от **АО «Энергосбыт Примерска»** составляет **4\u00A0842,37\u00A0₽**. Оплатите его до **%s**.\n\n" +
                "- Период: ноябрь 2026, 512 кВт·ч\n- Лицевой счёт: 2048-7731\n- Номер счёта: СЧ-2026-11-4471\n\n" +
                "Это на 386,20\u00A0₽ больше, чем в прошлом месяце, в основном из-за большего расхода.",
            listOf("Svet-dekabr.pdf (Page 1)", "Svet-dekabr.pdf (Page 2)", "Svet-noyabr.pdf (Page 1)"),
            "АО «Энергосбыт Примерска»", "4\u00A0842,37\u00A0₽", "Svet-dekabr.pdf",
            "УК «Примерный двор»", "Страховая компания «Пример»", "1\u00A0290,00\u00A0₽", "Экспресс-Посылка Взыскание", "Администрация города Примерска"),
    )

    /**
     * The second exchange of the chat: is the parcel company's reminder (the one with the scam tag on the home screen)
     * genuine? The answer starts with the PC's own scam warning, word for word as backend/app/services/scam_alert.py
     * (line) writes it in front of an answer, then the signs the model names, with the letter as its one source.
     */
    class Scam(val file: String, val question: String, val answer: String)

    val scams = mapOf(
        "en" to Scam("Parcel-reminder.pdf", "Is the reminder from Parcel Express Collections genuine?",
            "**Warning:** [Parcel-reminder.pdf] looks like a scam. Real authorities and companies never ask for payment by gift cards, vouchers or crypto, or to a private person's account. Do not pay and do not send any codes; check it through the official channel, with a phone number or website you already know, not one from the demand.\n\n" +
                "Signs of a scam in the letter:\n\n- payment by gift card code or through an unknown link\n- pressure: \$2.99 **within 24 hours**"),
        "de" to Scam("Paket-Mahnung.pdf", "Ist die Mahnung vom Express-Paketdienst Inkasso echt?",
            "**Achtung:** [Paket-Mahnung.pdf] sieht nach Betrug aus. Echte Behörden und Firmen verlangen nie eine Zahlung mit Gutschein- oder Geschenkkarten, Kryptowährung oder auf das Konto einer Privatperson. Zahlen Sie nicht und senden Sie keine Codes; prüfen Sie es über den offiziellen Weg, mit einer Telefonnummer oder Website, die Sie selbst schon kennen, nicht mit einer aus der Forderung.\n\n" +
                "Anzeichen im Brief:\n\n- Zahlung per Gutscheincode oder über einen unbekannten Link\n- Druck: 2,99 € **innerhalb von 24 Stunden**"),
        "es" to Scam("Aviso-paquete.pdf", "¿Es auténtico el recordatorio de Envíos Rápidos Cobros?",
            "**Atención:** [Aviso-paquete.pdf] parece una estafa. Las autoridades y empresas reales nunca piden pagos con tarjetas regalo, cupones o criptomonedas, ni a la cuenta de un particular. No pague ni envíe ningún código; compruébelo por el canal oficial, con un teléfono o una web que ya conozca, no con los de la exigencia.\n\n" +
                "Señales en la carta:\n\n- pago con código de tarjeta regalo o mediante un enlace desconocido\n- presión: 2,99 € **en 24 horas**"),
        "fr" to Scam("Relance-colis.pdf", "Le rappel de Colis Express Recouvrement est-il authentique ?",
            "**Attention :** [Relance-colis.pdf] ressemble à une arnaque. Les vraies administrations et entreprises ne demandent jamais un paiement en cartes cadeaux, en bons d'achat ou en cryptomonnaie, ni sur le compte d'un particulier. Ne payez pas et n'envoyez aucun code ; vérifiez par le canal officiel, avec un numéro de téléphone ou un site que vous connaissez déjà, et non ceux indiqués dans la demande.\n\n" +
                "Les signes dans la lettre :\n\n- paiement par code de carte cadeau ou via un lien inconnu\n- pression : 2,99 € **sous 24 heures**"),
        "it" to Scam("Sollecito-pacco.pdf", "Il sollecito di Pacchi Veloci Recupero Crediti è autentico?",
            "**Attenzione:** [Sollecito-pacco.pdf] sembra una truffa. Le vere autorità e aziende non chiedono mai pagamenti con carte regalo, buoni o criptovalute, né su un conto di un privato. Non paghi e non invii codici; verifichi tramite il canale ufficiale, con un numero di telefono o un sito che conosce già, non con quelli della richiesta.\n\n" +
                "I segnali nella lettera:\n\n- pagamento con codice di una carta regalo o tramite un link sconosciuto\n- pressione: 2,99 € **entro 24 ore**"),
        "tr" to Scam("Kargo-uyari.pdf", "Hızlı Kargo Tahsilat'tan gelen hatırlatma gerçek mi?",
            "**Uyarı:** [Kargo-uyari.pdf] dolandırıcılığa benziyor. Gerçek kurumlar ve şirketler hiçbir zaman hediye kartı, kupon veya kripto para ile ya da bir kişinin özel hesabına ödeme istemez. Ödeme yapmayın ve hiçbir kod göndermeyin; resmi kanaldan, zaten bildiğiniz bir telefon numarası veya web sitesiyle kontrol edin, talepteki iletişim bilgileriyle değil.\n\n" +
                "Mektuptaki işaretler:\n\n- hediye kartı koduyla ya da bilinmeyen bir bağlantıdan ödeme\n- baskı: **24 saat içinde** 49,90 TL"),
        "zh" to Scam("快递催款单.pdf", "快递理赔中心的催款单是真的吗？",
            "**警告：** [快递催款单.pdf] 看起来是诈骗。 真正的政府机关和公司绝不会要求用礼品卡、代金券或加密货币付款，也不会要求转账到个人账户。请不要付款，也不要发送任何代码；请通过官方渠道核实，使用您原本就知道的电话号码或网站，而不是要求中给出的联系方式。\n\n" +
                "信中的诈骗迹象：\n\n- 要求用礼品卡代码或通过陌生链接付款\n- 施压：**24 小时内** 支付 19.90 元"),
        "ja" to Scam("宅配便督促状.pdf", "宅配便未払い通知センターからの督促状は本物ですか？",
            "**警告：** [宅配便督促状.pdf] は詐欺の可能性が高いです。 本物の官公庁や企業が、ギフトカード、プリペイド券、暗号資産での支払いや個人の口座への振込を求めることはありません。支払わず、コードも送らないでください。要求に書かれた連絡先ではなく、ご自身で以前から知っている電話番号やウェブサイトなど公式の窓口で確認してください。\n\n" +
                "手紙にある詐欺の特徴：\n\n- ギフトカードのコードか不明なリンクでの支払い\n- **24時間以内**に300円を払うよう急かしている"),
        "ar" to Scam("تذكير-الطرد.pdf", "هل التذكير من خدمة الطرود السريعة للتحصيل حقيقي؟",
            "**تحذير:** \u2066[تذكير-الطرد.pdf]\u2069 يبدو احتيالًا. الجهات الرسمية والشركات الحقيقية لا تطلب أبدًا الدفع ببطاقات الهدايا أو القسائم أو العملات المشفرة، ولا التحويل إلى حساب شخص. لا تدفع ولا ترسل أي رموز، وتحقق عبر القناة الرسمية، برقم هاتف أو موقع تعرفه مسبقًا، لا بما ورد في الطلب.\n\n" +
                "علامات الاحتيال في الرسالة:\n\n- الدفع برمز بطاقة هدايا أو عبر رابط غير معروف\n- الضغط: ١٢ ريالًا **خلال ٢٤ ساعة**"),
        "fa" to Scam("اخطار-مرسوله.pdf", "اخطار پیگیری مرسولات پست سریع واقعی است؟",
            "**هشدار:** \u2066[اخطار-مرسوله.pdf]\u2069 به احتمال زیاد کلاهبرداری است. نهادهای رسمی و شرکت\u200Cهای واقعی هرگز پرداخت با کارت هدیه، کوپن یا رمزارز، یا واریز به حساب یک شخص را نمی\u200Cخواهند. پولی نپردازید و هیچ کدی نفرستید؛ موضوع را از راه رسمی بررسی کنید، با شماره تلفن یا وبگاهی که از قبل می\u200Cشناسید، نه با آنچه در این درخواست آمده است.\n\n" +
                "نشانه\u200Cهای کلاهبرداری در نامه:\n\n- پرداخت با کد کارت هدیه یا از راه یک پیوند ناشناس\n- فشار: ۹۸٬۰۰۰ تومان **ظرف ۲۴ ساعت**"),
        "pt" to Scam("Aviso-encomenda.pdf", "A cobrança da Entregas Rápidas Cobrança é verdadeira?",
            "**Atenção:** [Aviso-encomenda.pdf] parece um golpe. Órgãos públicos e empresas de verdade nunca pedem pagamento com cartões-presente, vales ou criptomoedas, nem na conta de uma pessoa física. Não pague e não envie nenhum código; confira pelo canal oficial, com um telefone ou site que você já conhece, e não com os da cobrança.\n\n" +
                "Sinais de golpe na carta:\n\n- pagamento com código de cartão-presente ou por um link desconhecido\n- pressão: R\$ 9,90 **em 24 horas**"),
        "ru" to Scam("Uvedomlenie-posylka.pdf", "Это настоящее требование от «Экспресс-Посылка Взыскание»?",
            "**Внимание:** [Uvedomlenie-posylka.pdf] похоже на мошенничество. Настоящие госорганы и компании никогда не требуют оплаты подарочными картами, купонами или криптовалютой и не просят переводить деньги на счёт частного лица. Не платите и не отправляйте никакие коды; проверьте через официальный канал — по телефону или на сайте, которые вы уже знаете, а не по контактам из требования.\n\n" +
                "Признаки мошенничества в письме:\n\n- оплата кодом подарочной карты или по незнакомой ссылке\n- давление: 199\u00A0₽ **в течение 24 часов**"),
    )

    /** The other demo letters' file names in each language: the meter reading, the insurance and the tax notice */
    class Papers(val meter: String, val insurance: String, val tax: String)

    val papers = mapOf(
        "en" to Papers("Meter-reading.pdf", "Insurance-renewal.pdf", "Tax-notice.pdf"),
        "de" to Papers("Zählerablesung.pdf", "Versicherung-Beitrag.pdf", "Steuerbescheid.pdf"),
        "es" to Papers("Lectura-contador.pdf", "Seguro-renovacion.pdf", "Impuesto-municipal.pdf"),
        "fr" to Papers("Releve-compteur.pdf", "Assurance-echeance.pdf", "Avis-impot.pdf"),
        "it" to Papers("Lettura-contatore.pdf", "Assicurazione-rinnovo.pdf", "Avviso-tributi.pdf"),
        "tr" to Papers("Sayac-okuma.pdf", "Sigorta-yenileme.pdf", "Vergi-bildirimi.pdf"),
        "zh" to Papers("抄表通知.pdf", "保险续费.pdf", "税务通知.pdf"),
        "ja" to Papers("検針のお知らせ.pdf", "保険料のお知らせ.pdf", "納税通知書.pdf"),
        "ar" to Papers("قراءة-العداد.pdf", "تجديد-التأمين.pdf", "إشعار-الضريبة.pdf"),
        "fa" to Papers("قرائت-کنتور.pdf", "تمدید-بیمه.pdf", "برگه-مالیات.pdf"),
        "pt" to Papers("Leitura-medidor.pdf", "Seguro-renovacao.pdf", "Aviso-IPTU.pdf"),
        "ru" to Papers("Pokazaniya-schetchika.pdf", "Strakhovka-prodlenie.pdf", "Nalogovoe-uvedomlenie.pdf"),
    )

    /** 1080 x 2340 px at 480 dpi */
    fun device(site: Site) = "${site.qualifiers}-w360dp-h780dp-port-480dpi"

    /**
     * The room of the status bar at the top (84 px): the app is drawn edge to edge under it, as on a phone, so the notch
     * of the website's phone frame sits in it and not on the title. It stays empty: no clock, no icons.
     */
    val statusBar = 28.dp

    val today: LocalDate = LocalDate.now()
    val due: LocalDate = today.plusDays(4)

    /**
     * The due date as the answer writes it: a long date in the language, Solar Hijri in Persian. Kept on one line: no
     * space to break at (no-break spaces), and in Chinese and Japanese word joiners between its characters.
     */
    fun dueText(language: String): String {
        val locale = Locale.forLanguageTag(language)
        val date = if (language == "fa") Dates.show(due, locale)
            else Words.digits(due.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(locale)), locale)
        val whole = date.replace(' ', ' ')
        return if (language == "zh" || language == "ja") whole.toList().joinToString("⁠") else whole
    }

    fun state(site: Site): UiState {
        val folder = Workspace(1, site.folder)
        val paper = papers.getValue(site.language)
        val link = Link(site.pc, listOf("192.168.0.10"), 8443, "demo-fingerprint", "demo-device", "demo-token")
        val deadlines = listOf(
            Deadline("bill", today.plusDays(4).toString(), kind = "payment", amount = site.amount, sender = site.sender, filename = site.bill,
                days = 4, state = "soon", workspaceId = 1),
            Deadline("meter", today.plusDays(9).toString(), sender = site.housing, filename = paper.meter, days = 9, state = "upcoming", workspaceId = 1),
            Deadline("insurance", today.plusDays(24).toString(), kind = "payment", amount = site.insurance, sender = site.insurer,
                filename = paper.insurance, days = 24, state = "upcoming", workspaceId = 1),
        )
        val recent = listOf(
            RecentDocument(1, site.bill, site.folder, 1, sender = site.sender, letterKind = "invoice"),
            RecentDocument(2, scams.getValue(site.language).file, site.folder, 1, sender = site.scam, letterKind = "reminder", askedAmount = "2.99", suspicious = true),
            RecentDocument(3, paper.tax, site.folder, 1, sender = site.city, letterKind = "tax_notice"),
        )
        return UiState(
            screen = Screen.Home,
            links = listOf(link),
            link = link,
            hello = Hello(pcName = site.pc, version = RepoFacts.version, signedIn = true, level = "work"),
            // StarkLLM on the computer is running with its default model, ready to answer
            engine = EngineStatus(ollama = EngineStatus.Part("online"), textModel = EngineStatus.Part("online", RepoFacts.defaultModel)),
            workspaces = listOf(folder),
            workspaceId = 1,
            home = Home(today = today.toString(), recent = recent),
            inboxCount = 2,
            deadlines = deadlines,
        )
    }

}
