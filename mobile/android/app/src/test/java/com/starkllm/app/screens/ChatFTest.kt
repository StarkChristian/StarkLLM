package com.starkllm.app.screens

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.assertIsFocused
import androidx.compose.ui.test.assertIsNotFocused
import androidx.compose.ui.test.assertIsOff
import androidx.compose.ui.test.assertIsOn
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.text.TextLayoutResult
import androidx.compose.ui.text.style.ResolvedTextDirection
import com.starkllm.app.R
import com.starkllm.app.data.ChatSummary
import com.starkllm.app.data.RecentChat
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.Drawer
import com.starkllm.app.ui.LeaveFieldWhen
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
    /** a later PC, which says that it searches the web for a phone */
    private val webState = chatState.copy(hello = chatState.hello?.copy(features = listOf(com.starkllm.app.data.FEATURE_WEB_SEARCH)))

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
                show(device = FLIP5.replaceFirst("de-", "$language-"), fontScale = 1.0f, theme = theme) { a, vm -> ChatScreen(webState, vm, Demo.chat, a, openDrawer = {}) }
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
            ChatScreen(webState.copy(useKnowledgeBase = live.useKnowledgeBase, useWebSearch = live.useWebSearch), vm, Demo.chat, a, openDrawer = {})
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

    /** Flip5, 19 Dec: in Persian "... bills?" had its question mark in front of the last line */
    @Test
    fun anEnglishQuestionBeingWrittenInPersianKeepsItsQuestionMarkAtItsEnd() {
        show(device = FLIP5.replaceFirst("de-", "fa-"), fontScale = 1.0f) { a, vm -> ChatScreen(chatState, vm, Demo.chat, a, openDrawer = {}) }
        val field = compose.onNode(hasSetTextAction())
        field.performTextInput("Which bills are open?")
        compose.waitForIdle()
        val results = mutableListOf<TextLayoutResult>()
        field.fetchSemanticsNode().config[SemanticsActions.GetTextLayoutResult].action?.invoke(results)
        assertEquals(ResolvedTextDirection.Ltr, results.single().getParagraphDirection(0))
    }

    /** Flip5, 19 Dec: the keyboard stayed and covered the lower half of the drawer */
    @Test
    fun openingTheDrawerLeavesTheField() {
        var open by mutableStateOf(false)
        show { _, _ ->
            LeaveFieldWhen(open)
            BasicTextField(value = "", onValueChange = {}, modifier = Modifier.fillMaxWidth().testTag("field"))
        }
        compose.onNodeWithTag("field").performClick().assertIsFocused()
        open = true
        compose.waitForIdle()
        compose.onNodeWithTag("field").assertIsNotFocused()
    }

    /** up to 2.8.3 nothing showed that Stop was noted, for up to three seconds */
    @Test
    fun stopSaysThatItWasNoted() {
        val lines = listOf(com.starkllm.app.data.ChatLine("user", "Lang"), com.starkllm.app.data.ChatLine("assistant", "Wort1 Wort2", streaming = true))
        show(fontScale = 1.0f) { a, vm ->
            ChatScreen(chatState.copy(lines = lines, answeringFor = Demo.chat.nonce, stoppingFor = Demo.chat.nonce), vm, Demo.chat, a, openDrawer = {})
        }
        assertTrue(nodesWithText(activity.getString(R.string.answer_stopping)).isNotEmpty())
        screenshot("f-chat-stopping")
    }

    @Test
    fun theDrawerCallsTheFirstPlaceAsItsPageIsCalled() {
        show(fontScale = 1.0f) { _, vm -> Drawer(Demo.state(), vm) {} }
        assertTrue(nodesWithText(activity.getString(R.string.home_title)).isNotEmpty())
    }

    /** Flip5, 19 Dec: the switch was on, the PC dropped it and answered without the web */
    @Test
    fun noWebSwitchForAPcThatDoesNotSayItSearchesTheWebForAPhone() {
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chatState.copy(useWebSearch = true), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("kb-switch", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertDoesNotExist()
        screenshot("f-chat-no-web")
    }

    @Test
    fun noWebSwitchWhileThePcIsOffline() {
        show(fontScale = 1.0f) { a, vm ->
            ChatScreen(webState.copy(pc = com.starkllm.app.data.PcStatus(offline = true)), vm, Demo.chat, a, openDrawer = {})
        }
        compose.onNodeWithTag("kb-switch", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("web-switch", useUnmergedTree = true).assertDoesNotExist()
    }
}
