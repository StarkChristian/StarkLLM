package com.starkllm.app.screens

import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.onNodeWithTag
import com.starkllm.app.R
import com.starkllm.app.data.AnswerSources
import com.starkllm.app.data.AwayWhy
import com.starkllm.app.data.ChatLine
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.RecentChat
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.Drawer
import com.starkllm.app.ui.HomeScreen
import org.junit.Assert.assertTrue
import org.junit.Test

/** The PC's state in the top bar (#645), and Latin text in the Persian and Arabic interface (#652) */
class ReachAndBidiScreenTest : ScreenTest() {
    private fun home(state: com.starkllm.app.UiState) =
        show { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }

    @Test
    fun theTopBarSaysConnectedOnlyAfterAnAnsweredHello() {
        home(Demo.state().copy(checking = true))
        val connected = activity.getString(R.string.connected)
        assertTrue("checking", nodesWithText(activity.getString(R.string.pc_checking)).isNotEmpty())
        assertTrue("not yet connected", nodesWithText(connected).isEmpty())
        close()
        home(Demo.state().copy(checking = true, checkingAway = true))
        assertTrue("trying away from home", nodesWithText(activity.getString(R.string.pc_checking_away)).isNotEmpty())
        assertTrue(nodesWithText(connected).isEmpty())
        close()
        home(Demo.state(online = false))
        assertTrue("the PC's port did not answer", nodesWithText(activity.getString(R.string.pc_unreachable)).isNotEmpty())
        assertTrue(nodesWithText(connected).isEmpty())
        close()
        home(Demo.state(online = false).copy(awayWhy = AwayWhy.PC_NOT_ONLINE))
        assertTrue("the relay said why", nodesWithText(activity.getString(R.string.pc_not_online_short)).isNotEmpty())
        close()
        home(Demo.state())
        assertTrue(nodesWithText(connected).isNotEmpty())
    }

    @Test
    fun webSearchCannotBeTurnedOnWhileThePcCannotBeReached() {
        val demo = Demo.state()
        val chat = demo.copy(screen = Demo.chat, lines = Demo.chatLines,
            hello = demo.hello?.copy(features = listOf(com.starkllm.app.data.FEATURE_WEB_SEARCH)))
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat.copy(hello = null), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertDoesNotExist()
        close()
        // asked again whether it can be reached: the switch stays, dimmed
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat.copy(checking = true), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertIsNotEnabled()
        close()
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat, vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertIsEnabled()
    }

    @Test
    fun anEnglishListInThePersianInterfaceHasItsBulletsOnTheLeft() {
        val answer = "Here are your deadlines:\n\n- Pay the invoice of Stadtwerke\n- Send the tax form"
        val state = Demo.state().copy(screen = Demo.chat, lines = listOf(ChatLine("user", "Which deadlines?"),
            ChatLine("assistant", answer, sources = AnswerSources(listOf("07_rechnung_de.txt"), emptyList()))))
        for (language in listOf("fa", "ar")) {
            show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f) { a, vm -> ChatScreen(state, vm, Demo.chat, a, openDrawer = {}) }
            screenshot("$language-english-list")
            val bullet = nodesWithText("\u2022").first().boundsInRoot
            val item = nodesWithText("Pay the invoice").first().boundsInRoot
            assertTrue("$language: the bullet is left of its text", bullet.left < item.left)
            // the source chip keeps the file name's order: one isolated piece
            assertTrue("$language: the file name isolated", nodesWithText("\u206807_rechnung_de.txt\u2069").isNotEmpty())
            close()
        }
    }

    @Test
    fun anEnglishChatTitleInTheDrawerKeepsItsQuestionMarkAtItsEnd() {
        val title = "Which deadlines are open?"
        val state = Demo.state().copy(recent = listOf(RecentChat(Demo.workspace, ChatSummary(7, title, createdAt = java.time.LocalDateTime.now().toString()))))
        show(device = FLIP5.replaceFirst("de-", "fa-"), fontScale = 1.0f) { _, vm -> Drawer(state, vm) {} }
        assertTrue(nodesWithText("\u2068$title\u2069").isNotEmpty())
    }

    @Test
    fun namesOfThePcAreIsolatedOnEveryPage() {
        val fa = FLIP5.replaceFirst("de-", "fa-")
        val letters = com.starkllm.app.data.Workspace(1, "Letters 2026 (old)")
        fun isolated(what: String, text: String) = assertTrue(what, nodesWithText("\u2068$text\u2069").isNotEmpty())
        val state = Demo.state(queue = Demo.queue.take(1).map { it.copy(workspaceName = letters.name, text = "Is it paid?") }).copy(
            workspaces = listOf(letters), recent = listOf(RecentChat(letters, ChatSummary(7, "Which deadlines are open?"))), deadlines = emptyList())
        show(device = fa, fontScale = 1.0f) { _, vm -> androidx.compose.foundation.layout.Column { com.starkllm.app.ui.RecentChatsCard(state, vm) } }
        isolated("Today: the chat", "Which deadlines are open?")
        isolated("Today: its workspace", letters.name)
        close()
        show(device = fa, fontScale = 1.0f) { a, vm -> HomeScreen(state, vm, a, openDrawer = {}, focusAsk = 0) }
        isolated("a waiting question", "Is it paid?")
        isolated("its workspace", letters.name)
        close()
        show(device = fa, fontScale = 1.0f) { _, vm -> com.starkllm.app.ui.WorkspacesScreen(state, vm, openDrawer = {}) }
        isolated("Workspaces", letters.name)
        close()
        val chats = com.starkllm.app.Screen.Chats(letters)
        show(device = fa, fontScale = 1.0f) { _, vm -> com.starkllm.app.ui.ChatsScreen(state.copy(screen = chats), vm, chats) }
        isolated("the chats of a workspace", letters.name)
        close()
        show(device = fa, fontScale = 1.0f) { _, vm -> com.starkllm.app.ui.DocumentsScreen(state.copy(home = null), vm, openDrawer = {}) }
        isolated("Documents", letters.name)
    }
}
