package com.starkllm.app.screens

import androidx.compose.runtime.CompositionLocalProvider
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.Deadline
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
 * The pictures of the app for the website (starkllm.com), in its ten languages: the chat with one question about an
 * electricity bill and its answer (phone-01-chat), and the home screen with deadlines (phone-02-home). Made-up,
 * localized demo data: every person, company, PC and document is fictional. Default theme (Doodle Night), a phone of
 * 1080 x 2340 px. Screenshots: build/outputs/screens/site-<language>-phone-01-chat.png and site-<language>-phone-02-home.png.
 */
class SiteShotsTest : ScreenTest() {
    /** One language's demo letters; amounts are written as letters in that country write them */
    private class Site(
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

    private val sites = listOf(
        Site("en", "en-rUS", "Home PC", "Letters", "Electricity bill",
            "How much is the electricity bill and when is it due?",
            "Your bill from **Sampletown Power & Light** is **\$142.37**. Please pay it by **%s**.\n\n" +
                "- Period: November 2026, 512 kWh\n- Customer number: 2048-7731\n- Invoice number: INV-2026-11-4471\n\n" +
                "That is \$11.20 more than last month, mainly because you used more electricity.",
            listOf("Electric-bill-Dec.pdf (Page 1)", "Electric-bill-Dec.pdf (Page 2)", "Electric-bill-Nov.pdf (Page 1)"),
            "Sampletown Power & Light", "\$142.37", "Electric-bill-Dec.pdf",
            "Elm Court Property Management", "Example Mutual Insurance", "\$89.90", "Parcel Express Collections", "Sampletown City Hall"),
        Site("de", "de", "Büro-PC", "Briefe", "Stromrechnung",
            "Wie viel kostet die Stromrechnung und bis wann muss ich zahlen?",
            "Die Rechnung der **Stadtwerke Musterstadt** beträgt **142,37 €**. Bitte überweisen Sie den Betrag bis zum **%s**.\n\n" +
                "- Zeitraum: November 2026, 512 kWh\n- Kundennummer: 2048-7731\n- Verwendungszweck: RE-2026-11-4471\n\n" +
                "Das sind 11,20 € mehr als im Vormonat, vor allem wegen des höheren Verbrauchs.",
            listOf("Strom-Dezember.pdf (Page 1)", "Strom-Dezember.pdf (Page 2)", "Strom-November.pdf (Page 1)"),
            "Stadtwerke Musterstadt", "142,37 €", "Strom-Dezember.pdf",
            "Hausverwaltung Beispielweg", "Musterland Versicherung AG", "89,90 €", "Express-Paketdienst Inkasso", "Finanzamt Musterstadt"),
        Site("es", "es-rES", "PC de casa", "Cartas", "Factura de la luz",
            "¿Cuánto es la factura de la luz y hasta cuándo tengo que pagarla?",
            "La factura de **Energía Villaejemplo** es de **142,37 €**. Debe pagarla antes del **%s**.\n\n" +
                "- Periodo: noviembre de 2026, 512 kWh\n- Número de cliente: 2048-7731\n- Concepto: FAC-2026-11-4471\n\n" +
                "Son 11,20 € más que el mes pasado, sobre todo por un mayor consumo.",
            listOf("Luz-diciembre.pdf (Page 1)", "Luz-diciembre.pdf (Page 2)", "Luz-noviembre.pdf (Page 1)"),
            "Energía Villaejemplo", "142,37 €", "Luz-diciembre.pdf",
            "Comunidad de Propietarios Calle Ejemplo", "Seguros Ejemplo Mutua", "89,90 €", "Envíos Rápidos Cobros", "Ayuntamiento de Villaejemplo"),
        Site("fr", "fr-rFR", "PC du salon", "Courrier", "Facture d'électricité",
            "Combien coûte la facture d'électricité et avant quelle date dois-je payer ?",
            "La facture d'**Énergie de Villexemple** s'élève à **142,37 €**. Merci de la régler avant le **%s**.\n\n" +
                "- Période : novembre 2026, 512 kWh\n- Numéro client : 2048-7731\n- Référence : FAC-2026-11-4471\n\n" +
                "C'est 11,20 € de plus que le mois dernier, surtout à cause d'une consommation plus élevée.",
            listOf("Electricite-dec.pdf (Page 1)", "Electricite-dec.pdf (Page 2)", "Electricite-nov.pdf (Page 1)"),
            "Énergie de Villexemple", "142,37 €", "Electricite-dec.pdf",
            "Syndic Résidence des Exemples", "Mutuelle Exemple Assurances", "89,90 €", "Colis Express Recouvrement", "Mairie de Villexemple"),
        Site("it", "it-rIT", "PC di casa", "Posta", "Bolletta della luce",
            "Quanto costa la bolletta della luce e entro quando devo pagarla?",
            "La bolletta di **Luce e Gas Città Esempio** è di **142,37 €**. Va pagata entro il **%s**.\n\n" +
                "- Periodo: novembre 2026, 512 kWh\n- Codice cliente: 2048-7731\n- Causale: FAT-2026-11-4471\n\n" +
                "Sono 11,20 € in più rispetto al mese scorso, soprattutto per i consumi più alti.",
            listOf("Luce-dicembre.pdf (Page 1)", "Luce-dicembre.pdf (Page 2)", "Luce-novembre.pdf (Page 1)"),
            "Luce e Gas Città Esempio", "142,37 €", "Luce-dicembre.pdf",
            "Condominio Via Esempio", "Assicurazioni Esempio SpA", "89,90 €", "Pacchi Veloci Recupero Crediti", "Comune di Città Esempio"),
        Site("tr", "tr-rTR", "Ev bilgisayarı", "Mektuplar", "Elektrik faturası",
            "Elektrik faturası ne kadar ve son ödeme tarihi ne zaman?",
            "**Örnekkent Elektrik A.Ş.** faturası **1.842,37 TL**. Son ödeme tarihi **%s**.\n\n" +
                "- Dönem: Kasım 2026, 512 kWh\n- Abone numarası: 2048-7731\n- Fatura no: FTR-2026-11-4471\n\n" +
                "Bu, geçen aya göre 146,20 TL daha fazla; bunun ana nedeni daha yüksek tüketim.",
            listOf("Elektrik-Aralik.pdf (Page 1)", "Elektrik-Aralik.pdf (Page 2)", "Elektrik-Kasim.pdf (Page 1)"),
            "Örnekkent Elektrik A.Ş.", "1.842,37 TL", "Elektrik-Aralik.pdf",
            "Örnek Sitesi Yönetimi", "Örnek Sigorta A.Ş.", "1.290,00 TL", "Hızlı Kargo Tahsilat", "Örnekkent Belediyesi"),
        Site("zh", "zh-rCN", "家里的电脑", "信件", "电费账单",
            "这张电费账单要交多少钱？最晚什么时候交？",
            "**示例市电力公司**的账单金额为 **386.50 元**，请在 **%s** 之前缴纳。\n\n" +
                "- 计费周期：2026年11月，用电 512 千瓦时\n- 户号：2048-7731\n- 账单编号：DF-2026-11-4471\n\n" +
                "比上个月多了 28.60 元，主要是因为用电量增加。",
            listOf("电费账单-12月.pdf (Page 1)", "电费账单-12月.pdf (Page 2)", "电费账单-11月.pdf (Page 1)"),
            "示例市电力公司", "386.50 元", "电费账单-12月.pdf",
            "示例花园物业", "示例人寿保险", "1,280.00 元", "快递理赔中心", "示例市税务局"),
        Site("ja", "ja-rJP", "自宅のPC", "郵便物", "電気料金",
            "電気料金はいくらで、いつまでに払えばいいですか？",
            "**サンプル電力株式会社**からの請求額は **12,480円** です。**%s** までにお支払いください。\n\n" +
                "- 対象期間：2026年11月分（512 kWh）\n- お客様番号：2048-7731\n- 請求番号：DK-2026-11-4471\n\n" +
                "先月より960円高く、主な理由は使用量の増加です。",
            listOf("電気料金-12月.pdf (Page 1)", "電気料金-12月.pdf (Page 2)", "電気料金-11月.pdf (Page 1)"),
            "サンプル電力株式会社", "12,480円", "電気料金-12月.pdf",
            "サンプル荘管理センター", "見本損害保険株式会社", "8,900円", "宅配便未払い通知センター", "サンプル市役所"),
        Site("ar", "ar-ldrtl", "حاسوب المنزل", "الرسائل", "فاتورة الكهرباء",
            "كم قيمة فاتورة الكهرباء، وما آخر موعد للدفع؟",
            "قيمة فاتورة **شركة كهرباء مدينة المثال** هي **٤٨٦٫٥٠ ريال**. يرجى الدفع قبل **%s**.\n\n" +
                "- الفترة: نوفمبر ٢٠٢٦، الاستهلاك ٥١٢ كيلوواط ساعة\n- رقم الحساب: ٢٠٤٨٧٧٣١\n- رقم الفاتورة: ٤٤٧١٠٩\n\n" +
                "المبلغ أعلى بـ ٣٨٫٢٠ ريال من الشهر الماضي، ويعود ذلك أساسًا إلى زيادة الاستهلاك.",
            listOf("كهرباء-ديسمبر.pdf (Page 1)", "كهرباء-ديسمبر.pdf (Page 2)", "كهرباء-نوفمبر.pdf (Page 1)"),
            "شركة كهرباء مدينة المثال", "٤٨٦٫٥٠ ريال", "كهرباء-ديسمبر.pdf",
            "إدارة عمارة النموذج", "شركة التأمين النموذجية", "٣٥٠٫٠٠ ريال", "خدمة الطرود السريعة للتحصيل", "بلدية مدينة المثال"),
        Site("fa", "fa-ldrtl", "کامپیوتر خانه", "نامه‌ها", "قبض برق",
            "قبض برق چقدر است و تا کی باید پرداخت کنم؟",
            "مبلغ قبض **شرکت برق شهر نمونه** **۴۸۶٬۰۰۰ تومان** است. لطفاً تا **%s** پرداخت کنید.\n\n" +
                "- دوره: آبان ۱۴۰۵، مصرف ۵۱۲ کیلووات‌ساعت\n- شناسه قبض: ۲۰۴۸۷۷۳۱\n- شناسه پرداخت: ۴۴۷۱۰۹\n\n" +
                "این مبلغ ۳۸٬۰۰۰ تومان بیشتر از ماه قبل است، بیشتر به خاطر مصرف بالاتر.",
            listOf("قبض-برق-آذر.pdf (Page 1)", "قبض-برق-آذر.pdf (Page 2)", "قبض-برق-آبان.pdf (Page 1)"),
            "شرکت برق شهر نمونه", "۴۸۶٬۰۰۰ تومان", "قبض-برق-آذر.pdf",
            "مدیریت ساختمان نمونه", "بیمه نمونه", "۲٬۹۰۰٬۰۰۰ تومان", "پیگیری مرسولات پست سریع", "شهرداری شهر نمونه"),
    )

    /** 1080 x 2340 px at 480 dpi */
    private fun device(site: Site) = "${site.qualifiers}-w360dp-h780dp-port-480dpi"

    private val today: LocalDate = LocalDate.now()
    private val due: LocalDate = today.plusDays(4)

    /**
     * The due date as the answer writes it: a long date in the language, Solar Hijri in Persian. Kept on one line: no
     * space to break at (no-break spaces), and in Chinese and Japanese word joiners between its characters.
     */
    private fun dueText(language: String): String {
        val locale = Locale.forLanguageTag(language)
        val date = if (language == "fa") Dates.show(due, locale)
            else Words.digits(due.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.LONG).withLocale(locale)), locale)
        val whole = date.replace(' ', ' ')
        return if (language == "zh" || language == "ja") whole.toList().joinToString("⁠") else whole
    }

    private fun state(site: Site): UiState {
        val folder = Workspace(1, site.folder)
        val link = Link(site.pc, listOf("192.168.0.10"), 8443, "demo-fingerprint", "demo-device", "demo-token")
        val deadlines = listOf(
            Deadline("bill", today.plusDays(4).toString(), kind = "payment", amount = site.amount, sender = site.sender, filename = site.bill,
                days = 4, state = "soon", workspaceId = 1),
            Deadline("meter", today.plusDays(9).toString(), sender = site.housing, filename = "meter.pdf", days = 9, state = "upcoming", workspaceId = 1),
            Deadline("insurance", today.plusDays(24).toString(), kind = "payment", amount = site.insurance, sender = site.insurer,
                filename = "insurance.pdf", days = 24, state = "upcoming", workspaceId = 1),
        )
        val recent = listOf(
            RecentDocument(1, site.bill, site.folder, 1, sender = site.sender, letterKind = "invoice"),
            RecentDocument(2, "parcel.pdf", site.folder, 1, sender = site.scam, letterKind = "reminder", askedAmount = "2.99", suspicious = true),
            RecentDocument(3, "tax.pdf", site.folder, 1, sender = site.city, letterKind = "tax_notice"),
        )
        return UiState(
            screen = Screen.Home,
            links = listOf(link),
            link = link,
            hello = Hello(pcName = site.pc, version = "2.8.1", signedIn = true, level = "work"),
            workspaces = listOf(folder),
            workspaceId = 1,
            home = Home(today = today.toString(), recent = recent),
            inboxCount = 2,
            deadlines = deadlines,
        )
    }

    private val problems = mutableListOf<String>()

    private fun check(name: String) {
        cutTexts().forEach { problems += "$name: cut $it" }
    }

    @Test
    fun chatAndHomeInTenLanguages() {
        for (site in sites) {
            val base = state(site)
            val chat = Screen.Chat(Workspace(1, site.folder), 7, site.title, Screen.Home, nonce = 1)
            val lines = listOf(
                ChatLine("user", site.question),
                ChatLine("assistant", site.answer.format(dueText(site.language)), AnswerSources(site.sources, emptyList())),
            )
            show(device = device(site), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { ChatScreen(base.copy(screen = chat, lines = lines), vm, chat, a) }
            }
            // the question and the chat's title are seen whole, at the top
            val q = nodesWithText(site.question)
            if (q.isEmpty() || q.first().boundsInRoot.top < 0f) problems += "${site.language}: question not seen whole"
            if (nodesWithText(site.title).isEmpty()) problems += "${site.language}: title not shown"
            check("${site.language} chat")
            screenshot("site-${site.language}-phone-01-chat")
            close()

            show(device = device(site), fontScale = 1.15f, theme = DEFAULT_THEME) { a, vm ->
                CompositionLocalProvider(LocalNavigate provides { _: Screen -> }) { HomeScreen(base, vm, a, openDrawer = {}, focusAsk = 0) }
            }
            check("${site.language} home")
            screenshot("site-${site.language}-phone-02-home")
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }
}
