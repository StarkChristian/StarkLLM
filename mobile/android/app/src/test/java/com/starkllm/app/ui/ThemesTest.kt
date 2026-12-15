package com.starkllm.app.ui

import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.graphics.toArgb
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The phone has its two warm colours first, then the PC's 23 themes in the PC's order (frontend/src/utils/themeIds.js THEME_IDS) */
class ThemesTest {
    private val pc = listOf(
        "dark", "pink", "black", "emerald", "amber", "nord", "light", "doodle", "doodle-night", "flowers", "matrix", "stars",
        "midnight", "oled", "ember", "fjord", "forest", "paper", "contrast-dark", "contrast-light", "rose", "mist", "doodle-plus",
    )

    @Test
    fun theSameThemesInTheSameOrderAsOnThePc() {
        assertEquals(pc, PC_THEMES.map { it.id })
        assertEquals(listOf("warm-light", "warm-dark") + pc, THEMES.map { it.id })
    }

    /** Owner, 14 Dec 2026: light = the Paper colours with F's violet, dark = D1, the almost neutral brown (COLORS.md) */
    @Test
    fun automaticIsTheWarmPaperOrTheWarmBrown() {
        val dark = themeFor(SYSTEM_THEME, systemDark = true)
        val light = themeFor(SYSTEM_THEME, systemDark = false)
        assertEquals("warm-dark", dark.id)
        assertEquals("warm-light", light.id)
        assertEquals(androidx.compose.ui.graphics.Color(0xFF1C1814), dark.bg)
        assertEquals(androidx.compose.ui.graphics.Color(0xFF26211B), dark.card)
        assertEquals(androidx.compose.ui.graphics.Color(0xFFF4EFE4), light.bg)
        assertTrue(light.light && !dark.light)
    }

    /** The text, the quiet labels and the accent text of the warm colours reach 4.5:1 on their background and cards */
    @Test
    fun theWarmColoursAreReadable() {
        for (t in WARM_THEMES) {
            val c = colorSchemeOf(t)
            for ((what, fg) in listOf("text" to c.onBackground, "quiet" to c.onSurfaceVariant, "accent text" to c.primary)) {
                for (bg in listOf(t.bg, t.card)) assertTrue("${t.id} $what", Contrast.ratio(fg.toArgb(), bg.toArgb()) >= Contrast.AA)
            }
        }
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

    /** Chat page F: the question's text on its tinted bubble reaches 4.5:1 in every theme */
    @Test
    fun theQuestionIsReadableOnItsBubbleInEveryTheme() {
        val low = THEMES.filter { Contrast.ratio(colorSchemeOf(it).onSurface.toArgb(), questionBubbleOf(it).toArgb()) < Contrast.AA }.map { it.id }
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
