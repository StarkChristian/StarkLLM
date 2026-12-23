package com.starkllm.app.reminders

import com.starkllm.app.data.Deadline
import org.junit.Assert.assertEquals
import org.junit.Test

class ToRemindTest {
    private fun d(key: String, state: String, days: Int) = Deadline(key = key, date = java.time.LocalDate.now().plusDays(days.toLong()).toString(), state = state, days = days)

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

    // tablet round 15 Dec 2026: the shade must follow the home card's order, also across the worker's runs
    @Test
    fun theShadeFollowsTheHomeCardOrderUnderTheCapOfFive() {
        val open = listOf(
            d("overdue-4", "overdue", -4), d("in-7", "soon", 7), d("overdue-1", "overdue", -1),
            d("tomorrow", "soon", 1), d("today", "today", 0), d("in-30", "upcoming", 30), d("feb", "overdue", -300),
        )
        val home = com.starkllm.app.data.openDeadlines(open).map { it.key }
        val top = toRemind(open).take(5)
        assertEquals(listOf("today", "tomorrow", "in-7", "overdue-1", "overdue-4"), top.map { it.key })
        assertEquals(home.filter { k -> top.any { it.key == k } }, top.map { it.key })
        // a later run with one new reminder posts the ones still shown again, in the same order; swiped ones stay away
        val shown = setOf("today", "tomorrow", "overdue-1", "overdue-4").map { it.hashCode() }.toSet()
        val post = toPost(top, fresh = setOf("in-7"), shownIds = shown)
        assertEquals(listOf("today", "tomorrow", "in-7", "overdue-1", "overdue-4"), post.map { it.key })
        assertEquals(listOf("overdue-4", "overdue-1", "in-7", "tomorrow", "today"), postingOrder(post).map { it.first.key })
        assertEquals(listOf("today", "in-7"), toPost(top, setOf("in-7"), setOf("today".hashCode())).map { it.key })
        assertEquals(emptyList<Deadline>(), toPost(top, emptySet(), shown))
    }
}
