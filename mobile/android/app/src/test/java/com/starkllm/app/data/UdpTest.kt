package com.starkllm.app.data

import org.junit.After
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.InetAddress
import java.net.InetSocketAddress
import java.util.Random
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

/**
 * Away from home, directly over IPv4 through NAT (Udp.kt): the same bytes as the PC (desktop/test/udp-direct.test.js),
 * the STUN answer, the reliable stream over a link that loses and reorders packets, punching on loopback against
 * a PC that follows desktop/udp-direct.js, and that the phone gives up in time. The whole way between two NATed networks
 * is tested in relay/lab/nat.
 */
class UdpTest {
    // the bytes shared with the PC (desktop/test/udp-direct.test.js) and iOS (UdpWireTests.swift)
    private val wire = kotlinx.serialization.json.Json.parseToJsonElement(wireFile().readText()).jsonObject
    private val key = unhex(wire.str("key"))
    private val session = unhex(wire.str("session"))
    private val closers = mutableListOf<() -> Unit>()
    private val loopback: (InetAddress) -> Boolean = { it.isLoopbackAddress }

    @After
    fun stop() = closers.forEach { runCatching(it) }

    private fun hex(b: ByteArray) = b.joinToString("") { "%02x".format(it) }

    @Test
    fun `packets are the same bytes as on the PC`() {
        val probe = wire.obj("probe")
        assertEquals(
            probe.str("hex"),
            hex(UdpWire.packet(UdpWire.PROBE, session, key, UdpWire.probeBody(probe.str("role").toInt(), unhex(probe.str("nonce"))))),
        )
        val skey = UdpWire.sessionKey(key, session)
        assertEquals(wire.str("sessionKey"), hex(skey))
        val d = wire.obj("data")
        val data = UdpWire.packet(UdpWire.DATA, session, skey,
            UdpWire.dataBody(d.str("seq").toLong(), d.str("ack").toLong(), unhex(d.str("payload")), d.str("fin").toBoolean()))
        assertEquals(d.str("hex"), hex(data))
        val a = wire.obj("ack")
        assertEquals(a.str("hex"), hex(UdpWire.packet(UdpWire.ACK, session, skey, UdpWire.ackBody(a.str("ack").toLong(), a.str("sack").toLong()))))
        assertEquals(UdpWire.DATA, UdpWire.type(data, data.size))
        assertNotNull(UdpWire.open(data, data.size, skey))
        val bad = data.copyOf().also { it[14] = (it[14].toInt() xor 1).toByte() }
        assertNull(UdpWire.open(bad, bad.size, skey))
        assertNull(UdpWire.open(data, data.size, key))
    }

    @Test
    fun `the STUN answer gives the public address and port, from XOR-MAPPED-ADDRESS only`() {
        val stun = wire.obj("stun")
        val tid = unhex(stun.str("tid"))
        assertEquals(stun.str("request"), hex(UdpWire.stunRequest(tid)))
        // MAPPED-ADDRESS alone is not taken
        val mappedOnly = unhex(stun.str("mappedOnly"))
        assertNull(UdpWire.stunParse(mappedOnly, mappedOnly.size, tid))
        val answer = unhex(stun.str("answer"))
        val got = UdpWire.stunParse(answer, answer.size, tid)
        assertEquals(stun.str("address"), got?.address?.hostAddress)
        assertEquals(stun.str("port").toInt(), got?.port)
        assertNull(UdpWire.stunParse(answer, answer.size, ByteArray(12) { 8 }))
    }

    @Test
    fun `candidates of the PC are literal public IPv4 addresses only`() {
        assertEquals(InetSocketAddress(InetAddress.getByName("8.8.4.4"), 5000), udpCandidate("8.8.4.4", 5000))
        assertNull(udpCandidate("192.168.1.2", 5000))
        assertNull(udpCandidate("100.64.0.1", 5000))
        assertNull(udpCandidate("stun.example.com", 5000))
        assertNull(udpCandidate("2001:4860::1", 5000))
        assertNull(udpCandidate("8.8.4.4", 0))
        assertNull(udpCandidate("8.8.4.4", 1023))
        assertNotNull(udpCandidate("8.8.4.4", 1024))
    }

