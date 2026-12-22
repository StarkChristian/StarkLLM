package com.starkllm.app.ui

import android.content.Context
import android.content.res.Configuration
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.R
import com.starkllm.app.data.AppPrefs
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import java.util.Locale

/**
 * Below Android 13 the app keeps its language itself (AppPrefs.language) and wraps the activity's context with it. The
 * tablet test (Android 12, German system language): a stored "zh" showed German, only "zh-CN" worked.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [31], qualifiers = "de")
class AppLanguageWrapTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    private fun cancelWithStored(stored: String): Pair<String, String> {
        AppPrefs(app).language = stored
        val wrapped = AppLanguage.wrap(app)
        return wrapped.resources.configuration.locales[0].language to wrapped.getString(R.string.cancel)
    }

    @Test
    fun everyStoredFormOfChineseGivesChineseNotTheSystemLanguage() {
        val english = app.createConfigurationContext(Configuration(app.resources.configuration).apply { setLocale(Locale.ENGLISH) }).getString(R.string.cancel)
        val german = app.getString(R.string.cancel)
        for (stored in listOf("zh-CN", "zh", "zh-Hans", "zh-Hans-CN", "zh-TW")) {
            val (language, cancel) = cancelWithStored(stored)
            assertEquals(stored, "zh", language)
            assertNotEquals("$stored shows German", german, cancel)
            assertNotEquals("$stored shows English", english, cancel)
        }
    }

    @Test
    fun otherLanguagesAndTheSystemLanguageAreAsBefore() {
        assertEquals("fr", cancelWithStored("fr").first)
        assertEquals("de", cancelWithStored("de-AT").first)
        // nothing chosen, or a language the app does not have: the system's German
        assertEquals("de", cancelWithStored("").first)
        assertEquals("de", cancelWithStored("pt-BR").first)
    }

    @Test
    fun theLanguageListMarksTheChineseThatWasStored() {
        AppPrefs(app).language = "zh"
        assertEquals("zh-CN", AppLanguage.current(app))
        AppPrefs(app).language = ""
        assertEquals("", AppLanguage.current(app))
    }
}
