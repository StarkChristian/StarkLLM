package com.starkllm.app.ui

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** Latin text in a Persian or Arabic interface (#652). Persian and Arabic letters are code points (scripts/check-languages.py). */
class BidiTest {
    private val fsi = "\u2068"
    private val pdi = "\u2069"
    // "salam" in Persian letters, and an Arabic word
    private val persian = "\u0633\u0644\u0627\u0645"
    private val arabic = "\u0645\u0631\u062D\u0628\u0627"

    @Test
    fun theFirstLetterDecides() {
        assertEquals(false, Bidi.firstStrongRtl("Which deadlines are open?"))
        assertEquals(true, Bidi.firstStrongRtl("$persian Windows 11"))
        assertEquals(false, Bidi.firstStrongRtl("07_rechnung_de.txt"))           // digits and signs before the first letter
        assertEquals(false, Bidi.firstStrongRtl("2025: Steuerbescheid $persian"))
        assertEquals(true, Bidi.firstStrongRtl("\u2022 ** $arabic"))
        assertNull(Bidi.firstStrongRtl("1.240,00 \u20AC"))
        assertNull(Bidi.firstStrongRtl(""))
        assertEquals("a CJK letter reads left to right", false, Bidi.firstStrongRtl("\u63A5\u7D9A"))
    }

    @Test
    fun aFileNameAndATitleAreIsolatedInARightToLeftInterface() {
        assertEquals("${fsi}07_rechnung_de.txt$pdi", Bidi.forUi("07_rechnung_de.txt", rtlUi = true))
        assertEquals("${fsi}Which deadlines are open?$pdi", Bidi.forUi("Which deadlines are open?", rtlUi = true))
        // a left-to-right text in a left-to-right interface stays as it is (nothing to reorder)
        assertEquals("Steuerbescheid 2025", Bidi.forUi("Steuerbescheid 2025", rtlUi = false))
        // a Persian title in the German interface is isolated: its question mark stays at its end
        assertEquals("$fsi$persian?$pdi", Bidi.forUi("$persian?", rtlUi = false))
        // nothing to show: nothing added (the "New chat" fallback still applies)
        assertEquals("", Bidi.forUi("", rtlUi = true))
        assertEquals("  ", Bidi.forUi("  ", rtlUi = true))
    }

    @Test
    fun isolatedJoinedQuotedAndPlain() {
        assertEquals("", Bidi.isolated(""))
        assertEquals("${fsi}Topol$pdi \u00B7 ${fsi}12 GB$pdi", Bidi.joined(listOf("Topol", "12 GB")))
        assertEquals("$fsi\u201CCall me Ishmael.\u201D$pdi", Bidi.quoted("Call me Ishmael."))
        assertEquals("$fsi\u00AB$persian\u00BB$pdi", Bidi.quoted(persian))
        assertEquals("07_rechnung_de.txt", Bidi.plain(Bidi.forUi("\u200F07_rechnung_de.txt", rtlUi = true)))
    }

    @Test
    fun eachBlockOfAnAnswerTakesTheDirectionOfItsFirstLetter() {
        val answerRtl = Bidi.answerRtl("Here are the deadlines:\n- Pay the invoice", rtlUi = true)
        assertFalse("an English answer in the Persian interface", answerRtl)
        assertFalse("an English list item", Bidi.blockRtl("Pay the invoice by **20 Nov**", answerRtl))
        assertTrue("a Persian item in it", Bidi.blockRtl("$persian 2025", answerRtl))
        // a block of digits only follows the answer
        assertFalse(Bidi.blockRtl("1.240,00 EUR", answerRtl))
        assertTrue(Bidi.blockRtl("2025", Bidi.answerRtl("$persian\n\n2025", rtlUi = false)))
        // an answer of digits only takes the interface's direction
        assertTrue(Bidi.answerRtl("42", rtlUi = true))
        assertFalse(Bidi.answerRtl("42", rtlUi = false))
    }
}
