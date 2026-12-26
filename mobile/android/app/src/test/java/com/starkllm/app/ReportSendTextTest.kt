package com.starkllm.app

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/** What a report sent to StarkLLM would carry: only the reason, the note, the answer and the app's version */
class ReportSendTextTest {
    @Test
    fun theTextHasOnlyTheListedParts() {
        assertEquals("reason: wrong\nnote: It is the 4th\nanswer: Due on 3 January.\napp: StarkLLM for Android 0.4.0",
            AnswerReports.sendText("Due on 3 January.", "wrong", "  It is the 4th ", "0.4.0"))
        assertEquals("reason: other\nanswer: Hi\napp: StarkLLM for Android 0.4.0", AnswerReports.sendText("Hi", "other", "   ", "0.4.0"))
    }

    @Test
    fun aLongAnswerIsCutAtAWholeCharacter() {
        val long = "a".repeat(AnswerReports.ANSWER_MAX - 1) + "\uD83D\uDE00" + "tail"
        val text = AnswerReports.sendText(long, "wrong", "", "1")
        val answer = text.substringAfter("answer: ").substringBefore("\napp:")
        assertEquals(AnswerReports.ANSWER_MAX - 1, answer.length)
        assertFalse(answer.last().isHighSurrogate())
        assertTrue(text.endsWith("app: StarkLLM for Android 1"))
    }
}
