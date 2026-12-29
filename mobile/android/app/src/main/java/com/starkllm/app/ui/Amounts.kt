package com.starkllm.app.ui

import java.math.BigDecimal
import java.math.RoundingMode
import java.text.NumberFormat
import java.util.Locale

/**
 * An amount the PC read from a letter ("1,800 CNY" from a Chinese letter, "4.200 TRY" from a Turkish one) shown in the
 * app's language: "1.800 CNY" and "4.200 TRY" in German, "1,800 CNY" and "4,200 TRY" in English (tablet, 23 Dec: the
 * deadlines card mixed both ways in one list). The PC sends the number as the letter writes it and its currency code;
 * its value is read with the PC's own rule (dates_service.parse_number), so the app shows the value the PC counts with.
 * The sentence the amount stands in is still shown word for word, so it can be found in the letter.
 */
object Amounts {
    /** currencies with three decimals: "12.500 KWD" is twelve and a half (locale_rules.THREE_DECIMALS) */
    private val THREE_DECIMALS = setOf("KWD", "BHD", "OMR", "JOD", "TND", "LYD")
    private val CODE = Regex("^[A-Z]{3}$")
    private val NUMBER = Regex("^[0-9][0-9.,\\s\u00A0\u202F'\u2019]*(?:[.,][-\u2013\u2014]+)?$")
    private val GAPS = Regex("[\\s\u00A0\u202F'\u2019]")
    private val DASH_CENTS = Regex("[.,][-\u2013\u2014]+$")
    private val PLAIN = Regex("^\\d+(?:\\.\\d+)?$")
    private val CENTS = Regex("[.,]\\d{2}$")

    /** "1.234,56", "1,234.56", "1 234,56", "1'234.50", "412,-" as 1234.56 (dates_service.parse_number); null: unreadable */
    fun value(written: String, code: String?): BigDecimal? {
        if (code in THREE_DECIMALS) return threeDecimals(written)
        var s = written.trim().replace(DASH_CENTS, ",00").replace(GAPS, "")
        if (',' in s && '.' in s) {
            val decimal = if (s.lastIndexOf(',') > s.lastIndexOf('.')) ',' else '.'
            s = s.replace(if (decimal == '.') "," else ".", "").replace(decimal, '.')
        } else if (',' in s || '.' in s) {
            val parts = s.split(if (',' in s) ',' else '.')
            // 1.234 / 1,234,567: thousands; 12,5 / 84,90: decimals
            s = if (parts.size > 2 || (parts.last().length == 3 && parts[0] !in setOf("0", "00"))) parts.joinToString("") else parts.joinToString(".")
        }
        return if (PLAIN.matches(s)) BigDecimal(s).setScale(2, RoundingMode.HALF_EVEN) else null
    }

    /** the PC's _three_decimals: "12.500" is 12.500; "12,500" says nothing (null) */
    private fun threeDecimals(written: String): BigDecimal? {
        var s = written.trim().replace(DASH_CENTS, "").replace(GAPS, "")
        val seps = s.filter { it == '.' || it == ',' }
        if (seps.toSet().size == 2) {
            val decimal = seps.last()
            s = s.replace(if (decimal == '.') "," else ".", "").replace(decimal, '.')
        } else if (seps.length > 1) {
            s = s.replace(",", "").replace(".", "")
        } else if (seps.isNotEmpty()) {
            val (whole, part) = s.split('.', ',')
            if (part.length == 3 && seps[0] == ',' && whole.length <= 3 && whole.trim('0').isNotEmpty()) return null
            s = "$whole.$part"
        }
        return if (PLAIN.matches(s)) BigDecimal(s).setScale(3, RoundingMode.HALF_EVEN) else null
    }

    /**
     * "1,800 CNY" in [locale]: grouping and decimal sign of its language (not its region), cents only when the letter writes them, the
     * currency code kept. The digits stay Latin in every language, Persian and Arabic too: an amount is text from a
     * letter (Words.digits), only its separators follow the app. null when the text is not "number CODE" or the number
     * cannot be read: then it is shown as written.
     */
    fun format(text: String, locale: Locale): String? {
        val t = text.trim()
        val cut = t.indexOfLast { it == ' ' || it == '\u00A0' || it == '\u202F' }
        if (cut <= 0) return null
        val number = t.substring(0, cut).trim()
        val code = t.substring(cut + 1)
        if (!CODE.matches(code) || !NUMBER.matches(number)) return null
        val v = value(number, code) ?: return null
        val three = code in THREE_DECIMALS
        val fraction = when {
            v.stripTrailingZeros().scale() > 0 -> if (three) 3 else 2
            !three && CENTS.containsMatchIn(number) -> 2 // "100,00 EUR" keeps its cents
            else -> 0
        }
        // only the language counts, as on iOS and the PC, never the region of the phone: German with the region USA or
        // Switzerland is still "1.800" (a "1,800" reads as 1.8 in German)
        val latn = runCatching { Locale.Builder().setLanguage(locale.language).setScript(locale.script).setUnicodeLocaleKeyword("nu", "latn").build() }
            .getOrDefault(Locale.forLanguageTag(locale.language))
        val nf = NumberFormat.getNumberInstance(latn).apply {
            minimumFractionDigits = fraction
            maximumFractionDigits = fraction
            isGroupingUsed = true
        }
        return latin(nf.format(v)) + "\u00A0" + code
    }

    /** Persian (U+06F0..) and Eastern Arabic (U+0660..) digits as Latin ones, where a platform ignores "nu-latn" */
    private fun latin(text: String): String = buildString(text.length) {
        text.forEach { c ->
            append(when (c) { in '\u06F0'..'\u06F9' -> '0' + (c - '\u06F0'); in '\u0660'..'\u0669' -> '0' + (c - '\u0660'); else -> c })
        }
    }
}
