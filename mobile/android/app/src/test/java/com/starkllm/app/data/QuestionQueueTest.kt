package com.starkllm.app.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import org.junit.Test
import java.util.Base64

class QuestionQueueTest {
    /** stands in for the Android Keystore: "encrypts" by reversing and base64 */
    private class FakeBox : Box {
        var destroyed = false
        override fun seal(plain: String) = Base64.getEncoder().encodeToString(plain.reversed().toByteArray()) to "iv"
        override fun open(cipherText: String, iv: String): String {
            check(!destroyed)
            return String(Base64.getDecoder().decode(cipherText)).reversed()
        }
        override fun destroy() { destroyed = true }
    }

    private var stored: String? = null
    private val box = FakeBox()
    private val queue = QuestionQueue(read = { stored }, write = { stored = it; true }, box = box)

    private fun q(id: String, pc: String = "pc1", chat: Int? = null) = QuestionQueue.run {
        QueuedQuestion(id, pc, workspaceId = 1, workspaceName = "Briefe", chatId = chat, text = "Frage $id")
    }

    @Test
    fun questionsAreKeptSealedAndInOrder() {
        queue.add(q("a"))
        queue.add(q("b"))
        assertEquals(listOf("a", "b"), queue.all().map { it.id })
        assertFalse("the question is not stored in clear text", stored!!.contains("Frage a"))
    }

    @Test
    fun cancelFailAndUnpair() {
        queue.add(q("a"))
        queue.add(q("b", pc = "pc2"))
        queue.add(q("c"))
        queue.remove("a")
        queue.markFailed("c")
        assertEquals(listOf("c"), queue.forPc("pc1").map { it.id })
        assertTrue(queue.forPc("pc1").single().failed)
        queue.removePc("pc2")
        queue.remove("c")
        assertNull("an empty queue leaves nothing behind", stored)
    }

    /** what the app does whenever the PC can be reached: send every question that is to be sent, one after the other */
    private fun flush(attempt: (QueuedQuestion) -> QuestionQueue.Outcome): List<String> {
        val tried = mutableListOf<String>()
        runBlocking {
            for (q in queue.toSend("pc1")) queue.send(q) { tried += it.id; attempt(it) }
        }
        return tried
    }

    @Test
    fun aQuestionSentThenBrokenOffIsFailedAndNotRetried() {
        queue.add(q("a"))
        assertEquals(listOf("a"), flush { QuestionQueue.Outcome.INTERRUPTED })
        val a = queue.forPc("pc1").single()
        assertTrue(a.failed)
        assertTrue("the PC may have it", a.interrupted)
        assertFalse(a.sending)
        assertEquals("never sent again on its own", emptyList<String>(), flush { QuestionQueue.Outcome.ANSWERED })
        assertEquals(1, queue.forPc("pc1").size)
    }

    @Test
    fun aQuestionTheAppEndedWhileSendingIsFailedOnTheNextStart() {
        queue.add(q("a"))
        queue.add(q("b"))
        // the app ends while "a" is on its way: the coroutine is cancelled in the middle of the request
        runBlocking {
            val job = launch(start = CoroutineStart.UNDISPATCHED) { queue.send(queue.toSend("pc1").first()) { awaitCancellation() } }
            job.cancelAndJoin()
        }
        assertTrue(queue.forPc("pc1").first { it.id == "a" }.sending)
        // the next start
        val next = QuestionQueue(read = { stored }, write = { stored = it; true }, box = box)
        next.failInterrupted()
        val a = next.forPc("pc1").first { it.id == "a" }
        assertTrue(a.failed && a.interrupted && !a.sending)
        assertEquals("only the one that never started is sent", listOf("b"), next.toSend("pc1").map { it.id })
    }

    @Test
    fun aQuestionNotSentYetIsStillRetriedOnItsOwn() {
        queue.add(q("a"))
        assertEquals(listOf("a"), flush { QuestionQueue.Outcome.NOT_SENT })
        assertFalse(queue.forPc("pc1").single().let { it.failed || it.sending })
        assertEquals("tried again when the PC can be reached", listOf("a"), flush { QuestionQueue.Outcome.ANSWERED })
        assertEquals(emptyList<QueuedQuestion>(), queue.all())
    }