    // two streams joined by a link that loses 10 %, duplicates and reorders packets
    private fun lossyPair(): Pair<UdpStream, UdpStream> {
        val rnd = Random(42)
        val pool = Executors.newScheduledThreadPool(2)
        closers += { pool.shutdownNow() }
        lateinit var a: UdpStream
        lateinit var b: UdpStream
        fun deliver(to: () -> UdpStream): (ByteArray) -> Unit = { buf ->
            synchronized(rnd) {
                if (rnd.nextDouble() >= 0.1) {
                    val copies = if (rnd.nextDouble() < 0.05) 2 else 1
                    repeat(copies) {
                        pool.schedule({
                            val s = to()
                            val body = UdpWire.open(buf, buf.size, s.skey)
                            if (body != null) s.receive(UdpWire.type(buf, buf.size), body)
                        }, 2L + rnd.nextInt(15), TimeUnit.MILLISECONDS)
                    }
                }
            }
        }
        a = UdpStream(session, key, deliver { b })
        b = UdpStream(session, key, deliver { a })
        closers += { a.close(); b.close() }
        return a to b
    }

    private fun readAll(s: UdpStream): ByteArray {
        val out = java.io.ByteArrayOutputStream()
        while (true) out.write(s.read() ?: break)
        return out.toByteArray()
    }

    @Test(timeout = 60_000)
    fun `the stream delivers everything in order over a lossy link, both ways`() {
        val (a, b) = lossyPair()
        val one = ByteArray(300 * 1024).also { Random(1).nextBytes(it) }
        val two = ByteArray(80 * 1024 + 17).also { Random(2).nextBytes(it) }
        var gotB = ByteArray(0)
        val reader = thread { gotB = readAll(b) }
        thread { a.write(one, 0, one.size); a.finish() }
        b.write(two, 0, two.size)
        b.finish()
        val gotA = readAll(a)
        reader.join()
        assertArrayEquals(one, gotB)
        assertArrayEquals(two, gotA)
    }

    // a PC on loopback that follows desktop/udp-direct.js: answers the STUN server's part too, probes the phone, ACKs data
    private class FakePc(val key: ByteArray, val session: ByteArray) {
        val socket = DatagramSocket(0, InetAddress.getLoopbackAddress())
        val received = java.io.ByteArrayOutputStream()
        @Volatile var phone: InetSocketAddress? = null
        private var next = 0L
        val skey = UdpWire.sessionKey(key, session)
        init {
            thread(isDaemon = true) {
                val buf = ByteArray(2048)
                while (!socket.isClosed) {
                    val dp = DatagramPacket(buf, buf.size)
                    runCatching { socket.receive(dp) }.onFailure { return@thread }
                    val from = InetSocketAddress(dp.address, dp.port)
                    val pkt = buf.copyOf(dp.length)
                    if (UdpWire.isStun(pkt, pkt.size)) {
                        // the STUN server: the sender's address, XOR-mapped (RFC 8489)
                        val tid = pkt.copyOfRange(8, 20)
                        val a = java.nio.ByteBuffer.wrap(from.address.address).int xor 0x2112a442
                        val ans = java.nio.ByteBuffer.allocate(32).putShort(0x0101).putShort(12).putInt(0x2112a442).put(tid)
                            .putShort(0x0020).putShort(8).put(0).put(1).putShort((from.port xor 0x2112).toShort()).putInt(a).array()
                        socket.send(DatagramPacket(ans, ans.size, from))
                        continue
                    }
                    when (UdpWire.type(pkt, pkt.size)) {
                        UdpWire.PROBE -> if (UdpWire.open(pkt, pkt.size, key) != null) {
                            phone = from
                            val ack = UdpWire.packet(UdpWire.PROBE_ACK, session, key, UdpWire.probeBody(UdpWire.ROLE_PC, ByteArray(8)))
                            socket.send(DatagramPacket(ack, ack.size, from))
                        }
                        UdpWire.DATA -> UdpWire.open(pkt, pkt.size, skey)?.let { body ->
                            val seq = UdpWire.u32(body, 1)
                            synchronized(received) { if (seq == next) { received.write(body, 9, body.size - 9); next += 1 } }
                            val a = UdpWire.packet(UdpWire.ACK, session, skey, UdpWire.ackBody(next))
                            socket.send(DatagramPacket(a, a.size, from))
                        }
                    }
                }
            }
        }
        val address get() = InetSocketAddress(InetAddress.getLoopbackAddress(), socket.localPort)
        fun sendData(seq: Long, payload: ByteArray) {
            val p = UdpWire.packet(UdpWire.DATA, session, skey, UdpWire.dataBody(seq, 0, payload, false))
            socket.send(DatagramPacket(p, p.size, phone))
        }
    }

