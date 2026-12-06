package com.starkllm.app.screens

import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.Paint
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.starkllm.app.HelperResult
import com.starkllm.app.HelperState
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.UiState
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.look.Look
import com.starkllm.app.look.LookBox
import com.starkllm.app.look.LookService
import com.starkllm.app.look.LookSession
import com.starkllm.app.look.LookStep
import com.starkllm.app.look.LookUi
import com.starkllm.app.ui.HelperScreen
import com.starkllm.app.ui.SettingsScreen
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test
import org.robolectric.Shadows.shadowOf
import java.io.ByteArrayOutputStream

/** "Look with me" (docs/phone-helper.md, stage 2; experimental): what the user is told and shown */
class LookScreenTest : ScreenTest() {
    private fun state(look: Boolean = true, via: String = "home"): UiState {
        val s = Demo.state()
        return s.copy(screen = Screen.Helper, lookWithMe = true, hello = s.hello?.copy(look = look, via = via, viaRelay = via == "relay"),
            helper = HelperState(result = HelperResult.Found("text-size", byPc = true)))
    }

    private fun tags(tag: String) = compose.onAllNodesWithTag(tag).fetchSemanticsNodes().size

    /** an invented settings page as a JPEG, as the service would hold it in memory */
    private fun screenPicture(): ByteArray {
        val b = Bitmap.createBitmap(360, 800, Bitmap.Config.ARGB_8888)
        val c = Canvas(b)
        c.drawColor(Color.WHITE)
        val p = Paint().apply { color = Color.DKGRAY; textSize = 28f }
        listOf("Settings", "Network", "Display", "Sound", "Apps").forEachIndexed { i, t -> c.drawText(t, 30f, 120f + i * 90f, p) }
        return ByteArrayOutputStream().also { b.compress(Bitmap.CompressFormat.JPEG, 80, it) }.toByteArray()
    }

    @After
    fun reset() {
        Look.state.value = LookUi()
        Look.send = null
    }

    @Test
    fun aUsualBuildShowsNothingOfLookWithMeAndItIsOffInTheSettings() {
        show { a, vm -> HelperScreen(state(), vm, openDrawer = {}) }
        assertEquals("the build flag is off", 0, tags("look-card"))
        assertFalse(AppPrefs(activity).lookWithMe)
        assertFalse(vm.state.value.lookWithMe)
    }

    @Test
    fun theSettingsOfAUsualBuildHaveNoSwitchForIt() {
        show { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
        assertEquals(0, compose.onAllNodes(androidx.compose.ui.test.hasText(activity.getString(R.string.look_title))).fetchSemanticsNodes().size)
    }

    @Test
    fun beforeItStartsTheUserIsToldWhatHappensAndThatOtherPeoplesNamesMayBeOnTheScreen() {
        show { _, vm -> HelperScreen(state(), vm, openDrawer = {}, look = true) }
        compose.onNodeWithTag("look-people").performScrollTo().assertExists()
        compose.onNodeWithText(activity.getString(R.string.look_people)).assertExists()
        compose.onNodeWithText(activity.getString(R.string.look_intro)).assertExists()
        compose.onNodeWithTag("look-start").assertIsEnabled()
        assertEquals(0, tags("look-only-home"))
        assertEveryTapTargetIsLabelled()
        screenshot("look-before")
    }

    @Test
    fun awayFromHomeOrWithAPcThatDoesNotLookItCannotBeStarted() {
        for (s in listOf(state(via = "relay"), state(via = "direct"), state(look = false), state().copy(hello = null))) {
            show { _, vm -> HelperScreen(s, vm, openDrawer = {}, look = true) }
            compose.onNodeWithTag("look-start").performScrollTo().assertIsNotEnabled()
            assertEquals(1, tags("look-only-home"))
            close()
        }
    }

    @Test
    fun theStepIsShownOnThePictureInsideTheAppWithStopAlwaysThere() {
        Look.state.value = LookUi(active = true, endsAt = System.currentTimeMillis() + 120_000, picture = screenPicture(),
            step = LookStep(LookStep.Kind.STEP, "Tippen Sie auf „Display“.", LookBox(0.05f, 0.33f, 0.6f, 0.07f)))
        show { _, vm -> HelperScreen(state(), vm, openDrawer = {}, look = true) }
        compose.onNodeWithTag("look-text").performScrollTo().assertExists()
        compose.onNodeWithText("Tippen Sie auf „Display“.").assertExists()
        assertEquals(1, tags("look-picture"))
        assertEquals(0, tags("look-start"))
        compose.onNodeWithTag("look-next").assertIsEnabled()
        assertEveryTapTargetIsLabelled()
        screenshot("look-step")
        // "Stop" goes to the service, which ends the session
        compose.onNodeWithTag("look-stop").performScrollTo().performClick()
        val stop = shadowOf(activity.application).nextStartedService
        assertEquals(LookService.ACTION_STOP, stop.action)
        assertEquals(LookService::class.java.name, stop.component?.className)
    }

    @Test
    fun whileAPictureIsOnItsWayThereIsNoSecondOneAndARefusalShowsNoPicture() {
        Look.state.value = LookUi(active = true, endsAt = System.currentTimeMillis() + 60_000, phase = LookSession.Phase.WORKING)
        show { _, vm -> HelperScreen(state(), vm, openDrawer = {}, look = true) }
        compose.onNodeWithTag("look-next").performScrollTo().assertIsNotEnabled()
        compose.onNodeWithText(activity.getString(R.string.look_waiting)).assertExists()
        Look.state.value = LookUi(active = true, endsAt = System.currentTimeMillis() + 60_000, step = LookStep(LookStep.Kind.REFUSE_SENSITIVE))
        compose.waitForIdle()
        compose.onNodeWithText(activity.getString(R.string.look_refuse_sensitive)).assertExists()
        assertEquals(0, tags("look-picture"))
        Look.state.value = LookUi(active = true, endsAt = System.currentTimeMillis() + 60_000, note = LookUi.Note.BLANK)
        compose.waitForIdle()
        compose.onNodeWithText(activity.getString(R.string.look_blank)).assertExists()
    }

    @Test
    fun afterTheEndThePictureIsGoneAndTheReasonIsSaid() {
        Look.state.value = LookUi(ended = LookSession.End.LOCKED)
        show { _, vm -> HelperScreen(state(), vm, openDrawer = {}, look = true) }
        compose.onNodeWithTag("look-ended").performScrollTo().assertExists()
        compose.onNodeWithText(activity.getString(R.string.look_ended_lock)).assertExists()
        assertEquals(0, tags("look-picture"))
        assertEquals(0, tags("look-text"))
        assertNull(Look.state.value.picture)
        // without a running session "Next" and "Stop" start nothing
        vm.lookNext()
        vm.lookStop()
        assertNull(shadowOf(activity.application).nextStartedService)
    }

    @Test
    fun theCardIsReadableInPersianAtTheLargestText() {
        show(device = "fa-w339dp-h829dp-port-510dpi", fontScale = LARGEST_TEXT) { _, vm -> HelperScreen(state(), vm, openDrawer = {}, look = true) }
        val cut = cutTexts()
        screenshot("look-fa-largest-text")
        assertEquals("cut: $cut", 0, cut.size)
    }
}
