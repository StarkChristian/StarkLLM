package com.starkllm.app.ui

import android.icu.text.SimpleDateFormat
import android.icu.util.GregorianCalendar
import android.icu.util.TimeZone
import android.icu.util.ULocale
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/**
 * Every date the app shows goes through here. The data stays ISO and Gregorian ("2026-11-29": what the PC sends, what
 * the calendar insert and the PC get back); only the text on the screens and in the widgets changes.
 *
 * - Persian interface (fa): the Solar Hijri calendar with Persian digits and the Persian month names (Farvardin to
 *   Esfand), "8 Azar 1405" in Persian script. ICU's Persian calendar (android.icu, API 24+; the app's minSdk is 29,
 *   so no fallback is needed).
 * - Every other language, Arabic included: the locale's medium Gregorian date, as before.
 *
 * A deadline was read from a letter with a Gregorian date: in the Persian interface that date stays visible next to the
 * Solar Hijri one, "8 Azar 1405 (29.11.2026)", so the user can find it in the letter.
 */
object Dates {
    /** The Persian interface counts in the Solar Hijri calendar; Arabic and the rest stay Gregorian */
    fun solarHijri(locale: Locale): Boolean = locale.language == "fa"

    /** "2026-11-29" as the screen shows it; an unreadable date is shown as the PC sent it */
    fun show(iso: String, locale: Locale = Locale.getDefault()): String =
        parse(iso)?.let { show(it, locale) } ?: iso

    fun show(day: LocalDate, locale: Locale = Locale.getDefault()): String =
        if (solarHijri(locale)) persian(day) else day.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale))

    /**
     * The date of a deadline from a letter: as [show], and in the Persian interface also the letter's own Gregorian
     * date in brackets, kept left to right inside the right-to-left line (a Unicode isolate) so it reads "29.11.2026".
     */
    fun deadline(iso: String, locale: Locale = Locale.getDefault()): String {
        val day = parse(iso) ?: return iso
        if (!solarHijri(locale)) return show(day, locale)
        return "${persian(day)} $LRI(${original(day)})$PDI"
    }

    /** "29.11.2026": the Gregorian date with Latin digits, as it is printed on the (German) letters */
    fun original(day: LocalDate): String = String.format(Locale.ROOT, "%02d.%02d.%04d", day.dayOfMonth, day.monthValue, day.year)

    /** Solar Hijri with Persian digits: day, month name, year (ICU, the fa locale with the Persian calendar) */
    fun persian(day: LocalDate): String {
        val format = SimpleDateFormat("d MMMM y", PERSIAN)
        format.timeZone = TimeZone.GMT_ZONE
        val gregorian = GregorianCalendar(TimeZone.GMT_ZONE).apply {
            clear()
            set(day.year, day.monthValue - 1, day.dayOfMonth)
        }
        return format.format(gregorian.time)
    }

    private fun parse(iso: String): LocalDate? = runCatching { LocalDate.parse(iso.trim()) }.getOrNull()

    private val PERSIAN = ULocale("fa_IR@calendar=persian")

    /** left-to-right isolate and its end (U+2066, U+2069) */
    const val LRI = "\u2066"
    const val PDI = "\u2069"
}
