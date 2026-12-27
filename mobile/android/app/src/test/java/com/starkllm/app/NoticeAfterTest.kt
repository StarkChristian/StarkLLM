package com.starkllm.app

import com.starkllm.app.data.Problem
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** The notice that the phone was removed on a PC stays until the user dismisses it (Line T, 26 Dec 2026) */
class NoticeAfterTest {
    private val removed = Notice(Problem.UNPAIRED)
    private val unreachable = Notice(Problem.UNREACHABLE)

    @Test
    fun theRemovedNoticeIsKept() {
        val s = UiState(notice = removed)
        assertEquals(removed, s.noticeAfter(unreachable))
        assertEquals("a load that starts does not clear it", removed, s.noticeAfter(null))
    }

    @Test
    fun anyOtherNoticeIsReplacedAsBefore() {
        assertEquals(unreachable, UiState(notice = Notice(Problem.NO_ANSWER)).noticeAfter(unreachable))
        assertNull(UiState(notice = unreachable).noticeAfter(null))
        assertEquals(removed, UiState().noticeAfter(removed))
    }
}
