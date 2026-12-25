package com.starkllm.app.ui

import android.icu.text.DateFormat
import android.icu.text.SimpleDateFormat
import android.icu.util.GregorianCalendar
import android.icu.util.TimeZone
import android.icu.util.ULocale
import com.starkllm.app.data.CalendarChoice
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale

/**
 * Every date the app shows goes through here. The data stays ISO and Gregorian ("2026-11-29": what the PC sends, what
 * the calendar insert and the PC get back); only the text on the screens and in the widgets changes. The digits and the
 * month names are the language's, the calendar is the user's choice ([CalendarChoice], Settings).
 *
 * - By language (the default): Persian (fa) is Solar Hijri with Persian digits and the Persian month names (Farvardin to
 *   Esfand), "8 Azar 1405" in Persian script; every other language, Arabic included, is Gregorian, the locale's medium date.
 *   Arabic writes its dates in Eastern Arabic digits (U+0660..), Persian in Persian ones ([Words.digits]).
 * - Solar Hijri and Islamic (Umm al-Qura) come from ICU (android.icu, API 24+; the app's minSdk is 29, so no fallback is
 *   needed).
 *
 * A deadline was read from a letter with a Gregorian date: in another calendar that date stays visible next to it,
 * "8 Azar 1405 (29.11.2026)", so the user can find it in the letter.
 */
object Dates {
    /** Are dates written in the Solar Hijri calendar? */
    fun solarHijri(locale: Locale, choice: CalendarChoice = CalendarChoice.AUTO): Boolean = choice.of(locale) == CalendarChoice.PERSIAN

    /** "2026-11-29" as the screen shows it; an unreadable date is shown as the PC sent it */
    fun show(iso: String, locale: Locale = Locale.getDefault(), choice: CalendarChoice = CalendarChoice.AUTO): String =
        parse(iso)?.let { show(it, locale, choice) } ?: iso

    fun show(day: LocalDate, locale: Locale = Locale.getDefault(), choice: CalendarChoice = CalendarChoice.AUTO): String {
        val calendar = choice.of(locale)
        val persian = locale.language == "fa"
        return when {
            // the digits of the language (java.time writes Latin ones), as in the app's other numbers
            calendar == CalendarChoice.GREGORY && !persian -> Words.digits(day.format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withLocale(locale)), locale)
            // Persian with the Gregorian calendar: Persian digits and month names, as in its other dates
            persian -> icu(day, SimpleDateFormat("d MMMM y", withCalendar(if (calendar == CalendarChoice.PERSIAN) IRAN else ULocale.forLocale(locale), calendar)))
            // Arabic with Islamic or Solar Hijri dates: ICU may write Latin digits, the app writes Eastern Arabic ones
            else -> Words.digits(monthAsWritten(icu(day, DateFormat.getDateInstance(DateFormat.LONG, withCalendar(ULocale.forLocale(locale), calendar))), locale, calendar), locale)
        }
    }

    /**
     * A Solar Hijri month the phone's own list spells in a way nobody writes it in the language: German gets "D\u00e9i"
     * for the tenth month (tablet test, 22 Dec 2026), which is written "Dey" there as in the other languages.
     */
    private fun monthAsWritten(date: String, locale: Locale, calendar: CalendarChoice): String =
        if (calendar != CalendarChoice.PERSIAN) date
        else SOLAR_HIJRI_MONTHS[locale.language].orEmpty().entries.fold(date) { text, (phone, written) -> text.replace(phone, written) }

    private val SOLAR_HIJRI_MONTHS = mapOf("de" to mapOf("D\u00e9i" to "Dey"))

    /**
     * The date of a deadline from a letter: as [show], and in a calendar that is not Gregorian also the letter's own
     * Gregorian date in brackets, kept left to right (a Unicode isolate) so it reads "29.11.2026" in a right-to-left line.
     */
    fun deadline(iso: String, locale: Locale = Locale.getDefault(), choice: CalendarChoice = CalendarChoice.AUTO): String {
        val day = parse(iso) ?: return iso
        if (choice.of(locale) == CalendarChoice.GREGORY) return show(day, locale, choice)
        return "${show(day, locale, choice)} $LRI(${original(day, locale)})$PDI"
    }

    /**
     * "29.11.2026": the Gregorian date as it is printed on the letters, in the digits of the language (Persian gets its
     * own, like the rest of the line), kept left to right by the caller
     */
    fun original(day: LocalDate, locale: Locale = Locale.ROOT): String =
        Words.digits(String.format(Locale.ROOT, "%02d.%02d.%04d", day.dayOfMonth, day.monthValue, day.year), locale)

    private fun icu(day: LocalDate, format: DateFormat): String {
        format.timeZone = TimeZone.GMT_ZONE
        val gregorian = GregorianCalendar(TimeZone.GMT_ZONE).apply {
            clear()
            set(day.year, day.monthValue - 1, day.dayOfMonth)
        }
        return format.format(gregorian.time)
    }

    private fun withCalendar(locale: ULocale, calendar: CalendarChoice): ULocale =
        locale.setKeywordValue("calendar", if (calendar == CalendarChoice.GREGORY) "gregorian" else calendar.id)

    private fun parse(iso: String): LocalDate? = runCatching { LocalDate.parse(iso.trim()) }.getOrNull()

    private val IRAN = ULocale("fa_IR")

    /** left-to-right isolate and its end (U+2066, U+2069) */
    const val LRI = "\u2066"
    const val PDI = "\u2069"
}
