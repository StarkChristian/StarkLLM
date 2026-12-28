package com.starkllm.app.data

import okhttp3.OkHttpClient
import org.junit.After
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.util.concurrent.CopyOnWriteArrayList
import java.util.concurrent.atomic.AtomicReference
import kotlin.concurrent.thread

/** Away from home: a relay that does not connect the PC must not keep the phone at "Connecting…" past its time limit */
class RelayConnectTest {
    private var relay: ServerSocket? = null
    private val held = CopyOnWriteArrayList<java.net.Socket>()

    @After
    fun stop() {
        held.forEach { runCatching { it.close() } }
        relay?.close()
    }

    /** a relay that takes the connection and never answers the WebSocket handshake */
    private fun silentRelay(): String {
        val s = ServerSocket(0, 50, InetAddress.getByName("127.0.0.1")).also { relay = it }
        thread(isDaemon = true) { runCatching { while (true) held += s.accept() } }
        return "ws://127.0.0.1:${s.localPort}"
    }

    @Test
    fun closingTheSocketEndsAConnectThatWaitsForTheRelay() {
        val socket = RelaySocket(silentRelay(), RelayIds("a".repeat(22)), OkHttpClient())
        val error = AtomicReference<Throwable?>(null)
        val connecting = thread { try { socket.connect(InetSocketAddress.createUnresolved(Relay.HOST, 443), 20_000) } catch (e: Throwable) { error.set(e) } }
        val until = System.currentTimeMillis() + 5_000
        while (held.isEmpty() && System.currentTimeMillis() < until) Thread.sleep(10)
        assertTrue("the relay was reached", held.isNotEmpty())
        val began = System.nanoTime()
        socket.close()          // what OkHttp does when the hello's time is over
        connecting.join(5_000)
        val ms = (System.nanoTime() - began) / 1_000_000
        if (connecting.isAlive) fail("connect() still waits after close()")
        assertTrue("ended with an error: ${error.get()}", error.get() is IOException)
        assertTrue("at once, not after its 20 s ($ms ms)", ms < 2_000)
    }

    @Test
    fun thePhoneWaitsForTheRelayLittleMoreThanTheRelayWaitsForThePc() {
        // relay/server.js gives the PC 10 s (pcWaitMs) to take a phone
        assertTrue(RELAY_CONNECT_S in 10L..15L)
    }
}
