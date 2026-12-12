package com.starkllm.app.ui

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.R
import com.starkllm.app.data.AppPrefs
import org.junit.Assert.assertEquals
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RuntimeEnvironment
import org.robolectric.annotation.Config

/** A tablet calls itself "device" in any window, also in a split screen narrower than 600 dp */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [31], qualifiers = "de-w818dp-h1244dp-port-360dpi")
class DeviceScreenTest {
    private val app: Context = ApplicationProvider.getApplicationContext()

    /** the configuration of a window that is only 400 dp wide, as in split screen: what Android then picks texts by */
    private fun splitWindow(): Context {
        RuntimeEnvironment.setQualifiers("de-sw400dp-w400dp-h1244dp-port-360dpi")
        return ApplicationProvider.getApplicationContext()
    }

    @Test
    fun theWholeScreenIsMeasuredNotTheWindow() {
        assertEquals(818, deviceSmallestWidthDp(app))
    }

    @Test
    fun aTabletSaysDeviceInANarrowWindow() {
        val window = splitWindow()
        // what Android does on its own: the window picks the phone's words
        assertEquals("Dieses Telefon entkoppeln", window.getString(R.string.unpair))
        val wrapped = AppLanguage.wrap(window, deviceWidthDp = 818)
        assertEquals("Dieses Gerät entkoppeln", wrapped.getString(R.string.unpair))
        assertEquals("the window keeps its own width", 400, wrapped.resources.configuration.screenWidthDp)
    }

    @Test
    fun aPhoneIsLeftAlone() {
        RuntimeEnvironment.setQualifiers("de-w339dp-h829dp-port-510dpi")
        val phone: Context = ApplicationProvider.getApplicationContext()
        assertTrue(deviceSmallestWidthDp(phone) < TABLET_DP)
        assertSame(phone, AppLanguage.wrap(phone))
        assertEquals("Dieses Telefon entkoppeln", AppLanguage.wrap(phone).getString(R.string.unpair))
    }

    @Test
    fun theChosenLanguageAndTheSystemTextSizeStayTogether() {
        val window = splitWindow()
        RuntimeEnvironment.setFontScale(1.3f)
        AppPrefs(window).language = "fr"
        val wrapped = AppLanguage.wrap(window, deviceWidthDp = 818)
        assertEquals("fr", wrapped.resources.configuration.locales[0].language)
        assertEquals(1.3f, wrapped.resources.configuration.fontScale, 0.001f)
        assertEquals(400, wrapped.resources.configuration.screenWidthDp)
        assertEquals(818, wrapped.resources.configuration.smallestScreenWidthDp)
        AppPrefs(window).language = ""
    }

    @Test
    @Config(sdk = [36])
    fun fromAndroid13OnTheTabletWordsWorkTheSameWay() {
        assertEquals("Dieses Gerät entkoppeln", AppLanguage.wrap(splitWindow(), deviceWidthDp = 818).getString(R.string.unpair))
    }
}
