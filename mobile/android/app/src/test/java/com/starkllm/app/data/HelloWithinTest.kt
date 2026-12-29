package com.starkllm.app.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.net.InetAddress
import java.net.ServerSocket
import kotlin.concurrent.thread

/** The hello that says whether the PC can be reached (#645): a port that takes the connection and says nothing is "not reachable" in time */
class HelloWithinTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val pin = Pinning.fingerprintOf(pcCertificate.certificate)
    private var server: MockWebServer? = null
    private var mute: ServerSocket? = null

    @After
    fun stop() {
        server?.close()
        mute?.close()
    }

    @Test
    fun aPcThatAnswersIsThere() = runBlocking {
        val s = MockWebServer().also { server = it }
        s.useHttps(HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslSocketFactory())
        s.start(InetAddress.getByName("127.0.0.1"), 0)
        s.enqueue(MockResponse.Builder().body("""{"pc_name":"Topol","signed_in":true,"via":"home"}""").build())
        val hello = StarkApi(listOf("127.0.0.1"), s.port, pin, "TOKEN").hello(5_000)
        assertEquals("Topol", hello.pcName)
        assertTrue(hello.signedIn)
    }

    @Test
    fun aPortThatTakesTheConnectionAndSaysNothingIsNotReachableInTime() = runBlocking {
        // the PC's port accepts and then is silent (no TLS handshake): before, the phone waited for its long silence limit
        val socket = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")).also { mute = it }
        val held = java.util.concurrent.CopyOnWriteArrayList<java.net.Socket>()
        thread(isDaemon = true) { runCatching { while (true) held += socket.accept() } }
        val api = StarkApi(listOf("127.0.0.1"), socket.localPort, pin, "TOKEN", silenceMs = 60_000)
        val began = System.nanoTime()
        try {
            api.hello(800)
            fail("no hello was answered")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE, e.problem)
        }
        val ms = (System.nanoTime() - began) / 1_000_000
        assertTrue("given up after about 0.8 s, not after the silence limit ($ms ms)", ms < 5_000)
        held.forEach { runCatching { it.close() } }
    }

    @Test
    fun anAddressThatDoesNotAnswerIsAskedOnlyOnce() = runBlocking {
        // the port takes the connection and the handshake never comes: asking it a second time only doubled the wait
        val socket = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")).also { mute = it }
        val held = java.util.concurrent.CopyOnWriteArrayList<java.net.Socket>()
        thread(isDaemon = true) { runCatching { while (true) held += socket.accept() } }
        val api = StarkApi(listOf("127.0.0.1"), socket.localPort, pin, "TOKEN", silenceMs = 400)
        val began = System.nanoTime()
        try {
            api.hello(10_000)
            fail("no hello was answered")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE, e.problem)
        }
        val ms = (System.nanoTime() - began) / 1_000_000
        assertEquals("one connection, not a second try", 1, held.size)
        assertTrue("given up after its handshake time, not twice that and not the 10 s ($ms ms)", ms < 3_000)
        held.forEach { runCatching { it.close() } }
    }

    @Test
    fun aClosedPortIsNotReachable() = runBlocking {
        val port = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")).use { it.localPort }
        try {
            StarkApi(listOf("127.0.0.1"), port, pin, "TOKEN").hello(5_000)
            fail("nothing listens there")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE, e.problem)
        }
    }

    @Test
    fun aCheckNobodyWaitsForEndsAtOnce() = runBlocking {
        // the app goes into the background during a quiet check: the connection must not stay open for its whole time
        val socket = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")).also { mute = it }
        val held = java.util.concurrent.CopyOnWriteArrayList<java.net.Socket>()
        thread(isDaemon = true) { runCatching { while (true) held += socket.accept() } }
        val api = StarkApi(listOf("127.0.0.1"), socket.localPort, pin, "TOKEN", silenceMs = 60_000)
        val check = launch(Dispatchers.IO) { runCatching { api.hello(30_000) } }
        while (held.isEmpty()) delay(10)
        val began = System.nanoTime()
        check.cancelAndJoin()
        val ms = (System.nanoTime() - began) / 1_000_000
        assertTrue("ended at once, not after its 30 s ($ms ms)", ms < 5_000)
        held.forEach { runCatching { it.close() } }
    }
}
