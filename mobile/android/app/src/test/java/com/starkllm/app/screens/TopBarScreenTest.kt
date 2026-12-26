package com.starkllm.app.screens

import androidx.compose.ui.test.onAllNodesWithTag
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
    // too long for the Flip5 top bar next to its state at 130 % (a 43-character name still fits there next to "Verbunden")
    private val longName = "MacBook im Arbeitszimmer oben links neben dem großen Fenster"

    private fun stateWithName(online: Boolean = true) = Demo.state(online = online).let { it.copy(link = it.link!!.copy(pcName = longName)) }

    private fun assertStateWhole(state: com.starkllm.app.UiState, fontScale: Float, short: Boolean = true, picture: String) {
        show(device = FLIP5, fontScale = fontScale) { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        val text = activity.getString(reachText(state.reach, state.hello, short)!!)
        assertTrue("the state is its own text", nodesWithText(" · $text").isNotEmpty())
        val cut = cutTexts()
        assertTrue("the state is never cut: $cut", cut.none { it.contains(text) })
        // measured on the layout: Robolectric does not always mark a cut line with "…"
        screenshot(picture)
        val name = textLayout("bar-pc-name")!!
        val shown = textLayout("bar-pc-state")!!
        val box = { tag: String -> compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().first().boundsInRoot }
        val width = activity.window.decorView.width
        val seen = "name ${name.size.width}/${name.multiParagraph.intrinsics.maxIntrinsicWidth} at ${box("bar-pc-name")}, " +
            "state ${shown.size.width}/${shown.multiParagraph.intrinsics.maxIntrinsicWidth} at ${box("bar-pc-state")}, screen $width"
        assertTrue("the state is on the screen: $seen", box("bar-pc-state").right <= width + 1)
        assertTrue("the state has all the room it needs: $seen", shown.multiParagraph.intrinsics.maxIntrinsicWidth <= shown.size.width + 1)
        assertTrue("the long name is shortened instead: $seen", name.multiParagraph.intrinsics.maxIntrinsicWidth > name.size.width + 1)
    }

    @Test
    fun aLongNameIsShortenedAndConnectedStaysWhole() = assertStateWhole(stateWithName(), 1.3f, picture = "topbar-long-name-connected")

    /** the top bar says it short ("StarkLLM not ready"), whole on the Flip5 (339 dp) at 130 %; the drawer keeps the long text */
    @Test
    fun aStoppedEngineIsSaidShortAndWholeInTheTopBar() {
        val down = stateWithName(online = false).afterNoHello(Problem.NOT_READY)
        assertEquals(R.string.pc_engine_down_short, reachText(down.reach, down.hello, short = true))
        assertEquals(R.string.pc_engine_down, reachText(down.reach, down.hello))
        assertStateWhole(down, 1.3f, short = true, picture = "topbar-long-name-not-ready")
        assertTrue(nodesWithText(activity.getString(R.string.pc_unreachable)).isEmpty())
    }
}
