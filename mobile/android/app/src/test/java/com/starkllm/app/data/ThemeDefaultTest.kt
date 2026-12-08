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

/** 2.8.1 (owner, 8 Dec): Doodle Night is the default on every device; a theme someone picked stays, "system" included */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class ThemeDefaultTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun clean() = app.getSharedPreferences("app", Context.MODE_PRIVATE).edit().clear().commit().let { }

    @Test
    fun nothingChosenIsDoodleNightOnADarkAndALightPhone() {
        assertEquals("doodle-night", DEFAULT_THEME)
        assertEquals(DEFAULT_THEME, AppPrefs(app).theme)
        assertEquals("doodle-night", themeFor(AppPrefs(app).theme, systemDark = false).id)
        assertEquals("doodle-night", themeFor(AppPrefs(app).theme, systemDark = true).id)
    }

    @Test
    fun aPickedThemeStaysSystemIncluded() {
        val prefs = AppPrefs(app)
        prefs.theme = SYSTEM_THEME
        assertEquals(SYSTEM_THEME, AppPrefs(app).theme)
        assertEquals("paper", themeFor(AppPrefs(app).theme, systemDark = false).id)
        prefs.theme = "dark"
        assertEquals("dark", AppPrefs(app).theme)
        prefs.theme = "glass"
        assertEquals("midnight", AppPrefs(app).theme)
    }
}
