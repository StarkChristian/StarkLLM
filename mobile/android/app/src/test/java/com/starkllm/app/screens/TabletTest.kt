package com.starkllm.app.screens

import android.Manifest
import android.content.Intent
import android.provider.Settings
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.hasAnyAncestor
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.isDialog
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.ui.CappedWidth
import com.starkllm.app.ui.EmptyChat
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.InfoBanner
import com.starkllm.app.ui.MaxContentWidth
import com.starkllm.app.ui.PairScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.robolectric.Shadows.shadowOf

/** A tablet (the Huawei MatePad Pro of the test: 2800 x 1840 px at 360 dpi) and the phone it must not change for */
class TabletTest : ScreenTest() {
    private var density = 1f

    private fun home(device: String) = show(device = device, fontScale = 1f) { a, vm ->
        val d = LocalDensity.current
        SideEffect { density = d.density }
        CappedWidth { HomeScreen(Demo.state(), vm, a, openDrawer = {}, focusAsk = 0) }
    }

    @Test
    fun onATabletTheContentIsCappedAndCentred() {
        home(MATEPAD)
        val window = activity.window.decorView.width.toFloat()
        val photo = compose.onNodeWithTag("photo-letter").fetchSemanticsNode().boundsInRoot
        val cap = MaxContentWidth.value * density
        assertTrue("the window is wider than the cap: $window", window > cap * 1.2f)
        assertTrue("the button is at most the cap wide: ${photo.width}", photo.width <= cap + 1f)
        assertEquals("centred", window / 2f, (photo.left + photo.right) / 2f, 2f)
        screenshot("tablet-home")
    }

    @Test
    fun aPhoneIsNotChanged() {
        home(FLIP5)
        val window = activity.window.decorView.width.toFloat()
        val photo = compose.onNodeWithTag("photo-letter").fetchSemanticsNode().boundsInRoot
        assertTrue("the content is narrower than the cap on a phone", window < MaxContentWidth.value * density)
        assertTrue("the button spans the phone's width: $photo", photo.left < window * 0.08f && photo.right > window * 0.92f)
    }

    @Test
    fun theTabletSaysDeviceAndThePhoneSaysPhone() {
        show(device = MATEPAD) { _, _ -> }
        assertEquals("Dieses Gerät entkoppeln", activity.getString(R.string.unpair))
        // "Settings > Phone" is the name of the PC's menu: it stays
        assertTrue(activity.getString(R.string.error_not_allowed).contains("Einstellungen > Telefon"))
        assertTrue(activity.getString(R.string.error_not_allowed).contains("dieses Gerät"))
        show(device = FLIP5) { _, _ -> }
        assertEquals("Dieses Telefon entkoppeln", activity.getString(R.string.unpair))
        show(device = MATEPAD.replaceFirst("de-", "en-")) { _, _ -> }
        assertEquals("Unpair this device", activity.getString(R.string.unpair))
    }

    @Test
    fun theSecondTapAfterAPermanentRefusalShowsTheSettingsDialog() {
        show(device = MATEPAD) { _, vm -> PairScreen(Demo.state().copy(link = null, links = emptyList(), screen = Screen.Pair), vm) }
        shadowOf(activity.application).denyPermissions(Manifest.permission.CAMERA)
        // the first tap asks Android (the app has not asked before)
        compose.onNodeWithText(activity.getString(R.string.scan_button)).performClick()
        compose.waitForIdle()
        assertNotNull("the permission prompt was started", shadowOf(activity).nextStartedActivity)
        compose.onNodeWithText(activity.getString(R.string.permission_title)).assertDoesNotExist()
        // Android answered "no" for good (HarmonyOS: after one refusal): the app knows it asked, and there is nothing to explain
        assertTrue(AppPrefs(activity).askedFor(Manifest.permission.CAMERA))
        compose.onNodeWithText(activity.getString(R.string.scan_button)).performClick()
        compose.waitForIdle()
        compose.onNodeWithText(activity.getString(R.string.permission_title)).assertIsDisplayed()
        assertNull("no prompt that never comes", shadowOf(activity).nextStartedActivity)
        // the dialog's button (the note under the scan button has one too)
        compose.onNode(hasText(activity.getString(R.string.open_settings)) and hasAnyAncestor(isDialog())).performClick()
        val intent = shadowOf(activity).nextStartedActivity
        assertEquals(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, intent.action)
        assertEquals("package:${activity.packageName}", intent.data.toString())
    }

