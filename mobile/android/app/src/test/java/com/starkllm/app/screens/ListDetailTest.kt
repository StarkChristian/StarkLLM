package com.starkllm.app.screens

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.ui.ChatListDetail
import com.starkllm.app.ui.StarkApp
import com.starkllm.app.ui.chatListOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

/** A workspace's chats and the open chat side by side on a tablet; one at a time on a phone, as before */
class ListDetailTest : ScreenTest() {
    private val list = Screen.Chats(Demo.workspace)
    private val open = Screen.Chat(Demo.workspace, 7, "Steuerbescheid 2025", list, nonce = 1)
    private val chats = listOf(ChatSummary(7, "Steuerbescheid 2025"), ChatSummary(8, "Versicherung 2027"))

    private fun panes(chat: Screen.Chat? = open) =
        Demo.state().copy(screen = chat ?: list, chats = chats, lines = if (chat != null) Demo.chatLines else emptyList())

    private fun showPanes(device: String = TabletTest.MATEPAD, chat: Screen.Chat? = open) =
        show(device = device, fontScale = 1f) { a, vm -> ChatListDetail(panes(chat), vm, list, chat, a) }

    private fun bounds(tag: String) = compose.onNodeWithTag(tag).fetchSemanticsNode().boundsInRoot

    private fun panesShown() = compose.onAllNodesWithTag("list-pane").fetchSemanticsNodes().size

    private fun fields() = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.EditableText)).fetchSemanticsNodes().size

    private fun backArrows() = compose.onAllNodesWithContentDescription(activity.getString(R.string.back)).fetchSemanticsNodes().size

    private fun hint() = nodesWithText(activity.getString(R.string.empty_chat_hint))

    /** the whole app with its own navigation, in a workspace's chats */
    private fun openWorkspaceInTheApp(device: String) {
        show(device = device, fontScale = 1f) { a, vm -> StarkApp(vm, a, shared = null, onSharedDone = {}, focusAsk = 0, onExit = {}) }
        compose.runOnUiThread {
            vm.introDone()
            vm.openWorkspace(Demo.workspace)
        }
        compose.waitForIdle()
    }

    @Test
    fun onATabletTheChatOpensBesideTheListAndBackClosesIt() {
        openWorkspaceInTheApp(TabletTest.MATEPAD)
        assertEquals(1, panesShown())
        assertTrue("no chat yet: the hint beside the list", hint().isNotEmpty())
        assertEquals(0, fields())
        compose.runOnUiThread { vm.newChat(Demo.workspace) }
        compose.waitForIdle()
        assertEquals("the list stays", 1, panesShown())
        assertEquals("the chat's question field", 1, fields())
        assertEquals("only the list has a back arrow", 1, backArrows())
        // the system's back closes the chat, the list stays
        compose.runOnUiThread { vm.back() }
        compose.waitForIdle()
        assertEquals(1, panesShown())
        assertEquals(0, fields())
    }

    @Test
    fun theListsBackArrowLeavesTheListEvenWithAChatOpen() {
        openWorkspaceInTheApp(TabletTest.MATEPAD)
        compose.runOnUiThread { vm.newChat(Demo.workspace) }
        compose.waitForIdle()
        compose.onNodeWithContentDescription(activity.getString(R.string.back)).performClick()
        compose.waitForIdle()
        assertEquals(Screen.Workspaces, vm.state.value.screen)
        assertEquals(0, panesShown())
    }

    @Test
    fun aPhoneShowsOneAtATimeAsBefore() {
        openWorkspaceInTheApp(ScreenTest.FLIP5)
        assertEquals(0, panesShown())
        assertEquals(0, fields())
        assertEquals(1, backArrows())
        compose.runOnUiThread { vm.newChat(Demo.workspace) }
        compose.waitForIdle()
        assertEquals(0, panesShown())
        assertEquals(1, fields())
        assertEquals("the chat has its back arrow", 1, backArrows())
        compose.onNodeWithContentDescription(activity.getString(R.string.back)).performClick()
        compose.waitForIdle()
        assertTrue(vm.state.value.screen is Screen.Chats)
    }

    @Test
    fun theListIsOnTheLeftAndTheOpenChatIsMarkedInIt() {
        showPanes()
        assertTrue("list left of the chat", bounds("list-pane").right <= bounds("detail-pane").left + 2f)
        compose.onNode(hasText("Steuerbescheid 2025") and hasClickAction()).assertIsSelected()
        val other = compose.onNode(hasText("Versicherung 2027") and hasClickAction()).fetchSemanticsNode()
        assertNull(other.config.getOrNull(SemanticsProperties.Selected))
        assertEveryTapTargetIsLabelled()
        screenshot("tablet-list-detail")
    }

    @Test
    fun inArabicTheListIsOnTheRight() {
        showPanes(device = "ar-ldrtl-w818dp-h1244dp-port-360dpi")
        assertTrue("list right of the chat", bounds("list-pane").left >= bounds("detail-pane").right - 2f)
        screenshot("tablet-list-detail-rtl")
    }

    @Test
    fun landscapeHasAWiderListAndWithoutAChatTheHint() {
        showPanes(device = "de-w1244dp-h818dp-land-360dpi", chat = null)
        val window = activity.window.decorView.width.toFloat()
        assertTrue("the list is narrow beside the detail", bounds("list-pane").width < window * 0.35f)
        assertTrue(bounds("detail-pane").width > window * 0.6f)
        assertTrue(hint().isNotEmpty())
        screenshot("tablet-list-detail-landscape")
    }

    @Test
    fun deletingTheOpenChatClosesItsPane() {
        var state by mutableStateOf<UiState>(panes())
        show(device = TabletTest.MATEPAD, fontScale = 1f) { a, vm -> ChatListDetail(state, vm, list, open, a) }
        compose.runOnUiThread {
            vm.openWorkspace(Demo.workspace)
            vm.newChat(Demo.workspace)
        }
        compose.waitForIdle()
        assertTrue(vm.state.value.screen is Screen.Chat)
        compose.runOnUiThread { state = state.copy(chats = chats.filter { it.id != 7 }) }
        compose.waitForIdle()
        assertTrue("back to the list: ${vm.state.value.screen}", vm.state.value.screen is Screen.Chats)
    }

    @Test
    fun onlyAChatListAndItsChatsGoSideBySide() {
        assertEquals(list, chatListOf(list))
        assertEquals(list, chatListOf(open))
        // a chat opened from the home screen stays a screen of its own
        assertNull(chatListOf(open.copy(from = Screen.Home)))
        assertNull(chatListOf(Screen.Home))
        assertNull(chatListOf(Screen.Workspaces))
    }
}
