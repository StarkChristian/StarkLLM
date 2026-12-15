package com.starkllm.app.screens

import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.onNodeWithTag
import com.starkllm.app.R
import com.starkllm.app.data.AnswerSources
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
        home(Demo.state(online = false))
        assertTrue("the PC's port did not answer", nodesWithText(activity.getString(R.string.pc_unreachable)).isNotEmpty())
        assertTrue(nodesWithText(connected).isEmpty())
        close()
        home(Demo.state())
        assertTrue(nodesWithText(connected).isNotEmpty())
    }

    @Test
    fun webSearchCannotBeTurnedOnWhileThePcCannotBeReached() {
        val chat = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines)
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat.copy(hello = null), vm, Demo.chat, a, openDrawer = {}) }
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
}
