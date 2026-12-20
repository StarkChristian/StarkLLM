package com.starkllm.app

import org.junit.Assert.assertEquals
import org.junit.Test
import java.util.Locale

/** The phone's languages that go with a dictation */
class PhoneLanguagesTest {
    private fun locales(vararg tags: String) = tags.map { Locale.forLanguageTag(it) }

    @Test
    fun theSystemsLanguagesComeFirstAndEachOnlyOnce() {
        assertEquals(listOf("de", "fa", "en", "ar"),
            PhoneLanguages.merged(locales("de-DE", "fa-IR", "de-AT"), listOf("en-US", "fa", "ar")))
    }

    @Test
    fun olderKeyboardsNameTheirLanguageWithAnUnderscoreAndSomeNameNone() {
        assertEquals(listOf("de", "fa", "zh"), PhoneLanguages.merged(locales("de"), listOf("fa_IR", "", "zz", "und", "zh_CN")))
    }

    @Test
    fun notMoreThanThePcReads() {
        val many = listOf("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it", "pt", "ru", "ko", "nl")
        assertEquals(many.take(12), PhoneLanguages.merged(emptyList(), many))
    }
}
