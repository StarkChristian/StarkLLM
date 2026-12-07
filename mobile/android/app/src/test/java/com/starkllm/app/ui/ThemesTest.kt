package com.starkllm.app.ui

import org.junit.Assert.assertEquals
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
}
