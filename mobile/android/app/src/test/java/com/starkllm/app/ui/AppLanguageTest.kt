package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Locale

class AppLanguageTest {
    @Test
    fun everySimplifiedChineseIsTheAppsChinese() {
        for (tag in listOf("zh", "zh-CN", "zh-Hans", "zh-Hans-CN")) {
            assertEquals(tag, "zh-CN", AppLanguage.match(Locale.forLanguageTag(tag)))
        }
    }

    @Test
    fun otherLanguagesKeepTheirOwnTagAndUnknownOnesAreThePhonesLanguage() {
        assertEquals("de", AppLanguage.match(Locale.forLanguageTag("de-AT")))
        assertEquals("fa", AppLanguage.match(Locale.forLanguageTag("fa-IR")))
        // Portuguese since 2.9.0: Brazil and Portugal both get the app's Portuguese (res/values-pt)
        assertEquals("pt", AppLanguage.match(Locale.forLanguageTag("pt-BR")))
        assertEquals("pt", AppLanguage.match(Locale.forLanguageTag("pt-PT")))
        // Russian since 2.10.0
        assertEquals("ru", AppLanguage.match(Locale.forLanguageTag("ru-RU")))
        assertEquals("ru", AppLanguage.match(Locale.forLanguageTag("ru-KZ")))
        // Hindi since 2.11.0
        assertEquals("hi", AppLanguage.match(Locale.forLanguageTag("hi-IN")))
        // Indonesian since 2.12.0 (Android's own code is still "in")
        assertEquals("id", AppLanguage.match(Locale.forLanguageTag("id-ID")))
        assertEquals("id", AppLanguage.match(Locale("in", "ID")))
        // Ukrainian since 2.10.0 (prepared)
        assertEquals("uk", AppLanguage.match(Locale.forLanguageTag("uk-UA")))
        assertEquals("", AppLanguage.match(Locale.forLanguageTag("ko-KR")))
    }

    @Test
    fun aStoredLanguageThatIsNotAnExactListTagIsStillTheAppsLanguage() {
        for (stored in listOf("zh", "zh-CN", "zh-Hans", "zh-Hans-CN", "zh-TW", "zh-HK")) assertEquals(stored, "zh-CN", AppLanguage.canonical(stored))
        assertEquals("de", AppLanguage.canonical("de"))
        assertEquals("de", AppLanguage.canonical("de-AT"))
        assertEquals("fa", AppLanguage.canonical("fa-IR"))
        // nothing chosen, or a language the app does not have: the phone's language
        assertEquals("", AppLanguage.canonical(""))
        assertEquals("pt", AppLanguage.canonical("pt-BR"))
        assertEquals("ru", AppLanguage.canonical("ru-RU"))
        assertEquals("hi", AppLanguage.canonical("hi-IN"))
        assertEquals("id", AppLanguage.canonical("id-ID"))
        assertEquals("", AppLanguage.canonical("ko-KR"))
        assertEquals("", AppLanguage.canonical("nonsense"))
    }

    /**
     * The app has every language of the PC app (frontend/src/i18n), in the PC's order by total speakers, largest first,
     * in the picker, in Android's per-app list and in the APK; Portuguese was missing on the phone (23 Dec 2026).
     */
    @Test
    fun theAppHasThePcsLanguagesInTheOrderOfSpeakers() {
        val figures = Regex("TOTAL_SPEAKERS_MILLIONS = \\{([^}]*)\\}").find(File("../../../frontend/src/i18n/locales.js").readText())!!.groupValues[1]
        val figured = Regex("(\\w+): (\\d+)").findAll(figures).map { it.groupValues[1] to it.groupValues[2].toInt() }.sortedByDescending { it.second }.map { it.first }.toList()
        // a language of the PC app without a figure yet (Ukrainian) comes after them, by its English name, as in locales.js
        val files = File("../../../frontend/src/i18n").list()!!.filter { it.matches(Regex("[a-z]{2}\\.json")) }.map { it.removeSuffix(".json") }
        val pc = figured + files.filter { it !in figured }.sortedBy { Locale.forLanguageTag(it).getDisplayLanguage(Locale.ENGLISH) }
        assertEquals(pc, AppLanguage.TAGS.map { Locale.forLanguageTag(it).language })
        assertEquals(AppLanguage.TAGS.toSet(), AppLanguage.NAMES.keys)
        val config = Regex("<locale android:name=\"([\\w-]+)\"").findAll(File("src/main/res/xml/locales_config.xml").readText()).map { it.groupValues[1] }.toList()
        assertEquals(AppLanguage.TAGS, config)
        val filters = Regex("localeFilters \\+= listOf\\(([^)]*)\\)").find(File("build.gradle.kts").readText())!!.groupValues[1]
        assertEquals(pc.toSet(), Regex("\"(\\w+)\"").findAll(filters).map { it.groupValues[1] }.map { if (it == "in") "id" else it }.toSet())
        for (l in pc.filter { it != "en" }) for (size in listOf("", "-sw600dp")) assertTrue("values-$l$size", File("src/main/res/values-${if (l == "id") "in" else l}$size/strings.xml").isFile)
    }
}
