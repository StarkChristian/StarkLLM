package com.starkllm.app.screens

import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasTestTag
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import com.starkllm.app.R
import com.starkllm.app.data.ChatLine
import com.starkllm.app.ui.Answer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** Reporting an answer (AnswerReports.kt): only a saved answer, a reason first, the answer shown, and taking it back */
class ReportAnswerScreenTest : ScreenTest() {
    private val saved = ChatLine("assistant", "The letter is due on 3 January.", id = 7)
    private val sent = mutableListOf<Triple<Int?, String?, String>>()

    private fun answer(line: ChatLine, fontScale: Float = 1.3f) =
        show(fontScale = fontScale) { _, _ -> Answer(line, onReport = { l, reason, note -> sent += Triple(l.id, reason, note) }) }

    private fun text(id: Int) = activity.getString(id)

    @Test
    fun anAnswerNotYetSavedOnThePcHasNoReport() {
        answer(saved.copy(id = null))
        assertTrue(compose.onAllNodesWithTag("report-button").fetchSemanticsNodes().isEmpty())
    }

    @Test
    fun aReasonIsChosenFirstAndTheAnswerIsShown() {
        answer(saved)
        compose.onNodeWithTag("report-button").performClick()
        compose.onNodeWithTag("report-quote").assertExists()
        // the answer itself is on the page too: look for its words inside the sheet's quote only
        compose.onNode(hasText(saved.text, substring = true) and (hasTestTag("report-quote") or hasAnyAncestor(hasTestTag("report-quote"))),
            useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("report-send").performScrollTo().assertIsNotEnabled()
        compose.onNodeWithTag("report-wrong").performClick()
        compose.onNodeWithTag("report-note").performScrollTo().performTextInput("It is the 4th")
        compose.onNodeWithTag("report-send").performScrollTo().assertIsEnabled().performClick()
        compose.waitForIdle()
        assertEquals(listOf(Triple<Int?, String?, String>(7, "wrong", "It is the 4th")), sent)
        assertTrue("the sheet closed", compose.onAllNodesWithTag("report-sheet").fetchSemanticsNodes().isEmpty())
    }

    @Test
    fun theSheetSaysTheReportStaysOnTheComputer() {
        answer(saved)
        compose.onNodeWithTag("report-button").performClick()
        compose.onNodeWithText(text(R.string.report_where)).assertExists()
        assertEveryTapTargetIsLabelled()
    }

    @Test
    fun aReportedAnswerCanBeTakenBack() {
        answer(saved.copy(reported = true))
        compose.onNodeWithText(text(R.string.report_reported), useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("report-button").performClick()
        compose.onNodeWithTag("report-take-back").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(listOf(Triple<Int?, String?, String>(7, null, "")), sent)
    }

    @Test
    fun aReportedAnswerStartsWithItsReport() {
        answer(saved.copy(reported = true, report = com.starkllm.app.data.AnswerReport("wrong", "It is the 4th")))
        compose.onNodeWithTag("report-button").performClick()
        compose.onNodeWithText("It is the 4th", useUnmergedTree = true).assertExists()
        compose.onNodeWithTag("report-send").performScrollTo().assertIsEnabled()
    }

    @Test
    fun atTheLargestTextTheButtonsAreReached() {
        answer(saved, fontScale = LARGEST_TEXT)
        compose.onNodeWithTag("report-button").performClick()
        compose.onNodeWithTag("report-other").performScrollTo().performClick()
        compose.onNodeWithTag("report-send").performScrollTo().assertIsEnabled()
    }
}
