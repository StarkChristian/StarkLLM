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
    fun theQuestionGoesOnlyWhenGiven() {
        assertEquals("reason: wrong\nquestion: When is it due?\nanswer: On 3 January.\napp: StarkLLM for Android 0.4.0",
            AnswerReports.sendText("On 3 January.", "wrong", "", "0.4.0", question = " When is it due? "))
        assertFalse(AnswerReports.sendText("On 3 January.", "wrong", "", "0.4.0").contains("question"))
    }

    @Test
    fun theContactAddressIsPlainAscii() {
        assertEquals("info@starkllm.com", com.starkllm.app.ui.CONTACT_ADDRESS)
        assertTrue(com.starkllm.app.ui.CONTACT_ADDRESS.all { it.code in 0x21..0x7e })
    }

    @Test
    fun aLongAnswerIsCutAtAWholeCharacter() {
        val long = "a".repeat(AnswerReports.ANSWER_MAX - 1) + "\uD83D\uDE00" + "tail"
        val text = AnswerReports.sendText(long, "wrong", "", "1")
        val answer = text.substringAfter("answer: ").substringBefore("\napp:")
        // 8000 code points: the emoji counts as one and stays whole
        assertEquals(AnswerReports.ANSWER_MAX, answer.codePointCount(0, answer.length))
        assertTrue(answer.endsWith("\uD83D\uDE00"))
        assertFalse(answer.last().isHighSurrogate())
        assertTrue(text.endsWith("app: StarkLLM for Android 1"))
    }

    @Test
    fun aLongQuestionIsCutAtAWholeCharacterToo() {
        val long = "q".repeat(AnswerReports.ANSWER_MAX - 1) + "\uD83D\uDE00" + "tail"
        val text = AnswerReports.sendText("a", "wrong", "", "1", long)
        val question = text.substringAfter("question: ").substringBefore("\nanswer:")
        assertEquals(AnswerReports.ANSWER_MAX, question.codePointCount(0, question.length))
        assertTrue(question.endsWith("\uD83D\uDE00"))
    }

    @Test
    fun aLongNoteIsCutAt500CodePointsInTheSentText() {
        val text = AnswerReports.sendText("a", "wrong", "\uD83D\uDE00".repeat(600), "1")
        val note = text.substringAfter("note: ").substringBefore("\nanswer:")
        assertEquals(AnswerReports.NOTE_MAX, note.codePointCount(0, note.length))
        assertFalse(note.last().isHighSurrogate())
    }
}
