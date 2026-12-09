package com.starkllm.app.ui

import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.toArgb
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The phone has the PC's 23 themes, in the PC's order (frontend/src/utils/themeIds.js THEME_IDS) */
class ThemesTest {
    private val pc = listOf(
        "dark", "pink", "black", "emerald", "amber", "nord", "light", "doodle", "doodle-night", "flowers", "matrix", "stars",
        "midnight", "oled", "ember", "fjord", "forest", "paper", "contrast-dark", "contrast-light", "rose", "mist", "doodle-plus",
    )

    @Test
    fun theSameThemesInTheSameOrderAsOnThePc() = assertEquals(pc, THEMES.map { it.id })

    @Test
    fun automaticIsDoodleNightOrPaperAsOnThePc() {
        assertEquals("doodle-night", themeFor(SYSTEM_THEME, systemDark = true).id)
        assertEquals("paper", themeFor(SYSTEM_THEME, systemDark = false).id)
    }

    @Test
    fun liquidGlassMovesToMidnight() = assertEquals("midnight", themeFor("glass", systemDark = true).id)

    /** Design B's brand colour is each theme's own accent (owner, 8 Dec), not one violet for all */
    @Test
    fun theBrandColourFollowsTheTheme() {
        THEMES.forEach { assertEquals(it.id, it.accent, brandOf(it)) }
        assertEquals(THEMES.map { it.accent }.toSet().size, THEMES.map { brandOf(it) }.toSet().size)
        assertTrue(brandOf(THEMES.first { it.id == "paper" }) != brandOf(THEMES.first { it.id == "dark" }))
    }

    /** Text in the brand colour, and the normal text on the brand tints, reach 4.5:1 (WCAG AA) in all 23 themes */
    @Test
    fun textInAndOnTheBrandColourIsReadableInEveryTheme() {
        val low = mutableListOf<String>()
        fun check(theme: String, what: String, text: androidx.compose.ui.graphics.Color, on: androidx.compose.ui.graphics.Color) {
            val r = Contrast.ratio(text.toArgb(), on.toArgb())
            if (r < Contrast.AA) low += "$theme: $what ${"%.2f".format(r)}"
        }
        for (t in THEMES) {
            val text = brandTextOf(t)
            brandTextBackgrounds(t).forEachIndexed { i, bg -> check(t.id, "brand text on background $i", text, bg) }
            val onSurface = colorSchemeOf(t).onSurface
            for (under in listOf(t.bg, glassFillOf(t).compositeOver(t.bg))) {
                check(t.id, "text on a source chip", onSurface, sourceChipOf(t).compositeOver(under))
                check(t.id, "text on the privacy note", onSurface, brandOf(t).copy(alpha = NOTE_TINT).compositeOver(under))
            }
        }
        assertTrue("$low", low.isEmpty())
    }

    /** Where the theme's own tone is readable already it is used as it is */
    @Test
    fun theBrandTextIsTheThemesOwnToneWhereItIsReadable() {
        for (t in THEMES) {
            val start = if (t.light) t.accent else t.bright
            if (brandTextBackgrounds(t).all { Contrast.ratio(start.toArgb(), it.toArgb()) >= Contrast.AA }) assertEquals(t.id, start, brandTextOf(t))
        }
    }
}
