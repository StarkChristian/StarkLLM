package com.starkllm.app.screens

import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import com.starkllm.app.AnswerReports
import com.starkllm.app.BuildConfig
import com.starkllm.app.data.ChatLine
import com.starkllm.app.ui.Answer
import com.starkllm.app.ui.CONTACT_ADDRESS
import com.starkllm.app.ui.ReportSheet
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * The opt-in send of a report (owner, 26 Dec 2026): off until a server receives reports; once offered, unticked, and
 * the exact text is shown before it is sent. The contact address is in the sheet either way.
 */
class ReportSendScreenTest : ScreenTest() {
    private val saved = ChatLine("assistant", "The letter is due on 3 January.", id = 7)
    private val marked = mutableListOf<Pair<String?, String>>()
    private val sentTexts = mutableListOf<String>()

    private fun none(tag: String) = compose.onAllNodesWithTag(tag, useUnmergedTree = true).fetchSemanticsNodes().isEmpty()

    @Test
    fun theAppDoesNotOfferToSendYet() {
        assertFalse("no server for reports yet", AnswerReports.SEND_TO_STARKLLM)
        show(fontScale = 1.3f) { _, _ -> Answer(saved, onReport = { _, _, _ -> }) }
        compose.onNodeWithTag("report-button").performClick()
        assertTrue(none("report-send-also"))
        assertTrue(none("report-send-text"))
        compose.onNodeWithTag("contact").performScrollTo()
        compose.onNodeWithText(CONTACT_ADDRESS, substring = true, useUnmergedTree = true).assertExists()
        compose.onNodeWithText("14", substring = true, useUnmergedTree = true).assertExists()
    }

    @Test
    fun onceOfferedTheExactTextIsShownAndOnlyThatIsSent() {
        show(fontScale = 1.3f) { _, _ -> ReportSheet(saved, onClose = {}, onSend = { sentTexts += it }) { r, n -> marked += r to n } }
        compose.onNodeWithTag("report-wrong").performClick()
        compose.onNodeWithTag("report-note").performScrollTo().performTextInput("It is the 4th")
        assertTrue("unticked", none("report-send-text"))
        compose.onNodeWithTag("report-send-also").performScrollTo().performClick()
        val expected = AnswerReports.sendText(saved.text, "wrong", "It is the 4th", BuildConfig.VERSION_NAME)
        assertTrue("shown before sending", nodesWithText(expected).isNotEmpty())
        compose.onNodeWithTag("report-send").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(listOf<Pair<String?, String>>("wrong" to "It is the 4th"), marked)
        assertEquals(listOf(expected), sentTexts)
    }

    @Test
    fun theQuestionIsAddedOnlyWhenTickedAndShownFirst() {
        val question = "When is the letter due?"
        show(fontScale = 1.3f) { _, _ -> ReportSheet(saved, question, onClose = {}, onSend = { sentTexts += it }) { r, n -> marked += r to n } }
        compose.onNodeWithTag("report-wrong").performClick()
        assertTrue("only after Also send", none("report-send-question"))
        compose.onNodeWithTag("report-send-also").performScrollTo().performClick()
        val without = AnswerReports.sendText(saved.text, "wrong", "", BuildConfig.VERSION_NAME)
        assertTrue("unticked: no question", nodesWithText(without).isNotEmpty())
        compose.onNodeWithTag("report-send-question").performScrollTo().performClick()
        val with = AnswerReports.sendText(saved.text, "wrong", "", BuildConfig.VERSION_NAME, question)
        assertTrue("ticked: the question in the shown text", nodesWithText(with).isNotEmpty())
        compose.onNodeWithTag("report-send").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(listOf(with), sentTexts)
    }

    @Test
    fun tickedBeforeAReasonTheSheetDoesNotSayNothingIsSent() {
        show(fontScale = 1.3f) { _, _ -> ReportSheet(saved, onClose = {}, onSend = { sentTexts += it }) { r, n -> marked += r to n } }
        compose.onNodeWithTag("report-where").performScrollTo()
        compose.onNodeWithTag("report-send-also").performScrollTo().performClick()
        assertTrue("no reason yet: no preview", none("report-send-text"))
        assertTrue("and not \"nothing is sent anywhere else\" beside the ticked box", none("report-where"))
        compose.onNodeWithTag("report-send-also").performScrollTo().performClick()
        compose.onNodeWithTag("report-where").performScrollTo()
    }

    @Test
    fun notTickedNothingIsSent() {
        show { _, _ -> ReportSheet(saved, onClose = {}, onSend = { sentTexts += it }) { r, n -> marked += r to n } }
        compose.onNodeWithTag("report-offensive").performClick()
        compose.onNodeWithTag("report-send").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(1, marked.size)
        assertTrue(sentTexts.isEmpty())
    }
}
