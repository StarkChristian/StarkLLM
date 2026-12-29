package com.starkllm.app.ui

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.CalendarChoice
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
        assertEquals("\u06F8 \u0622\u0630\u0631 \u06F1\u06F4\u06F0\u06F5", Dates.show("2026-11-29", fa))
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
        assertEquals(persian(8, AZAR, 1405) + " \u2066(" + digits("29.11.2026") + ")\u2069", Dates.deadline("2026-11-29", fa))
        assertEquals(persian(1, FARVARDIN, 1405) + " \u2066(" + digits("21.03.2026") + ")\u2069", Dates.deadline("2026-03-21", fa))
    }

    @Test
    fun `Arabic and the other languages stay Gregorian as before`() {
        for (tag in listOf("ar", "de", "en", "es", "fr", "it", "tr", "zh-CN", "ja", "pt-BR", "pt-PT", "ru", "hi", "id")) {
            val locale = Locale.forLanguageTag(tag)
            // Arabic in Arabic digits; the others as before
            val before = Words.digits(LocalDate.of(2026, 11, 29).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale)), locale)
            assertEquals(tag, before, Dates.show("2026-11-29", locale))
            assertEquals(tag, before, Dates.deadline("2026-11-29", locale))
            assertFalse(tag, Dates.solarHijri(locale))
        }
        assertEquals("29.11.2026", Dates.show("2026-11-29", Locale.GERMANY))
    }

    @Test
    fun `Arabic dates are in Eastern Arabic digits in every calendar`() {
        val ar = Locale.forLanguageTag("ar")
        val shown = listOf(
            Dates.show("2026-11-29", ar), Dates.deadline("2026-11-29", ar),
            Dates.deadline("2026-06-16", ar, CalendarChoice.ISLAMIC), Dates.deadline("2026-11-29", ar, CalendarChoice.PERSIAN),
        )
        for (s in shown) {
            assertTrue(s, s.none { it in '0'..'9' })
            assertTrue(s, s.any { it in '\u0660'..'\u0669' })
        }
        // the letter's own date beside an Islamic one: 16.06.2026
        assertTrue(shown[2], shown[2].endsWith("(\u0661\u0666.\u0660\u0666.\u0662\u0660\u0662\u0666)\u2069"))
        // Persian keeps its own digits, English its Latin ones
        assertTrue(Dates.show("2026-11-29", fa).none { it in '\u0660'..'\u0669' || it in '0'..'9' })
        assertTrue(Dates.show("2026-11-29", Locale.US).none { it in '\u0660'..'\u0669' || it in '\u06F0'..'\u06F9' })
    }

    @Test
    @Config(qualifiers = "ar")
    fun `the widget line in Arabic has Arabic digits in the date and the letter's amount in Latin digits`() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val line = DeadlinesWidget.line(context, Deadline("k", "2026-11-29", sender = "Finanzamt", amount = "12,00 EUR"))
        val date = line.substringBefore("  ")
        assertTrue(line, date.none { it in '0'..'9' } && date.any { it in '\u0660'..'\u0669' })
        // the amount keeps its Latin digits; only its separators follow the app (tablet, 23 Dec: "1,800 CNY" next to "4.200 TRY")
        val amount = line.substringAfterLast('\u060C').trim('\u2068', '\u2069', ' ')
        assertTrue(line, amount.endsWith("\u00A0EUR") && amount.none { it in '\u0660'..'\u0669' } && amount.filter { it in '0'..'9' } == "1200")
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
        assertEquals(persian(8, AZAR, 1405) + " \u2066(" + digits("29.11.2026") + ")\u2069  \u2068Finanzamt\u2069\u060C \u2068" +
            Words.amount("12,00 EUR", fa) + "\u2069", line)
        assertTrue(line, line.substringAfterLast('\u060C').none { it in '\u06F0'..'\u06F9' })
    }

    @Test
    @Config(qualifiers = "de")
    fun `the widget line in German is unchanged`() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val line = DeadlinesWidget.line(context, Deadline("k", "2026-11-29", sender = "Finanzamt"))
        assertEquals("29.11.2026  Finanzamt", line)
        assertTrue(line.none { it in '\u0600'..'\u06FF' })
    }

    @Test
    fun `the choice by language is what the app did before`() {
        for (tag in listOf("fa", "ar", "de", "en")) {
            val l = Locale.forLanguageTag(tag)
            assertEquals(Dates.deadline("2026-11-29", l), Dates.deadline("2026-11-29", l, CalendarChoice.AUTO))
        }
    }

    @Test
    fun `Persian with the Gregorian calendar has Persian digits and no second date`() {
        val shown = Dates.deadline("2026-11-29", fa, CalendarChoice.GREGORY)
        assertTrue(shown, shown.startsWith(digits("29") + " ") && shown.endsWith(" " + digits("2026")))
        assertFalse(shown, shown.contains('(') || shown.contains(AZAR))
    }

    @Test
    fun `Solar Hijri in another language keeps its language and the letter's date`() {
        val en = Dates.deadline("2026-11-29", Locale.UK, CalendarChoice.PERSIAN)
        assertTrue(en, en.contains("Azar") && en.contains("1405") && en.endsWith(" \u2066(29.11.2026)\u2069"))
        val de = Dates.deadline("2026-11-29", Locale.GERMANY, CalendarChoice.PERSIAN)
        assertTrue(de, de.contains("1405") && de.endsWith("(29.11.2026)\u2069"))
    }

    /** Tablet test, 22 Dec 2026: the calendar sample in German said "D\u00e9i" for the tenth month */
    @Test
    fun `the tenth Solar Hijri month is Dey in the languages with Latin letters`() {
        val de = Dates.show(LocalDate.of(2026, 12, 22), Locale.GERMANY, CalendarChoice.PERSIAN)
        assertTrue(de, de.contains("Dey") && !de.contains("D\u00e9i") && de.contains("1405"))
        for (tag in listOf("en", "es", "fr", "it", "tr")) {
            val text = Dates.show(LocalDate.of(2026, 12, 22), Locale.forLanguageTag(tag), CalendarChoice.PERSIAN)
            assertTrue("$tag: $text", text.contains("dey", ignoreCase = true))
        }
    }

    @Test
    fun `Islamic dates are those of Umm al-Qura`() {
        // 16 June 2026 is 1 Muharram 1448
        val en = Dates.deadline("2026-06-16", Locale.UK, CalendarChoice.ISLAMIC)
        assertTrue(en, en.contains("Muharram") && en.contains("1448") && Regex("(^|[^0-9])1([^0-9]|$)").containsMatchIn(en))
        assertTrue(en, en.endsWith("(16.06.2026)\u2069"))
        val p = Dates.show("2026-06-16", fa, CalendarChoice.ISLAMIC)
        assertTrue(p, p.startsWith(digits("1") + " ") && p.endsWith(" " + digits("1448")))
    }

    @Test
    fun `Gregorian in the other languages is as before`() {
        for (tag in listOf("ar", "de", "en", "es", "fr", "it", "tr", "zh-CN", "ja", "pt-BR", "pt-PT", "ru", "hi", "id")) {
            val l = Locale.forLanguageTag(tag)
            assertEquals(tag, Dates.show("2026-11-29", l), Dates.deadline("2026-11-29", l, CalendarChoice.GREGORY))
        }
    }

    @Test
    fun `an unknown saved choice is by language`() {
        assertEquals(CalendarChoice.AUTO, CalendarChoice.of(null))
        assertEquals(CalendarChoice.AUTO, CalendarChoice.of("hebrew"))
        CalendarChoice.entries.forEach { assertEquals(it, CalendarChoice.of(it.id)) }
    }

    @Test
    @Config(qualifiers = "de")
    fun `the widget follows the choice`() {
        val context = ApplicationProvider.getApplicationContext<Context>()
        val d = Deadline("k", "2026-11-29", sender = "Finanzamt")
        AppPrefs(context).calendar = CalendarChoice.PERSIAN
        val line = DeadlinesWidget.line(context, d)
        assertTrue(line, line.contains("1405") && line.contains("(29.11.2026)"))
        AppPrefs(context).calendar = CalendarChoice.AUTO
        assertEquals("29.11.2026  Finanzamt", DeadlinesWidget.line(context, d))
    }

    private companion object {
        const val FARVARDIN = "\u0641\u0631\u0648\u0631\u062F\u06CC\u0646"
        const val AZAR = "\u0622\u0630\u0631"
        const val ESFAND = "\u0627\u0633\u0641\u0646\u062F"
        val MONTHS = listOf(
            FARVARDIN,
            "\u0627\u0631\u062F\u06CC\u0628\u0647\u0634\u062A",
            "\u062E\u0631\u062F\u0627\u062F",
            "\u062A\u06CC\u0631",
            "\u0645\u0631\u062F\u0627\u062F",
            "\u0634\u0647\u0631\u06CC\u0648\u0631",
            "\u0645\u0647\u0631",
            "\u0622\u0628\u0627\u0646",
            AZAR,
            "\u062F\u06CC",
            "\u0628\u0647\u0645\u0646",
            ESFAND,
        )
    }
}
