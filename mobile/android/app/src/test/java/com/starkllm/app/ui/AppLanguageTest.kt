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
}
