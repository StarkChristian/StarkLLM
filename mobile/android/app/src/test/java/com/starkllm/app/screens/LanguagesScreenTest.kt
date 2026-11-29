package com.starkllm.app.screens

import android.content.res.Configuration
import android.view.View
import androidx.compose.ui.test.onAllNodesWithTag
import com.starkllm.app.R
import com.starkllm.app.ui.HomeScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

/**
 * The home screen in the four languages added last: Arabic and Persian are laid out from right to left (the date of a
 * deadline starts at the right edge), Chinese and Japanese from left to right, and the texts come from their own
 * files, not English. Screenshots: build/outputs/screens/home-<language>.png.
 */
class LanguagesScreenTest : ScreenTest() {
    private fun home(qualifiers: String) =
        show(device = FLIP5.replaceFirst("de-", "$qualifiers-")) { a, vm -> HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }

    private fun assertDirection(rtl: Boolean) {
        assertEquals(if (rtl) View.LAYOUT_DIRECTION_RTL else View.LAYOUT_DIRECTION_LTR, activity.resources.configuration.layoutDirection)
        val dates = compose.onAllNodesWithTag("deadline-when", useUnmergedTree = true).fetchSemanticsNodes()
        assertTrue(dates.isNotEmpty())
        val middle = activity.window.decorView.width / 2f
        dates.forEach { d ->
            val b = d.boundsInRoot
            if (rtl) assertTrue("date starts on the right: $b", b.right > middle) else assertTrue("date starts on the left: $b", b.left < middle)
        }
    }

    private fun assertTranslated(language: String) {
        val english = activity.createConfigurationContext(Configuration(activity.resources.configuration).apply { setLocale(Locale.ENGLISH) })
            .getString(R.string.cancel)
        assertNotEquals("$language has its own text for Cancel", english, activity.getString(R.string.cancel))
    }

    @Test
    fun arabicIsRightToLeft() {
        home("ar-ldrtl")
        assertTranslated("ar")
        assertDirection(rtl = true)
        screenshot("home-ar")
    }

    @Test
    fun persianIsRightToLeft() {
        home("fa-ldrtl")
        assertTranslated("fa")
        assertDirection(rtl = true)
        screenshot("home-fa")
    }

    @Test
    fun chineseIsLeftToRight() {
        home("zh-rCN-ldltr")
        assertTranslated("zh")
        assertDirection(rtl = false)
        screenshot("home-zh")
    }

    @Test
    fun japaneseIsLeftToRight() {
        home("ja-ldltr")
        assertTranslated("ja")
        assertDirection(rtl = false)
        screenshot("home-ja")
    }
}
