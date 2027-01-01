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

/** Owner, 1 Jan 2027: nothing chosen is Doodle Night, as on Windows, Mac and iPhone; a picked theme stays, "Automatic" too */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class ThemeDefaultTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun clean() = app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().clear().commit().let { }

    @Test
    fun aFreshProfileGetsDoodleNightOnALightAndOnADarkPhone() {
        assertEquals("doodle-night", DEFAULT_THEME)
        assertEquals("doodle-night", AppPrefs(app).theme)
        assertEquals("doodle-night", themeFor(AppPrefs(app).theme, systemDark = false).id)
        assertEquals("doodle-night", themeFor(AppPrefs(app).theme, systemDark = true).id)
        assertEquals(null, app.getSharedPreferences("app", Context.MODE_PRIVATE).getString("theme", null))
    }

    /** Someone who picked "Automatic" before keeps the warm colours following the phone */
    @Test
    fun aSavedAutomaticStaysAutomatic() {
        app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().putString("theme", SYSTEM_THEME).commit()
        assertEquals(SYSTEM_THEME, AppPrefs(app).theme)
        assertEquals("warm-light", themeFor(AppPrefs(app).theme, systemDark = false).id)
        assertEquals("warm-dark", themeFor(AppPrefs(app).theme, systemDark = true).id)
    }

    /** Any other saved theme stays as it was */
    @Test
    fun aSavedThemeIsKept() {
        app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().putString("theme", "paper").commit()
        assertEquals("paper", AppPrefs(app).theme)
        assertEquals("paper", themeFor(AppPrefs(app).theme, systemDark = true).id)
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
