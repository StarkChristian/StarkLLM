package com.starkllm.app.screens

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.starkllm.app.R
import com.starkllm.app.data.Workspace
import com.starkllm.app.ui.AttachSheet
import com.starkllm.app.ui.LocalTakePhoto
import com.starkllm.app.ui.PhotoLetterButton
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * A letter photographed from inside a chat (the camera of its attach sheet) goes with that chat's next question, as a
 * document attached there does (FreshUploads). The camera buttons outside a chat (Home, Documents) are for no chat.
 */
class CameraForChatTest : ScreenTest() {
    private val taken = mutableListOf<Pair<Workspace, Long?>>()

    @Test
    fun aPhotoFromTheChatsAttachSheetIsForThatChat() {
        val state = Demo.state().copy(screen = Demo.chat.copy(nonce = 5))
        show { _, vm ->
            CompositionLocalProvider(LocalTakePhoto provides { ws, chat -> taken += ws to chat }) {
                AttachSheet(state, vm, Demo.workspace) {}
            }
        }
        compose.onNodeWithText(activity.getString(R.string.attach_camera)).performClick()
        compose.waitForIdle()
        assertEquals(listOf(Demo.workspace to 5L), taken)
    }

    @Test
    fun aPhotoFromTheButtonOutsideAChatIsForNoChat() {
        show { _, _ ->
            CompositionLocalProvider(LocalTakePhoto provides { ws, chat -> taken += ws to chat }) {
                PhotoLetterButton(Demo.state())
            }
        }
        compose.onNodeWithTag("photo-letter").performClick()
        compose.waitForIdle()
        assertEquals(listOf<Pair<Workspace, Long?>>(Demo.workspace to null), taken)
    }
}
