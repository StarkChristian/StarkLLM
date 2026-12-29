package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Every text of the app is in the app's language (owner, 19 Dec 2026): none is missing and none was left in English */
class UntranslatedTest {
    private val languages = listOf("de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt", "ru", "hi", "in", "uk")

    /** words that are the same in the language, looked at one by one */
    private val sameWord = mapOf(
        "de" to setOf("chats", "switch_web_short", "theme_fjord"),
        "es" to setOf("switch_web_short", "switch_kb_short"),
        "fr" to setOf("switch_web_short", "switch_kb_short", "theme_fjord", "menu", "attach_photos", "photo_file_prefix", "document_fallback",
            "src_page", "src_photo", "kind_invitation", "nav_documents"),
        "it" to setOf("switch_web_short", "menu", "nav_home", "nav_privacy"),
        "tr" to setOf("switch_web_short"),
        "ja" to setOf("switch_web_short"),
        // Brazilian Portuguese, as the PC (frontend/src/i18n/pt.json): "Chats", "Menu", "Slide" are its own words there
        "pt" to setOf("chats", "menu", "switch_web_short", "switch_kb_short", "src_slide"),
        // Indonesian (res/values-in): "Menu", "Web", "Slide" and the theme name "Fjord" are its own words too
        "in" to setOf("menu", "switch_web_short", "theme_fjord", "src_slide"),
    )

    /** names that keep their Latin letters in every language */
    private val names = setOf("StarkLLM", "PC", "QR", "PDF", "Lucy", "Wi", "Fi", "Windows", "Android", "Keystore", "PIN", "OLED", "AI", "OCR", "Word", "EPUB",
        "PowerPoint", "Web", "MB", "Google", "Play")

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

    /** Tablet test, 22 Dec 2026: the help said "menu > your PC", the menu's item is "This PC" */
    @Test
    fun theHelpNamesTheMenuItemAsTheMenuDoes() {
        for (size in listOf("", "-sw600dp")) for (l in listOf("") + languages.map { "-$it" }) {
            val item = texts("values$l").getValue("nav_this_pc")
            val help = texts("values$l$size")["help_connect"] ?: continue
            assertTrue("$l$size: $help", help.substringAfterLast("\\n").contains(item))
        }
    }

    /** The names of the colours in English are written alike: every word with a capital, as on the PC ("Midnight Indigo") */
    @Test
    fun englishThemeNamesAreWrittenAlike() {
        val names = texts("values").filterKeys { it.startsWith("theme_") }
        assertTrue("themes: ${names.size}", names.size > 20)
        for ((key, name) in names) assertTrue("$key: $name", name.split(' ', '-').all { it.first().isUpperCase() })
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
