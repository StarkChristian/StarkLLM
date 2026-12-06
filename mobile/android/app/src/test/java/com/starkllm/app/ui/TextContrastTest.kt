package com.starkllm.app.ui

import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.graphics.toArgb
import org.junit.Assert.assertTrue
import org.junit.Test

/** Small red and amber text on every theme: 4.5:1 (WCAG AA) */
class TextContrastTest {
    private fun ratio(a: Color, b: Color) = Contrast.ratio(a.toArgb(), b.toArgb())

    @Test
    fun redAndAmberAreReadable() {
        val low = mutableListOf<String>()
        for (t in THEMES) {
            val c = colorSchemeOf(t)
            val amber = if (c.surfaceContainer.luminance() < 0.5f) AmberOnDark else Amber
            val note = AmberBackground.compositeOver(c.background)      // the note about unchecked quotations
            for ((name, text, on) in listOf(
                Triple("red on background", c.error, c.background), Triple("red on card", c.error, c.surfaceContainer),
                Triple("red on field", c.error, c.surfaceContainerHigh), Triple("red tag", c.onErrorContainer, c.errorContainer),
                Triple("amber on card", amber, c.surfaceContainer), Triple("amber note", amber, note),
            )) if (ratio(text, on) < Contrast.AA) low += "${t.id}: $name ${"%.2f".format(ratio(text, on))}"
        }
        assertTrue("$low", low.isEmpty())
    }

    @Test
    fun theAmberBeforeWasTooDarkOnTheDarkThemes() {
        val before = Color(0xFFB45309)
        val dark = colorSchemeOf(THEMES.first { it.id == "dark" }).background
        assertTrue(ratio(before, AmberBackground.compositeOver(dark)) < Contrast.AA)
    }
}
