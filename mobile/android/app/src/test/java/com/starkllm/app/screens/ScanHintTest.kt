package com.starkllm.app.screens

import androidx.compose.ui.test.onNodeWithText
import com.starkllm.app.R
import com.starkllm.app.ui.SCAN_HELP_AFTER_MS
import com.starkllm.app.ui.ScanHint
import org.junit.Test

/** The line under the camera picture: after a while without a code it says what helps (a darker screen, the link) */
class ScanHintTest : ScreenTest() {
    @Test
    fun afterAWhileItSaysWhatHelps() {
        compose.mainClock.autoAdvance = false
        show { _, _ -> ScanHint(notACode = false) }
        compose.mainClock.advanceTimeBy(SCAN_HELP_AFTER_MS - 2_000)
        compose.onNodeWithText(activity.getString(R.string.scan_hint)).assertExists()
        compose.mainClock.advanceTimeBy(3_000)
        compose.onNodeWithText(activity.getString(R.string.scan_help)).assertExists()
    }

    @Test
    fun aWrongCodeIsStillSaidSo() {
        compose.mainClock.autoAdvance = false
        show { _, _ -> ScanHint(notACode = true) }
        compose.mainClock.advanceTimeBy(SCAN_HELP_AFTER_MS + 1_000)
        compose.onNodeWithText(activity.getString(R.string.not_a_starkllm_code)).assertExists()
    }
}
