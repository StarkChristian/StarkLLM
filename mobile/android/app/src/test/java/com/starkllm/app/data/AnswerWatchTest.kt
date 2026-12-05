package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.ResponseBody.Companion.toResponseBody
import okhttp3.tls.HeldCertificate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test

/**
 * The phone's side of the answer contract (the PC's docs/phone-answer-api.md): the PC finishes every answer; the phone
 * fetches the chat every 2 s while it is being written, stops after 2 minutes without a change, and counts an answer
 * as arrived only when it is complete. The PC here is a fake: a list of chat states and a clock that moves with sleep.
 */
class AnswerWatchTest {
    private fun session(generating: Boolean?, status: String?, text: String, messageStatus: String? = status) = Session(
        chatId = 12,
        messages = listOf(
            SessionMessage(40, "user", "Whom does Effi marry?", status = if (generating == null) null else "complete"),
            SessionMessage(if (messageStatus == "generating") null else 41, "assistant", text, status = messageStatus),
        ),
        generating = generating,
        answerStatus = status,
    )

    private fun writing(text: String) = session(true, "generating", text)

    /** a fake PC: answers the chat states in turn (the last one again and again); the clock moves only with sleep */
    private class FakePc(private val states: List<Session>) {
        var fetches = 0
        var clock = 0L
        val sleeps = mutableListOf<Long>()
        val seen = mutableListOf<String>()

        suspend fun follow(wanted: () -> Boolean = { true }): AnswerEnd = AnswerWatch.follow(
            fetch = { states[minOf(fetches++, states.size - 1)] },
            onUpdate = { seen += it.messages.last().content },
            wanted = wanted,
            now = { clock },
            sleep = { sleeps += it; clock += it },
        )
    }

    @Test
    fun theGrowingAnswerIsFetchedEveryTwoSecondsUntilItIsComplete() = runBlocking {
        val pc = FakePc(listOf(writing("Effi"), writing("Effi marries"), session(false, "complete", "Effi marries Instetten.")))
        assertEquals(AnswerEnd.COMPLETE, pc.follow())
        assertEquals("first the part, then the whole answer", listOf("Effi", "Effi marries", "Effi marries Instetten."), pc.seen)
        assertEquals(listOf(AnswerWatch.POLL_MS, AnswerWatch.POLL_MS), pc.sleeps)
        assertEquals(2_000L, AnswerWatch.POLL_MS)
    }

    @Test
    fun fetchingEndsAfterTwoMinutesWithoutAChange() = runBlocking {
        val pc = FakePc(listOf(writing("Effi")))
        assertEquals(AnswerEnd.GAVE_UP, pc.follow())
        assertEquals(120_000L, pc.clock)
        assertEquals("the first fetch and one every 2 s for 2 minutes", 61, pc.fetches)
    }

    @Test
    fun anAnswerThatKeepsGrowingIsFollowedLongerThanTwoMinutes() = runBlocking {
        val growing = (1..100).map { writing("word ".repeat(it)) } + session(false, "complete", "done")
        val pc = FakePc(growing)
        assertEquals(AnswerEnd.COMPLETE, pc.follow())
        assertTrue(pc.clock > AnswerWatch.QUIET_MS)
    }

    @Test
    fun leavingTheChatEndsFetching() = runBlocking {
        val pc = FakePc(listOf(writing("Effi")))
        var open = 3
        assertEquals(AnswerEnd.LEFT, pc.follow(wanted = { open-- > 0 }))
        assertEquals(4, pc.fetches)
    }

    @Test
    fun stoppedAndFailedAnswersEndSo() = runBlocking {
        assertEquals(AnswerEnd.STOPPED, FakePc(listOf(writing("Effi"), session(false, "stopped", "Effi"))).follow())
        assertEquals(AnswerEnd.ERROR, FakePc(listOf(writing("Effi"), session(false, "error", "Effi"))).follow())
        // the PC was restarted: it knows of no answer; the saved messages are all there is
        assertEquals(AnswerEnd.UNKNOWN, FakePc(listOf(session(false, null, "Effi", messageStatus = "complete"))).follow())
    }

