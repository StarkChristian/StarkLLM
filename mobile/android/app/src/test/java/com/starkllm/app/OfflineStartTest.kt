package com.starkllm.app

import android.app.Application
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.Workspace
import com.starkllm.app.data.phoneToday
import com.starkllm.app.pc.FakeAndroidKeyStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** What the phone keeps of a PC for a start without it (#668): its workspaces and its open deadlines */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class OfflineStartTest {
    private val prefs = AppPrefs(ApplicationProvider.getApplicationContext<Application>())
    private val briefe = Workspace(1, "Briefe")
    private val steuer = Workspace(2, "Steuer")

    @Before
    fun keystore() = FakeAndroidKeyStore.install()

    @Test
    fun theWorkspacesAreKeptForEachPc() {
        assertNull("never read", prefs.workspacesOf("pc-a"))
        prefs.keepWorkspaces("pc-a", listOf(briefe, steuer))
        prefs.keepWorkspaces("pc-b", listOf(Workspace(9, "Büro")))
        assertEquals(listOf(briefe, steuer), prefs.workspacesOf("pc-a"))
        prefs.forgetWorkspaces("pc-b")
        assertNull("an unpaired PC leaves nothing", prefs.workspacesOf("pc-b"))
        assertEquals(listOf(briefe, steuer), prefs.workspacesOf("pc-a"))
    }

    @Test
    fun aStartWithoutThePcOpensNewChatsInTheWorkspaceUsedLast() {
        prefs.keepWorkspaces("pc-a", listOf(briefe, steuer))
        val s = UiState(workspaceId = 2).withKept(prefs, "pc-a")
        assertEquals(steuer, s.workspace)
        assertTrue(s.workspacesKept)
        assertFalse("the PC is still asked for them", s.workspacesRead)
    }

    @Test
    fun workspacesReadFromThePcStay() {
        prefs.keepWorkspaces("pc-a", listOf(briefe))
        val s = UiState(workspaces = listOf(steuer)).withKept(prefs, "pc-a")
        assertEquals(listOf(steuer), s.workspaces)
        assertFalse(s.workspacesKept)
        assertTrue(s.workspacesRead)
    }

    @Test
    fun theKeptDeadlinesAreShownAndMarked() {
        assertFalse(prefs.deadlinesKept)
        val none = UiState().withKept(prefs, "pc-a")
        assertNull("never read: Loading", none.deadlines)
        assertFalse(none.deadlinesKept)
        val today = phoneToday()
        // kept yesterday as "today": counted again for this day
        prefs.cachedDeadlines = listOf(Deadline("a", today.minusDays(1).toString(), sender = "Finanzamt", state = "today"))
        val s = UiState().withKept(prefs, "pc-a")
        assertTrue(s.deadlinesKept)
        assertEquals("overdue", s.deadlines!!.single().state)
        prefs.forgetDeadlines()
        assertFalse("another PC: none of the PC before", prefs.deadlinesKept)
        assertNull(UiState().withKept(prefs, "pc-a").deadlines)
    }

    @Test
    fun noOpenDeadlinesIsAnAnswerToo() {
        prefs.cachedDeadlines = emptyList()
        val s = UiState().withKept(prefs, "pc-a")
        assertEquals("no Loading for ever", emptyList<Deadline>(), s.deadlines)
        assertTrue(s.deadlinesKept)
    }
}
