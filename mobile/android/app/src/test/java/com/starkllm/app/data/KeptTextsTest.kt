package com.starkllm.app.data

import android.app.Application
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.starkllm.app.pc.FakeAndroidKeyStore
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Deadlines and workspaces on the phone: encrypted, moved from an earlier version without a loss, and no crash without the key */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class KeptTextsTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()
    private val stored = app.getSharedPreferences("app", Context.MODE_PRIVATE)
    private val oldDeadlines = """[{"key":"a","date":"2099-12-03","sender":"Finanzamt","amount":"12,00 EUR","state":"upcoming","days":9}]"""
    private val oldWorkspaces = """[{"id":1,"name":"Briefe"}]"""
    private val briefe = listOf(Workspace(1, "Briefe"))

    /** a Keystore that fails */
    private val broken = object : Box {
        override fun seal(plain: String): Pair<String, String> = error("Keystore")
        override fun open(cipherText: String, iv: String): String = error("Keystore")
        override fun destroy(): Unit = error("Keystore")
    }

    @Before
    fun keystore() = FakeAndroidKeyStore.install()

    private fun nothingInClear() = stored.all.forEach { (k, v) ->
        assertFalse("$k: $v", listOf("Finanzamt", "12,00", "Briefe").any { it in v.toString() })
    }

    /** what a version without encryption left */
    private fun old() = stored.edit().putString("deadlines", oldDeadlines).putString("workspaces:pc-a", oldWorkspaces)
        .putString("workspaces:pc-b", oldWorkspaces).putString("theme", "dark").commit()

    @Test
    fun whatIsKeptIsEncrypted() {
        val prefs = AppPrefs(app)
        prefs.cachedDeadlines = listOf(Deadline("a", "2099-12-03", sender = "Finanzamt", amount = "12,00 EUR"))
        prefs.keepWorkspaces("pc-a", briefe)
        nothingInClear()
        assertEquals("Finanzamt", AppPrefs(app).cachedDeadlines.single().sender)
        assertEquals(briefe, AppPrefs(app).workspacesOf("pc-a"))
        prefs.forgetDeadlines()
        prefs.forgetWorkspaces("pc-a")
        assertFalse(prefs.deadlinesKept)
        assertTrue("nothing is left: ${stored.all}", stored.all.isEmpty())
    }

    @Test
    fun anUpdateMovesEverythingAndLeavesNothingInClear() {
        old()
        val prefs = AppPrefs(app)
        nothingInClear()
        assertEquals("Finanzamt", prefs.cachedDeadlines.single().sender)
        assertEquals(briefe, prefs.workspacesOf("pc-a"))
        assertEquals("also of a PC that is not in use", briefe, prefs.workspacesOf("pc-b"))
        assertEquals("the settings stay", "dark", prefs.theme)
    }

    @Test
    fun anAppThatEndsWhileItMovesLosesNothing() {
        old()
        // the encrypted text is written, the old one is still there
        AppPrefs(app)
        stored.edit().putString("deadlines", oldDeadlines).commit()
        assertEquals("Finanzamt", AppPrefs(app).cachedDeadlines.single().sender)
        nothingInClear()
        // the same, and the encrypted one cannot be read
        stored.edit().putString("sealed:deadlines", "x y").putString("deadlines", oldDeadlines).commit()
        assertEquals("Finanzamt", AppPrefs(app).cachedDeadlines.single().sender)
        nothingInClear()
    }

    @Test
    fun theOldTextStaysUntilTheEncryptedOneIsThere() {
        old()
        val prefs = AppPrefs(app, broken)
        assertEquals("Finanzamt", prefs.cachedDeadlines.single().sender)
        assertEquals(oldDeadlines, stored.getString("deadlines", null))
        assertEquals("the next start moves it", "Finanzamt", AppPrefs(app).cachedDeadlines.single().sender)
        nothingInClear()
    }

    @Test
    fun withoutTheKeyItIsReadFromThePcAgain() {
        val prefs = AppPrefs(app)
        prefs.cachedDeadlines = listOf(Deadline("a", "2099-12-03", sender = "Finanzamt"))
        prefs.keepWorkspaces("pc-a", briefe)
        FakeAndroidKeyStore.KEYS.clear()
        val after = AppPrefs(app)
        assertFalse("not kept: the app asks the PC", after.deadlinesKept)
        assertTrue(after.cachedDeadlines.isEmpty())
        assertNull(after.workspacesOf("pc-a"))
        after.cachedDeadlines = listOf(Deadline("b", "2099-12-03", sender = "Finanzamt Mitte"))
        assertEquals("kept again, with a new key", "Finanzamt Mitte", AppPrefs(app).cachedDeadlines.single().sender)
    }

    @Test
    fun aKeystoreThatFailsKeepsNothingInClear() {
        old()
        val prefs = AppPrefs(app, broken)
        prefs.cachedDeadlines = listOf(Deadline("b", "2099-12-03", sender = "Finanzamt"))
        prefs.keepWorkspaces("pc-a", briefe)
        prefs.keepWorkspaces("pc-b", briefe)
        assertFalse(prefs.deadlinesKept)
        assertNull(prefs.workspacesOf("pc-a"))
        nothingInClear()
    }

    @Test
    fun aKeyThatNoLongerWorksIsReplaced() {
        var dead = true
        val inner = KeystoreBox("starkllm_kept")
        val box = object : Box {
            override fun seal(plain: String) = if (dead) error("key") else inner.seal(plain)
            override fun open(cipherText: String, iv: String) = if (dead) error("key") else inner.open(cipherText, iv)
            override fun destroy() { dead = false }
        }
        AppPrefs(app, box).keepWorkspaces("pc-a", briefe)
        assertEquals(briefe, AppPrefs(app, box).workspacesOf("pc-a"))
    }
}