    @Test
    fun aCutOffStreamIsNotAnArrivedAnswer() {
        assertFalse("still being written", AnswerWatch.arrived(writing("Effi")))
        assertFalse("stopped early", AnswerWatch.arrived(session(false, "stopped", "Effi")))
        assertFalse("the model failed", AnswerWatch.arrived(session(false, "error", "Effi")))
        assertFalse("the PC lost it", AnswerWatch.arrived(session(false, null, "Effi", messageStatus = "complete")))
        assertTrue(AnswerWatch.arrived(session(false, "complete", "Effi marries Instetten.")))
    }

    @Test
    fun anOlderPcIsFetchedOnceAndCountsAsBefore() = runBlocking {
        // an older PC sends neither "generating" nor "answer_status" nor a message status
        val old = json.decodeFromString(Session.serializer(),
            """{"chat_id":12,"title":"Effi","messages":[{"id":40,"role":"user","content":"Q"},{"id":41,"role":"assistant","content":"A"}]}""")
        assertNull(old.generating)
        assertTrue(AnswerWatch.oldPc(old))
        assertTrue("the end of the stream counts, as before", AnswerWatch.arrived(old))
        val pc = FakePc(listOf(old))
        assertEquals(AnswerEnd.OLD_PC, pc.follow())
        assertEquals(1, pc.fetches)
        assertEquals(emptyList<Long>(), pc.sleeps)
    }

    @Test
    fun theChatOfTheContractIsRead() {
        val s = json.decodeFromString(Session.serializer(), """
            {"chat_id":12,"title":"Effi","generating":true,"answer_status":"generating","messages":[
              {"id":40,"role":"user","content":"Q","timestamp":"2026-11-30T10:00:00","feedback":null,"sources":null,"status":"complete"},
              {"id":null,"role":"assistant","content":"The answer so f","timestamp":null,"feedback":null,"sources":null,"status":"generating"}]}
        """.trimIndent())
        assertEquals(true, s.generating)
        assertEquals("generating", s.answerStatus)
        assertNull(s.messages.last().id)
        assertEquals("generating", s.messages.last().status)
        assertFalse(AnswerWatch.arrived(s))
    }

    // ---- Stop

    private val requests = mutableListOf<String>()

    private fun api(code: Int, body: String): StarkApi {
        val pc = Interceptor { chain ->
            val r = chain.request()
            requests += "${r.method} ${r.url.encodedPath}"
            Response.Builder().request(r).protocol(Protocol.HTTP_1_1).code(code).message("x")
                .body(body.toResponseBody("application/json".toMediaType())).build()
        }
        val pin = Pinning.fingerprintOf(HeldCertificate.Builder().build().certificate)
        return StarkApi(listOf("10.0.0.1"), 8443, pin, "TOKEN", OkHttpClient.Builder().addInterceptor(pc).build())
    }

    @Test
    fun stopAsksThePcToStop() = runBlocking {
        val r = api(200, """{"stopped":true,"message_id":41,"generating":false,"answer_status":"stopped"}""").stopAnswer(12)
        assertEquals(listOf("POST /api/v1/chat/session/12/stop"), requests)
        assertTrue(r.stopped)
        assertEquals(41, r.messageId)
        assertEquals("stopped", r.answerStatus)
    }

    @Test
    fun stopWithNothingBeingWrittenIsNoError() = runBlocking {
        val r = api(200, """{"stopped":false,"message_id":null,"generating":false,"answer_status":"complete"}""").stopAnswer(12)
        assertFalse(r.stopped)
        assertNull(r.messageId)
    }

    @Test
    fun anOlderPcHasNoStopCall() = runBlocking {
        try {
            api(404, """{"detail":"Not Found"}""").stopAnswer(12)
            fail("an older PC answered the stop call")
        } catch (e: ApiException) {
            // the app then closes the connection, which stops the answer on an older PC
            assertEquals(Problem.SERVER, e.problem)
        }
    }
}
