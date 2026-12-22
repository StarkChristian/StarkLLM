package com.starkllm.app.screens

import android.content.Intent
import android.provider.CalendarContract
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.test.assertIsNotSelected
import androidx.compose.ui.test.assertIsSelected
import androidx.compose.ui.test.onAllNodesWithTag
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.starkllm.app.R
import com.starkllm.app.Screen
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.CalendarChoice
import com.starkllm.app.ui.ChatScreen
import com.starkllm.app.ui.Dates
import com.starkllm.app.ui.DeadlinesScreen
import com.starkllm.app.ui.HomeScreen
import com.starkllm.app.ui.SettingsScreen
import com.starkllm.app.ui.ThisPcScreen
import com.starkllm.app.ui.WorkspacesScreen
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.robolectric.Shadows.shadowOf
import java.time.LocalDate
import java.time.ZoneId

class OtherScreensTest : ScreenTest() {
    @Test
    fun deadlinesOfferTheCalendarWithTheDateFilledIn() {
        show { a, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        assertEquals(4, compose.onAllNodesWithTag("add-to-calendar").fetchSemanticsNodes().size)
        screenshot("deadlines")
        compose.onAllNodesWithTag("add-to-calendar").onFirst().performClick()
        val intent = shadowOf(activity).nextStartedActivity
        assertEquals(Intent.ACTION_INSERT, intent.action)
        assertEquals(CalendarContract.Events.CONTENT_URI, intent.data)
        assertTrue(intent.getBooleanExtra(CalendarContract.EXTRA_EVENT_ALL_DAY, false))
        assertEquals("Stadtwerke Musterstadt Energie- und Wasserversorgung GmbH · 486,00 EUR", intent.getStringExtra(CalendarContract.Events.TITLE))
        val begin = LocalDate.parse("2026-11-20").atStartOfDay(ZoneId.systemDefault()).toInstant().toEpochMilli()
        assertEquals(begin, intent.getLongExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, 0))
    }

