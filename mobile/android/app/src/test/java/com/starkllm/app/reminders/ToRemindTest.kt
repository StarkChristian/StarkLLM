package com.starkllm.app.reminders

import com.starkllm.app.data.Deadline
import org.junit.Assert.assertEquals
import org.junit.Test

class ToRemindTest {
    private fun d(key: String, state: String, days: Int) = Deadline(key = key, date = "2026-12-14", state = state, days = days)

    @Test
    fun todayComesFirstThenSoonThenRecentOverdueAndOldOverdueIsLeftOut() {
        val open = listOf(
            d("feb", "overdue", -300), d("nov", "overdue", -20), d("last-week", "overdue", -6), d("yesterday", "overdue", -1),
            d("in-2", "soon", 2), d("today", "today", 0), d("in-1", "soon", 1), d("later", "upcoming", 30),
        )
        assertEquals(listOf("today", "in-1", "in-2", "yesterday", "last-week"), toRemind(open).map { it.key })
    }

    // #573: the shade shows the newest notification on top; the one due today was posted first and ended up last
    @Test
    fun theMostPressingIsPostedLastSoItIsOnTopOfTheShade() {
        val pressingFirst = listOf(d("today", "today", 0), d("in-1", "soon", 1), d("yesterday", "overdue", -1))
        val order = postingOrder(pressingFirst)
        assertEquals(listOf("yesterday", "in-1", "today"), order.map { it.first.key })
        assertEquals(listOf(2, 1, 0), order.map { it.second })
    }
}
