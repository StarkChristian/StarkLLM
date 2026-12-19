package com.starkllm.app.screens

import androidx.compose.runtime.collectAsState
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import com.starkllm.app.R
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.RecentChat
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.Drawer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.LocalDateTime
import java.time.ZoneOffset

/**
 * Chat page F on the phone (owner, 14 Dec 2026): the drawer with the big New chat button first and the chats of the
 * workspace by day; in the chat the menu button, Lucy above a plain answer, the question in a tint, and the two switches
 * (Knowledge base, Web search) beside +. Screenshots: f-<what>-<language>-<theme>.png (build/outputs/screens).
 */
class ChatFTest : ScreenTest() {
    private val now = LocalDateTime.now(ZoneOffset.UTC)
    private val recent = listOf(
        RecentChat(Demo.workspace, ChatSummary(7, "Steuerbescheid 2025", createdAt = now.toString())),
        RecentChat(Demo.workspace, ChatSummary(8, "Stadtwerke Nachzahlung", createdAt = now.minusDays(1).toString())),
        RecentChat(Demo.workspace, ChatSummary(9, "Mietvertrag Kündigung", pinned = true, createdAt = now.minusDays(30).toString())),
        RecentChat(Workspace(2, "Versicherungen"), ChatSummary(10, "Kfz-Versicherung", createdAt = now.toString())),
    )
    private val chatState = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines, recent = recent)

    @Test
    fun theDrawerBeginsWithNewChatAndListsTheChatsOfTheWorkspaceByDay() {
        for (language in listOf("en", "fa")) {
            for (theme in listOf("warm-light", "warm-dark")) {
                show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f, theme = theme) { _, vm -> Drawer(chatState, vm) {} }
                compose.onNodeWithTag("drawer-new-chat").assertExists()
                // the other workspace's chat is not listed
                assertEquals(3, compose.onAllNodesWithTag("drawer-chat", useUnmergedTree = true).fetchSemanticsNodes().size)
                for (day in listOf(R.string.chats_pinned, R.string.chats_today, R.string.chats_yesterday)) {
                    // section labels are written in capitals
                    assertTrue(activity.getString(day), nodesWithText(activity.getString(day).uppercase()).isNotEmpty())
                }
                assertTrue(nodesWithText("Kfz-Versicherung").isEmpty())
                assertEveryTapTargetIsLabelled()
                screenshot("f-drawer-$language-$theme")
                close()
            }
        }
    }

    @Test
    fun theNewChatButtonComesBeforeTheChats() {
        show(fontScale = 1.0f, theme = "warm-light") { _, vm -> Drawer(chatState, vm) {} }
        val button = compose.onNodeWithTag("drawer-new-chat").fetchSemanticsNode().boundsInRoot
        val firstChat = compose.onAllNodesWithTag("drawer-chat", useUnmergedTree = true).fetchSemanticsNodes().first().boundsInRoot
        assertTrue(button.bottom <= firstChat.top)
        assertTrue(button.height >= 48f)
    }

    @Test
    fun theChatHasTheMenuLucyAboveThePlainAnswerAndTheTwoSwitches() {
        for (language in listOf("en", "fa", "ar")) {
            for (theme in listOf("warm-light", "warm-dark")) {
                show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f, theme = theme) { a, vm -> ChatScreen(chatState, vm, Demo.chat, a, openDrawer = {}) }
                compose.onNodeWithContentDescription(activity.getString(R.string.menu)).assertExists()
                compose.onNodeWithTag("kb-switch", useUnmergedTree = true).assertExists()
                compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertExists()
                assertTrue(compose.onAllNodesWithTag("answer", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty())
                assertTrue(compose.onAllNodesWithTag("question", useUnmergedTree = true).fetchSemanticsNodes().isNotEmpty())
                assertEveryTapTargetIsLabelled()
                screenshot("f-chat-$language-$theme")
                close()
            }
        }
    }

    @Test
    fun theSwitchesAreSwitchesAndTurnTheirSettingOnAndOff() {
        show(fontScale = 1.0f, theme = "warm-dark") { a, vm ->
            val live = vm.state.collectAsState().value
            ChatScreen(chatState.copy(useKnowledgeBase = live.useKnowledgeBase, useWebSearch = live.useWebSearch), vm, Demo.chat, a, openDrawer = {})
        }
        val kb = compose.onNodeWithTag("kb-switch", useUnmergedTree = true)
        kb.assertIsOff()
        kb.performClick()
        compose.waitForIdle()
        assertTrue(vm.state.value.useKnowledgeBase)
        kb.assertIsOn()
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).performClick()
        assertTrue(vm.state.value.useWebSearch)
        val role = compose.onNodeWithTag("web-switch", useUnmergedTree = true).fetchSemanticsNode().config.getOrNull(SemanticsProperties.Role)
        assertEquals(androidx.compose.ui.semantics.Role.Switch, role)
    }

    @Test
    fun noWebSwitchWhileThePcIsOffline() {
        show(fontScale = 1.0f) { a, vm ->
            ChatScreen(chatState.copy(pc = com.starkllm.app.data.PcStatus(offline = true)), vm, Demo.chat, a, openDrawer = {})
        }
        compose.onNodeWithTag("kb-switch", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertDoesNotExist()
    }
}