    @Test
    fun sendAgainByHandSendsItOnce() {
        queue.add(q("a"))
        flush { QuestionQueue.Outcome.INTERRUPTED }
        queue.sendAgain("a")
        var sends = 0
        // the app may try to send at several moments (a refresh, the half-minute check): the question goes out once
        flush { sends++; QuestionQueue.Outcome.ANSWERED }
        flush { sends++; QuestionQueue.Outcome.ANSWERED }
        assertEquals(1, sends)
        assertEquals(emptyList<QueuedQuestion>(), queue.all())
    }

    @Test
    fun aQuestionBeingSentIsNotPickedUpASecondTime() {
        queue.add(q("a"))
        runBlocking {
            queue.send(queue.toSend("pc1").single()) {
                assertEquals("a second flush meanwhile finds nothing to send", emptyList<QueuedQuestion>(), queue.toSend("pc1"))
                QuestionQueue.Outcome.ANSWERED
            }
        }
    }

    @Test
    fun aQuestionThatWentOutFromTheChatWaitsForItsAnswerNotToBeSent() {
        queue.add(q("a").copy(sent = true, chatId = 42))
        assertEquals(emptyList<QueuedQuestion>(), queue.toSend("pc1"))
        assertEquals(42, queue.sentTo("pc1").single().chatId)
    }

    @Test
    fun aQuestionStoredBeforeTheSentMarkIsStillToBeSent() {
        // a queue stored by an older version has no "sent", "sending" or "interrupted": it reads as still to be sent
        val old = json.decodeFromString(QueuedQuestion.serializer(), "{\"id\":\"old\",\"pcId\":\"pc1\",\"workspaceId\":1,\"text\":\"Frage\"}")
        assertFalse(old.sent || old.sending || old.interrupted || old.failed)
    }

    @Test
    fun atMostTwentyWait() {
        repeat(QuestionQueue.MAX) { assertEquals(QuestionQueue.Added.KEPT, queue.add(q("$it"))) }
        assertEquals(QuestionQueue.Added.FULL, queue.add(q("one more")))
        assertEquals(QuestionQueue.MAX, queue.all().size)
    }

    @Test
    fun withoutItsKeyNothingIsReadAndNothingSent() {
        queue.add(q("a"))
        box.destroy()
        assertEquals(emptyList<QueuedQuestion>(), queue.all())
    }

    @Test
    fun aQuestionThatCannotBeWrittenIsNotKept() {
        var full = false
        // as Android's preferences: the value is in memory although it could not be stored
        val q2 = QuestionQueue(read = { stored }, write = { stored = it; !full }, box = box)
        assertEquals(QuestionQueue.Added.KEPT, q2.add(q("a")))
        full = true
        assertEquals(QuestionQueue.Added.NOT_WRITTEN, q2.add(q("b")))
        assertEquals("it must not look kept", listOf("a"), q2.all().map { it.id })
    }

    @Test
    fun aKeyThatFailsIsNotACrash() {
        val broken = object : Box by box {
            override fun seal(plain: String): Pair<String, String> = throw IllegalStateException("keystore")
        }
        assertEquals(QuestionQueue.Added.NOT_WRITTEN, QuestionQueue(read = { stored }, write = { stored = it; true }, box = broken).add(q("a")))
        assertNull(stored)
    }

    @Test
    fun theQuestionsOfOneNewChatGetItsFirstNumber() {
        queue.add(q("a").copy(newChat = 5))
        queue.add(q("b").copy(newChat = 5))
        queue.add(q("other").copy(newChat = 6))
        queue.add(q("old"))
        queue.add(q("known", chat = 3).copy(newChat = 5))
        queue.markFailed("b")
        assertTrue(queue.named(5, 42))
        assertFalse("the first number stays", queue.named(5, 43))
        assertEquals(mapOf("a" to 42, "b" to 42, "other" to null, "old" to null, "known" to 3), queue.all().associate { it.id to it.chatId })
        // one that comes into the queue only now, from the same open chat
        queue.add(q("late").copy(newChat = 5))
        assertEquals(42, queue.all().last().chatId)
    }

    @Test
    fun aQuestionStoredByAnEarlierVersionIsStillRead() {
        val old = """[{"id":"a","pcId":"pc1","workspaceId":1,"workspaceName":"Briefe","text":"Frage a","askedAt":5}]"""
        val (sealed, iv) = box.seal(old)
        stored = """{"c":"$sealed","iv":"$iv"}"""
        val a = queue.toSend("pc1").single()
        assertEquals("Frage a", a.text)
        assertNull(a.newChat)
        assertNull(a.chatId)
    }
}
