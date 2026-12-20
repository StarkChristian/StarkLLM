package com.starkllm.app

import com.starkllm.app.data.Deadline
import com.starkllm.app.data.onDay
import com.starkllm.app.data.openDeadlines
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

/** Days left are counted on the phone from the deadline's date, never taken from the number the PC once sent */
class DaysLeftTest {
    private val day = LocalDate.of(2026, 12, 20)
    private fun due(date: String, days: Int = 99, state: String = "upcoming") = Deadline("k$date", date, days = days, state = state)

    @Test
    fun aStoredOldNumberIsNotShown() {
        // the PC said "3 days" yesterday; the date is two days away today
        val shown = openDeadlines(listOf(due("2026-12-22", days = 3, state = "soon")), day).single()
        assertEquals(2, shown.days)
        assertEquals("soon", shown.state)
    }

    @Test
    fun theOrderFollowsTheDatesNotTheStoredNumbers() {
        val list = listOf(due("2026-12-25", days = 1, state = "soon"), due("2026-12-21", days = 9, state = "upcoming"))
        assertEquals(listOf("2026-12-21", "2026-12-25"), openDeadlines(list, day).map { it.date })
    }

    @Test
    fun overdueAndToday() {
        val shown = openDeadlines(listOf(due("2026-12-19", 0, "today"), due("2026-12-20", 5, "upcoming")), day)
        assertEquals(listOf("today", "overdue"), shown.map { it.state })
        assertEquals(-1, shown.last().days)
    }

    @Test
    fun acrossMidnightTheNumberDropsByOne() {
        val d = due("2026-12-23")
        assertEquals(3, d.onDay(day).days)
        assertEquals(2, d.onDay(day.plusDays(1)).days)
        assertEquals(0, d.onDay(day.plusDays(3)).days)
        assertEquals("overdue", d.onDay(day.plusDays(4)).state)
    }

    @Test
    fun theAppOpenOverMidnightCountsAgain() {
        val s = UiState(deadlines = listOf(due("2026-12-21").onDay(day)))
        assertEquals("soon", s.deadlines!!.single().state)
        val next = s.onToday(day.plusDays(1))
        assertEquals("today", next.deadlines!!.single().state)
        assertEquals("overdue", next.onToday(day.plusDays(2)).deadlines!!.single().state)
    }

    @Test
    fun summerTimeChangeDoesNotMoveTheDay() {
        // Berlin: 29 Mar 2026 has 23 hours, 25 Oct 2026 has 25 hours; days are counted between dates
        assertEquals(1, due("2026-03-29").onDay(LocalDate.of(2026, 3, 28)).days)
        assertEquals(1, due("2026-10-26").onDay(LocalDate.of(2026, 10, 25)).days)
        val berlin = ZoneId.of("Europe/Berlin")
        val shortDay = ZonedDateTime.of(2026, 3, 29, 0, 30, 0, 0, berlin)
        assertEquals(22L * 3_600_000 + 30 * 60_000 + 1_000, untilNextDay(shortDay))
        val longDay = ZonedDateTime.of(2026, 10, 25, 0, 30, 0, 0, berlin)
        assertEquals(24L * 3_600_000 + 30 * 60_000 + 1_000, untilNextDay(longDay))
    }

    @Test
    fun anUnreadableDateKeepsThePcsNumber() {
        val odd = Deadline("k", "soon", days = 4, state = "soon")
        assertEquals(4, openDeadlines(listOf(odd), day).single().days)
    }

    @Test
    fun aListThatCouldNotBeReadStaysAndIsMarkedOld() {
        val had = UiState(deadlines = listOf(due("2026-12-22").onDay(day)), deadlinesKept = false)
        val failed = had.withDashboard(null, null, null)
        assertTrue(failed.deadlinesKept)
        assertEquals(had.deadlines, failed.deadlines)
        val read = failed.withDashboard(null, null, listOf(due("2026-12-22")))
        assertFalse(read.deadlinesKept)
        assertFalse(UiState().withDashboard(null, null, null).deadlinesKept)
    }
}