    @Test
    fun theInfoBannerIsAtTheTopAndReadOutByTalkBack() {
        var dismissed = false
        show(device = MATEPAD) { _, _ -> CappedWidth { InfoBanner("Gesendet an „Briefe“.") { dismissed = true } } }
        val banner = compose.onNodeWithTag("info-banner").fetchSemanticsNode()
        assertTrue("at the top: ${banner.boundsInRoot}", banner.boundsInRoot.top < activity.window.decorView.height / 6f)
        assertEquals(LiveRegionMode.Polite, banner.config.getOrNull(SemanticsProperties.LiveRegion))
        compose.onNodeWithContentDescription(activity.getString(R.string.close)).performClick()
        assertTrue(dismissed)
        assertFalse(banner.boundsInRoot.isEmpty)
    }

    // #572: sideways with the keyboard up, the room above the question field is small although the screen is tall; the
    // hint slid under the field (Lucy took its place). Now Lucy gives way and the hint stays whole above the field.
    @Test
    fun theEmptyChatHintStaysAboveTheQuestionFieldWithTheKeyboardUp() {
        for (language in listOf("en", "fa")) {
            show(device = "$language-w1244dp-h818dp-land-360dpi", fontScale = 1f) { _, _ ->
                Column(Modifier.fillMaxWidth().height(330.dp)) {
                    EmptyChat(Modifier.weight(1f)) {}
                    Box(Modifier.fillMaxWidth().height(64.dp).testTag("field"))
                }
            }
            val hint = compose.onNodeWithTag("empty-chat-hint").fetchSemanticsNode()
            val field = compose.onNodeWithTag("field").fetchSemanticsNode().boundsInRoot
            assertTrue("$language: the hint ${hint.boundsInRoot} ends above the field $field", hint.boundsInRoot.bottom <= field.top + 0.5f)
            assertTrue("$language: the hint is seen whole", hint.boundsInRoot.top >= 0f && !hint.boundsInRoot.isEmpty)
            compose.onNodeWithContentDescription(activity.getString(R.string.lucy)).assertDoesNotExist()
            // the examples shown are seen whole above the field: none is cut by it (tablet round 15 Dec 2026)
            val shown = compose.onAllNodesWithTag("example-question").fetchSemanticsNodes().map { it.boundsInRoot }.filter { !it.isEmpty }
            assertTrue("$language: at least one example is shown", shown.isNotEmpty())
            shown.forEach { assertTrue("$language: the example $it ends above the field $field", it.bottom <= field.top + 0.5f) }
            screenshot("tablet-empty-chat-keyboard-$language")
        }
        // with room, Lucy is there
        show(device = "en-w1244dp-h818dp-land-360dpi", fontScale = 1f) { _, _ -> Column(Modifier.fillMaxWidth().height(600.dp)) { EmptyChat(Modifier.weight(1f)) {} } }
        compose.onNodeWithContentDescription(activity.getString(R.string.lucy)).assertExists()
        assertEquals(3, compose.onAllNodesWithTag("example-question").fetchSemanticsNodes().count { !it.boundsInRoot.isEmpty })
    }

    companion object {
        /** HUAWEI MatePad Pro, portrait: 1840 x 2800 px at 360 dpi (818 x 1244 dp), German */
        const val MATEPAD = "de-w818dp-h1244dp-port-360dpi"
    }
}
