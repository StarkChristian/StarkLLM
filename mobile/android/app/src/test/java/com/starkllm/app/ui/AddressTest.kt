package com.starkllm.app.ui

import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** One form of address per language (phone test of #673): the Privacy page said "deinem PC" where the app says "Ihr" */
class AddressTest {
    private val informal = mapOf(
        "-de" to "\\b(du|dir|dich|dein\\p{L}*)\\b",
        "-fr" to "\\b(tu|te|toi|ton|ta|tes)\\b",
        "-es" to "\\b(t\u00fa|tu|tus|te|ti|contigo)\\b",
        "-it" to "\\b(tu|ti|te|tuo|tua|tuoi|tue)\\b",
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
}
