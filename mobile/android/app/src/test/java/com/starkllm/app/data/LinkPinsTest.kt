package com.starkllm.app.data

import android.app.Application
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** A link keeps its id, token and place while the PC's certificate is renewed (PinRollover); old links keep their fingerprint as id */
@RunWith(AndroidJUnit4::class)
@Config(sdk = [36])
class LinkPinsTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()
    private val store = LinkStore(app)

    @After
    fun clear() = store.all().forEach { store.remove(it.id) }

    private fun link(name: String, pin: String) = Link(name, listOf("192.168.1.20"), 8765, pin, "device-$name", "token-$name")

    private fun stored(): String = app.getSharedPreferences("link", Context.MODE_PRIVATE).getString("links", null).orEmpty()

    @Test
    fun aLinkWrittenWithoutAnIdOfItsOwnIsKnownByItsFingerprint() {
        store.save(link("Home", A))
        assertFalse("written as before: no id apart from the fingerprint", "\"id\"" in stored())
        assertEquals(A, store.all().single().id)
    }

    @Test
    fun aRenewalKeepsTheIdTheTokenAndThePlace() {
        store.save(link("Home", A))
        store.save(link("Office", D))
        store.select(A)
        store.updatePins(A, Pins(A, B))
        assertEquals(B, store.all().first().nextPin)
        store.updatePins(A, Pins(B))
        val home = store.all().first()
        assertEquals(listOf("Home", "Office"), store.all().map { it.pcName })
        assertEquals(A, home.id)
        assertEquals(B, home.fingerprint)
        assertNull(home.nextPin)
        assertEquals("token-Home", home.token)
        assertEquals(A, store.current()?.id)
        // what is kept under the id still finds it
        store.preferAddress(A, "192.168.1.20")
        store.remove(A)
        assertEquals(listOf("Office"), store.all().map { it.pcName })
    }

    @Test
    fun pairingAgainReplacesTheLinkUnderItsId() {
        store.save(link("Home", A))
        store.updatePins(A, Pins(B))
        // pairing again with the renewed PC: found by its pin now, and saved under the same id (AppViewModel.confirmPairing)
        val earlier = store.all().first { it.fingerprint == B || it.nextPin == B }
        store.save(link("Home", B).copy(token = "token-new", linkId = earlier.id))
        assertEquals(listOf(A), store.all().map { it.id })
        assertEquals("token-new", store.all().single().token)
    }

    @Test
    fun pinsOfAnUnknownLinkChangeNothing() {
        store.save(link("Home", A))
        store.updatePins(D, Pins(B))
        assertEquals(A, store.all().single().fingerprint)
    }

    private companion object {
        const val A = "CurrentCertificatePin______________________"
        const val B = "NextCertificatePin_________________________"
        const val D = "OtherComputerPin___________________________"
    }
}
