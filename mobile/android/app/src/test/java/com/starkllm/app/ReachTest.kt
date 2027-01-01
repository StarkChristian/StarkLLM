package com.starkllm.app

import com.starkllm.app.data.AwayWhy
import com.starkllm.app.data.Hello
import com.starkllm.app.data.Link
import com.starkllm.app.data.Problem
import com.starkllm.app.ui.reachText
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** What the top bar says about the PC (#645): "Connected" only after a hello that was answered */
class ReachTest {
    private val link = Link("Topol", listOf("192.168.0.47"), 8443, "fp", "dev", "token")
    private val hello = Hello(pcName = "Topol", signedIn = true)

    @Test
    fun onlyAnAnsweredHelloIsConnected() {
        assertEquals(Reach.NONE, reachOf(paired = false, answered = true, silent = false, checking = false))
        assertEquals(Reach.CONNECTED, reachOf(paired = true, answered = true, silent = false, checking = false))
        assertEquals(Reach.UNREACHABLE, reachOf(paired = true, answered = false, silent = false, checking = false))
        assertEquals(Reach.BUSY, reachOf(paired = true, answered = true, silent = true, checking = false))
        // a check on its way: an older answer is not shown as "Connected" meanwhile
        assertEquals(Reach.CHECKING, reachOf(paired = true, answered = true, silent = false, checking = true))
        assertEquals(Reach.CHECKING, reachOf(paired = true, answered = false, silent = true, checking = true))
    }

    @Test
    fun theStateOfTheApp() {
        assertEquals(Reach.NONE, UiState().reach)
        // cold start: paired, the hello not answered yet
        assertEquals(Reach.CHECKING, UiState(link = link, checking = true).reach)
        assertFalse(UiState(link = link, checking = true).online)
        // the PC's port did not answer: not reachable, not just the PC's name without a state
        assertEquals(Reach.UNREACHABLE, UiState(link = link).reach)
        assertFalse(UiState(link = link).online)
        assertTrue(UiState(link = link, hello = hello).online)
        assertFalse("back from the background, checked again", UiState(link = link, hello = hello, checking = true).online)
    }

    @Test
    fun theWebSearchIsOfferedOnlyByAPcThatSaysSo() {
        val json = kotlinx.serialization.json.Json { ignoreUnknownKeys = true }
        val today = json.decodeFromString(Hello.serializer(), """{"pc_name":"Topol","version":"2.8.3","signed_in":true,"level":"manage"}""")
        assertFalse(UiState(link = link, hello = today).offersWebSearch)
        val later = json.decodeFromString(Hello.serializer(), """{"pc_name":"Topol","signed_in":true,"features":["something","web_search"]}""")
        assertTrue(UiState(link = link, hello = later).offersWebSearch)
        assertFalse(UiState(link = link, hello = later, pc = com.starkllm.app.data.PcStatus(offline = true)).offersWebSearch)
        assertFalse("unknown while it cannot be reached", UiState(link = link).offersWebSearch)
    }

    @Test
    fun theListsAreReadAgainAfterAFewMinutesAway() {
        assertFalse(listsAreOld(0))
        assertFalse(listsAreOld(60_000))
        assertTrue(listsAreOld(LISTS_OLD_MS))
        assertTrue(listsAreOld(11 * 60_000L))
    }

    @Test
    fun everyStateHasItsText() {
        assertNull(reachText(Reach.NONE, null))
        assertEquals(R.string.pc_checking, reachText(Reach.CHECKING, hello))
        assertEquals("the home network did not answer", R.string.pc_checking_away, reachText(Reach.CHECKING, hello, away = true))
        assertEquals("only while checking", R.string.pc_unreachable, reachText(Reach.UNREACHABLE, null, away = true))
        // away from home, and the relay said why (item 18); the top bar says the reason alone
        assertEquals(R.string.pc_unreachable_pc_not_online, reachText(Reach.UNREACHABLE, null, why = AwayWhy.PC_NOT_ONLINE))
        assertEquals(R.string.pc_unreachable_no_internet, reachText(Reach.UNREACHABLE, null, why = AwayWhy.NO_INTERNET))
        assertEquals(R.string.pc_unreachable_relay_down, reachText(Reach.UNREACHABLE, null, why = AwayWhy.RELAY_DOWN))
        assertEquals(R.string.no_internet_short, reachText(Reach.UNREACHABLE, null, short = true, why = AwayWhy.NO_INTERNET))
        assertEquals(R.string.pc_not_online_short, reachText(Reach.UNREACHABLE, null, short = true, why = AwayWhy.PC_NOT_ONLINE))
        assertEquals(R.string.relay_down_short, reachText(Reach.UNREACHABLE, null, short = true, why = AwayWhy.RELAY_DOWN))
        assertEquals("a reason is only for not reachable", R.string.pc_checking, reachText(Reach.CHECKING, null, why = AwayWhy.NO_INTERNET))
        assertEquals(R.string.connected, reachText(Reach.CONNECTED, hello))
        assertEquals(R.string.connected_away, reachText(Reach.CONNECTED, hello.copy(via = "relay")))
        assertEquals(R.string.connected_away_direct, reachText(Reach.CONNECTED, hello.copy(via = "direct")))
        assertEquals(R.string.connection_busy, reachText(Reach.BUSY, hello))
        assertEquals(R.string.pc_unreachable, reachText(Reach.UNREACHABLE, null))
    }

    @Test
    fun theQuietChecksStayOftenEnoughToNoticeAComputerLeaving() {
        val pauses = generateSequence(RECHECK_FIRST_MS) { nextPause(it, changed = false) }.take(6).map { it / 1000 }.toList()
        // within about 15 s, also after a long quiet time (2.10 phone test: the open app noticed only after minutes)
        assertEquals(listOf(10L, 15L, 15L, 15L, 15L, 15L), pauses)
        assertEquals(RECHECK_FIRST_MS, nextPause(RECHECK_MAX_MS, changed = true))
    }

    @Test
    fun noQuietCheckWhileSomethingElseAsksThePc() {
        val link = com.starkllm.app.data.Link("PC", listOf("192.168.0.10"), 1, "f", "d", "t")
        val idle = UiState(link = link)
        assertEquals(true, idle.mayRecheck)
        val waiting = com.starkllm.app.data.QueuedQuestion("q", link.id, 1, text = "Frage")
        for (s in listOf(UiState(), idle.copy(busy = true), idle.copy(checking = true), idle.copy(answeringFor = 1), idle.copy(uploading = true),
            idle.copy(queueSending = "q"), idle.copy(transcribing = true), idle.copy(queue = listOf(waiting)))) assertEquals(false, s.mayRecheck)
    }

    /** Line K's engine restart: the phone link answers hello with 503 engine-not-ready while StarkLLM on the PC does not run */
    @Test
    fun aComputerThatAnswersWhileStarkLlmIsStoppedIsNotUnreachable() {
        val down = UiState(link = link, hello = hello, checking = true).afterNoHello(Problem.NOT_READY)
        assertEquals(Reach.ENGINE_DOWN, down.reach)
        assertFalse("never Connected", down.online)
        assertNull(down.hello)
        assertEquals(R.string.pc_engine_down, reachText(down.reach, down.hello))
        // another hello on its way says "checking"; one that is answered ends it (AppViewModel sets engineDown = false)
        assertEquals(Reach.CHECKING, down.copy(checking = true).reach)
        assertEquals(Reach.CONNECTED, down.copy(hello = hello, engineDown = false).reach)
        // other failures as before
        assertEquals(Reach.UNREACHABLE, down.afterNoHello(Problem.UNREACHABLE).reach)
        assertEquals(Reach.UNREACHABLE, UiState(link = link, hello = hello).afterNoHello(null).reach)
        val away = UiState(link = link, hello = hello).afterNoHello(Problem.UNREACHABLE_AWAY, AwayWhy.NO_INTERNET)
        assertEquals(AwayWhy.NO_INTERNET, away.awayWhy)
        assertNull("the next hello that fails without a reason takes it away", away.afterNoHello(Problem.UNREACHABLE).awayWhy)
        assertEquals(Reach.BUSY, UiState(link = link, hello = hello).afterNoHello(Problem.NO_ANSWER).reach)
    }

    /** 429 try-later: the computer answers and does not take this phone for about 10 minutes (too many wrong tries) */
    @Test
    fun aComputerThatBlocksThisPhoneForAWhileSaysSo() {
        val blocked = UiState(link = link, hello = hello, checking = true).afterNoHello(Problem.TOO_MANY_TRIES)
        assertEquals(Reach.TOO_MANY_TRIES, blocked.reach)
        assertFalse("never Connected", blocked.online)
        assertNull(blocked.hello)
        assertEquals(R.string.pc_too_many_tries, reachText(blocked.reach, blocked.hello))
        assertEquals(R.string.pc_too_many_tries_short, reachText(blocked.reach, blocked.hello, short = true))
        // not the engine's state, and it ends like it
        assertFalse(blocked.engineDown)
        assertEquals(Reach.ENGINE_DOWN, blocked.afterNoHello(Problem.NOT_READY).reach)
        assertEquals(Reach.CHECKING, blocked.copy(checking = true).reach)
        assertEquals(Reach.CONNECTED, blocked.copy(hello = hello, engineDown = false, tooManyTries = false).reach)
        assertEquals(Reach.UNREACHABLE, blocked.afterNoHello(Problem.UNREACHABLE).reach)
    }
}
