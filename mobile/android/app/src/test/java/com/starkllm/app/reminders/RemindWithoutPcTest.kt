package com.starkllm.app.reminders

import android.app.Application
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.data.AppPrefs
import com.starkllm.app.data.Deadline
import com.starkllm.app.data.phoneToday
import com.starkllm.app.pc.FakeAndroidKeyStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Reminders while the PC is switched off or the phone is away from home: from the deadlines kept on the phone */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class RemindWithoutPcTest {
    private val prefs = AppPrefs(ApplicationProvider.getApplicationContext<Application>())
    private val today = phoneToday()

    @Before
    fun keystore() = FakeAndroidKeyStore.install()

    @Test
    fun nothingWasEverReadSoNothingIsReminded() {
        assertNull(remindFrom(prefs, read = null))
    }

    @Test
    fun aListReadFromThePcIsKeptAndUsed() {
        val read = listOf(
            Deadline("tax", today.plusDays(2).toString(), sender = "Finanzamt", state = "soon", days = 2),
            Deadline("paid", today.toString(), state = "today", done = true),
        )
        assertEquals(listOf("tax"), remindFrom(prefs, read)!!.map { it.key })
        // the next run cannot reach the PC: the same list, from the phone
        assertEquals(listOf("tax"), remindFrom(prefs, read = null)!!.map { it.key })
    }

    @Test
    fun withThePcOffTheKeptListIsCountedForTodaySoADeadlineThatWasSoonIsDueToday() {
        // read three days ago as "in 3 days" and "in 9 days"; the PC has been off since
        prefs.cachedDeadlines = listOf(
            Deadline("rent", today.toString(), sender = "Vermieter", state = "soon", days = 3),
            Deadline("insurance", today.plusDays(6).toString(), state = "upcoming", days = 9),
            Deadline("old", today.minusDays(40).toString(), state = "upcoming", days = 10),
        )
        val open = remindFrom(prefs, read = null)!!
        val rent = open.first { it.key == "rent" }
        assertEquals("today", rent.state)
        assertEquals(0, rent.days)
        assertEquals("soon", open.first { it.key == "insurance" }.state)
        // what is due today is reminded first; overdue for longer than two weeks gets no new reminder
        assertEquals(listOf("rent", "insurance"), toRemind(open).map { it.key })
    }

    @Test
    fun anotherPcForgetsTheKeptListSoItsDeadlinesAreNotReminded() {
        prefs.cachedDeadlines = listOf(Deadline("rent", today.toString(), state = "today"))
        prefs.forgetDeadlines()
        assertNull(remindFrom(prefs, read = null))
    }
}
