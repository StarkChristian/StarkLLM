package com.starkllm.app.screens

import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import com.starkllm.app.R
import com.starkllm.app.ui.ChatScreen
import org.junit.Test

/**
 * A document picked in a chat's attach sheet shows as a chip in the message box until the answer to the next question
 * has come (it goes with that question). In the 2.10 phone test only a short message said that it was read.
 */
class AttachedChipTest : ScreenTest() {
    private val chat = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines)

    @Test
    fun theDocumentAttachedInThisChatShows() {
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat.copy(attached = mapOf(Demo.chat.nonce to listOf("Rechnung-2026.pdf"))), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("attached-files", useUnmergedTree = true).assertExists()
        compose.onNodeWithContentDescription(activity.getString(R.string.attached_for_next, "Rechnung-2026.pdf")).assertExists()
    }

    @Test
    fun notTheOneOfAnotherChat() {
        show(fontScale = 1.0f) { a, vm -> ChatScreen(chat.copy(attached = mapOf(Demo.chat.nonce + 1 to listOf("Rechnung-2026.pdf"))), vm, Demo.chat, a, openDrawer = {}) }
        compose.onNodeWithTag("attached-files", useUnmergedTree = true).assertDoesNotExist()
    }
}
