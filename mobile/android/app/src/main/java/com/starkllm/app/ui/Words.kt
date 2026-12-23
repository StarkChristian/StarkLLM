package com.starkllm.app.ui

import java.text.NumberFormat
import java.util.Locale

/** Small things of the app's own texts that differ between languages (the iOS app's L.swift) */
object Words {
    private val RTL = setOf("ar", "fa")

    /** between the parts of a list */
    fun comma(locale: Locale): String = when (locale.language) {
        in RTL -> "\u060C "
        "zh", "ja" -> "\u3001"
        else -> ", "
    }

    /** addresses in a text: each left to right by itself, so a list of them keeps its order in Arabic and Persian too */
    fun addresses(list: List<String>, locale: Locale): String =
        if (locale.language !in RTL) list.joinToString(", ")
        else "\u200F" + list.joinToString(comma(locale)) { "\u2066$it\u2069" }

    /** a number of the app's own (a page, a step) in the digits of the language; anything else as it is */
    fun number(text: String, locale: Locale): String =
        text.toLongOrNull()?.let { number(it, locale) } ?: text

    /** a count of the app's own (questions waiting, new letters) in the digits of the language */
    fun number(n: Long, locale: Locale): String =
        digits(NumberFormat.getIntegerInstance(locale).apply { isGroupingUsed = false }.format(n), locale)

    /**
     * A piece of text from a letter (a sender, an amount, a file name) kept as one unit inside a line of another
     * direction: a first-strong isolate (U+2068 .. U+2069), so "Stadtwerke · 52,40 EUR" in a Persian line keeps its order
     * and the full stop or the euro sign stays on its side.
     */
    fun isolate(text: String): String = if (text.isEmpty()) text else "$FSI$text$PDI"

    /**
     * A line made only of what a letter says (sender, amount): the parts joined with a middle dot and nothing isolated, to
     * be shown in its own direction (TextDirection.Content). A German sender makes it a left-to-right line in any
     * interface, an Arabic one a right-to-left line; either way the dot stays between the sender and the amount, also
     * where the line wraps.
     */
    fun letterLine(list: List<String>): String = list.map { it.trim() }.filter { it.isNotEmpty() }.joinToString(" \u00B7 ")

    /** An amount of a letter as it stands there, kept together: "84,90 EUR" never breaks before its currency */
    fun amount(text: String): String = text.trim().replace(' ', '\u00A0')

    /** An amount of a letter in the app's language ("1.800 CNY" in German, "1,800 CNY" in English; Amounts.format), kept together */
    fun amount(text: String, locale: Locale): String = Amounts.format(text, locale) ?: amount(text)

    /**
     * Between the parts of one of the app's own lines ("date · in 3 days", "sender · amount"): a middle dot, and in Persian
     * and Arabic the Arabic comma (U+060C), as in their lists. There a middle dot next to a digit reads as their digit
     * zero (U+06F0, U+0660): "in 4 days" in Persian looked like "0 4 days" (2.8.1).
     */
    fun separator(locale: Locale): String = if (locale.language in RTL) "\u060C " else " \u00B7 "

    /** Parts of one line joined with [separator]; in Persian and Arabic each part is isolated */
    fun parts(list: List<String>, locale: Locale): String =
        list.filter { it.isNotEmpty() }.joinToString(separator(locale)) { if (locale.language in RTL) isolate(it) else it }

    fun rtl(locale: Locale): Boolean = locale.language in RTL

    /**
     * Latin digits (0-9) in the digits of the language: Persian ones (U+06F0..) in Persian, Eastern Arabic ones (U+0660..)
     * in Arabic, whatever Android's own Arabic uses (owner, 8 Dec). Only for the app's own numbers and dates, never for
     * text from a letter (an IBAN, a quoted sentence); an amount the app shows in its lists is formatted from its value
     * (Amounts.format) and gets them too.
     */
    fun digits(text: String, locale: Locale): String {
        val zero = zeroOf(locale) ?: return text
        return buildString(text.length) { text.forEach { c -> append(if (c in '0'..'9') zero + (c - '0') else c) } }
    }

    /** 0.42 as the language writes it ("42%", "42 %"), in the digits of [digits] */
    fun percent(part: Float, locale: Locale): String = digits(java.text.NumberFormat.getPercentInstance(locale).format(part.toDouble()), locale)

    private fun zeroOf(locale: Locale): Char? = when (locale.language) {
        "fa" -> '\u06F0'
        "ar" -> '\u0660'
        else -> null
    }

    const val FSI = "\u2068"
    const val PDI = "\u2069"
}
