package com.starkllm.app.data

import java.util.Locale

/** The calendar of the dates the app writes, as on the PC (frontend/src/i18n/locales.js): the same four values */
enum class CalendarChoice(val id: String) {
    /** by language: Persian is Solar Hijri, every other language (Arabic included) Gregorian */
    AUTO("auto"),
    GREGORY("gregory"),
    PERSIAN("persian"),
    ISLAMIC("islamic-umalqura");

    /** never AUTO */
    fun of(locale: Locale): CalendarChoice = if (this != AUTO) this else if (locale.language == "fa") PERSIAN else GREGORY

    companion object {
        /** for the PC's answers (only "gregory" makes a difference there); not sent for AUTO */
        const val HEADER = "X-StarkLLM-Calendar"

        fun of(id: String?): CalendarChoice = entries.firstOrNull { it.id == id } ?: AUTO
    }
}
