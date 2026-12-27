package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.Dns
import okhttp3.OkHttpClient
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.Socket
import java.util.Collections

/**
 * The move to the phone's own relay id ends in the app itself (RelayIds.kt, relay-id-move.json): StarkApi's relay client
 * over a fake relay that passes the bytes to a stand-in PC with its own certificate. The PC's answer is told to RelayIds
 * through the TLS socket and the relay socket under it (Pinning.kt, RelayUnder).
 */
class RelayMoveEndToEndTest {
    private val shared = "SharedOlderPairingId_x"
    private val own = "OwnIdOfThisPhone_abc12"

    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val relayCertificate = HeldCertificate.Builder().addSubjectAlternativeName("relay.example.org").build()
    private val pc = MockWebServer()
    private val relay = MockWebServer()

    /** what the relay does with each id: "404" refuses it, "pc" connects the stand-in PC */
    private val relayAnswers = mutableMapOf<String, String>()
    private val askedIds = Collections.synchronizedList(mutableListOf<String>())
    /** what the PC answers to hello */
    private var helloCode = 200
    private var helloBody = """{"pc_name":"GEEKOM"}"""

    @Before
    fun start() {
        pc.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        pc.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse =
                if (request.url.encodedPath == "/phone/v1/hello") MockResponse.Builder().code(helloCode).body(helloBody).build()
                else MockResponse.Builder().code(404).body("{}").build()
        }
        pc.start(InetAddress.getByName("127.0.0.1"), 0)
        relay.useHttps(HandshakeCertificates.Builder().heldCertificate(relayCertificate).build().sslSocketFactory())
        relay.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val id = request.url.queryParameter("id").orEmpty()
                askedIds += id
                return if (relayAnswers[id] == "pc") MockResponse.Builder().webSocketUpgrade(bridgeToPc()).build()
                else MockResponse.Builder().code(404).build()
            }
        }
        relay.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() {
        relay.close()
        pc.close()
    }

    /** the relay's part: says "ready" once the PC is connected, then passes the bytes both ways */
    private fun bridgeToPc() = object : WebSocketListener() {
        @Volatile private var toPc: Socket? = null

        override fun onOpen(webSocket: WebSocket, response: Response) {
            val s = Socket("127.0.0.1", pc.port)
            toPc = s
            webSocket.send("""{"type":"ready"}""")
            Thread {
                val buf = ByteArray(16 * 1024)
                runCatching {
                    while (true) {
                        val n = s.getInputStream().read(buf)
                        if (n < 0) break
                        webSocket.send(buf.toByteString(0, n))
                    }
                }
                webSocket.close(1000, null)
            }.apply { isDaemon = true }.start()
        }

        override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
            runCatching { toPc?.getOutputStream()?.apply { write(bytes.toByteArray()); flush() } }
        }

        override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            runCatching { toPc?.close() }
        }
    }

    /** the phone's client for the relay: trusts the test relay and finds it on this machine */
    private val trustRelay = HandshakeCertificates.Builder().addTrustedCertificate(relayCertificate.certificate).build()
    private val base = OkHttpClient.Builder()
        .sslSocketFactory(trustRelay.sslSocketFactory(), trustRelay.trustManager)
        .dns(Dns { host -> if (host == "relay.example.org") listOf(InetAddress.getByName("127.0.0.1")) else Dns.SYSTEM.lookup(host) })
        .build()

    private val kept = Collections.synchronizedList(mutableListOf<Pair<String, String?>>())

    /** a pairing in the middle of the move, away from home: only the relay */
    private fun api() = StarkApi(emptyList(), pc.port, Pinning.fingerprintOf(pcCertificate.certificate), "TOKEN", base,
        relayUrl = "wss://relay.example.org:${relay.port}", relayId = own, relayIdBefore = shared,
        onRelayIds = { _, now, before -> kept += now to before })

    @Test
    fun aHelloOnTheOwnIdEndsTheMove() = runBlocking {
        relayAnswers[own] = "pc"
        api().hello()
        assertEquals(own, askedIds.first())
        assertEquals("the shared id is forgotten", listOf(own to null), kept.toList())
    }

    @Test
    fun aHelloThroughTheSharedIdKeepsIt() = runBlocking {
        relayAnswers[own] = "404"
        relayAnswers[shared] = "pc"
        api().hello()
        assertEquals(listOf(own, shared), askedIds.take(2))
        assertTrue("still moving: nothing new to keep", kept.isEmpty())
    }

    @Test
    fun aWrongDeviceThroughTheSharedIdEndsTheMove() = runBlocking {
        relayAnswers[own] = "404"
        relayAnswers[shared] = "pc"
        helloCode = 403
        helloBody = """{"error": "wrong-device"}"""
        try {
            api().hello()
            fail("a refused hello")
        } catch (e: Exception) {
            // the refusal itself is the PC's; what matters here is the pairing's ids
        }
        assertEquals(listOf(own, shared), askedIds.take(2))
        assertEquals("the PC moved the phone already: the shared id is forgotten", listOf(own to null), kept.toList())
    }
}
