package com.starkllm.app.data

import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.tls.HandshakeCertificates
import okhttp3.tls.HeldCertificate
import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.nio.ByteBuffer
import java.util.Collections
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import javax.net.ssl.SSLSocket
import kotlin.concurrent.thread

/**
 * Away from home, directly (Direct.kt): the 68 bytes before TLS, the pinned TLS over the direct connection, the order
 * of the ways and the addresses a direct way may go to. The whole way (PC, relay, phone) is simulated in
 * relay/direct.test.js; the PC's side is tested in desktop/test/phone-direct.test.js.
 */
class DirectTest {
    private val pcCertificate = HeldCertificate.Builder().commonName("StarkLLM phone link (test)").build()
    private val pin = Pinning.fingerprintOf(pcCertificate.certificate)
    private val keyId = ByteArray(8) { (it + 1).toByte() }
    private val key = ByteArray(32) { it.toByte() }
    private val servers = mutableListOf<ServerSocket>()

    @After
    fun stop() = servers.forEach { it.close() }

    private fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it) }

    @Test
    fun theSixtyEightBytesAreTheSameAsOnThePc() {
        // the same vector as desktop/test/phone-direct.test.js
        val b = Direct.preamble(keyId, key, 1764000000000L, ByteArray(16) { 0xaa.toByte() })
        assertEquals(Direct.PREAMBLE_SIZE, b.size)
        assertEquals(
            "534c443101020304050607080000019ab697e800aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa6b2a268ac92061ba1b7f82139e75651b1f06eee8f5a8d46fa6078e0d8ed8672f",
            hex(b),
        )
        // a new nonce every time: the PC accepts each one once
        assertFalse(Direct.preamble(keyId, key).contentEquals(Direct.preamble(keyId, key)))
    }

    /**
     * A stand-in for the PC (desktop/phone-direct.js + phonelink.js): it checks the 68 bytes, answers one byte, then
     * speaks TLS with its own certificate and answers one HTTP request.
     */
    private fun fakePc(accept: (ByteArray) -> Boolean = { verify(it) }, seen: MutableList<String> = Collections.synchronizedList(mutableListOf())): Int {
        val server = ServerSocket(0, 10, InetAddress.getByName("127.0.0.1")).also { servers += it }
        val tls = HandshakeCertificates.Builder().heldCertificate(pcCertificate).build().sslContext().socketFactory
        thread(isDaemon = true) {
            while (!server.isClosed) {
                val raw = runCatching { server.accept() }.getOrNull() ?: break
                thread(isDaemon = true) {
                    // a client that gives up (wrong certificate, closed socket) ends this thread quietly
                    runCatching { serveOne(raw, tls, accept, seen) }
                }
            }
        }
        return server.localPort
    }

    private fun serveOne(raw: java.net.Socket, tls: javax.net.ssl.SSLSocketFactory, accept: (ByteArray) -> Boolean, seen: MutableList<String>) {
        raw.use { s ->
            val head = ByteArray(Direct.PREAMBLE_SIZE)
            var n = 0
            while (n < head.size) {
                val r = s.getInputStream().read(head, n, head.size - n)
                if (r < 0) return
                n += r
            }
            if (!accept(head)) return
            s.getOutputStream().write(Direct.ACK)
            s.getOutputStream().flush()
            val ssl = tls.createSocket(s, null, s.port, false) as SSLSocket
            ssl.useClientMode = false
            ssl.startHandshake()
            val reader = ssl.inputStream.bufferedReader()
            val lines = generateSequence { reader.readLine() }.takeWhile { it.isNotEmpty() }.toList()
            seen += lines
            val body = """{"pc_name":"Demo-PC","via":"direct","via_relay":false}"""
            ssl.outputStream.write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: ${body.length}\r\nConnection: close\r\n\r\n$body".toByteArray())
            ssl.outputStream.flush()
            ssl.close()
        }
    }

    // what the PC checks: magic, key id, time, HMAC
    private fun verify(b: ByteArray): Boolean {
        val head = b.copyOfRange(0, 36)
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")) }.doFinal(head)
        val time = ByteBuffer.wrap(b, 12, 8).long
        return String(b, 0, 4, Charsets.US_ASCII) == "SLD1" && head.copyOfRange(4, 12).contentEquals(keyId) &&
            Math.abs(System.currentTimeMillis() - time) < 120_000 && mac.contentEquals(b.copyOfRange(36, 68))
    }

    private fun plan(port: Int, k: ByteArray = key, expires: Long = System.currentTimeMillis() + 600_000) =
        DirectPlan(DirectWay.Mapped(InetSocketAddress(InetAddress.getByName("127.0.0.1"), port)), DirectKey(keyId, k, expires)) { _, _ -> fail("no signal on a router port"); throw IOException() }

    private fun hello(client: OkHttpClient) =
        client.newCall(Request.Builder().url("https://${Direct.HOST}:47615/phone/v1/hello").header(DEVICE_HEADER, "TOKEN").build()).execute()

    @Test
    fun theDirectWayIsTheSamePinnedTls() {
        val seen = Collections.synchronizedList(mutableListOf<String>())
        val port = fakePc(seen = seen)
        hello(Direct.client(Pinning.client(pin), plan(port))).use { res ->
            assertEquals(200, res.code)
            assertTrue(res.body.string().contains("\"via\":\"direct\""))
        }
        assertTrue(seen.any { it == "GET /phone/v1/hello HTTP/1.1" })
        assertTrue(seen.any { it.equals("$DEVICE_HEADER: TOKEN", ignoreCase = true) })
    }

    @Test
    fun anotherCertificateOnTheDirectWayGetsNothing() {
        val seen = Collections.synchronizedList(mutableListOf<String>())
        val port = fakePc(seen = seen)
        val other = Pinning.fingerprintOf(HeldCertificate.Builder().build().certificate)
        try {
            hello(Direct.client(Pinning.client(other), plan(port))).close()
            fail("a PC with another certificate was trusted")
        } catch (e: IOException) {
            // the handshake failed before the request was sent
        }
        Thread.sleep(100)
        assertTrue("no request reached the other device", seen.isEmpty())
    }

    @Test
    fun aWrongOrExpiredKeyIsRefusedQuickly() {
        val port = fakePc()
        val started = System.currentTimeMillis()
        try {
            hello(Direct.client(Pinning.client(pin), plan(port, k = ByteArray(32) { 7 }))).close()
            fail("a wrong key was accepted")
        } catch (e: IOException) {
            assertTrue(System.currentTimeMillis() - started < 5_000)
        }
        try {
            hello(Direct.client(Pinning.client(pin), plan(port, expires = System.currentTimeMillis() - 1))).close()
            fail("an expired key was used")
        } catch (e: IOException) {
            assertTrue(e.message.orEmpty().contains("expired") || e.cause?.message.orEmpty().contains("expired"))
        }
    }

    @Test
    fun aClosedPortFailsAtOnce() {
        val s = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1"))
        val port = s.localPort
        s.close()
        val started = System.currentTimeMillis()
        try {
            hello(Direct.client(Pinning.client(pin), plan(port))).close()
            fail("connected to a closed port")
        } catch (e: IOException) {
            assertTrue("the relay can take over at once", System.currentTimeMillis() - started < 3_000)
        }
    }

    @Test
    fun theDirectWayComesBeforeTheRelay() {
        val home = listOf("192.168.0.47")
        // at home: the home address first
        assertEquals(listOf("192.168.0.47", WAY_DIRECT, WAY_RELAY), routeOrder(home, direct = true, relay = true, current = null, homeAgain = false))
        // away: the way that worked, and the direct way before the relay even when the relay worked last
        assertEquals(listOf(WAY_DIRECT, "192.168.0.47", WAY_RELAY), routeOrder(home, direct = true, relay = true, current = WAY_DIRECT, homeAgain = false))
        assertEquals(listOf(WAY_DIRECT, "192.168.0.47", WAY_RELAY), routeOrder(home, direct = true, relay = true, current = WAY_RELAY, homeAgain = false))
        // the direct way failed: the relay
        assertEquals(listOf(WAY_RELAY, "192.168.0.47"), routeOrder(home, direct = false, relay = true, current = WAY_RELAY, homeAgain = false))
        assertEquals(listOf("192.168.0.47", WAY_RELAY), routeOrder(home, direct = false, relay = true, current = WAY_DIRECT, homeAgain = false))
        // after a minute away from home the home address goes first again
        assertEquals(listOf("192.168.0.47", WAY_DIRECT, WAY_RELAY), routeOrder(home, direct = true, relay = true, current = WAY_DIRECT, homeAgain = true))
        // a PC without a relay: home only
        assertEquals(home, routeOrder(home, direct = false, relay = false, current = null, homeAgain = false))
    }

    @Test
    fun aDirectWayGoesOnlyToTheInternet() {
        fun a(s: String) = Direct.literal(s)
        for (s in listOf("84.130.12.7", "2a02:810d:4b40::5", "2001:4860:4860::8888")) assertTrue(s, Direct.allowed(a(s)))
        for (s in listOf("192.168.0.2", "10.1.2.3", "172.20.0.1", "100.64.0.1", "127.0.0.1", "169.254.0.1", "::1", "fe80::1", "fd00::1", "2001:db8::1", "2002:c000:204::1", "2001:0:4136::1", "ff02::1")) {
            assertFalse(s, Direct.allowed(a(s)))
        }
        assertTrue(Direct.isGlobalIpv6(a("2a02:810d::7")))
        assertFalse(Direct.isGlobalIpv6(a("84.130.12.7")))
        // only literals: a name in an answer is never looked up
        assertNull(Direct.literal("example.org"))
        assertNull(Direct.literal(""))
        assertNull(Direct.literal("1.2.3"))
        assertArrayEquals(byteArrayOf(84, 130.toByte(), 12, 7), Direct.literal("84.130.12.7")!!.address)
    }

    @Test
    fun theTopBarNamesTheWay() {
        assertEquals(Route.DIRECT, Hello(via = "direct").route)
        assertEquals(Route.RELAY, Hello(via = "relay", viaRelay = true).route)
        assertEquals(Route.RELAY, Hello(viaRelay = true).route)            // a PC before 2.7
        assertEquals(Route.HOME, Hello().route)
        assertEquals(Route.HOME, Hello(via = "home").route)
        val offer = json.decodeFromString(DirectOffer.serializer(), """{"key_id":"AQIDBAUGBwg","key":"AAECAwQFBgcICQoLDA0ODxAREhMUFRYXGBkaGxwdHh8","expires_in":900,"ipv6":true,"mapped":null}""")
        assertArrayEquals(keyId, Direct.decode(offer.keyId))
        assertArrayEquals(key, Direct.decode(offer.key))
        assertTrue(offer.ipv6)
        assertNull(offer.mapped)
    }

    @Test
    fun theIpv6WayTellsThePcItsPortAndTriesUntilTheDeadline() {
        // the "PC" listens on the port it named (as when its SYN and the phone's crossed); the phone binds its own port first
        val pc = ServerSocket(0, 1, InetAddress.getByName("127.0.0.1")).also { servers += it }
        val told = mutableListOf<Int>()
        thread(isDaemon = true) {
            runCatching {
                pc.accept().use { s ->
                    val head = ByteArray(Direct.PREAMBLE_SIZE)
                    var n = 0
                    while (n < head.size) n += s.getInputStream().read(head, n, head.size - n)
                    if (verify(head)) s.getOutputStream().write(Direct.ACK)
                    Thread.sleep(200)
                }
            }
        }
        val plan = DirectPlan(DirectWay.Ipv6(InetAddress.getByName("127.0.0.1")), DirectKey(keyId, key, System.currentTimeMillis() + 600_000)) { _, port ->
            told += port
            InetSocketAddress(InetAddress.getByName("127.0.0.1"), pc.localPort)
        }
        val socket = DirectSocket(plan)
        socket.connect(InetSocketAddress(Direct.HOST, 47615), 5_000)
        assertTrue(socket.isConnected)
        assertEquals(1, told.size)
        assertEquals(told[0], socket.localPort)
        socket.close()

        // the PC refuses (no IPv6, too many tries): no further attempts, the relay answers
        val refused = DirectPlan(DirectWay.Ipv6(InetAddress.getByName("127.0.0.1")), DirectKey(keyId, key, System.currentTimeMillis() + 600_000)) { _, _ ->
            throw DirectRefusedException("punch 409")
        }
        val started = System.currentTimeMillis()
        try {
            DirectSocket(refused).connect(InetSocketAddress(Direct.HOST, 47615), 5_000)
            fail("connected without the PC")
        } catch (e: DirectRefusedException) {
            assertTrue(System.currentTimeMillis() - started < 1_000)
        }
    }

    @Test
    fun theSocketIsAPlainSocketUnderneath() {
        // OkHttp sets the read timeout before connecting; the direct socket keeps it for the connection
        val port = fakePc()
        val s = DirectSocket(plan(port))
        s.soTimeout = 12_345
        s.connect(InetSocketAddress(Direct.HOST, 47615), 4_000)
        assertEquals(12_345, s.soTimeout)
        assertTrue(s.isConnected)
        assertFalse(s.isClosed)
        s.close()
        assertTrue(s.isClosed)
    }
}
