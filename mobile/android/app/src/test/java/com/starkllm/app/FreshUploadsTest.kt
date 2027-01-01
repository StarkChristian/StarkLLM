package com.starkllm.app

import com.starkllm.app.data.ChatRequest
import com.starkllm.app.data.json
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

/**
 * Documents attached in a chat's message box go with that chat's next question as fresh_document_ids, and only until
 * its answer has come. Without any, the field is not sent at all: the PC then decides on its own.
 */
class FreshUploadsTest {
    private val question = ChatRequest(workspaceId = 3, chatId = 7, message = "What does the new letter want?")
    private fun body(r: ChatRequest) = json.encodeToString(ChatRequest.serializer(), r)

    @Test
    fun noAttachedDocumentsLeaveTheFieldOut() = runBlocking {
        val fresh = FreshUploads()
        var sent: ChatRequest? = null
        fresh.sendWith(1L, question) { sent = it }
        assertFalse(body(sent!!), "fresh_document_ids" in body(sent!!))
    }

    @Test
    fun attachedDocumentsGoWithTheNextQuestionOfThatChatOnly() = runBlocking {
        val fresh = FreshUploads()
        fresh.add(1L, 41)
        fresh.add(1L, 42)
        fresh.add(2L, 99)
        var sent: ChatRequest? = null
        fresh.sendWith(1L, question) { sent = it }
        assertEquals(listOf(41, 42), sent!!.freshDocumentIds)
        assertTrue(body(sent!!), "\"fresh_document_ids\":[41,42]" in body(sent!!))
        // the other chat keeps its own
        assertEquals(listOf(99), fresh.of(2L))
    }

    @Test
    fun theAnswerEndsThemAndTheNextQuestionGoesWithout() = runBlocking {
        val fresh = FreshUploads()
        fresh.add(1L, 41)
        fresh.sendWith(1L, question) { }
        assertNull(fresh.of(1L))
        var sent: ChatRequest? = null
        fresh.sendWith(1L, question) { sent = it }
        assertNull(sent!!.freshDocumentIds)
    }

    @Test
    fun aFailedQuestionKeepsThemForTheNextOne() = runBlocking {
        val fresh = FreshUploads()
        fresh.add(1L, 41)
        try {
            fresh.sendWith(1L, question) { throw IllegalStateException("no connection") }
            fail("the failure goes on to the caller")
        } catch (e: IllegalStateException) {
            // expected
        }
        assertEquals(listOf(41), fresh.of(1L))
    }

    @Test
    fun aDocumentThatArrivesDuringTheAnswerStaysForTheNextQuestion() = runBlocking {
        val fresh = FreshUploads()
        fresh.add(1L, 41)
        fresh.sendWith(1L, question) { fresh.add(1L, 42) }
        assertEquals(listOf(42), fresh.of(1L))
    }

    @Test
    fun atMostTwentyTheNewestAndEachOnce() {
        val fresh = FreshUploads()
        (1..25).forEach { fresh.add(1L, it) }
        fresh.add(1L, 10)
        val ids = fresh.of(1L)!!
        assertEquals(MAX_FRESH_DOCUMENTS, ids.size)
        assertEquals(10, ids.last())
        assertEquals(ids.size, ids.toSet().size)
        assertFalse(1 in ids)
    }

    @Test
    fun theNamesAreToldForTheMessageBoxAndGoWithTheAnswer() = runBlocking {
        var shown: Map<Long, List<String>> = emptyMap()
        val fresh = FreshUploads { shown = it }
        fresh.add(1L, 10, "Rechnung.pdf")
        fresh.add(1L, 11, "Mahnung.pdf")
        fresh.add(2L, 12, "Vertrag.pdf")
        assertEquals(mapOf(1L to listOf("Rechnung.pdf", "Mahnung.pdf"), 2L to listOf("Vertrag.pdf")), shown)
        fresh.sendWith(1L, question) { }
        assertEquals("chat 1's went with its answer", mapOf(2L to listOf("Vertrag.pdf")), shown)
    }
}
