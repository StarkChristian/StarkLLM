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
        for (dir in listOf("", "-de", "-es", "-fr", "-it", "-tr", "-ar", "-fa", "-zh", "-ja", "-pt", "-ru", "-hi", "-in", "-uk").flatMap { listOf(it, "$it-sw600dp") }) {
            val xml = File("src/main/res/values$dir/strings.xml").readText()
            val said = listOf("help_dictate" to 4, "help_privacy" to 5).map { (name, points) ->
                val text = Regex("<string name=\"$name\">(.*?)</string>").find(xml)!!.groupValues[1]
                assertEquals("$dir $name", points, text.count { it == '\u2022' })
                text.substringAfterLast('\u2022')
            }
            assertTrue("$dir: the same sentence in both places", said.toSet().size == 1)
        }
    }

    /** The note under the PC and the guide name what the app keeps here, in the same words on a phone and a tablet */
    @Test
    fun theNoteAndTheGuideSayWhatIsKeptHere() {
        val kept = mapOf("" to "This device also keeps", "-de" to "Dieses Ger\u00e4t beh\u00e4lt auch", "-es" to "Este dispositivo tambi\u00e9n guarda",
            "-fr" to "Cet appareil garde aussi", "-it" to "Questo dispositivo conserva anche", "-tr" to "Bu cihaz ayr\u0131ca",
            "-ar" to "\u064a\u062d\u062a\u0641\u0638 \u0647\u0630\u0627 \u0627\u0644\u062c\u0647\u0627\u0632", "-fa" to "\u0627\u06cc\u0646 \u062f\u0633\u062a\u06af\u0627\u0647 \u0641\u0636\u0627\u0647\u0627\u06cc",
            "-zh" to "\u6b64\u8bbe\u5907\u8fd8\u4f1a", "-ja" to "\u3053\u306e\u7aef\u672b\u306b\u306f",
            "-pt" to "Este dispositivo tamb\u00e9m guarda",
            "-ru" to "\u042d\u0442\u043e \u0443\u0441\u0442\u0440\u043e\u0439\u0441\u0442\u0432\u043e \u0442\u0430\u043a\u0436\u0435 \u0445\u0440\u0430\u043d\u0438\u0442",
            "-hi" to "\u092f\u0939 \u0921\u093f\u0935\u093e\u0907\u0938 \u0906\u092a\u0915\u0947",
            "-in" to "Perangkat ini juga",
            "-uk" to "\u0426\u0435\u0439 \u043f\u0440\u0438\u0441\u0442\u0440\u0456\u0439 \u0442\u0430\u043a\u043e\u0436 \u0437\u0431\u0435\u0440\u0456\u0433\u0430\u0454")
        for ((language, start) in kept) {
            val said = listOf(language, "$language-sw600dp").flatMap { dir ->
                val xml = File("src/main/res/values$dir/strings.xml").readText()
                listOf("privacy_note", "help_privacy").map { name ->
                    val text = Regex("<string name=\"$name\">(.*?)</string>").find(xml)!!.groupValues[1].substringBefore("\\n")
                    assertTrue("$dir $name: $text", start in text)
                    text.substring(text.indexOf(start))
                }
            }
            assertEquals("$language: one sentence everywhere", 1, said.toSet().size)
        }
    }
}
