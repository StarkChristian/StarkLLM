package com.starkllm.app.data

import com.starkllm.app.HelperResult
import com.starkllm.app.helperResult
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** "Help with this phone" (docs/phone-helper.md): the fixed list, its pages, the keyword search and the warning words */
class HelperTest {
    private val assets = File("src/main/assets/helper")
    private val byLanguage = HelperCatalog.LANGUAGES.associateWith { HelperCatalog.parse(File(assets, "$it.tsv").readText()) }
    private val helper = Helper(HelperTexts(byLanguage), HelperWords.lists(File(assets, "words.json").readText()))
    private val ids = HelperCatalog.OPENS.keys.toList()

    @Test
    fun theListHas40To60EntriesAndEveryLanguageHasAllOfThem() {
        assertTrue(ids.size in 40..60)
        for ((language, list) in byLanguage) {
            assertEquals(language, ids, list.map { it.id })
            assertEquals(language, ids.size, File(assets, "$language.tsv").readLines().count { it.isNotBlank() })
            for (t in list) {
                assertTrue("$language ${t.id}", t.title.isNotBlank() && t.hint.isNotBlank() && t.keywords.isNotEmpty())
                // the texts are shown as they are: no link, nothing that looks like an address or a command
                assertFalse("$language ${t.id}", Regex("https?:|www\\.|://|\\badb\\b").containsMatchIn(t.title + t.hint))
            }
        }
    }

    @Test
    fun thePcHasTheSameListAndTheSameWords() {
        val desktop = File("../../../desktop")
        val pc = Regex("\"id\":\"([a-z-]+)\"").findAll(File(desktop, "phone-helper-tasks.json").readText()).map { it.groupValues[1] }.toList()
        assertEquals(ids, pc)
        assertEquals(File(assets, "words.json").readText(), File(desktop, "phone-helper-words.json").readText())
    }

    @Test
    fun noEntryOpensAPageTheHelperNeverOpens() {
        val never = listOf(
            "android.settings.MANAGE_UNKNOWN_APP_SOURCES", "android.settings.APPLICATION_DEVELOPMENT_SETTINGS", "android.settings.ACCESSIBILITY_SETTINGS",
            "android.settings.action.MANAGE_OVERLAY_PERMISSION", "android.settings.SECURITY_SETTINGS", "android.settings.ADD_ACCOUNT_SETTINGS",
            "android.settings.SYNC_SETTINGS", "android.app.action.ADD_DEVICE_ADMIN", "android.app.action.SET_NEW_PASSWORD", "android.settings.NFC_PAYMENT_SETTINGS",
            "android.settings.REQUEST_SET_AUTOFILL_SERVICE", "android.settings.BIOMETRIC_ENROLL", "android.settings.FINGERPRINT_ENROLL",
            "android.settings.ACTION_NOTIFICATION_LISTENER_SETTINGS", "android.settings.USAGE_ACCESS_SETTINGS", "android.settings.action.MANAGE_WRITE_SETTINGS",
            "android.settings.MANAGE_ALL_FILES_ACCESS_PERMISSION", "android.settings.APPLICATION_DETAILS_SETTINGS", "android.settings.VPN_SETTINGS",
            "android.settings.DEVICE_ADMIN_SETTINGS", "android.settings.LOCK_SCREEN_SETTINGS",
            "android.intent.action.VIEW", "android.intent.action.CALL", "android.intent.action.INSTALL_PACKAGE", "com.evil.remote.START",
            "https://example.com/app.apk", "market://details?id=x", "android.settings.X Y", "",
        )
        for (a in never) assertFalse(a, HelperCatalog.mayOpen(a))
        for ((id, opens) in HelperCatalog.OPENS) for (o in opens) assertTrue("$id ${o.action}", HelperCatalog.mayOpen(o.action))
        // the entries about a PIN or password have words only
        assertTrue(HelperCatalog.OPENS.getValue("screen-lock").isEmpty())
    }

    @Test
    fun thePagesDependOnTheAndroidVersionAndTheMaker() {
        assertEquals(listOf("android.settings.DISPLAY_SETTINGS"), HelperCatalog.candidates("text-size", sdk = 29, maker = "Google"))
        assertEquals(listOf("android.settings.TEXT_READING_SETTINGS", "android.settings.DISPLAY_SETTINGS"), HelperCatalog.candidates("text-size", sdk = 34, maker = "Google"))
        assertEquals("com.samsung.android.sm.ACTION_BATTERY", HelperCatalog.candidates("battery", sdk = 34, maker = "samsung").first())
        assertFalse(HelperCatalog.candidates("battery", sdk = 34, maker = "Google").any { "samsung" in it })
        assertTrue(HelperCatalog.candidates("restart", sdk = 34, maker = "Google").isEmpty())
        assertTrue(HelperCatalog.candidates("developer-options", sdk = 34, maker = "Google").isEmpty())
    }

