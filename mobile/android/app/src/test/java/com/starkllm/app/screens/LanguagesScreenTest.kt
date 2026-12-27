package com.starkllm.app.screens

import android.content.res.Configuration
import android.view.View
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.text.TextLayoutResult
import com.starkllm.app.R
import com.starkllm.app.ui.Dates
import com.starkllm.app.ui.Words
import com.starkllm.app.ui.HomeScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

/**
 * The home screen in the four languages added last: Arabic and Persian are laid out from right to left (the date of a
 * deadline starts at the right edge), Chinese and Japanese from left to right, and the texts come from their own
 * files, not English. The deadlines' dates are Solar Hijri in Persian (with the letter's Gregorian date) and Gregorian in
 * Arabic and the others. Screenshots: build/outputs/screens/home-<language>.png.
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

    /**
     * The home card's deadlines show their dates as [Dates] writes them for [language], and each date is seen whole:
     * at this text size the line may end with "…" in how urgent it is (" · in 3 days"), never inside the date.
     */
    private fun assertDates(language: String) {
        val locale = Locale.forLanguageTag(language)
        Demo.deadlines.take(3).forEach { d ->
            val shown = Dates.deadline(d.date, locale)
            assertTrue("$language: $shown on the home card", nodesWithText(shown).isNotEmpty())
        }
        val lines = compose.onAllNodesWithTag("deadline-when", useUnmergedTree = true).fetchSemanticsNodes()
        assertTrue(lines.isNotEmpty())
        lines.forEach { n ->
            val results = mutableListOf<TextLayoutResult>()
            n.config[SemanticsActions.GetTextLayoutResult].action?.invoke(results)
            val r = results.first()
            val text = r.layoutInput.text.text
            val date = text.substringBefore(Words.separator(locale))
            // Persian and Arabic: no middle dot, which next to their digits reads as a zero
            if (Words.rtl(locale)) assertFalse("$language: $text", text.contains('\u00B7'))
            assertTrue("$language: the date is seen whole in $text", r.getLineEnd(0, visibleEnd = true) >= date.length)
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
        assertDates("ar")
        assertFalse(Dates.solarHijri(Locale.forLanguageTag("ar")))
        screenshot("home-ar")
    }

    @Test
    fun persianIsRightToLeft() {
        home("fa-ldrtl")
        assertTranslated("fa")
        assertDirection(rtl = true)
        assertDates("fa")
        // the letter's own date stays next to the Solar Hijri one, in Persian digits: "(20.11.2026)"
        assertTrue(nodesWithText(com.starkllm.app.ui.Words.digits("(20.11.2026)", java.util.Locale("fa"))).isNotEmpty())
        screenshot("home-fa")
    }

    @Test
    fun chineseIsLeftToRight() {
        home("zh-rCN-ldltr")
        assertTranslated("zh")
        assertDirection(rtl = false)
        screenshot("home-zh")
    }

    /**
     * A phone or a per-app choice that says only "zh" (HarmonyOS, adb), or "zh-Hans": Chinese, not English. (Traditional
     * Chinese, zh-TW and zh-HK, is not translated: Android does not give it the simplified texts, it shows English.)
     */
    @Test
    fun chineseWithoutARegionIsChineseToo() {
        for (tag in listOf("zh-ldltr", "zh-rCN-ldltr", "b+zh+Hans-ldltr", "b+zh+Hans+CN-ldltr")) {
            home(tag)
            assertTranslated(tag)
            assertEquals("zh", activity.resources.configuration.locales[0].language)
        }
    }

    @Test
    fun japaneseIsLeftToRight() {
        home("ja-ldltr")
        assertTranslated("ja")
        assertDirection(rtl = false)
        screenshot("home-ja")
    }

    /** Portuguese (2.9.0): Brazil, Portugal and a plain "pt" all get the app's Portuguese, left to right, not English */
    @Test
    fun portugueseIsLeftToRightForBrazilAndPortugal() {
        for (tag in listOf("pt-rBR-ldltr", "pt-rPT-ldltr", "pt-ldltr")) {
            home(tag)
            assertTranslated(tag)
            assertEquals("pt", activity.resources.configuration.locales[0].language)
            assertDirection(rtl = false)
            // each country writes its dates its own way (Portugal: 20/11/2026, Brazil: 20 de nov. de 2026)
            assertDates(activity.resources.configuration.locales[0].toLanguageTag())
        }
        screenshot("home-pt")
    }

    /** Russian (2.10.0): Russia, Kazakhstan and a plain "ru" all get the app's Russian, left to right, not English */
    @Test
    fun russianIsLeftToRight() {
        for (tag in listOf("ru-rRU-ldltr", "ru-rKZ-ldltr", "ru-ldltr")) {
            home(tag)
            assertTranslated(tag)
            assertEquals("ru", activity.resources.configuration.locales[0].language)
            assertDirection(rtl = false)
            assertDates(activity.resources.configuration.locales[0].toLanguageTag())
        }
        screenshot("home-ru")
    }

    /** Hindi (2.11.0): the app's own texts, left to right, not English */
    @Test
    fun hiIsLeftToRight() {
        for (tag in listOf("hi-rIN-ldltr", "hi-ldltr")) {
            home(tag)
            assertTranslated(tag)
            assertEquals("hi", activity.resources.configuration.locales[0].language)
            assertDirection(rtl = false)
            assertDates(activity.resources.configuration.locales[0].toLanguageTag())
        }
        screenshot("home-hi")
    }

    /** Indonesian (2.12.0): the app's own texts, left to right, not English; Android's folder code is "in" (res/values-in) */
    @Test
    fun indonesianIsLeftToRight() {
        for (tag in listOf("in-rID-ldltr", "in-ldltr")) {
            home(tag)
            assertTranslated(tag)
            assertTrue(activity.resources.configuration.locales[0].language in setOf("in", "id"))
            assertDirection(rtl = false)
            assertDates(activity.resources.configuration.locales[0].toLanguageTag())
        }
        screenshot("home-id")
    }
}
