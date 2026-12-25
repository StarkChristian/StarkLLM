package com.starkllm.app.screens

import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.style.Hyphens
import com.starkllm.app.Screen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.THEMES
import com.starkllm.app.ui.hasBrokenWord
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The names under the theme tiles (Settings > Appearance) are whole in every language of the app: none ends with "…",
 * and a name is divided between its words only. On the Flip5 in Portuguese "Rosa cyberpunk neon" was "Rosa cyberpunk n…"
 * and "Noite estrelada" was "Noite estre-lada".
 */
class ThemeNamesTest : ScreenTest() {
    private val languages = listOf("en", "de", "es", "fr", "it", "tr", "zh", "ja", "ar", "fa", "pt")

    private fun settings(language: String, device: String = FLIP5, fontScale: Float = 1.3f) =
        show(device = device.replaceFirst("de-", "$language-"), fontScale = fontScale) { a, vm ->
            SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {})
        }

    private fun names(): List<TextLayoutResult> =
        compose.onAllNodesWithTag("theme-name", useUnmergedTree = true).fetchSemanticsNodes().mapNotNull { n ->
            val results = mutableListOf<TextLayoutResult>()
            n.config[SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            results.firstOrNull()
        }

    private fun TextLayoutResult.cut() = multiParagraph.didExceedMaxLines || size.height + 1 < multiParagraph.height ||
        (0 until lineCount).any { isLineEllipsized(it) }

    private fun TextLayoutResult.lines() = (0 until lineCount).map { layoutInput.text.text.substring(getLineStart(it), getLineEnd(it)).trim() }

    @Test
    fun onTheFlip5InPortugueseTheNamesAreWholeAndDividedBetweenWords() {
        settings("pt")
        val names = names().associateBy { it.layoutInput.text.text }
        for (name in listOf("Rosa cyberpunk neon", "Noite estrelada", "Preto absoluto para OLED", "\u00CDndigo da meia-noite")) {
            val r = names[name] ?: error("no theme is named $name: ${names.keys}")
            assertTrue("$name is cut: ${r.lines()}", !r.cut())
            assertEquals("$name is not hyphenated", Hyphens.None, r.layoutInput.style.hyphens)
            assertTrue("$name is divided inside a word: ${r.lines()}", !hasBrokenWord(r))
            assertTrue("$name in at most three lines: ${r.lines()}", r.lineCount <= 3)
        }
        screenshot("theme-names-pt")
    }

    @Test
    fun everyNameIsWholeInEveryLanguageAndAtEveryTextSize() {
        val problems = mutableListOf<String>()
        // the owner's text size, Android's own, and the largest text with the largest display zoom
        for (language in languages) for ((device, fontScale) in listOf(FLIP5 to 1.3f, FLIP5 to 1.0f, FLIP5_LARGEST to LARGEST_TEXT)) {
            settings(language, device, fontScale)
            val at = "$language at $fontScale"
            val names = names()
            if (names.size != THEMES.size + 1) problems += "$at: ${names.size} names for ${THEMES.size + 1} tiles"
            for (r in names) {
                val name = r.layoutInput.text.text
                if (r.cut()) problems += "$at: \"$name\" is cut: ${r.lines()}"
                // only a name with a word wider than the tile at the smallest size is hyphenated (themeNameStyle)
                if (r.layoutInput.style.hyphens != Hyphens.Auto && hasBrokenWord(r)) problems += "$at: \"$name\" is divided inside a word: ${r.lines()}"
            }
            if (fontScale == 1.3f && language in setOf("de", "fr", "tr", "ja", "fa")) screenshot("theme-names-$language")
            close()
        }
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    /** at the phone's own text size every name has room without a hyphen, in every language */
    @Test
    fun atTheOwnersTextSizeNoNameOfTwoWordsIsHyphenated() {
        val hyphenated = mutableListOf<String>()
        for (language in languages) {
            settings(language)
            names().filter { it.layoutInput.style.hyphens == Hyphens.Auto && it.layoutInput.text.text.any { c -> c == ' ' } &&
                it.layoutInput.text.text.split(' ').all { w -> w.length <= 10 } }.forEach { hyphenated += "$language: ${it.layoutInput.text.text}" }
            close()
        }
        assertTrue("$hyphenated", hyphenated.isEmpty())
    }
}
