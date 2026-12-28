package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Dns
import okhttp3.OkHttpClient
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.UnknownHostException
import java.util.Collections

/**
 * A phone paired without a relay is given one in hello (relay_url with relay_id, desktop/test/fixtures/relay-id-move.json):
 * it is kept with the pairing and used from then on. A pairing that has a relay keeps its address.
 */
class RelayFromHelloTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val server = MockWebServer()
    private val own = "OwnIdOfThisPhone_abc12"
    private val kept = Collections.synchronizedList(mutableListOf<Triple<String, String, String?>>())
    // the relay is never looked up: nothing leaves this machine
    private val base = OkHttpClient.Builder()
        .dns(Dns { host -> if (host == "127.0.0.1") listOf(InetAddress.getByName(host)) else throw UnknownHostException(host) })
        .build()

    @Before
    fun start() {
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun api(relayUrl: String? = null, relayId: String? = null) =
        StarkApi(listOf("127.0.0.1"), server.port, Pinning.fingerprintOf(pcCertificate.certificate), "TOKEN", base,
            relayUrl = relayUrl, relayId = relayId, onRelayIds = { url, now, before -> kept += Triple(url, now, before) })

    private fun hello(body: String) = server.enqueue(MockResponse.Builder().code(200).body(body).build())

    @Test
    fun aPairingWithoutARelayTakesTheOneHelloNames() = runBlocking {
        val a = api()
        hello("""{"pc_name":"PC","relay_id":"$own","relay_url":"wss://relay.example.org"}""")
        a.hello()
        assertEquals(listOf(Triple("wss://relay.example.org", own, null)), kept.toList())
        // from then on the relay is the way away from home: with the home network gone, the phone tries it
        server.close()
        try {
            a.hello(5_000)
            fail("the PC is not there")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE_AWAY, e.problem)
        }
    }

    @Test
    fun withoutARelayIdOrWithABadAddressNothingIsTaken() = runBlocking {
        val a = api()
        for (body in listOf("""{"relay_url":"wss://relay.example.org"}""", """{"relay_id":"$own","relay_url":"ws://relay.example.org"}""",
                """{"relay_id":"$own","relay_url":"wss://192.168.0.10"}""", """{"relay_id":"$own","relay_url":7}""")) {
            hello(body)
            a.hello()
        }
        assertTrue(kept.toString(), kept.isEmpty())
        server.close()
        try {
            a.hello(5_000)
            fail("the PC is not there")
        } catch (e: ApiException) {
            assertEquals("no relay: not reachable at home", Problem.UNREACHABLE, e.problem)
        }
    }

    @Test
    fun aPairingWithARelayKeepsItsAddress() = runBlocking {
        val shared = "SharedOlderPairingId_x"
        hello("""{"relay_id":"$own","relay_url":"wss://other.example.com"}""")
        api("wss://relay.example.org", shared).hello()
        assertEquals(listOf(Triple("wss://relay.example.org", own, shared)), kept.toList())
    }
}
