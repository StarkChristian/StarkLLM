package com.starkllm.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.util.Locale

/** The phone's languages that go with a dictation: Android's list, nothing else, and the app says so */
class PhoneLanguagesTest {
    private fun locales(vararg tags: String) = tags.map { Locale.forLanguageTag(it) }

    @Test
    fun eachLanguageOnceInTheOrderOfTheSettings() {
        assertEquals(listOf("de", "fa", "en"), PhoneLanguages.codes(locales("de-DE", "fa-IR", "de-AT", "en-US", "und")))
    }

    @Test
    fun notMoreThanThePcReads() {
        val many = listOf("en", "zh", "es", "ar", "fr", "de", "ja", "tr", "fa", "it", "pt", "ru", "ko", "nl")
        assertEquals(many.take(12), PhoneLanguages.codes(locales(*many.toTypedArray())))
    }

    @Test
    fun theKeyboardsAreNotRead() {
        val code = File("src/main/java").walk().filter { it.extension == "kt" }.joinToString { it.readText() }
        assertFalse(Regex("InputMethod(Manager|Subtype|Info)").containsMatchIn(code))
    }

    @Test
    fun theGuideSaysWhatIsSentInEveryLanguage() {
        for (dir in listOf("", "-de", "-es", "-fr", "-it", "-tr", "-ar", "-fa", "-zh", "-ja").flatMap { listOf(it, "$it-sw600dp") }) {
            val xml = File("src/main/res/values$dir/strings.xml").readText()
            val said = listOf("help_dictate" to 4, "help_privacy" to 5).map { (name, points) ->
                val text = Regex("<string name=\"$name\">(.*?)</string>").find(xml)!!.groupValues[1]
                assertEquals("$dir $name", points, text.count { it == '\u2022' })
                text.substringAfterLast('\u2022')
            }
            assertTrue("$dir: the same sentence in both places", said.toSet().size == 1)
        }
    }
}
