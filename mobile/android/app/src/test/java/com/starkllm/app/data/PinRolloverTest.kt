package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.Protocol
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.Socket
import javax.net.ssl.SSLSocketFactory

/**
 * The PC's next certificate, taken without pairing again: the shared cases (desktop/test/fixtures/pin-rollover.json,
 * read as it is) against PinRollover, then the same over real TLS against a test server that changes its certificate.
 */
class PinRolloverTest {
    private val fixture = json.parseToJsonElement(fixtureFile().readText()).jsonObject

    private fun cases(name: String) = fixture.getValue(name).jsonArray.map { it.jsonObject }

    private fun JsonObject.text(name: String): String? = get(name)?.takeIf { it !is JsonNull }?.jsonPrimitive?.content

    /** a link as the fixture writes it: its own id, and the pins */
    private fun link(o: JsonElement): Link = o.jsonObject.let {
        Link("Demo-PC", listOf("127.0.0.1"), 9, it.text("pin")!!, "device-1", "token-1", nextPin = it.text("nextPin"), linkId = it.text("id"))
    }

    private fun Link.pins() = Pins(fingerprint, nextPin)

    private fun Link.with(p: Pins) = copy(fingerprint = p.pin, nextPin = p.nextPin)

    @Test
    fun theSharedCasesAreAllThere() {
        assertEquals(12, fixture.getValue("rules").jsonArray.size)
        assertEquals(listOf(9, 7, 2), listOf("hello", "connect", "ready").map { cases(it).size })
    }

    @Test
    fun helloCases() {
        for (c in cases("hello")) {
            val name = c.text("name")
            assertEquals(name, "pin", c.text("via"))
            val before = link(c.getValue("link"))
            val after = before.with(PinRollover.afterHello(before.pins(), c.getValue("hello").jsonObject.text("next_pin")))
            assertEquals(name, link(c.getValue("then")), after)
            assertEquals(name, before.id, after.id)        // the token, waiting questions and settings stay under it
        }
    }

    @Test
    fun connectCases() {
        for (c in cases("connect")) {
            val name = c.text("name")
            val before = link(c.getValue("link"))
            val certificate = c.text("certificate")!!
            val accepted = before.pins().accepts(certificate)
            assertEquals(name, c.getValue("accepted").jsonPrimitive.content.toBoolean(), accepted)
            val code = c.text("answer")?.toIntOrNull()          // "timeout" and none: no answer came
            if (!accepted) assertNull(name, c.text("answer"))    // nothing is sent to another device
            val after = if (accepted) before.with(PinRollover.afterNext(before.pins(), certificate, code, withToken = true)) else before
            assertEquals(name, link(c.getValue("then")), after)
            assertEquals(name, before.id, after.id)
        }
    }

    @Test
    fun readyCases() {
        for (c in cases("ready")) {
            assertEquals(c.text("name"), c.text("header"), PinRollover.readyHeader(link(c.getValue("link")).pins()))
        }
    }

    @Test
    fun aHelloOverTheNextCertificateWithoutTheTokenPromotesNothing() {
        val pins = Pins(A, B)
        assertEquals(pins, PinRollover.afterNext(pins, B, 200, withToken = false))
        assertEquals(Pins(B), PinRollover.afterNext(pins, B, 200, withToken = true))
        // over the current pin a hello is read for next_pin; over the next one, only promotion counts
        assertEquals(Pins(A), PinRollover.afterAnswer(pins, A, 200, true, Hello()))
        assertEquals(Pins(B), PinRollover.afterAnswer(pins, B, 200, true, Hello(nextPin = C)))
    }

    @Test
    fun linksMadeBeforeKeepTheirFingerprintAsId() {
        val old = Link("Demo-PC", listOf("127.0.0.1"), 9, A, "device-1", "token-1")
        assertEquals(A, old.id)
        val promoted = old.copy(fingerprint = B, linkId = old.id)
        assertEquals(A, promoted.id)
        assertEquals(B, promoted.fingerprint)
    }

    // --- over real TLS: a test server with its own self-signed certificates, like the PC before and after it renews ---

    private val certA = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val certB = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val certC = HeldCertificate.Builder().commonName("Another device (test)").build()
    private val pinA = Pinning.fingerprintOf(certA.certificate)
    private val pinB = Pinning.fingerprintOf(certB.certificate)
    private val tls = SwitchedTls(factory(certA))
    private val server = MockWebServer()