    @Test(timeout = 20_000)
    fun `punching on loopback finds the PC and the stream carries data both ways`() {
        val pc = FakePc(key, session)
        closers += { pc.socket.close() }
        val ep = UdpEndpoint(InetAddress.getLoopbackAddress(), loopback)
        closers += { ep.close() }
        val mine = ep.candidates(pc.address)
        assertEquals(listOf(InetSocketAddress(InetAddress.getLoopbackAddress(), ep.port)), mine)
        val stream = ep.connect(session, key, listOf(pc.address), 3_000)
        assertNotNull(stream)
        stream!!.write("ping".toByteArray(), 0, 4)
        val until = System.currentTimeMillis() + 3_000
        while (synchronized(pc.received) { pc.received.size() } < 4 && System.currentTimeMillis() < until) Thread.sleep(20)
        assertEquals("ping", synchronized(pc.received) { pc.received.toString(Charsets.UTF_8.name()) })
        pc.sendData(0, "pong".toByteArray())
        stream.readTimeoutMs = 3_000
        assertEquals("pong", String(stream.read()!!))
    }

    @Test(timeout = 20_000)
    fun `punching gives up in time when the PC never answers (symmetric or carrier NAT), and probes only allowed addresses`() {
        val hole = DatagramSocket(0, InetAddress.getLoopbackAddress())
        closers += { hole.close() }
        val ep = UdpEndpoint(InetAddress.getLoopbackAddress(), loopback)
        closers += { ep.close() }
        val t0 = System.currentTimeMillis()
        assertNull(ep.connect(session, key, listOf(InetSocketAddress(InetAddress.getLoopbackAddress(), hole.localPort)), 700))
        assertTrue(System.currentTimeMillis() - t0 < 2_000)
        val strict = UdpEndpoint(InetAddress.getLoopbackAddress())
        closers += { strict.close() }
        assertNull(strict.connect(session, key, listOf(InetSocketAddress(InetAddress.getLoopbackAddress(), hole.localPort)), 700))
        // the STUN server did not answer: no candidate, so the UDP way is not tried
        assertEquals(emptyList<InetSocketAddress>(), ep.candidates(InetSocketAddress(InetAddress.getLoopbackAddress(), hole.localPort)))
    }

    @Test(timeout = 20_000)
    fun `a STUN answer from another address than the server asked is ignored`() {
        // the "server" gets the request, but the answer (right transaction) comes from another socket
        val server = DatagramSocket(0, InetAddress.getLoopbackAddress())
        val other = DatagramSocket(0, InetAddress.getLoopbackAddress())
        closers += { server.close(); other.close() }
        thread(isDaemon = true) {
            val buf = ByteArray(2048)
            while (!server.isClosed) {
                val dp = DatagramPacket(buf, buf.size)
                runCatching { server.receive(dp) }.onFailure { return@thread }
                val tid = buf.copyOfRange(8, 20)
                val a = java.nio.ByteBuffer.wrap(dp.address.address).int xor 0x2112a442
                val ans = java.nio.ByteBuffer.allocate(32).putShort(0x0101).putShort(12).putInt(0x2112a442).put(tid)
                    .putShort(0x0020).putShort(8).put(0).put(1).putShort((dp.port xor 0x2112).toShort()).putInt(a).array()
                runCatching { other.send(DatagramPacket(ans, ans.size, dp.address, dp.port)) }
            }
        }
        val ep = UdpEndpoint(InetAddress.getLoopbackAddress(), loopback)
        closers += { ep.close() }
        assertNull(ep.reflexive(InetSocketAddress(InetAddress.getLoopbackAddress(), server.localPort), tries = 2, tryMs = 300))
        assertEquals("stun.cloudflare.com" to 3478, UdpEndpoint.STUN_SERVERS.first())
    }
}

private fun JsonObject.obj(name: String): JsonObject = getValue(name).jsonObject
private fun JsonObject.str(name: String): String = getValue(name).jsonPrimitive.content

private fun unhex(s: String) = ByteArray(s.length / 2) { s.substring(it * 2, it * 2 + 2).toInt(16).toByte() }

// desktop/test/fixtures/udp-wire.json, from the module directory (Gradle runs unit tests there) or the repository root
private fun wireFile(): java.io.File =
    listOf("../../../desktop/test/fixtures/udp-wire.json", "desktop/test/fixtures/udp-wire.json")
        .map { java.io.File(it) }.firstOrNull { it.isFile } ?: error("desktop/test/fixtures/udp-wire.json not found")
