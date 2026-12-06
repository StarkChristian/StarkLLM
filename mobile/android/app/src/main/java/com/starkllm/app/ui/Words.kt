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
        text.toLongOrNull()?.let { NumberFormat.getIntegerInstance(locale).apply { isGroupingUsed = false }.format(it) } ?: text
}
