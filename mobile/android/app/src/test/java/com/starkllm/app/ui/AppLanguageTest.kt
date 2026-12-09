package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Test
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
        assertEquals("", AppLanguage.match(Locale.forLanguageTag("pt-BR")))
    }

    @Test
    fun aStoredLanguageThatIsNotAnExactListTagIsStillTheAppsLanguage() {
        for (stored in listOf("zh", "zh-CN", "zh-Hans", "zh-Hans-CN", "zh-TW", "zh-HK")) assertEquals(stored, "zh-CN", AppLanguage.canonical(stored))
        assertEquals("de", AppLanguage.canonical("de"))
        assertEquals("de", AppLanguage.canonical("de-AT"))
        assertEquals("fa", AppLanguage.canonical("fa-IR"))
        // nothing chosen, or a language the app does not have: the phone's language
        assertEquals("", AppLanguage.canonical(""))
        assertEquals("", AppLanguage.canonical("pt-BR"))
        assertEquals("", AppLanguage.canonical("nonsense"))
    }
}
