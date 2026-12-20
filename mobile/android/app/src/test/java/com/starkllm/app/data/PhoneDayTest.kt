package com.starkllm.app.data

import com.starkllm.app.R
import com.starkllm.app.ui.greetingFor
import org.junit.Assert.assertEquals
import org.junit.Test
import java.time.Clock
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZoneOffset

/** One "today" on the phone (#668): the Today header (date, greeting) and the deadlines' states count from the same clock */
class PhoneDayTest {
    private val day = LocalDate.of(2026, 12, 16)
    private fun due(date: String, state: String = "upcoming") = Deadline("k", date, state = state)

    @Test
    fun theStatesAreThePcsRules() {
        // deadlines_service.py _state: overdue < 0, today 0, soon up to 7 days, then upcoming
        assertEquals(listOf("overdue", "today", "soon", "soon", "upcoming"), listOf(-1, 0, 1, 7, 8).map(::stateOf))
    }

    @Test
    fun aDeadlineIsCountedFromItsDateOnThePhonesDay() {
        assertEquals("today", due("2026-12-16").onDay(day).state)
        assertEquals(1, due("2026-12-17").onDay(day).days)
        assertEquals("soon", due("2026-12-17").onDay(day).state)
        assertEquals("upcoming", due("2026-12-24").onDay(day).state)
        assertEquals(-2, due("2026-12-14").onDay(day).days)
        assertEquals("overdue", due("2026-12-14").onDay(day).state)
    }

    @Test
    fun aDateThePhoneCannotReadKeepsWhatThePcSaid() {
        val odd = Deadline("k", "bald", days = 3, state = "soon")
        assertEquals(odd, odd.onDay(day))
    }

    @Test
    fun aDeadlineKeptFromYesterdayIsNotDueTodayAnyMore() {
        val kept = due("2026-12-15", state = "today")
        assertEquals("overdue", onDay(listOf(kept), day).single().state)
    }

    @Test
    fun nearMidnightTheHeaderAndTheDeadlinesAgree() {
        // the tablet round of 16 Dec 2026: 23:30 UTC is already 16 Dec in Berlin
        val instant = Instant.parse("2026-12-15T23:30:00Z")
        val utc = Clock.fixed(instant, ZoneOffset.UTC)
        assertEquals(LocalDate.of(2026, 12, 15), phoneToday(utc))
        assertEquals(R.string.greeting_evening, greetingFor(phoneNow(utc).hour))
        // a deadline on 16 Dec is tomorrow on this phone, not "due today" under a header that says 15 Dec
        assertEquals("soon", due("2026-12-16").onDay(phoneToday(utc)).state)
        val berlin = Clock.fixed(instant, ZoneId.of("Europe/Berlin"))
        assertEquals(LocalDate.of(2026, 12, 16), phoneToday(berlin))
        assertEquals("today", due("2026-12-16").onDay(phoneToday(berlin)).state)
    }

    @Test
    fun theGreetingFollowsTheHour() {
        assertEquals(R.string.greeting_evening, greetingFor(4))
        assertEquals(R.string.greeting_morning, greetingFor(5))
        assertEquals(R.string.greeting_morning, greetingFor(10))
        assertEquals(R.string.greeting_day, greetingFor(11))
        assertEquals(R.string.greeting_day, greetingFor(17))
        assertEquals(R.string.greeting_evening, greetingFor(18))
    }
}