    @Before
    fun start() {
        server.useHttps(tls)
        // HTTP/1.1 as the PC's phone link (Node https): "Connection: close" then really closes the connection, as the PC
        // closes every connection when it switches (docs/android-companion.md, renewal)
        server.protocols = listOf(Protocol.HTTP_1_1)
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun factory(c: HeldCertificate) = HandshakeCertificates.Builder().heldCertificate(c).build().sslSocketFactory()

    // each answer closes its connection: the next request makes a new TLS handshake and meets the certificate of now
    private fun hello(next: String? = null, code: Int = 200) {
        val extra = next?.let { ""","next_pin":"$it","pin_switch":"2028-12-01"""" }.orEmpty()
        server.enqueue(MockResponse.Builder().code(code).addHeader("Connection", "close")
            .body(if (code == 200) """{"pc_name":"Demo-PC","signed_in":true$extra}""" else "{}").build())
    }

    private fun api(token: String? = "TOKEN", nextPin: String? = null, changes: MutableList<Pins> = mutableListOf()) =
        StarkApi(listOf("127.0.0.1"), server.port, pinA, token, nextPin = nextPin, onPinsChanged = { changes += it })

    private fun problemOf(block: suspend () -> Unit): Problem? = runBlocking {
        try {
            block(); null
        } catch (e: ApiException) {
            e.problem
        }
    }

    @Test
    fun announcedReadyThenPromotedOverTls() = runBlocking {
        val changes = mutableListOf<Pins>()
        val api = api(changes = changes)
        hello(next = pinB)
        api.hello()
        assertNull("no ready mark before it holds a next pin", server.takeRequest().headers[PinRollover.HEADER])
        assertEquals(Pins(pinA, pinB), api.currentPins)
        hello(next = pinB)
        api.hello()
        assertEquals("the ready mark", pinB, server.takeRequest().headers[PinRollover.HEADER])
        tls.to = factory(certB)              // the PC switched to its next certificate
        hello()
        api.hello()
        assertEquals(Pins(pinB), api.currentPins)
        assertEquals(listOf(Pins(pinA, pinB), Pins(pinB)), changes)
        assertEquals("sent until it is promoted", pinB, server.takeRequest().headers[PinRollover.HEADER])
        // the old certificate is refused from now on, and nothing is sent to it
        tls.to = factory(certA)
        val before = server.requestCount
        assertEquals(Problem.WRONG_PC, problemOf { api.hello() })
        assertEquals(before, server.requestCount)
    }

    @Test
    fun withoutTheTokenOrWithA401NothingIsPromoted() = runBlocking {
        tls.to = factory(certB)
        val changes = mutableListOf<Pins>()
        val unpaired = api(token = null, nextPin = pinB, changes = changes)
        hello()
        unpaired.hello()
        assertEquals(Pins(pinA, pinB), unpaired.currentPins)
        val refused = api(nextPin = pinB, changes = changes)
        hello(code = 401)
        assertEquals(Problem.NOT_SIGNED_IN, problemOf { refused.hello() })
        assertEquals(Pins(pinA, pinB), refused.currentPins)
        assertTrue(changes.isEmpty())
    }

    @Test
    fun aHelloOverTheCurrentPinWithoutNextPinWithdrawsIt() = runBlocking {
        val changes = mutableListOf<Pins>()
        val api = api(nextPin = pinB, changes = changes)
        hello()
        api.hello()
        assertEquals(Pins(pinA), api.currentPins)
        assertEquals(listOf(Pins(pinA)), changes)
    }

    @Test
    fun anotherCertificateIsRefusedAndNothingIsSent() {
        tls.to = factory(certC)
        val changes = mutableListOf<Pins>()
        val api = api(nextPin = pinB, changes = changes)
        hello()
        assertEquals(Problem.WRONG_PC, problemOf { api.hello() })
        assertEquals(0, server.requestCount)
        assertEquals(Pins(pinA, pinB), api.currentPins)
        assertTrue(changes.isEmpty())
    }

    @Test
    fun theNextCertificateWithoutAStoredNextPinIsRefused() {
        tls.to = factory(certB)
        val api = api()
        hello()
        assertEquals(Problem.WRONG_PC, problemOf { api.hello() })
        assertEquals(0, server.requestCount)
        assertFalse(api.currentPins.accepts(pinB))
    }

    private companion object {
        const val A = "CurrentCertificatePin______________________"
        const val B = "NextCertificatePin_________________________"
        const val C = "NewerCertificatePin________________________"
    }
}

/** The test server's TLS, which the test switches to another certificate, as the PC does when it renews it */
private class SwitchedTls(@Volatile var to: SSLSocketFactory) : SSLSocketFactory() {
    override fun getDefaultCipherSuites(): Array<String> = to.defaultCipherSuites
    override fun getSupportedCipherSuites(): Array<String> = to.supportedCipherSuites
    override fun createSocket(s: Socket?, host: String?, port: Int, autoClose: Boolean): Socket = to.createSocket(s, host, port, autoClose)
    override fun createSocket(host: String?, port: Int): Socket = to.createSocket(host, port)
    override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket = to.createSocket(host, port, localHost, localPort)
    override fun createSocket(host: InetAddress?, port: Int): Socket = to.createSocket(host, port)
    override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket =
        to.createSocket(address, port, localAddress, localPort)
}

// desktop/test/fixtures/pin-rollover.json, from the module directory (Gradle runs unit tests there) or the repository root
private fun fixtureFile(): java.io.File =
    listOf("../../../desktop/test/fixtures/pin-rollover.json", "desktop/test/fixtures/pin-rollover.json")
        .map { java.io.File(it) }.firstOrNull { it.isFile } ?: error("desktop/test/fixtures/pin-rollover.json not found")
