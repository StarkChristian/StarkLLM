package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * On a tablet (res/values-<language>-sw600dp) the app says "device" for "phone", except in the name of the PC's menu
 * ("Settings > Phone"), which stays as the PC calls it.
 */
class TabletWordsTest {
    private val words = mapOf(
        "" to Regex("\\bphones?\\b", RegexOption.IGNORE_CASE), "-de" to Regex("Telefon"), "-es" to Regex("tel[ée]fono", RegexOption.IGNORE_CASE),
        "-fr" to Regex("t[ée]l[ée]phone", RegexOption.IGNORE_CASE), "-it" to Regex("telefon", RegexOption.IGNORE_CASE),
        "-tr" to Regex("telefon", RegexOption.IGNORE_CASE), "-zh" to Regex("手机"), "-ja" to Regex("スマートフォン|スマホ"),
        // Persian and Arabic as escapes: the language check (scripts/check-languages.py) keeps Arabic script out of code
        "-fa" to Regex("\\u06af\\u0648\\u0634\\u06cc"), "-ar" to Regex("\\u0647\\u0627\\u062a\\u0641|\\u0647\\u0648\\u0627\\u062a\\u0641"),
    )
    private val menu = Regex("(Settings|Einstellungen|Ajustes|Paramètres|Impostazioni|Ayarlar|设置|設定) &gt; (Phone|Telefon|Teléfono|Téléphone|Telefono|手机|スマートフォン)|\\u062a\\u0646\\u0638\\u06cc\\u0645\\u0627\\u062a ← \\u06af\\u0648\\u0634\\u06cc|\\u0627\\u0644\\u0625\\u0639\\u062f\\u0627\\u062f\\u0627\\u062a ← \\u0627\\u0644\\u0647\\u0627\\u062a\\u0641")

    private fun texts(dir: String): Map<String, String> =
        Regex("<string name=\"([^\"]+)\"[^>]*>(.*?)</string>", RegexOption.DOT_MATCHES_ALL)
            .findAll(File("src/main/res/values$dir/strings.xml").readText()).associate { it.groupValues[1] to it.groupValues[2] }

    private fun holes(s: String) = Regex("%[0-9]+[$][a-z]").findAll(s).map { it.value }.toSortedSet()

    @Test
    fun everyTabletTextKeepsItsPlaceholdersAndLosesThePhoneWord() {
        for ((dir, phone) in words) {
            val base = texts(dir)
            val tablet = texts("$dir-sw600dp")
            assertTrue("$dir: tablet texts", tablet.size > 25)
            for ((key, text) in tablet) {
                assertTrue("$dir $key is a text of the app", key in base)
                assertEquals("$dir $key", holes(base.getValue(key)), holes(text))
                assertTrue("$dir $key still says phone: $text", phone.find(menu.replace(text, "")) == null)
                // the PC's menu names are the same in both
                assertEquals("$dir $key", menu.findAll(base.getValue(key)).map { it.value }.toList(), menu.findAll(text).map { it.value }.toList())
            }
        }
    }

    @Test
    fun everyTextThatSaysPhoneHasATabletWording() {
        for ((dir, phone) in words) {
            val base = texts(dir)
            val tablet = texts("$dir-sw600dp")
            for ((key, text) in base) {
                if (phone.find(menu.replace(text, "")) != null) assertTrue("$dir $key has no tablet wording", key in tablet)
            }
        }
    }
}
