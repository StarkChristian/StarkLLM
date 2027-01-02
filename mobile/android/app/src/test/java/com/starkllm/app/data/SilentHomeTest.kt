package com.starkllm.app.data

import com.starkllm.app.HELLO_WITHIN_MS
import kotlinx.coroutines.runBlocking
import okhttp3.OkHttpClient
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketAddress
import java.net.SocketTimeoutException
import java.util.concurrent.CopyOnWriteArrayList
import javax.net.SocketFactory

/**
 * A firewall drops the connection instead of refusing it: every home address takes its whole connect time. All of them
 * together must leave the relay its turn before the hello is given up (HELLO_WITHIN_MS), the same as on iPhone.
 */
class SilentHomeTest {
    /** Home addresses that never answer, without the waiting: it notes how long each would have been waited for */
    private class SilentHome : SocketFactory() {
        val tries = CopyOnWriteArrayList<Pair<String, Int>>()

        override fun createSocket(): Socket = object : Socket() {
            override fun connect(endpoint: SocketAddress?, timeout: Int) {
                tries += (endpoint as InetSocketAddress).address.hostAddress!! to timeout
                throw SocketTimeoutException("connect timed out")
            }
        }

        override fun createSocket(host: String?, port: Int): Socket = throw UnsupportedOperationException()
        override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket = throw UnsupportedOperationException()
        override fun createSocket(host: InetAddress?, port: Int): Socket = throw UnsupportedOperationException()
        override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket = throw UnsupportedOperationException()
    }

    private fun silentHello(count: Int): List<Pair<String, Int>> = runBlocking {
        val silent = SilentHome()
        val addresses = (1..count).map { "192.168.0.$it" }
        val api = StarkApi(addresses, 8443, "x", "TOKEN", OkHttpClient.Builder().socketFactory(silent).build())
        try {
            api.hello(HELLO_WITHIN_MS)
            fail("no home address answers")
        } catch (e: ApiException) {
            assertEquals(Problem.UNREACHABLE, e.problem)
        }
        assertEquals("each address once", addresses, silent.tries.map { it.first })
        silent.tries
    }

    @Test
    fun oneSilentAddressWaitsFourSeconds() = assertEquals(listOf(4_000), silentHello(1).map { it.second })

    @Test
    fun twoSilentAddressesWaitAtMostTwoAndAHalfSecondsEach() = assertEquals(listOf(2_500, 2_500), silentHello(2).map { it.second })

    @Test
    fun fourAndEightSilentAddressesTakeTenSecondsTogether() {
        for (count in listOf(4, 8)) {
            val tries = silentHello(count)
            assertEquals(count, tries.size)
            assertTrue("$count addresses: ${tries.sumOf { it.second }} ms", tries.sumOf { it.second } <= HOME_ALL_MS)
        }
    }

    /** After all home addresses the relay still has the 10 s it waits for the PC (relay/server.js, pcWaitMs) */
    @Test
    fun theRelayKeepsItsTurn() {
        for (count in 1..16) assertTrue("$count", count * homeConnectMs(count) <= HOME_ALL_MS)
        assertTrue(HELLO_WITHIN_MS - HOME_ALL_MS >= 10_000)
    }
}
