package com.starkllm.app.screens

import androidx.compose.ui.test.onAllNodesWithTag
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.WorkspacesScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** A start while the PC cannot be reached (#668): kept workspaces and deadlines, and the PC's state in every top bar */
class OfflineScreenTest : ScreenTest() {
    private val offline = Demo.state(online = false).copy(workspacesKept = true, deadlinesKept = true)

    @Test
    fun todayShowsTheKeptDeadlinesWithANoteAndNotLoading() {
        show { a, vm -> HomeScreen(offline, vm, a, openDrawer = {}, focusAsk = 0) }
        screenshot("offline-today")
        assertTrue("not stuck at Loading", nodesWithText(activity.getString(R.string.loading)).isEmpty())
        assertEquals(1, compose.onAllNodesWithTag("deadlines-kept", useUnmergedTree = true).fetchSemanticsNodes().size)
        assertTrue("the workspace chip is there", nodesWithText(activity.getString(R.string.asks_in)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.pc_unreachable)).isNotEmpty())
    }

    @Test
    fun deadlinesSayTheyMayBeOutOfDate() {
        show { _, vm -> DeadlinesScreen(offline.copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        assertTrue(nodesWithText(activity.getString(R.string.deadlines_kept)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.pc_unreachable)).isNotEmpty())
        close()
        show { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        assertTrue("read from the PC: no note", nodesWithText(activity.getString(R.string.deadlines_kept)).isEmpty())
    }

    @Test
    fun theWorkspacesSubtitleSaysWhetherThePcCanBeReached() {
        show { _, vm -> WorkspacesScreen(offline.copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
        val name = Demo.link.pcName
        assertTrue(nodesWithText("$name · ${activity.getString(R.string.pc_unreachable)}").isNotEmpty())
        assertTrue("the kept workspaces are listed", nodesWithText("Versicherungen").isNotEmpty())
        close()
        show { _, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
        assertTrue(nodesWithText("$name · ${activity.getString(R.string.connected)}").isNotEmpty())
    }
}