    @Test
    fun theKeywordsFindTheEntryInTheTenLanguages() {
        val small = listOf(
            "the writing is too small", "Die Schrift ist zu klein", "la letra es muy pequeña", "l'écriture est trop petite", "la scritta è troppo piccola",
            "Yazı çok küçük", "الكتابة صغيرة جدًا", "نوشته‌ها خیلی ریز است", "字太小了", "文字が小さすぎる",
        )
        for (s in small) assertEquals(s, "text-size", helper.texts.search(s).firstOrNull())
        val internet = listOf(
            "no internet", "Ich habe kein Internet", "no hay internet", "pas d'internet", "internet non funziona", "İnternet yok", "لا يوجد إنترنت",
            "اینترنت ندارم", "没有网络", "インターネットにつながらない",
        )
        for (s in internet) assertEquals(s, "no-internet", helper.texts.search(s).firstOrNull())
        assertEquals("do-not-disturb", helper.texts.search("Mein Telefon klingelt nicht mehr").first())
        assertEquals("storage", helper.texts.search("Speicher voll").first())
        assertTrue(helper.texts.search("xyzzy").isEmpty())
        assertTrue(helper.texts.search("   ").isEmpty())
        // a keyword inside another word does not count ("sim" in "simple")
        assertFalse("sim-network" in helper.texts.search("a simple question"))
    }

    @Test
    fun wordsThatSoundLikeATrickAreFoundInTheTenLanguagesAndUsualProblemsAreNot() {
        val tricks = listOf(
            "A man from Microsoft called, he wants me to install AnyDesk", "Die Bank hat angerufen, ich soll eine Fernwartung starten", "Me piden una tarjeta regalo",
            "On me demande le code de vérification", "Vogliono un buono regalo", "Bankadan aradılar, doğrulama kodu istiyorlar", "يطلب مني رمز التحقق",
            "از بانک زنگ زدند و کد تایید می‌خواهند", "客服让我安装远程控制软件", "サポートから電話でギフトカードを買うように言われた",
        )
        for (t in tricks) assertTrue(t, helper.soundsLikeScam(t))
        for (ok in listOf("the writing is too small", "no internet", "la letra es tan pequeña", "Die Schrift ist zu klein", "Bluetooth-Kopfhörer koppeln", "ses yok")) {
            assertFalse(ok, helper.soundsLikeScam(ok))
        }
    }

    @Test
    fun onlyAnIdOfTheAppsOwnListIsTakenFromThePc() {
        assertEquals(HelperResult.Found("wifi", byPc = true), helperResult(helper, "x", "wifi"))
        assertEquals(HelperResult.Scam, helperResult(helper, "no internet", "scam"))
        // an id the app does not have, an intent, a link: the PC's answer is dropped and the keywords decide
        for (bad in listOf("developer-options", "android.settings.MANAGE_UNKNOWN_APP_SOURCES", "https://example.com", "none", "")) {
            assertEquals(bad, HelperResult.Found("no-internet", emptyList(), byPc = false), helperResult(helper, "no internet", bad))
            assertEquals(bad, HelperResult.NotFound(), helperResult(helper, "xyzzy", bad))
        }
        assertNotNull(helper.texts.text("wifi", "fa"))
        assertEquals(helper.texts.text("wifi", "en"), helper.texts.text("wifi", "xx"))
    }

    @Test
    fun theWordRulesAreTheOnesOfThePc() {
        assertTrue(HelperWords.hasWord("Please enter your PIN", listOf("pin")))
        assertFalse(HelperWords.hasWord("spinning opinion", listOf("pin")))
        assertTrue(HelperWords.hasWord("Onlinebanking? No: Bankverbindung", listOf("bank*")))
        assertFalse(HelperWords.hasWord("Datenbank", listOf("bank*")))
        assertTrue(HelperWords.hasWord("ＰＡＳＳＷＯＲＤ", listOf("password*")))
        assertTrue(HelperWords.hasWord("می‌گوید نصب کنم", listOf("میگوید نصب کنم")))
        assertTrue(HelperWords.hasWord("İBAN", listOf("iban")))
    }
}
