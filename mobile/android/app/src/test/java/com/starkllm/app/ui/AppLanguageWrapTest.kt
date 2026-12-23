package com.starkllm.app.ui

import android.content.Context
import android.content.res.Configuration
import androidx.activity.compose.setContent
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

    /**
     * Tablet test, 22 Dec 2026 (Android 12): after a change of language in the app the layout kept the direction of the
     * language before. The direction is that of the app's language, whatever direction the configuration still has.
     */
    @Test
    fun theDirectionIsThatOfTheChosenLanguage() {
        for ((stored, rtl) in listOf("fa" to true, "ar" to true, "de" to false, "zh" to false, "" to false)) {
            AppPrefs(app).language = stored
            val wrapped = AppLanguage.wrap(app)
            assertEquals(stored, rtl, AppLanguage.rtl(wrapped))
            assertEquals(stored, if (rtl) android.view.View.LAYOUT_DIRECTION_RTL else android.view.View.LAYOUT_DIRECTION_LTR, wrapped.resources.configuration.layoutDirection)
        }
        // a configuration that kept the direction of the language before: Persian words, still left to right
        val stale = Configuration(app.resources.configuration).apply {
            setLocale(Locale.forLanguageTag("fa"))
            screenLayout = (screenLayout and Configuration.SCREENLAYOUT_LAYOUTDIR_MASK.inv()) or Configuration.SCREENLAYOUT_LAYOUTDIR_LTR
        }
        assertEquals(true, AppLanguage.rtl(app.createConfigurationContext(stale)))
    }

    /** The activity's window and the screens get that direction when the activity is created again in the new language */
    @Test
    fun theWindowTurnsWithTheLanguage() {
        for ((stored, direction) in listOf("ar" to android.view.View.LAYOUT_DIRECTION_RTL, "de" to android.view.View.LAYOUT_DIRECTION_LTR, "fa" to android.view.View.LAYOUT_DIRECTION_RTL)) {
            AppPrefs(app).language = stored
            val activity = org.robolectric.Robolectric.buildActivity(DirectionActivity::class.java).setup().get()
            org.robolectric.shadows.ShadowLooper.idleMainLooper()
            assertEquals(stored, direction, activity.window.decorView.layoutDirection)
            assertEquals(stored, direction == android.view.View.LAYOUT_DIRECTION_RTL, activity.seen == androidx.compose.ui.unit.LayoutDirection.Rtl)
        }
        AppPrefs(app).language = ""
    }

    /** Reminders, the widget and the tile write in the app's language, not the phone's (German here) */
    @Test
    fun whatIsWrittenOutsideTheAppIsInTheAppsLanguage() {
        val german = app.getString(R.string.channel_deadlines)
        AppPrefs(app).language = "fr"
        val french = AppLanguage.wrap(app).getString(R.string.channel_deadlines)
        assertNotEquals(german, french)
        com.starkllm.app.reminders.Reminders.channel(app)
        val channel = app.getSystemService(android.app.NotificationManager::class.java).getNotificationChannel(com.starkllm.app.reminders.Reminders.CHANNEL)
        assertEquals(french, channel.name.toString())
        AppPrefs(app).language = ""
    }

    @Test
    fun theLanguageListMarksTheChineseThatWasStored() {
        AppPrefs(app).language = "zh"
        assertEquals("zh-CN", AppLanguage.current(app))
        AppPrefs(app).language = ""
        assertEquals("", AppLanguage.current(app))
    }
}

/** As MainActivity: the context in the app's language, the window and the screens in its direction */
class DirectionActivity : androidx.activity.ComponentActivity() {
    var seen: androidx.compose.ui.unit.LayoutDirection? = null

    override fun attachBaseContext(newBase: Context) = super.attachBaseContext(AppLanguage.wrap(newBase))

    override fun onCreate(savedInstanceState: android.os.Bundle?) {
        super.onCreate(savedInstanceState)
        AppLanguage.direct(this)
        setContent {
            LanguageDirection { seen = androidx.compose.ui.platform.LocalLayoutDirection.current }
        }
    }
}
