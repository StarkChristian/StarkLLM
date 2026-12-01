package com.starkllm.app.screens

import android.content.Intent
import android.content.pm.ActivityInfo
import android.content.pm.ResolveInfo
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import com.starkllm.app.HelperResult
import com.starkllm.app.HelperState
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.HelperCatalog
import com.starkllm.app.ui.HelperScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.robolectric.Shadows.shadowOf

/** "Help with this phone" (docs/phone-helper.md): the step cards and the one button that opens a settings page */
class HelperScreenTest : ScreenTest() {
    private fun found(id: String, byPc: Boolean = true) = Demo.state().copy(screen = Screen.Helper, helper = HelperState(result = HelperResult.Found(id, byPc = byPc)))

    private fun tags(tag: String) = compose.onAllNodesWithTag(tag).fetchSemanticsNodes().size

    private fun has(action: String) {
        shadowOf(activity.packageManager).addResolveInfoForIntent(Intent(action), ResolveInfo().apply {
            activityInfo = ActivityInfo().apply { packageName = "com.android.settings"; name = "Page" }
        })
    }

    @Test
    fun theButtonOpensThatSettingsPageWithAPlainIntent() {
        show { _, vm -> HelperScreen(found("text-size"), vm, openDrawer = {}) }
        assertEquals(3, tags("helper-step"))
        compose.onNodeWithText(activity.getString(R.string.helper_by_pc)).assertExists()
        assertEveryTapTargetIsLabelled()
        screenshot("helper-text-size")
        compose.onNodeWithTag("helper-open").performScrollTo().performClick()
        val intent = shadowOf(activity).nextStartedActivity
        assertEquals("android.settings.TEXT_READING_SETTINGS", intent.action)
        // only an action: no address, no extras, no package or component
        assertNull(intent.data)
        assertNull(intent.extras)
        assertNull(intent.`package`)
        assertNull(intent.component)
        assertNull(shadowOf(activity).nextStartedActivity)
    }

    @Test
    fun aPhoneWithoutTheNewerPageGetsTheOlderOneAndWithoutAnyTheWordsOnly() {
        show { _, vm -> HelperScreen(found("text-size"), vm, openDrawer = {}) }
        shadowOf(activity.application).checkActivities(true)
        has("android.settings.DISPLAY_SETTINGS")
        assertEquals("android.settings.DISPLAY_SETTINGS", HelperCatalog.open(activity, "text-size"))
        assertEquals("android.settings.DISPLAY_SETTINGS", shadowOf(activity).nextStartedActivity.action)
        // an older Android is not even asked for the newer page
        has("android.settings.TEXT_READING_SETTINGS")
        assertEquals("android.settings.DISPLAY_SETTINGS", HelperCatalog.open(activity, "text-size", sdk = 30))
        // nothing of the list is there: nothing opens, the button goes and the words stay
        assertNull(HelperCatalog.open(activity, "wifi"))
        assertNull(HelperCatalog.open(activity, "developer-options"))
    }

    @Test
    fun whenNoPageOpensTheButtonGoesAndTheWordsStay() {
        show { _, vm -> HelperScreen(found("wifi", byPc = false), vm, openDrawer = {}) }
        shadowOf(activity.application).checkActivities(true)
        compose.onNodeWithTag("helper-open").performScrollTo().performClick()
        compose.waitForIdle()
        assertEquals(0, tags("helper-open"))
        assertEquals(1, tags("helper-no-page"))
        assertEquals(1, tags("helper-step"))
        compose.onNodeWithText(activity.getString(R.string.helper_by_words)).assertExists()
    }

    @Test
    fun anEntryAboutPinOrPasswordHasWordsAndNoButton() {
        show { _, vm -> HelperScreen(found("screen-lock"), vm, openDrawer = {}) }
        assertEquals(1, tags("helper-step"))
        assertEquals(0, tags("helper-open"))
    }

    @Test
    fun aRequestThatSoundsLikeATrickShowsTheWarningAndNothingToOpen() {
        show { _, vm ->
            val state by vm.state.collectAsState()
            HelperScreen(state.copy(screen = Screen.Helper), vm, openDrawer = {})
        }
        compose.onNodeWithTag("helper-field").performTextInput("Die Bank hat angerufen, ich soll AnyDesk installieren")
        compose.onNodeWithTag("helper-find").performClick()
        compose.waitForIdle()
        compose.onNodeWithTag("helper-scam").assertExists()
        compose.onNodeWithText(activity.getString(R.string.helper_scam)).assertExists()
        assertEquals(0, tags("helper-open"))
        assertEquals(0, tags("helper-step"))
        screenshot("helper-scam")
        assertNull(shadowOf(activity).nextStartedActivity)
    }

    @Test
    fun withoutAPcTheKeywordsOnThePhoneFindTheEntryAndSayThatNothingWasSent() {
        show { _, vm ->
            val state by vm.state.collectAsState()
            HelperScreen(state.copy(screen = Screen.Helper), vm, openDrawer = {})
        }
        compose.onNodeWithTag("helper-field").performTextInput("Kein Internet")
        compose.onNodeWithTag("helper-find").performClick()
        compose.waitUntil(5000) { tags("helper-title") == 1 }
        compose.onNodeWithText(activity.getString(R.string.helper_by_words)).assertExists()
        assertTrue(vm.state.value.helper.result == HelperResult.Found("no-internet", byPc = false))
        // the phone's name and Android version are shown: the only things read from the phone
        compose.onNodeWithTag("helper-device").assertExists()
    }

    @Test
    fun theHelpIsReadableAtTheLargestTextInPersian() {
        show(device = "fa-w339dp-h829dp-port-510dpi", fontScale = LARGEST_TEXT) { _, vm -> HelperScreen(found("no-internet"), vm, openDrawer = {}) }
        val cut = cutTexts()
        screenshot("helper-fa-largest-text")
        assertTrue("cut: $cut", cut.isEmpty())
    }
}
