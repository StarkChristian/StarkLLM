package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.math.BigDecimal
import java.util.Locale

/** Amounts of letters in the app's language. Persian signs are code points (scripts/check-languages.py). */
class AmountsTest {
    private val nb = "\u00A0"

    @Test
    fun `a Chinese and a Turkish amount look alike in one German list (tablet, 23 Dec)`() {
        assertEquals("1.800${nb}CNY", Words.amount("1,800 CNY", Locale.GERMAN))
        assertEquals("4.200${nb}TRY", Words.amount("4.200 TRY", Locale.GERMAN))
        assertEquals("1,800${nb}CNY", Words.amount("1,800 CNY", Locale.UK))
        assertEquals("4,200${nb}TRY", Words.amount("4.200 TRY", Locale.UK))
    }

    @Test
    fun `cents only when the letter writes them, the decimal sign of the language`() {
        assertEquals("52,40${nb}EUR", Words.amount("52,40 EUR", Locale.GERMAN))
        assertEquals("52.40${nb}EUR", Words.amount("52,40 EUR", Locale.UK))
        assertEquals("1,234,567.89${nb}EUR", Words.amount("1.234.567,89 EUR", Locale.UK))
        assertEquals("1.234,56${nb}EUR", Words.amount("1 234,56 EUR", Locale.GERMAN))
        assertEquals("1.234,50${nb}CHF", Words.amount("1'234.50 CHF", Locale.GERMAN))
        assertEquals("100.00${nb}EUR", Words.amount("100,00 EUR", Locale.UK))
        assertEquals("412${nb}EUR", Words.amount("412,- EUR", Locale.GERMAN))
        assertEquals("63,40${nb}GBP", Words.amount("63.40 GBP", Locale.GERMAN))
    }

    @Test
    fun `the region of the phone changes no amount, only the language counts (as on iOS)`() {
        for (tag in listOf("de-US", "de-GB", "de-CH", "de-AT", "de-DE-u-rg-uszzzz", "de")) {
            val german = Locale.forLanguageTag(tag)
            assertEquals(tag, "1.800${nb}CNY", Words.amount("1,800 CNY", german))
            assertEquals(tag, "1.234,56${nb}USD", Words.amount("1,234.56 USD", german))
        }
        val englishInGermany = Locale.forLanguageTag("en-DE")
        assertEquals("4,200${nb}TRY", Words.amount("4.200 TRY", englishInGermany))
        assertEquals("1,234.56${nb}EUR", Words.amount("1.234,56 EUR", englishInGermany))
    }

    @Test
    fun `three decimal currencies keep their rule and an unclear one stays as written`() {
        assertEquals("12.500${nb}KWD", Words.amount("12.500 KWD", Locale.UK))
        assertEquals("12,500${nb}KWD", Words.amount("12,500 KWD", Locale.UK))
        assertNull(Amounts.format("12,500 KWD", Locale.UK))
    }

    @Test
    fun `in Persian and Arabic the amount keeps Latin digits, as text from a letter`() {
        for (tag in listOf("fa", "ar")) {
            val shown = Words.amount("1,800 CNY", Locale.forLanguageTag(tag))
            assertTrue(shown, shown.none { it in '\u06F0'..'\u06F9' || it in '\u0660'..'\u0669' })
            assertEquals(shown, "1800", shown.filter { it in '0'..'9' })
            assertTrue(shown, shown.endsWith("${nb}CNY"))
        }
    }

    @Test
    fun `text that is no number with a code is shown as written`() {
        assertEquals("142,37$nb\u20AC", Words.amount("142,37 \u20AC", Locale.UK))
        assertEquals("12,00", Words.amount("12,00", Locale.UK))
        assertEquals("ca.${nb}EUR", Words.amount("ca. EUR", Locale.UK))
    }

    @Test
    fun `the value is the PC's (dates_service parse_number)`() {
        assertEquals(BigDecimal("1800.00"), Amounts.value("1,800", "CNY"))
        assertEquals(BigDecimal("12.50"), Amounts.value("12,5", "EUR"))
        assertEquals(BigDecimal("0.50"), Amounts.value("0,500", "EUR"))
        assertEquals(BigDecimal("1234567.00"), Amounts.value("1,234,567", "USD"))
        assertEquals(BigDecimal("1250.500"), Amounts.value("1,250.500", "KWD"))
    }
}
