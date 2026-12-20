package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** One form of address per language (phone test of #673): the Privacy page said "deinem PC" where the app says "Ihr" */
class AddressTest {
    private val informal = mapOf(
        "-de" to "\\b(du|dir|dich|dein\\p{L}*)\\b",
        "-fr" to "\\b(tu|te|toi|ton|ta|tes)\\b",
        "-es" to "\\b(t\u00fa|tu|tus|te|ti|contigo)\\b",
        // "Lei", as in the PC and iPhone apps (owner, 20 Dec 2026), and not "voi"
        "-it" to "\\b(tu|ti|te|tuo|tua|tuoi|tue|voi|vostr[oaie]|avete|siete|potete|volete|aprite|fate|chiedete|scegliete|tenete|toccate|riprovate)\\b",
        "-zh" to "\u4f60",
    )

    @Test
    fun everyTextUsesThePoliteForm() {
        for ((dir, words) in informal) {
            // U: word limits of every alphabet, else "tes" is found in "\u00eates"
            val found = Regex("(?iU)$words")
            for (folder in listOf(dir, "$dir-sw600dp")) {
                val lines = File("src/main/res/values$folder/strings.xml").readLines()
                assertTrue("$folder: texts", lines.size > 25)
                // "\\n" and "\\'" are escapes of the file, not letters of a word
                for (line in lines) assertTrue("$folder: $line", found.find(line.substringAfter('>').replace(Regex("\\\\."), " ")) == null)
            }
        }
    }

    /** a second word for a chat or a letter, beside the one the app uses */
    private val secondWords = mapOf(
        "-de" to "\\b(Unterhaltung|Konversation)",
        "-es" to "\\b(chats?|misiva)\\b",
        "-fr" to "\\b(discussions?|chats?|lettres?)\\b",
        "-it" to "\\bconversazion",
        "-ar" to "\u062F\u0631\u062F\u0634|\u0639\u0646 \u0631\u0633\u0627\u0644\u0629",
        "-zh" to "\u804A\u5929|\u4F1A\u8BDD|\u4E00\u5C01\u4FE1(?!\u4EF6)",
        "-ja" to "\u4F1A\u8A71",
    )

    @Test
    fun oneWordForAChatAndOneForALetter() {
        for ((dir, words) in secondWords) for (folder in listOf(dir, "$dir-sw600dp")) {
            // "Doodle Chat" is the name of a colour theme, the same as on the PC
            for (line in File("src/main/res/values$folder/strings.xml").readLines().filter { "\"theme_doodle\"" !in it }) {
                assertTrue("$folder: $line", Regex("(?iU)$words").find(line.substringAfter('>').replace(Regex("\\\\."), " ")) == null)
            }
        }
    }

    /** The kinds of letters: a demand for payment is no calendar reminder, and the end of a contract is not the Cancel button */
    @Test
    fun kindsOfLettersAreNotTheWordsOfTheApp() {
        fun text(dir: String, name: String) =
            Regex("<string name=\"$name\"[^>]*>(.*?)</string>").find(File("src/main/res/values$dir/strings.xml").readText())!!.groupValues[1]
        assertEquals("Recordatorio de pago", text("-es", "kind_reminder"))
        assertEquals("Rappel de paiement", text("-fr", "kind_reminder"))
        assertEquals("\u062A\u0630\u0643\u064A\u0631 \u0628\u0627\u0644\u062F\u0641\u0639", text("-ar", "kind_reminder"))
        assertEquals("Rescisi\u00F3n del contrato", text("-es", "kind_termination"))
        assertEquals("Fesih bildirimi", text("-tr", "kind_termination"))
        for (dir in listOf("", "-de", "-es", "-fr", "-it", "-tr", "-zh", "-ja", "-ar", "-fa")) {
            assertTrue(dir, text(dir, "kind_termination") != text(dir, "cancel"))
        }
    }
}
