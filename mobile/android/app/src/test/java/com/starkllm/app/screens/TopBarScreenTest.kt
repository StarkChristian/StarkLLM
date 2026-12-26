package com.starkllm.app.screens

import com.starkllm.app.R
import com.starkllm.app.data.Problem
import com.starkllm.app.afterNoHello
import com.starkllm.app.reach
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.reachText
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The top bar's line: the computer's name and its state; a long name is shortened, the state stays whole (Mac re-test, 26 Dec 2026) */
class TopBarScreenTest : ScreenTest() {
    private val longName = "MacBook von Christian im Arbeitszimmer oben"

    private fun stateWithName(online: Boolean = true) = Demo.state(online = online).let { it.copy(link = it.link!!.copy(pcName = longName)) }

    private fun assertStateWhole(state: com.starkllm.app.UiState, fontScale: Float, short: Boolean = true) {
        show(device = FLIP5, fontScale = fontScale) { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        val text = activity.getString(reachText(state.reach, state.hello, short)!!)
        assertTrue("the state is its own text", nodesWithText(" · $text").isNotEmpty())
        val cut = cutTexts()
        assertTrue("the state is never cut: $cut", cut.none { it.contains(text) })
        assertTrue("the long name is shortened instead: $cut", cut.any { it.contains("MacBook") })
    }

    @Test
    fun aLongNameIsShortenedAndConnectedStaysWhole() = assertStateWhole(stateWithName(), 1.3f)

    /** the top bar says it short ("StarkLLM is starting"), whole on the Flip5 (339 dp) at 130 %; the drawer keeps the long text */
    @Test
    fun aStoppedEngineIsSaidShortAndWholeInTheTopBar() {
        val down = stateWithName(online = false).afterNoHello(Problem.NOT_READY)
        assertEquals(R.string.pc_engine_down_short, reachText(down.reach, down.hello, short = true))
        assertEquals(R.string.pc_engine_down, reachText(down.reach, down.hello))
        assertStateWhole(down, 1.3f, short = true)
        assertTrue(nodesWithText(activity.getString(R.string.pc_unreachable)).isEmpty())
    }
}
