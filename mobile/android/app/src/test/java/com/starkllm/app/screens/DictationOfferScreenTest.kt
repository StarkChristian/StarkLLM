package com.starkllm.app.screens

import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onRoot
import com.starkllm.app.R
import com.starkllm.app.data.Transcription
import com.starkllm.app.ui.ChatScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The line above the question field after a dictation the PC had more than one language for: "Written down as ...", "Change to ...", "Keep" */
class DictationOfferScreenTest : ScreenTest() {
    private val said = Transcription("Wann ist die Rechnung f\u00E4llig?", "de", alternatives = listOf("fa", "en"), id = "a")

    private fun chat(device: String, fontScale: Float, dictation: Transcription?, inField: String? = said.text) {
        val state = Demo.state().copy(screen = Demo.chat, lines = Demo.chatLines, dictated = inField, dictation = dictation)
        show(device = device, fontScale = fontScale) { a, vm -> ChatScreen(state, vm, Demo.chat, a, openDrawer = {}) }
    }

    @Test
    fun theOfferIsWholeOnSmallScreensInBothDirectionsAndWithLargeText() {
        val screens = listOf(FLIP5 to 1.3f, FLIP5.replaceFirst("de-", "fa-") to 1.3f, FLIP5.replaceFirst("de-", "ar-") to 1.3f,
            FLIP5_LARGEST to LARGEST_TEXT, FLIP5_LARGEST.replaceFirst("de-", "fa-") to LARGEST_TEXT, COVER to 1.0f)
        for ((n, screen) in screens.withIndex()) {
            val (device, size) = screen
            chat(device, size, said)
            screenshot("dictation-offer-$n-${device.take(2)}")
            val line = compose.onNodeWithTag("dictation-offer").fetchSemanticsNode().boundsInRoot
            val page = compose.onRoot().fetchSemanticsNode().boundsInRoot
            assertTrue("$device: on the screen $line in $page", line.height > 0 && line.top >= 0 && line.bottom <= page.bottom && line.right <= page.right)
            assertTrue("$device: Keep", nodesWithText(activity.getString(R.string.dictation_keep)).isNotEmpty())
            assertEquals("$device: cut", emptyList<String>(), cutTexts().filter { it.startsWith("dictation-offer") })
            assertEveryTapTargetIsLabelled()
            close()
        }
    }

    @Test
    fun theLanguagesHaveTheirNamesInTheLanguageOfTheApp() {
        chat(FLIP5, 1.0f, said)
        assertTrue(nodesWithText(activity.getString(R.string.dictation_written_as, "Deutsch")).isNotEmpty())
        assertTrue(nodesWithText(activity.getString(R.string.dictation_change_to, "Persisch")).isNotEmpty())
    }

    @Test
    fun noOfferWithOneLanguageOnlyOrWhenTheTextIsNotInThisField() {
        chat(FLIP5, 1.0f, said.copy(alternatives = emptyList()))
        compose.onNodeWithTag("dictation-offer").assertDoesNotExist()
        close()
        // another chat, or the text was deleted
        chat(FLIP5, 1.0f, said, inField = null)
        compose.onNodeWithTag("dictation-offer").assertDoesNotExist()
    }
}
