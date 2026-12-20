package com.starkllm.app.data

import org.junit.Assert.assertEquals
import org.junit.Test

class DeadlinesTest {
    private fun d(key: String, date: String, state: String, days: Int, done: Boolean = false) =
        Deadline(key = key, date = date, state = state, days = days, done = done)

    // #573: the home card and the widget show the first three; they began with overdue lines from February (tablet
    // round, 14 Dec 2026) while the invoice due today was not on the card
    @Test
    fun todayFirstThenThisWeekThenRecentOverdueThenLaterThenOldOverdueAndNothingDone() {
        val list = listOf(
            d("later", "2027-01-15", "upcoming", 32),
            d("done", "2026-12-01", "overdue", -13, done = true),
            d("feb", "2026-02-10", "overdue", -307),
            d("soon2", "2026-12-19", "soon", 5),
            d("nov", "2026-11-20", "overdue", -24),
            d("today", "2026-12-14", "today", 0),
            d("soon1", "2026-12-16", "soon", 2),
            d("last-week", "2026-12-08", "overdue", -6),
            d("yesterday", "2026-12-13", "overdue", -1),
        )
        assertEquals(listOf("today", "soon1", "soon2", "yesterday", "last-week", "later", "nov", "feb"), openDeadlines(list, java.time.LocalDate.of(2026, 12, 14)).map { it.key })
        assertEquals(listOf("today", "soon1", "soon2"), openDeadlines(list, java.time.LocalDate.of(2026, 12, 14)).take(3).map { it.key })
    }

    @Test
    fun theDeadlinesOfThePcAreRead() {
        val text = """{"today":"2026-11-18","deadlines":[{"key":"ws:1:2026-12-15:deadline","keys":["x"],"sources":[],"scope":"ws",
            "document_id":1,"workspace_id":1,"filename":"Stadtwerke-Rechnung.txt","title":null,"sender":"Stadtwerke Aachen GmbH",
            "type":"statement","kind":"deadline","date":"2026-12-15","time":null,"amount":"52,40 EUR","notice":null,
            "text":"Es ergibt sich eine Nachzahlung von 52,40 Euro.","page":1,"line":5,"days":27,"state":"upcoming",
            "reminders":[],"reminder_active":false,"done":false}],"counts":{"overdue":0}}"""
        val parsed = json.decodeFromString(Deadlines.serializer(), text)
        val one = parsed.deadlines.single()
        assertEquals("Stadtwerke Aachen GmbH", one.sender)
        assertEquals("52,40 EUR", one.amount)
        assertEquals(27, one.days)
        assertEquals(1, one.workspaceId)
    }
}
