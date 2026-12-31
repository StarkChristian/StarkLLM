package com.starkllm.app.screens

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import com.starkllm.app.Notice
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.Problem
import com.starkllm.app.ui.PairScreen
import org.junit.Test

/**
 * After the computer did not accept the phone (refused, nobody clicked Allow in time, the code closed or wrong) the
 * pairing page says so and offers "Scan again" right under it, which opens the camera for the new code. In the 2.10
 * phone test the owner could not find where to scan again after a refused pairing.
 */
class ScanAgainTest : ScreenTest() {
    private fun pairing(notice: Notice?) = show { _, vm -> PairScreen(UiState(screen = Screen.Pair, notice = notice), vm) }

    @Test
    fun afterARefusedPairingTheCameraIsOfferedAgain() {
        pairing(Notice(Problem.PAIR_REFUSED))
        compose.onNodeWithText(activity.getString(R.string.error_pair_refused)).assertExists()
        compose.onNodeWithTag("scan-again").assertIsDisplayed()
        compose.onNodeWithText(activity.getString(R.string.scan_again)).assertExists()
    }

    @Test fun alsoWhenNobodyAllowedInTime() = offered(Problem.PAIR_TIMEOUT)
    @Test fun alsoWhenTheCodeClosed() = offered(Problem.CODE_CLOSED)
    @Test fun alsoWhenTheCodeWasWrong() = offered(Problem.WRONG_CODE)

    private fun offered(problem: Problem) {
        pairing(Notice(problem))
        compose.onNodeWithTag("scan-again").assertExists()
    }

    @Test
    fun notWhenTheCodeStillHolds() {
        // another phone is being paired: the same code works a moment later (Pair again, not a new scan)
        pairing(Notice(Problem.PAIR_BUSY))
        compose.onNodeWithTag("scan-again").assertDoesNotExist()
    }

    @Test
    fun notBeforeAnyTry() {
        pairing(null)
        compose.onNodeWithTag("scan-again").assertDoesNotExist()
    }
}
