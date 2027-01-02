package com.starkllm.app.data

import com.starkllm.app.HELLO_WITHIN_MS
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.tls.HeldCertificate
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.IOException
import java.net.ConnectException
import java.net.UnknownHostException
import java.util.concurrent.atomic.AtomicInteger

/**
 * Away from home (item 18 of the stability list): a clear answer within about 15 s, either connected or "Not reachable",
 * with the reason where the relay's answer tells it. The network is a fake: an interceptor in place of the home
 * addresses and the relay, so each one fails exactly as wanted.
 */
class AwayWhyTest {
    private val pin = Pinning.fingerprintOf(HeldCertificate.Builder().build().certificate)
    private val relayTries = AtomicInteger()

    /** the home address does not answer; the relay fails as [relay] says (null: it holds the call until it is cancelled) */
    private fun api(relay: (() -> Exception)?): StarkApi {
        val net = Interceptor { chain ->
            if (chain.request().url.host != Relay.HOST) throw ConnectException("Network is unreachable")
            relayTries.incrementAndGet()
            if (relay != null) throw relay()
            while (!chain.call().isCanceled()) Thread.sleep(20)       // a relay that never connects the PC
            throw IOException("Canceled")
        }
        return StarkApi(listOf("192.168.0.20"), 8443, pin, "TOKEN", OkHttpClient.Builder().addInterceptor(net).build(),
            relayUrl = "wss://relay.example.org/v1", relayId = "phone-link-relay-id-0123456789")
    }

    private fun helloFails(api: StarkApi, withinMs: Long = 5_000): ApiException = runBlocking {
        try {
            api.hello(withinMs)
            fail("no hello was answered")
            throw AssertionError()
        } catch (e: ApiException) {
            e
        }
    }

    @Test
    fun theHelloEndsWithinTwentySeconds() {
        // it took about 70 s on a tablet: every way waited for its own time limit, some of them twice. 20 s as on iPhone
        assertTrue("$HELLO_WITHIN_MS ms", HELLO_WITHIN_MS <= 20_000)
        // the relay gets its 10 s for the PC (relay/server.js, pcWaitMs) inside it, after home addresses that do not answer
        assertTrue(RELAY_CONNECT_S * 1000 < HELLO_WITHIN_MS)
        assertTrue(HOME_ALL_MS + 10_000 <= HELLO_WITHIN_MS)
    }

    @Test
    fun aRelayThatHoldsIsNotReachableWhenTheTimeIsOver() {
        val began = System.nanoTime()
        val e = helloFails(api(null), withinMs = 1_500)
        val ms = (System.nanoTime() - began) / 1_000_000
        assertEquals(Problem.UNREACHABLE_AWAY, e.problem)
        assertNull("nothing said why", e.why)
        assertTrue("after its 1.5 s, not later ($ms ms)", ms < 3_000)
    }

    @Test
    fun aComputerThatIsNotAtTheRelaySaysSoAtOnce() {
        val began = System.nanoTime()
        val e = helloFails(api { RelayClosedException(404, "relay 404") })
        val ms = (System.nanoTime() - began) / 1_000_000
        assertEquals(Problem.UNREACHABLE_AWAY, e.problem)
        assertEquals(AwayWhy.PC_NOT_ONLINE, e.why)
        assertTrue("at once ($ms ms)", ms < 2_000)
        assertEquals("the relay's no is not asked a second time", 1, relayTries.get())
    }

    @Test
    fun aComputerThatDidNotTakeThePhoneInItsTimeIsNotAskedTwice() {
        // the relay closes with 4504 after its 10 s: a second try only doubled the wait
        val e = helloFails(api { RelayClosedException(RELAY_PC_DID_NOT_OPEN, "relay 4504") })
        assertEquals(AwayWhy.PC_NOT_ONLINE, e.why)
        assertEquals(1, relayTries.get())
    }

    @Test
    fun aPhoneWithoutInternetSaysSo() {
        val e = helloFails(api { IOException("relay", UnknownHostException("relay.example.org")) })
        assertEquals(AwayWhy.NO_INTERNET, e.why)
    }

    @Test
    fun aRelayThatIsDownSaysSo() {
        assertEquals(AwayWhy.RELAY_DOWN, helloFails(api { IOException("relay", ConnectException("Connection refused")) }).why)
        assertEquals(AwayWhy.RELAY_DOWN, helloFails(api { RelayClosedException(503, "relay 503") }).why)
    }

    @Test
    fun theReasonComesOnlyFromTheRelaysOwnAnswer() {
        assertNull(awayWhy(null))
        assertNull(awayWhy(IOException("closed during the handshake")))
        assertNull(awayWhy(RelayClosedException(429, "relay 429")))
        // at home only (no relay): no reason, the plain "Not reachable"
        val home = StarkApi(listOf("192.168.0.20"), 8443, pin, "TOKEN",
            OkHttpClient.Builder().addInterceptor { throw ConnectException("Connection refused") }.build())
        assertNull(helloFails(home).why)
    }
}
