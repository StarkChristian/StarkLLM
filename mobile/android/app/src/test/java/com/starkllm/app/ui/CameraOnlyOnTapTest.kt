package com.starkllm.app.ui

import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.junit4.StateRestorationTester
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/**
 * The pairing camera opens only on a tap: when the page is made anew (back from Settings or another app, or the app
 * restored by Android) it stays closed. In the 2.10 tablet test the camera sometimes started with the pairing page.
 */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class CameraOnlyOnTapTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun anOpenCameraIsClosedWhenThePageIsMadeAnew() {
        val restore = StateRestorationTester(compose)
        var open: (() -> Unit)? = null
        restore.setContent {
            var camera by rememberCameraOpen()
            open = { camera = true }
            Text(if (camera) "camera open" else "camera closed")
        }
        compose.onNodeWithText("camera closed").assertExists()
        compose.runOnIdle { open!!() }
        compose.onNodeWithText("camera open").assertExists()
        restore.emulateSavedInstanceStateRestore()
        compose.onNodeWithText("camera closed").assertExists()
    }
}
