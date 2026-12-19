package com.starkllm.app.screens

import androidx.compose.ui.test.onAllNodesWithTag
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.ui.ChatsScreen
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.DocumentsScreen
import com.starkllm.app.ui.Drawer
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.PrivacyScreen
import com.starkllm.app.ui.ThisPcScreen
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

    /** nothing was kept yet: the first start after an update, with the PC off (phone test of #673) */
    private val nothingKept = Demo.state(online = false).copy(workspaces = null, home = null, deadlines = null)

    @Test
    fun newChatWithoutKnownWorkspacesExplainsThePage() {
        show { _, vm -> WorkspacesScreen(nothingKept.copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
        screenshot("offline-workspaces-unread")
        assertTrue(nodesWithText(activity.getString(R.string.workspaces_unread)).isNotEmpty())
        assertTrue("it is not known that there are none", nodesWithText(activity.getString(R.string.no_workspaces)).isEmpty())
        close()
        show { _, vm -> WorkspacesScreen(nothingKept.copy(screen = Screen.Workspaces, checking = true), vm, openDrawer = {}) }
        assertTrue("the PC is being asked", nodesWithText(activity.getString(R.string.loading)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.workspaces_unread)).isEmpty())
    }

    @Test
    fun documentsHaveNoHeadingWithNothingUnderIt() {
        show { _, vm -> DocumentsScreen(nothingKept.copy(screen = Screen.Documents), vm, openDrawer = {}) }
        screenshot("offline-documents-unread")
        assertTrue(nodesWithText(activity.getString(R.string.documents_unread)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.workspaces_unread)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.documents_none)).isEmpty())
        close()
        show { _, vm -> DocumentsScreen(offline.copy(screen = Screen.Documents, home = null), vm, openDrawer = {}) }
        assertTrue("the kept workspaces stay", nodesWithText("Versicherungen").isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.workspaces_unread)).isEmpty())
    }

    @Test
    fun deadlinesThatWereNeverReadAreNotLoadingForever() {
        show { a, vm -> HomeScreen(nothingKept, vm, a, openDrawer = {}, focusAsk = 0) }
        assertTrue("Today", nodesWithText(activity.getString(R.string.deadlines_unread)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.loading)).isEmpty())
        close()
        show { _, vm -> DeadlinesScreen(nothingKept.copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        assertTrue("Deadlines", nodesWithText(activity.getString(R.string.deadlines_unread)).isNotEmpty())
        assertTrue("it is not known that there are none", nodesWithText(activity.getString(R.string.no_deadlines)).isEmpty())
    }

    @Test
    fun everyPlaceSaysThePcsState() {
        val unreachable = { "${Demo.link.pcName} \u00b7 ${activity.getString(R.string.pc_unreachable)}" }
        show { _, vm -> DocumentsScreen(offline.copy(screen = Screen.Documents), vm, openDrawer = {}) }
        assertTrue("Documents", nodesWithText(unreachable()).isNotEmpty())
        close()
        show { a, vm -> PrivacyScreen(offline.copy(screen = Screen.Privacy), vm, a, openDrawer = {}) }
        assertTrue("Privacy", nodesWithText(unreachable()).isNotEmpty())
        close()
        val chats = Screen.Chats(Demo.workspace)
        show { _, vm -> ChatsScreen(offline.copy(screen = chats), vm, chats) }
        assertTrue("the chats of a workspace", nodesWithText(unreachable()).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.chats_unread)).isNotEmpty())
    }

    /** Flip5, 19 Dec: "Loading" for ever, and "allow it on the PC" although this phone may manage it */
    @Test
    fun thisPcAndPrivacySayNothingThatOnlyThePcKnows() {
        show { a, vm -> ThisPcScreen(offline.copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
        screenshot("offline-pc")
        for (id in listOf(R.string.loading, R.string.this_phone_may, R.string.actions_not_allowed)) {
            assertTrue(activity.getString(id), nodesWithText(activity.getString(id)).isEmpty())
        }
        assertTrue("the paired PCs stay", nodesWithText(activity.getString(R.string.unpair)).isNotEmpty())
        close()
        show { a, vm -> PrivacyScreen(offline.copy(screen = Screen.Privacy), vm, a, openDrawer = {}) }
        assertTrue(nodesWithText(activity.getString(R.string.actions_not_allowed)).isEmpty())
        close()
        show { a, vm -> ThisPcScreen(Demo.state().copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
        assertTrue("the PC answered: it is said", nodesWithText(activity.getString(R.string.actions_not_allowed)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.this_phone_may)).isNotEmpty())
    }

    @Test
    fun theDrawerDoesNotSayNoChatsBeforeThePcWasAsked() {
        show(fontScale = 1.0f) { _, vm -> Drawer(offline, vm) {} }
        screenshot("offline-drawer-unread")
        assertTrue(nodesWithText(activity.getString(R.string.chats_unread)).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.no_chats)).isEmpty())
        close()
        show(fontScale = 1.0f) { _, vm -> Drawer(Demo.state().copy(chatsRead = setOf(1)), vm) {} }
        assertTrue(nodesWithText(activity.getString(R.string.no_chats)).isNotEmpty())
    }
}
