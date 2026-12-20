package com.starkllm.app.data

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.ui.DEFAULT_THEME
import com.starkllm.app.ui.SYSTEM_THEME
import com.starkllm.app.ui.themeFor
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Owner, 14 Dec 2026: nothing chosen is "Automatic" with the warm colours (2.8.1: Doodle Night); a picked theme stays */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class ThemeDefaultTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun clean() = app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().clear().commit().let { }

    @Test
    fun nothingChosenIsTheWarmPaperOnALightAndTheWarmBrownOnADarkPhone() {
        assertEquals(SYSTEM_THEME, DEFAULT_THEME)
        assertEquals(DEFAULT_THEME, AppPrefs(app).theme)
        assertEquals("warm-light", themeFor(AppPrefs(app).theme, systemDark = false).id)
        assertEquals("warm-dark", themeFor(AppPrefs(app).theme, systemDark = true).id)
    }

    @Test
    fun aPickedDoodleNightStays() {
        AppPrefs(app).theme = "doodle-night"
        assertEquals("doodle-night", themeFor(AppPrefs(app).theme, systemDark = false).id)
    }

    /** The layout is its own setting, apart from the colours: standard (F) when nothing or something unknown is saved */
    @Test
    fun theLayoutIsStandardAndApartFromTheTheme() {
        assertEquals(com.starkllm.app.ui.ChatLayout.STANDARD, AppPrefs(app).layout)
        app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().putString("layout", "glass").commit()
        assertEquals(com.starkllm.app.ui.ChatLayout.STANDARD, AppPrefs(app).layout)
        AppPrefs(app).theme = "dark"
        AppPrefs(app).layout = com.starkllm.app.ui.ChatLayout.STANDARD
        assertEquals("dark", AppPrefs(app).theme)
        assertEquals("standard", app.getSharedPreferences("app", Context.MODE_PRIVATE).getString("layout", null))
    }

    @Test
    fun aPickedThemeStaysSystemIncluded() {
        val prefs = AppPrefs(app)
        prefs.theme = SYSTEM_THEME
        assertEquals(SYSTEM_THEME, AppPrefs(app).theme)
        assertEquals("warm-light", themeFor(AppPrefs(app).theme, systemDark = false).id)
        prefs.theme = "dark"
        assertEquals("dark", AppPrefs(app).theme)
        prefs.theme = "glass"
        assertEquals("midnight", AppPrefs(app).theme)
    }
}
