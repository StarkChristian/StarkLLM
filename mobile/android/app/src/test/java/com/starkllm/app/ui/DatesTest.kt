package com.starkllm.app.ui

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.data.Deadline
import com.starkllm.app.widget.DeadlinesWidget
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/**
 * The dates on the screen: Solar Hijri with Persian digits in the Persian interface, Gregorian in every other language
 * (Arabic included), the data itself ISO. The Persian texts are built from code points: Persian script may only be in
 * the translation files (scripts/check-languages.py). Robolectric gives the JVM Android's ICU (android.icu).
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class DatesTest {
    private val fa = Locale.forLanguageTag("fa")

    /** "8 Azar 1405" with Persian digits: [month] is the month's name, the digits are turned into Persian ones */
    private fun persian(day: Int, month: String, year: Int) = "${digits(day.toString())} $month ${digits(year.toString())}"

    private fun digits(s: String) = s.map { if (it in '0'..'9') (0x06F0 + (it - '0')).toChar() else it }.joinToString("")

    @Test
    fun `29 November 2026 is 8 Azar 1405`() {
        assertEquals(persian(8, AZAR, 1405), Dates.show("2026-11-29", fa))
        assertEquals("۸ آذر ۱۴۰۵", Dates.show("2026-11-29", fa))
    }

    @Test
    fun `Nowruz 1405 starts on 21 March 2026`() {
        assertEquals(persian(29, ESFAND, 1404), Dates.show("2026-03-20", fa))
        assertEquals(persian(1, FARVARDIN, 1405), Dates.show("2026-03-21", fa))
    }

    @Test
    fun `the leap year 1403 has a 30th of Esfand`() {
        assertEquals(persian(29, ESFAND, 1403), Dates.show("2025-03-19", fa))
        assertEquals(persian(30, ESFAND, 1403), Dates.show("2025-03-20", fa))
        assertEquals(persian(1, FARVARDIN, 1404), Dates.show("2025-03-21", fa))
        // 1404 is no leap year: Esfand ends on the 29th
        assertEquals(persian(29, ESFAND, 1404), Dates.show("2026-03-20", fa))
    }

    @Test
    fun `the twelve months have their Persian names`() {
        var first = LocalDate.of(2026, 3, 21)
        MONTHS.forEachIndexed { i, name ->
            assertEquals("month ${i + 1}", persian(1, name, 1405), Dates.show(first, fa))
            first = first.plusDays(if (i < 6) 31L else 30L)
        }
    }

    @Test
    fun `a deadline keeps the letter's Gregorian date in Persian`() {
        assertEquals(persian(8, AZAR, 1405) + " ⁦(29.11.2026)⁩", Dates.deadline("2026-11-29", fa))
        assertEquals(persian(1, FARVARDIN, 1405) + " ⁦(21.03.2026)⁩", Dates.deadline("2026-03-21", fa))
    }

    @Test
    fun `Arabic and the other languages stay Gregorian as before`() {
        for (tag in listOf("ar", "de", "en", "es", "fr", "it", "tr", "zh-CN", "ja")) {
            val locale = Locale.forLanguageTag(tag)
            val before = LocalDate.of(2026, 11, 29).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale))
            assertEquals(tag, before, Dates.show("2026-11-29", locale))
            assertEquals(tag, before, Dates.deadline("2026-11-29", locale))
            assertFalse(tag, Dates.solarHijri(locale))
        }
        assertEquals("29.11.2026", Dates.show("2026-11-29", Locale.GERMANY))
    }

    @Test
    fun `an unreadable date is shown as the PC sent it`() {
        assertEquals("bald", Dates.show("bald", fa))
        assertEquals("", Dates.deadline("", fa))
        assertEquals("2026-13-01", Dates.deadline("2026-13-01", Locale.GERMAN))
    }

    @Test
    @Config(qualifiers = "fa")
    fun `the widget line in Persian has both dates`() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val line = DeadlinesWidget.line(context, Deadline("k", "2026-11-29", sender = "Finanzamt", amount = "12,00 EUR"))
        assertEquals(persian(8, AZAR, 1405) + " ⁦(29.11.2026)⁩  Finanzamt · 12,00 EUR", line)
    }

    @Test
    @Config(qualifiers = "de")
    fun `the widget line in German is unchanged`() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val line = DeadlinesWidget.line(context, Deadline("k", "2026-11-29", sender = "Finanzamt"))
        assertEquals("29.11.2026  Finanzamt", line)
        assertTrue(line.none { it in '؀'..'ۿ' })
    }

    private companion object {
        const val FARVARDIN = "فروردین"
        const val AZAR = "آذر"
        const val ESFAND = "اسفند"
        val MONTHS = listOf(
            FARVARDIN,
            "اردیبهشت",
            "خرداد",
            "تیر",
            "مرداد",
            "شهریور",
            "مهر",
            "آبان",
            AZAR,
            "دی",
            "بهمن",
            ESFAND,
        )
    }
}