    @Test
    fun deadlinesAtTheLargestTextKeepTheirButtonsAndDates() {
        show(device = FLIP5_LARGEST, fontScale = LARGEST_TEXT) { a, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        val cut = cutTexts()
        println("deadlines, largest text and display size, cut texts: $cut")
        screenshot("deadlines-largest-text")
        val keep = listOf(R.string.add_to_calendar, R.string.mark_done, R.string.deadline_overdue, R.string.deadline_today).map { activity.getString(it) }
        assertTrue("cut: $cut", cut.none { c -> keep.any { c.contains(it) } })
    }

    /** Flip5 with the owner's large text, 19 Dec: "bitte zahlen S...", "der Famil..." and "auf dem ..." were cut */
    @Test
    fun longSentencesNamesAndHintsWrapInsteadOfBeingCut() {
        val sentence = "Finanzamt Musterstadt Einkommensteuerbescheid 2025 Sehr geehrte Frau Mustermann, bitte zahlen Sie 312,40 EUR " +
            "bis zum 22.12.2026 auf das Konto der Finanzkasse und geben Sie dabei Ihre Steuernummer an."
        val deadline = com.starkllm.app.data.Deadline("long", "2026-12-22", text = sentence, filename = "bescheid.txt", workspaceId = 1, state = "soon")
        show { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines, deadlines = listOf(deadline)), vm, openDrawer = {}) }
        assertTrue(nodesWithText(sentence).isNotEmpty())
        assertTrue("${cutTexts()}", cutTexts().none { it.startsWith("deadline-quote") })
        close()
        val name = "Stadtwerke & Versicherungen der Familie Mustermann"
        show { _, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces, workspaces = listOf(com.starkllm.app.data.Workspace(1, name))), vm, openDrawer = {}) }
        assertTrue(nodesWithText(name).isNotEmpty())
        assertTrue("${cutTexts()}", cutTexts().none { name in it })
        close()
        show { a, vm -> ThisPcScreen(Demo.state().copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
        val hint = activity.getString(R.string.privacy_open_hint)
        assertTrue("${cutTexts()}", cutTexts().none { hint in it })
    }

    @Test
    fun theAppLockChangesOnlyAfterThePersonConfirmed() {
        show { _, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        vm.changeAppLock(true) { ok -> ok() }
        assertTrue(vm.state.value.appLock)
        var asked = 0
        vm.changeAppLock(false) { asked++ }                  // refused or cancelled: the fingerprint was not given
        assertEquals(1, asked)
        assertTrue("switched off without the person", vm.state.value.appLock)
        vm.changeAppLock(false) { ok -> ok() }
        assertEquals(false, vm.state.value.appLock)
    }

    @Test
    fun deadlinesAreLabelledForTalkBack() {
        show { a, vm -> DeadlinesScreen(Demo.state().copy(screen = Screen.Deadlines), vm, openDrawer = {}) }
        assertEveryTapTargetIsLabelled()
    }

    @Test
    fun aChatShowsItsWaitingQuestionWithCancel() {
        val state = Demo.state(online = false, queue = Demo.queue).copy(screen = Demo.chat, lines = Demo.chatLines)
        show { a, vm -> ChatScreen(state, vm, Demo.chat, a) }
        // only the question of this chat (chat 7), not the one for a new chat
        assertEquals(1, compose.onAllNodesWithTag("waiting-question").fetchSemanticsNodes().size)
        compose.onNodeWithText(Demo.queue[1].text).assertExists()
        assertEveryTapTargetIsLabelled()
        screenshot("chat-queue")
    }

    // #572: a question asked in a new chat while the PC cannot be reached waits in that chat, which stays open
    @Test
    fun aNewChatShowsTheQuestionItKept() {
        val chat = Screen.Chat(Demo.workspace, null, "", Screen.Home, nonce = 2, kept = listOf("q1"))
        val state = Demo.state(online = false, queue = Demo.queue).copy(screen = chat, lines = emptyList())
        show { a, vm -> ChatScreen(state, vm, chat, a) }
        assertEquals(1, compose.onAllNodesWithTag("waiting-question").fetchSemanticsNodes().size)
        compose.onNodeWithText(Demo.queue[0].text).assertExists()
        // another new chat does not show it
        val other = chat.copy(nonce = 3, kept = emptyList())
        show { a, vm -> ChatScreen(state.copy(screen = other), vm, other, a) }
        assertEquals(0, compose.onAllNodesWithTag("waiting-question").fetchSemanticsNodes().size)
    }

    @Test
    fun thisPcSettingsAndWorkspacesAreLabelledForTalkBack() {
        show { a, vm -> ThisPcScreen(Demo.state().copy(screen = Screen.ThisPc), vm, a, openDrawer = {}) }
        assertEveryTapTargetIsLabelled()
        compose.onNodeWithTag("photo-letter", useUnmergedTree = true).assertDoesNotExist()
    }

    @Test
    fun settingsAreLabelledForTalkBack() {
        show { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
        assertEveryTapTargetIsLabelled()
    }

    @Test
    fun theCalendarIsChosenInTheSettings() {
        show { a, vm ->
            val state by vm.state.collectAsState()
            SettingsScreen(state.copy(screen = Screen.Settings), vm, a, openDrawer = {})
        }
        compose.onNodeWithTag("calendar-auto").performScrollTo().assertIsSelected()
        compose.onNodeWithTag("calendar-persian").performScrollTo().performClick().assertIsSelected()
        compose.onNodeWithTag("calendar-auto").assertIsNotSelected()
        assertEquals(CalendarChoice.PERSIAN, AppPrefs(activity).calendar)
        assertEquals(CalendarChoice.PERSIAN, vm.state.value.calendar)
        assertEveryTapTargetIsLabelled()
        screenshot("settings-calendar")
    }

    @Test
    fun settingsInPersianOfferTheCalendars() {
        show(device = FLIP5.replaceFirst("de-", "fa-")) { a, vm -> SettingsScreen(Demo.state().copy(screen = Screen.Settings), vm, a, openDrawer = {}) }
        compose.onNodeWithTag("calendar-islamic-umalqura").performScrollTo()
        screenshot("settings-calendar-fa")
    }

    @Test
    fun deadlinesAndHomeFollowTheCalendar() {
        val state = Demo.state().copy(screen = Screen.Deadlines, calendar = CalendarChoice.ISLAMIC)
        show { a, vm -> DeadlinesScreen(state, vm, openDrawer = {}) }
        assertEquals(1, compose.onAllNodesWithText(Dates.deadline("2026-11-20", java.util.Locale.GERMANY, CalendarChoice.ISLAMIC)).fetchSemanticsNodes().size)
        screenshot("deadlines-islamic")
    }

    @Test
    fun theHomeCardKeepsBothDatesAndTheUrgency() {
        show { a, vm -> HomeScreen(Demo.state().copy(calendar = CalendarChoice.ISLAMIC), vm, a, openDrawer = {}, focusAsk = 0) }
        val cut = cutTexts()
        assertTrue("cut: $cut", cut.none { it.startsWith("deadline-when") })
        screenshot("home-islamic")
    }

    @Test
    fun workspacesAreLabelledForTalkBack() {
        show { a, vm -> WorkspacesScreen(Demo.state().copy(screen = Screen.Workspaces), vm, openDrawer = {}) }
        assertEveryTapTargetIsLabelled()
    }
}
