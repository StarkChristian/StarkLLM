package com.starkllm.app

import com.starkllm.app.data.Hello
import com.starkllm.app.data.Link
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
    fun everyStateHasItsText() {
        assertNull(reachText(Reach.NONE, null))
        assertEquals(R.string.pc_checking, reachText(Reach.CHECKING, hello))
        assertEquals(R.string.connected, reachText(Reach.CONNECTED, hello))
        assertEquals(R.string.connected_away, reachText(Reach.CONNECTED, hello.copy(via = "relay")))
        assertEquals(R.string.connected_away_direct, reachText(Reach.CONNECTED, hello.copy(via = "direct")))
        assertEquals(R.string.connection_busy, reachText(Reach.BUSY, hello))
        assertEquals(R.string.pc_unreachable, reachText(Reach.UNREACHABLE, null))
    }
}
