package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Every text of the app is in the app's language (owner, 19 Dec 2026): none is missing and none was left in English */
class UntranslatedTest {
    private val languages = listOf("de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa")

    /** words that are the same in the language, looked at one by one */
    private val sameWord = mapOf(
        "de" to setOf("chats", "switch_web_short", "theme_fjord"),
        "es" to setOf("chats", "switch_web_short", "switch_kb_short"),
        "fr" to setOf("chats", "switch_web_short", "switch_kb_short", "theme_fjord", "menu", "attach_photos", "photo_file_prefix", "document_fallback",
            "src_page", "src_photo", "kind_invitation", "nav_documents"),
        "it" to setOf("switch_web_short", "menu", "nav_home", "nav_privacy"),
        "tr" to setOf("switch_web_short"),
        "ja" to setOf("switch_web_short"),
    )

    /** names that keep their Latin letters in every language */
    private val names = setOf("StarkLLM", "PC", "QR", "PDF", "Lucy", "Wi", "Fi", "Windows", "Android", "Keystore", "PIN", "OLED", "AI", "OCR", "Word", "EPUB",
        "PowerPoint", "Web")

    private fun texts(folder: String): Map<String, String> {
        val file = File("src/main/res/$folder/strings.xml").readText()
        return Regex("<string name=\"(\\w+)\"(?![^>]*translatable=\"false\")[^>]*>(.*?)</string>", RegexOption.DOT_MATCHES_ALL).findAll(file)
            .associate { it.groupValues[1] to it.groupValues[2] }
    }

    private fun letters(text: String) = text.replace(Regex("%(\\d\\$)?[sd]|\\\\.|&\\w+;|<[^>]+>"), " ")

    @Test
    fun noTextIsMissingOrLeftInEnglish() {
        for (size in listOf("", "-sw600dp")) {
            val english = texts("values$size")
            assertTrue("texts: ${english.size}", english.size > 25)
            for (l in languages) {
                val own = texts("values-$l$size")
                assertEquals("$l$size: missing", emptySet<String>(), english.keys - own.keys)
                val same = own.filter { (k, v) -> v == english[k] && letters(v).any(Char::isLetter) }.keys - sameWord[l].orEmpty()
                assertEquals("$l$size: still English", emptySet<String>(), same)
            }
        }
    }

    @Test
    fun noEnglishWordsInLanguagesOfAnotherScript() {
        for (size in listOf("", "-sw600dp")) for (l in listOf("zh", "ja", "ar", "fa")) {
            for ((key, text) in texts("values-$l$size")) {
                val words = Regex("[A-Za-z]{2,}").findAll(letters(text)).map { it.value }.toSet() - names
                assertEquals("$l$size $key", emptySet<String>(), words)
            }
        }
    }
}
