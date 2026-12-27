package com.starkllm.app.data

import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.RequestBody
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import okio.BufferedSink
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Before
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import java.util.concurrent.TimeUnit

/** A PC that takes a request and is silent, and a file that cannot be read on the phone */
class SilentPcTest {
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

    private fun api(silenceMs: Long = 400, addresses: List<String> = listOf("127.0.0.1"), port: Int = server.port) =
        StarkApi(addresses, port, pin, "TOKEN", silenceMs = silenceMs)

    private fun silent() = server.enqueue(MockResponse.Builder().headersDelay(3, TimeUnit.SECONDS).body("[]").build())
    private fun list() = """[{"id":3,"name":"Books"}]"""

    private suspend fun problemOf(block: suspend () -> Unit): Problem? = try {
        block()
        null
    } catch (e: ApiException) {
        e.problem
    }

    @Test
    fun aReadIsAskedTwiceAndThenThePcIsBusy() = runBlocking {
        silent()
        silent()
        val began = System.nanoTime()
        assertEquals(Problem.NO_ANSWER, problemOf { api(addresses = listOf("127.0.0.1", "127.0.0.2")).workspaces() })
        assertTrue("two short silences", System.nanoTime() - began < 2_500_000_000L)
        assertEquals("asked twice, on the same way", 2, server.requestCount)
    }

    @Test
    fun aReadThatIsAnsweredTheSecondTimeIsFine() = runBlocking {
        silent()
        server.enqueue(MockResponse.Builder().body(list()).build())
        assertEquals(listOf(Workspace(3, "Books")), api().workspaces())
    }

    @Test
    fun aSlowAnswerThatKeepsComingIsNotCut() = runBlocking {
        // about 1.2 s in pieces, with a limit of 400 ms: the silence between two pieces counts, not the whole
        server.enqueue(MockResponse.Builder().body(list() + " ".repeat(200)).throttleBody(30, 150, TimeUnit.MILLISECONDS).build())
        assertEquals(listOf(Workspace(3, "Books")), api().workspaces())
        assertEquals(1, server.requestCount)
    }

    @Test
    fun silentInTheMiddleOfTheAnswerIsAskedOnceMore() = runBlocking {
        server.enqueue(MockResponse.Builder().body(list() + " ".repeat(200)).throttleBody(120, 3, TimeUnit.SECONDS).build())
        server.enqueue(MockResponse.Builder().body(list()).build())
        assertEquals(listOf(Workspace(3, "Books")), api().workspaces())
        repeat(2) { server.enqueue(MockResponse.Builder().body(list() + " ".repeat(200)).throttleBody(120, 3, TimeUnit.SECONDS).build()) }
        assertEquals(Problem.NO_ANSWER, problemOf { api().workspaces() })
    }

    @Test
    fun aQuestionMayTakeItsTime() = runBlocking {
        server.enqueue(MockResponse.Builder().headersDelay(1500, TimeUnit.MILLISECONDS).addHeader("X-Chat-ID", "42").body("Yes.").build())
        val seen = mutableListOf<String>()
        assertEquals(42, api().ask(ChatRequest(workspaceId = 3, message = "When?")) { seen += it })
        assertEquals("Yes.", seen.last())
        assertEquals(1, server.requestCount)
    }

    @Test
    fun theHandshakeIsLimitedForAQuestionTooAndNothingWasSent() = runBlocking {
        ServerSocket(0, 5, InetAddress.getByName("127.0.0.1")).use { dumb ->
            val began = System.nanoTime()
            assertEquals(Problem.UNREACHABLE, problemOf { api(port = dumb.localPort).ask(ChatRequest(workspaceId = 3, message = "When?")) {} })
            assertTrue(System.nanoTime() - began < 3_000_000_000L)
        }
    }

    @Test
    fun aPcThatIsNotReadyIsNotARefusal() = runBlocking {
        suspend fun answer(code: Int, body: String): Problem? {
            server.enqueue(MockResponse.Builder().code(code).body(body).build())
            return problemOf { api().ask(ChatRequest(workspaceId = 3, message = "When?")) {} }
        }
        val starting = answer(503, "{\"error\":\"engine-not-ready\"}")
        assertEquals(Problem.NOT_READY, starting)
        // the hello too, while StarkLLM on the PC is starting or stopped (Line K): the phone says so, not "Not reachable"
        server.enqueue(MockResponse.Builder().code(503).body("{\"error\":\"engine-not-ready\",\"pc_name\":\"Topol\"}").build())
        assertEquals(Problem.NOT_READY, problemOf { api().hello() })
        // too many wrong tries from this phone: its own state, not "not ready"; a waiting question waits
        val blocked = answer(429, "{\"error\":\"try-later\"}")
        assertEquals(Problem.TOO_MANY_TRIES, blocked)
        assertTrue(blocked!!.staysWaiting && !blocked.keepsForLater && !blocked.removesPairing)
        val nobody = answer(401, "{\"detail\":\"Not authenticated\"}")
        assertEquals(Problem.NOT_SIGNED_IN, nobody)
        assertTrue(starting!!.staysWaiting && nobody!!.staysWaiting)
        // StarkLLM is locked on the PC (Windows Hello): the phone says so, and a waiting question waits
        val locked = answer(423, "{\"error\":\"pc-locked\"}")
        assertEquals(Problem.PC_LOCKED, locked)
        assertTrue(locked!!.staysWaiting && !locked.keepsForLater)
        // the engine may have had the request when it broke: not this
        assertEquals(Problem.SERVER, answer(502, "{\"error\":\"engine-not-reached\"}"))
    }

    @Test
    fun whatAWaitingQuestionOutlives() {
        val stays = Problem.entries.filter { it.staysWaiting }.toSet()
        assertEquals(setOf(Problem.UNREACHABLE, Problem.UNREACHABLE_AWAY, Problem.PC_OFFLINE, Problem.NOT_READY, Problem.TOO_MANY_TRIES,
            Problem.NOT_SIGNED_IN, Problem.WRONG_PC, Problem.AWAY_OFF, Problem.PC_LOCKED), stays)
        // asked just now, only a PC that is not there keeps it; the others are said at once
        assertEquals(setOf(Problem.UNREACHABLE, Problem.UNREACHABLE_AWAY, Problem.PC_OFFLINE), Problem.entries.filter { it.keepsForLater }.toSet())
        assertTrue(Problem.entries.none { it.staysWaiting && it.removesPairing })
    }

    @Test
    fun aFileThatCannotBeReadIsNotABrokenConnection() = runBlocking {
        fun body(noSpace: Boolean) = object : RequestBody() {
            override fun contentType() = null
            override fun contentLength() = 10L
            override fun writeTo(sink: BufferedSink) {
                sink.writeUtf8("abc")
                throw LocalFileException(noSpace)
            }
        }
        assertEquals(Problem.FILE_UNREADABLE, problemOf { api().upload(3, "a.pdf", body(false)) })
        assertEquals(Problem.NO_SPACE, problemOf { api().upload(3, "a.pdf", body(true)) })
    }
}
