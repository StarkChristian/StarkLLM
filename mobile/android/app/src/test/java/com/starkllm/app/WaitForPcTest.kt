package com.starkllm.app

import com.starkllm.app.data.Hello
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.concurrent.CopyOnWriteArrayList

/** The check for waiting questions (WaitForPc.kt): only in the foreground, and each hello given up in time */
class WaitForPcTest {
    private val signedIn = Hello(pcName = "Topol", signedIn = true)

    @Test
    fun nothingIsAskedInTheBackgroundAndTheChecksGoOnWhenTheAppIsBack() = runBlocking {
        val foreground = MutableStateFlow(false)
        val asked = CopyOnWriteArrayList<Long>()
        val waiting = java.util.concurrent.atomic.AtomicBoolean(true)
        val back = CopyOnWriteArrayList<Hello>()
        val loop = launch(Dispatchers.Default) {
            retryWhileWaiting(foreground, waiting = { waiting.get() }, signedIn = { false }, send = {}, hello = { within -> asked += within; if (asked.size < 3) null else signedIn },
                back = { back += it; waiting.set(false) }, pauseMs = 10)
        }
        delay(300)
        assertEquals("nothing asked in the background", 0, asked.size)
        foreground.value = true
        withTimeout(5_000) { loop.join() }
        assertEquals("asked until the PC answered", 3, asked.size)
        assertEquals(listOf(signedIn), back.toList())
    }

    @Test
    fun eachHelloIsGivenUpLikeEveryOtherHello() = runBlocking {
        val asked = CopyOnWriteArrayList<Long>()
        val loop = launch(Dispatchers.Default) {
            retryWhileWaiting(MutableStateFlow(true), waiting = { true }, signedIn = { false }, send = {}, hello = { asked += it; null }, back = {}, pauseMs = 10)
        }
        withTimeout(5_000) { while (asked.size < 2) delay(10) }
        loop.cancelAndJoin()
        assertTrue("$asked", asked.all { it == HELLO_WITHIN_MS })
    }

    @Test
    fun aReachablePcGetsTheQuestionsAndNoHello() = runBlocking {
        var sent = 0
        var asked = 0
        withTimeout(5_000) {
            retryWhileWaiting(MutableStateFlow(true), waiting = { sent == 0 }, signedIn = { true }, send = { sent++ }, hello = { asked++; null }, back = {}, pauseMs = 10)
        }
        assertEquals(1, sent)
        assertEquals(0, asked)
    }

    @Test
    fun itEndsWhenNoQuestionWaitsAnyMore() = runBlocking {
        val foreground = MutableStateFlow(false)
        val waiting = java.util.concurrent.atomic.AtomicBoolean(true)
        val asked = java.util.concurrent.atomic.AtomicInteger()
        val loop = launch(Dispatchers.Default) {
            retryWhileWaiting(foreground, waiting = { waiting.get() }, signedIn = { false }, send = {}, hello = { asked.incrementAndGet(); null }, back = {}, pauseMs = 10)
        }
        delay(100)
        waiting.set(false)          // the question was cancelled while the app was in the background
        foreground.value = true
        withTimeout(5_000) { loop.join() }
        assertEquals(0, asked.get())
    }
}
