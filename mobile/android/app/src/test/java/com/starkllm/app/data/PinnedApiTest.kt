package com.starkllm.app.data

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.util.concurrent.TimeUnit

/** The phone's side of the phone link against a test server with its own self-signed certificate, like the PC. */
class PinnedApiTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val server = MockWebServer()
    private val pin = Pinning.fingerprintOf(pcCertificate.certificate)

    @Before
    fun start() {
        server.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        server.start(InetAddress.getByName("127.0.0.1"), 0)
    }

    @After
    fun stop() = server.close()

    private fun api(token: String? = "TOKEN", addresses: List<String> = listOf("127.0.0.1"), fingerprint: String = pin) =
        StarkApi(addresses, server.port, fingerprint, token)

    private fun reply(body: String, code: Int = 200, vararg headers: Pair<String, String>) =
        server.enqueue(MockResponse.Builder().code(code).body(body).apply { headers.forEach { addHeader(it.first, it.second) } }.build())

    @Test
    fun thePairedPcIsReachedWithTheDeviceToken() = runBlocking {
        reply("""[{"id":3,"name":"Books","system_prompt":null,"created_at":"2026-11-18T20:00:00"}]""")
        assertEquals(listOf(Workspace(3, "Books")), api().workspaces())
        val r = server.takeRequest()
        assertEquals("TOKEN", r.headers[DEVICE_HEADER])
        assertEquals("/api/v1/workspaces/", r.url.encodedPath)
    }

    @Test
    fun theCalendarGoesWithEachRequestUnlessItIsByLanguage() = runBlocking {
        var choice = CalendarChoice.AUTO
        val api = StarkApi(listOf("127.0.0.1"), server.port, pin, "TOKEN", calendar = { choice })
        val sent = CalendarChoice.entries.map {
            choice = it
            reply("[]")
            api.workspaces()
            server.takeRequest().headers[CalendarChoice.HEADER]
        }
        assertEquals(listOf(null, "gregory", "persian", "islamic-umalqura"), sent)
        // a question too
        choice = CalendarChoice.GREGORY
        reply("Yes", 200, "X-Chat-ID" to "42")
        api.ask(ChatRequest(workspaceId = 3, message = "When?")) {}
        assertEquals("gregory", server.takeRequest().headers[CalendarChoice.HEADER])
    }

    @Test
    fun anotherCertificateIsRefusedBeforeAnythingIsSent() = runBlocking {
        reply("[]")
        val other = Pinning.fingerprintOf(HeldCertificate.Builder().build().certificate)
        try {
            api(fingerprint = other).workspaces()
            fail("a device with another certificate was trusted")
        } catch (e: ApiException) {
            assertEquals(Problem.WRONG_PC, e.problem)
        }
        assertEquals(0, server.requestCount)
    }

    @Test
    fun theAnswerStreamsAndTheChatGetsItsNumber() = runBlocking {
        reply("Effi marries Instetten. ".repeat(50), 200, "X-Chat-ID" to "42")
        val seen = mutableListOf<String>()
        val chatId = api().ask(ChatRequest(workspaceId = 3, message = "Whom does Effi marry?", language = "en")) { seen += it }
        assertEquals(42, chatId)
        assertEquals("Effi marries Instetten. ".repeat(50), seen.last())
        val r = server.takeRequest()
        assertEquals("POST", r.method)
        assertEquals("/api/v1/chat/", r.url.encodedPath)
    }

    @Test
    fun theProblemsOfThePcHaveNames() = runBlocking {
        val cases = listOf(
            Triple(401, """{"error":"not-paired"}""", Problem.UNPAIRED),
            Triple(503, """{"error":"offline"}""", Problem.PC_OFFLINE),
            Triple(410, """{"error":"pairing-closed"}""", Problem.CODE_CLOSED),
            Triple(401, """{"error":"wrong-code"}""", Problem.WRONG_CODE),
            Triple(409, """{"error":"too-many-devices"}""", Problem.TOO_MANY_DEVICES),
            Triple(401, """{"detail":"Could not validate credentials"}""", Problem.NOT_SIGNED_IN),
            Triple(500, "Internal Server Error", Problem.SERVER),
        )
        for ((code, body, problem) in cases) {
            reply(body, code)
            try {
                api().hello()
                fail("no error for $code $body")
            } catch (e: ApiException) {
                assertEquals(body, problem, e.problem)
            }
        }
    }

    @Test
    fun theNextAddressIsTriedWhenOneDoesNotAnswer() = runBlocking {
        reply("""{"pc_name":"GEEKOM","version":"2.4.0","device_id":"d1","signed_in":true}""")
        val worked = mutableListOf<String>()
        val api = StarkApi(listOf("127.0.0.2", "127.0.0.1"), server.port, pin, "TOKEN", onAddressWorked = { worked += it })
        val hello = api.hello()
        assertTrue(hello.signedIn)
        assertEquals("GEEKOM", hello.pcName)
        assertEquals(listOf("127.0.0.1"), worked)
    }

    @Test
    fun stopClosesAnAnswerThatIsStillComingIn() = runBlocking {
        // 10 000 bytes at 200 bytes a second: 50 seconds, unless Stop really closes the connection (the throttle also
        // slows the status line and headers, so the first words need a moment)
        server.enqueue(
            MockResponse.Builder().body("word ".repeat(2000)).addHeader("X-Chat-ID", "7")
                .throttleBody(200, 1, TimeUnit.SECONDS).build()
        )
        val firstWords = CompletableDeferred<Unit>()
        val answer = launch(Dispatchers.Default) {
            api().ask(ChatRequest(workspaceId = 3, message = "A long answer, please")) { firstWords.complete(Unit) }
        }
        withTimeout(10_000) { firstWords.await() }
        answer.cancel()
        withTimeout(3_000) { answer.join() }
        assertTrue(answer.isCancelled)
    }

    @Test
    fun stopIsNeverReportedAsABrokenConnection() = runBlocking {
        // Stop closes the connection from another thread; the read that ends with it must see the cancellation, not an
        // error (an error would say the connection broke and keep the question as sent). Many times: it is a race.
        val failures = java.util.concurrent.atomic.AtomicInteger()
        repeat(40) {
            server.enqueue(
                MockResponse.Builder().body("word ".repeat(200_000)).addHeader("X-Chat-ID", "7")
                    .throttleBody(4_000, 20, TimeUnit.MILLISECONDS).build()
            )
            val firstWords = CompletableDeferred<Unit>()
            val answer = launch(Dispatchers.Default) {
                try {
                    api().ask(ChatRequest(workspaceId = 3, message = "A long answer, please")) { firstWords.complete(Unit) }
                } catch (e: ApiException) {
                    failures.incrementAndGet()
                }
            }
            withTimeout(10_000) { firstWords.await() }
            answer.cancel()
            withTimeout(3_000) { answer.join() }
        }
        assertEquals(0, failures.get())
    }

    /** A device in the Wi-Fi with its own certificate, at the same port as the PC */
    private fun otherDevice(address: String): MockWebServer {
        val other = MockWebServer()
        other.useHttps(HandshakeCertificates.Builder().heldCertificate(HeldCertificate.Builder().build()).build().sslSocketFactory())
        other.start(InetAddress.getByName(address), server.port)
        return other
    }

    @Test
    fun anotherDeviceAtOneAddressIsSkippedForThePcAtTheNext() = runBlocking {
        val other = otherDevice("127.0.0.3")
        try {
            reply("""{"pc_name":"GEEKOM","version":"2.4.0","device_id":"d1","signed_in":true}""")
            val worked = mutableListOf<String>()
            val api = StarkApi(listOf("127.0.0.3", "127.0.0.1"), server.port, pin, "TOKEN", onAddressWorked = { worked += it })
            assertEquals("GEEKOM", api.hello().pcName)
            assertEquals(listOf("127.0.0.1"), worked)
            assertEquals(0, other.requestCount)        // the token never went to the other device
        } finally {
            other.close()
        }
    }

    @Test
    fun onlyOtherDevicesAnsweringIsWrongPcNotUnreachable() = runBlocking {
        // the PC does not answer at 127.0.0.2; another device has its other address
        val other = otherDevice("127.0.0.3")
        try {
            api(addresses = listOf("127.0.0.2", "127.0.0.3")).hello()
            fail("another device was trusted")
        } catch (e: ApiException) {
            assertEquals(Problem.WRONG_PC, e.problem)
            assertEquals(0, other.requestCount)
        } finally {
            other.close()
        }
    }

    @Test
    fun onlyTheDeviceItselfSayingNotPairedRemovesThePairing() {
        assertTrue(Problem.UNPAIRED.removesPairing)
        Problem.entries.filter { it != Problem.UNPAIRED }.forEach { assertFalse(it.name, it.removesPairing) }
    }

    @Test
    fun pairingSendsTheCodeWithoutAToken() = runBlocking {
        reply("""{"device_id":"d1","token":"T0K3N","pc_name":"GEEKOM","version":"2.4.0"}""")
        val r = api(token = null).pair("code-from-the-qr-code", "Galaxy Z Flip5")
        assertEquals("T0K3N", r.token)
        assertEquals(null, server.takeRequest().headers[DEVICE_HEADER])
    }

    /**
     * StarkLLM on the PC is ended right after the phone read something: the phone still holds that connection, and OkHttp
     * takes one that was used in the last ten seconds without looking at it. A question written into it never arrives.
     */
    private fun http1(port: Int) = MockWebServer().apply {
        // as the phone link: HTTP/1.1 (over HTTP/2 a closed connection is noticed at once)
        protocols = listOf(okhttp3.Protocol.HTTP_1_1)
        useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        start(InetAddress.getByName("127.0.0.1"), port)
    }

    @Test
    fun aQuestionAfterThePcClosedIsNotTakenForSent() = runBlocking {
        val pc = http1(0)
        val api = StarkApi(listOf("127.0.0.1"), pc.port, pin, "TOKEN")
        pc.enqueue(MockResponse.Builder().body("[]").build())
        api.workspaces()
        pc.close()
        try {
            api.ask(ChatRequest(workspaceId = 3, message = "When?")) {}
            fail("nobody is there")
        } catch (e: ApiException) {
            assertEquals("it did not go out: it waits for the PC", Problem.UNREACHABLE, e.problem)
        }
    }
}
