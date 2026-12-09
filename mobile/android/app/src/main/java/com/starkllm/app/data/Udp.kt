package com.starkllm.app.data

import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Socket
import java.net.SocketAddress
import java.net.SocketException
import java.net.SocketTimeoutException
import java.nio.ByteBuffer
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.locks.ReentrantLock
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.concurrent.withLock

/**
 * Away from home, directly over IPv4 through NAT (docs/phone-away.md, "Direct over UDP"); the same protocol as the PC's
 * desktop/udp-direct.js, and the test vectors in UdpTest.kt are the same bytes as in desktop/test/udp-direct.test.js.
 *
 * The phone learns its public address and port from a public STUN server (a plain binding request, RFC 8489; by default
 * Cloudflare's stun.cloudflare.com:3478), tells the PC
 * through the relay (inside the pinned TLS) and both send authenticated probes at the same moment; each probe opens the
 * sender's own router for exactly the other side. When a probe of the PC arrives, a small reliable stream runs over that
 * path and carries the same 68 bytes and the same pinned TLS as the other direct ways ([DirectSocket]).
 *
 * Packets: "SLU", type, 8-byte session id, body, 16-byte tag (HMAC-SHA256, cut). PROBE (1) and PROBE_ACK (2): role and 8
 * random bytes, tagged with the direct key; DATA (16): flags (1 = FIN), seq, ack, payload; ACK (17): ack and 32 bits of
 * selective ACK; RST (19); these with the session key HMAC(direct key, "SLU1 data" | session id).
 */
object UdpWire {
    const val PROBE = 1
    const val PROBE_ACK = 2
    const val DATA = 16
    const val ACK = 17
    const val RST = 19
    const val ROLE_PHONE = 0
    const val ROLE_PC = 1
    const val HEAD = 12
    const val TAG = 16
    const val MSS = 1200
    private val MAGIC = "SLU".toByteArray(Charsets.US_ASCII)
    private const val STUN_COOKIE = 0x2112a442

    fun hmac(key: ByteArray, vararg parts: ByteArray): ByteArray =
        Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")); parts.forEach { update(it) } }.doFinal()

    fun sessionKey(key: ByteArray, session: ByteArray): ByteArray = hmac(key, "SLU1 data".toByteArray(Charsets.US_ASCII), session)

    fun packet(type: Int, session: ByteArray, key: ByteArray, body: ByteArray = ByteArray(0)): ByteArray {
        val head = ByteArray(HEAD)
        MAGIC.copyInto(head)
        head[3] = type.toByte()
        session.copyInto(head, 4, 0, 8)
        val tag = hmac(key, head, body).copyOf(TAG)
        return head + body + tag
    }

    /** the type of a packet that starts with "SLU", or -1 */
    fun type(b: ByteArray, len: Int): Int =
        if (len < HEAD + TAG || b[0] != MAGIC[0] || b[1] != MAGIC[1] || b[2] != MAGIC[2]) -1 else b[3].toInt() and 0xff

    fun session(b: ByteArray): ByteArray = b.copyOfRange(4, 12)

    /** the body when the tag is right, else null */
    fun open(b: ByteArray, len: Int, key: ByteArray): ByteArray? {
        if (len < HEAD + TAG) return null
        val head = b.copyOfRange(0, HEAD)
        val body = b.copyOfRange(HEAD, len - TAG)
        val tag = hmac(key, head, body).copyOf(TAG)
        return if (MessageDigest.isEqual(tag, b.copyOfRange(len - TAG, len))) body else null
    }

    fun probeBody(role: Int, nonce: ByteArray): ByteArray = byteArrayOf(role.toByte()) + nonce.copyOf(8)

    fun dataBody(seq: Long, ack: Long, payload: ByteArray, fin: Boolean): ByteArray =
        ByteBuffer.allocate(9 + payload.size).put((if (fin) 1 else 0).toByte()).putInt(seq.toInt()).putInt(ack.toInt()).put(payload).array()

    fun ackBody(ack: Long, sack: Long = 0): ByteArray = ByteBuffer.allocate(8).putInt(ack.toInt()).putInt(sack.toInt()).array()

    fun u32(b: ByteArray, at: Int): Long = ByteBuffer.wrap(b, at, 4).int.toLong() and 0xffffffffL

    /** a plain binding request: 20 bytes, no attribute (it names no app) */
    fun stunRequest(tid: ByteArray): ByteArray = ByteBuffer.allocate(20)
        .putShort(1).putShort(0).putInt(STUN_COOKIE).put(tid, 0, 12).array()

    fun isStun(b: ByteArray, len: Int): Boolean = len >= 20 && (b[0].toInt() and 0xc0) == 0 && ByteBuffer.wrap(b, 4, 4).int == STUN_COOKIE

    /** the IPv4 address and port of the XOR-MAPPED-ADDRESS in a binding success answer to tid, or null (MAPPED-ADDRESS alone
     *  is not taken: a middlebox may rewrite it) */
    fun stunParse(b: ByteArray, len: Int, tid: ByteArray): InetSocketAddress? {
        if (!isStun(b, len) || ByteBuffer.wrap(b, 0, 2).short.toInt() != 0x0101) return null
        if (!b.copyOfRange(8, 20).contentEquals(tid)) return null
        val total = 20 + (ByteBuffer.wrap(b, 2, 2).short.toInt() and 0xffff)
        if (total > len) return null
        var i = 20
        var mapped: InetSocketAddress? = null
        while (i + 4 <= total) {
            val type = ByteBuffer.wrap(b, i, 2).short.toInt() and 0xffff
            val alen = ByteBuffer.wrap(b, i + 2, 2).short.toInt() and 0xffff
            if (i + 4 + alen > total) return null
            if (type == 0x0020 && alen == 8 && b[i + 5].toInt() == 1 && mapped == null) {
                val port = (ByteBuffer.wrap(b, i + 6, 2).short.toInt() and 0xffff) xor (STUN_COOKIE ushr 16)
                val a = ByteBuffer.wrap(b, i + 8, 4).int xor STUN_COOKIE
                mapped = InetSocketAddress(InetAddress.getByAddress(ByteBuffer.allocate(4).putInt(a).array()), port)
            }
            i += 4 + alen + ((4 - alen % 4) % 4)
        }
        return mapped
    }
}

/** A candidate from the PC, or null: a literal public IPv4 address (never a name) and a port */
internal fun udpCandidate(host: String?, port: Int): InetSocketAddress? {
    val a = Direct.literal(host)?.takeIf { it is Inet4Address && Direct.isPublicIpv4(it) } ?: return null
    return if (port in 1024..65535) InetSocketAddress(a, port) else null
}

/**
 * One reliable, ordered byte stream over a UDP path that is bound to one address of the PC. Retransmission after a
 * timeout (RFC 6298) and when three later packets were acknowledged selectively; a window that grows like TCP's.
 * [send] puts one packet on the wire; [receive] is called by the endpoint for packets of this session that passed
 * their tag. Ends by itself after [idleMs] without data (battery: the routers' mappings need a packet every 15 s).
 */
class UdpStream internal constructor(
    session: ByteArray,
    key: ByteArray,
    private val send: (ByteArray) -> Unit,
    private val idleMs: Long = 60_000,
    private val now: () -> Long = System::currentTimeMillis,
    startTicker: Boolean = true,
) {
    private val session = session.copyOf()
    internal val skey = UdpWire.sessionKey(key, session)
    private val lock = ReentrantLock()
    private val wake = lock.newCondition()
    private val canWrite = lock.newCondition()
    private class Out(val seq: Long, val payload: ByteArray, val fin: Boolean, var sentAt: Long = 0, var tries: Int = 0, var again: Boolean = false)
    private val queue = ArrayDeque<Out>()
    private val inflight = sortedMapOf<Long, Out>()
    private var queuedBytes = 0
    private var nextSeq = 0L
    private var lastAck = 0L
    private var cwnd = 16.0
    private var ssthresh = 512.0
    private var srtt = 0.0
    private var rttvar = 0.0
    private var rto = 1000.0
    private var recoveryUntil = 0L
    internal var expected = 0L
        private set
    private val ooo = HashMap<Long, Pair<ByteArray, Boolean>>()
    private var finSeq = -1L
    private var finAcked = false
    private var lastSent = now()
    private var lastHeard = now()
    private var lastData = now()
    @Volatile var closed = false
        private set
    @Volatile private var error: IOException? = null
    private val incoming = LinkedBlockingQueue<ByteArray>()
    @Volatile private var eof = false
    @Volatile var readTimeoutMs = 0
    @Volatile private var gotRst = false
    var onGone: (() -> Unit)? = null

    init {
        if (startTicker) Thread({ while (!closed) { lock.withLock { wake.await(if (inflight.isEmpty()) 1000 else 50, TimeUnit.MILLISECONDS) }; tick() } }, "starkllm-udp").apply { isDaemon = true }.start()
    }

    private fun out(type: Int, body: ByteArray) {
        lastSent = now()
        runCatching { send(UdpWire.packet(type, session, skey, body)) }
    }

    private fun pump() {
        while (queue.isNotEmpty() && inflight.size < cwnd.toInt()) {
            val p = queue.removeFirst()
            queuedBytes -= p.payload.size
            p.sentAt = now(); p.tries = 1
            inflight[p.seq] = p
            out(UdpWire.DATA, UdpWire.dataBody(p.seq, expected, p.payload, p.fin))
        }
        if (queuedBytes < BUFFER_LIMIT / 2) canWrite.signalAll()
        wake.signalAll()
    }

    private fun resend(p: Out) {
        p.sentAt = now(); p.tries += 1; p.again = true
        out(UdpWire.DATA, UdpWire.dataBody(p.seq, expected, p.payload, p.fin))
    }

    fun write(b: ByteArray, off: Int, len: Int): Unit = lock.withLock {
        var i = 0
        while (i < len) {
            while (queuedBytes >= BUFFER_LIMIT && !closed) canWrite.await(200, TimeUnit.MILLISECONDS)
            error?.let { throw it }
            if (closed || finSeq >= 0) throw SocketException("closed")
            val n = minOf(UdpWire.MSS, len - i)
            queue.addLast(Out(nextSeq++, b.copyOfRange(off + i, off + i + n), false))
            queuedBytes += n
            i += n
        }
        lastData = now()
        pump()
    }

    /** sends the end of this side (FIN) after what is queued */
    fun finish() {
        lock.withLock {
            if (finSeq >= 0 || closed) return
            finSeq = nextSeq++
            queue.addLast(Out(finSeq, ByteArray(0), true))
            pump()
        }
    }

    /** the next bytes, null at the end; blocks up to [readTimeoutMs] (0: without a limit) */
    fun read(): ByteArray? {
        if (eof) return null
        val got = if (readTimeoutMs > 0) incoming.poll(readTimeoutMs.toLong(), TimeUnit.MILLISECONDS) else incoming.take()
        if (got == null) throw SocketTimeoutException("Read timed out")
        if (got === END) { eof = true; error?.let { throw it }; return null }
        return got
    }

    private fun grow() {
        cwnd = if (cwnd < ssthresh) cwnd + 1 else cwnd + 1 / cwnd
        if (cwnd > 512) cwnd = 512.0
    }

    private fun sample(rtt: Long) {
        if (srtt == 0.0) { srtt = rtt.toDouble(); rttvar = rtt / 2.0 } else {
            rttvar = 0.75 * rttvar + 0.25 * kotlin.math.abs(srtt - rtt)
            srtt = 0.875 * srtt + 0.125 * rtt
        }
        rto = (srtt + 4 * rttvar).coerceIn(200.0, 4000.0)
    }

    private fun acked(ack: Long, sack: Long) {
        if (ack > nextSeq) return
        val t = now()
        var progress = false
        fun done(p: Out) {
            if (!p.again) sample(t - p.sentAt)
            inflight.remove(p.seq)
            grow()
            progress = true
        }
        inflight.headMap(ack).values.toList().forEach(::done)
        var highest = -1L
        for (i in 0 until 32) {
            if (((sack ushr i) and 1L) == 0L) continue
            val seq = ack + 1 + i
            highest = seq
            inflight[seq]?.let(::done)
        }
        if (ack > lastAck) {
            lastAck = ack
            if (finSeq >= 0 && ack > finSeq) finAcked = true
        }
        if (highest >= 0) {
            var lost = false
            for (p in inflight.values.toList()) {
                if (p.seq > highest - 3) break
                if (t - p.sentAt < maxOf(srtt, 20.0)) continue
                resend(p)
                lost = true
            }
            if (lost && t >= recoveryUntil) {
                ssthresh = maxOf(4.0, kotlin.math.floor(cwnd / 2))
                cwnd = ssthresh
                recoveryUntil = t + (if (srtt > 0) srtt.toLong() else 100L)
            }
        }
        if (progress) pump()
        maybeDone()
    }

    private fun sack(): Long {
        var s = 0L
        for (i in 0 until 32) if (ooo.containsKey(expected + 1 + i)) s = s or (1L shl i)
        return s
    }

    /** a packet of this session whose tag was right */
    internal fun receive(type: Int, body: ByteArray) { lock.withLock {
        if (closed) return
        lastHeard = now()
        when {
            type == UdpWire.RST -> { gotRst = true; fail(SocketException("closed by the PC")); return }
            type == UdpWire.ACK && body.size == 8 -> { acked(UdpWire.u32(body, 0), UdpWire.u32(body, 4)); return }
            type != UdpWire.DATA || body.size < 9 -> return
        }
        val fin = (body[0].toInt() and 1) == 1
        val seq = UdpWire.u32(body, 1)
        acked(UdpWire.u32(body, 5), 0)
        val payload = body.copyOfRange(9, body.size)
        if (payload.isNotEmpty()) lastData = now()
        if (seq >= expected && seq < expected + 1024 && !ooo.containsKey(seq)) ooo[seq] = payload to fin
        while (true) {
            val p = ooo.remove(expected) ?: break
            expected += 1
            if (p.first.isNotEmpty()) incoming.put(p.first)
            if (p.second) incoming.put(END)
        }
        out(UdpWire.ACK, UdpWire.ackBody(expected, sack()))
        maybeDone()
    } }

    // both sides ended and ours was acknowledged: gone without a reset
    private fun maybeDone() {
        if (finAcked && incoming.contains(END) || (finAcked && eof)) end(null, rst = false)
    }

    internal fun tick() { lock.withLock {
        if (closed) return
        val t = now()
        if (t - lastHeard > 45_000) { fail(SocketTimeoutException("the direct path is gone")); return }
        if (t - lastData > idleMs && finSeq < 0 && inflight.isEmpty() && queue.isEmpty()) { finish(); return }
        var lost = false
        for (p in inflight.values.toList()) {
            if (t - p.sentAt < rto) continue
            if (p.tries >= 9) { fail(SocketTimeoutException("no answer on the direct path")); return }
            resend(p)
            lost = true
        }
        if (lost) {
            ssthresh = maxOf(4.0, kotlin.math.floor(cwnd / 2))
            cwnd = 4.0
            rto = minOf(4000.0, rto * 2)
        }
        if (t - lastSent > 15_000) out(UdpWire.ACK, UdpWire.ackBody(expected, sack()))
    } }

    private fun fail(e: IOException) {
        error = e
        end(e, rst = !gotRst)
    }

    private fun end(e: IOException?, rst: Boolean) {
        if (closed) return
        if (rst) out(UdpWire.RST, ByteArray(0))
        closed = true
        if (e != null) error = e
        incoming.put(END)
        canWrite.signalAll()
        wake.signalAll()
        onGone?.invoke()
    }

    /** ends at once (a reset when the other side has not ended cleanly) */
    fun close() { lock.withLock { end(null, rst = !(finAcked && eof)) } }

    companion object {
        private val END = ByteArray(0)
        private const val BUFFER_LIMIT = 1024 * 1024
    }
}

/**
 * The phone's end of the UDP way: one socket per direct connection, the STUN request, the probes, and the stream on it.
 * [peerAllowed]: where probes may go (public IPv4; tests: loopback).
 */
class UdpEndpoint(
    private val bindAddress: InetAddress? = null,
    private val peerAllowed: (InetAddress) -> Boolean = { it is Inet4Address && Direct.isPublicIpv4(it) },
    private val idleMs: Long = 60_000,
) {
    private val socket = DatagramSocket(InetSocketAddress(bindAddress, 0))
    private val random = SecureRandom()
    private class StunWait(val tid: ByteArray, val server: InetSocketAddress, val answer: LinkedBlockingQueue<InetSocketAddress>)
    @Volatile private var stunWait: StunWait? = null
    @Volatile private var punch: Punch? = null
    @Volatile private var closed = false

    private class Punch(val session: ByteArray, val key: ByteArray, val skey: ByteArray, val candidates: List<InetSocketAddress>) {
        @Volatile var peer: InetSocketAddress? = null
        @Volatile var stream: UdpStream? = null
        val ready = LinkedBlockingQueue<Boolean>()
    }

    init {
        Thread(::receiveLoop, "starkllm-udp-in").apply { isDaemon = true }.start()
    }

    val port: Int get() = socket.localPort

    private fun receiveLoop() {
        val buf = ByteArray(2048)
        while (!closed) {
            val dp = DatagramPacket(buf, buf.size)
            try { socket.receive(dp) } catch (e: IOException) { if (closed) return else continue }
            val len = dp.length
            val from = InetSocketAddress(dp.address, dp.port)
            if (UdpWire.isStun(buf, len)) {
                // only the answer to our transaction, and only from the server it was sent to
                stunWait?.takeIf { it.server == from }?.let { w -> UdpWire.stunParse(buf, len, w.tid)?.let { w.answer.offer(it) } }
                continue
            }
            val type = UdpWire.type(buf, len)
            val p = punch ?: continue
            if (type < 0 || !UdpWire.session(buf).contentEquals(p.session)) continue
            if (type == UdpWire.PROBE || type == UdpWire.PROBE_ACK) {
                val body = UdpWire.open(buf, len, p.key) ?: continue
                if (body.size != 9 || body[0].toInt() == UdpWire.ROLE_PHONE) continue
                if (!bindable(p, from)) continue
                if (type == UdpWire.PROBE) send(UdpWire.packet(UdpWire.PROBE_ACK, p.session, p.key, UdpWire.probeBody(UdpWire.ROLE_PHONE, nonce())), from)
                establish(p, from)
                continue
            }
            val body = UdpWire.open(buf, len, p.skey) ?: continue
            if (p.peer == null) { if (!bindable(p, from)) continue; establish(p, from) }
            if (from != p.peer) continue
            p.stream?.receive(type, body)
        }
    }

    // the first address heard from is kept: one of the PC's candidates, or the same address with another port
    private fun bindable(p: Punch, from: InetSocketAddress): Boolean =
        p.peer?.let { it == from } ?: p.candidates.any { it.address == from.address }

    @Synchronized private fun establish(p: Punch, from: InetSocketAddress) {
        if (p.peer != null) return
        p.peer = from
        p.stream = UdpStream(p.session, p.key, { b -> send(b, from) }, idleMs)
        p.ready.offer(true)
    }

    private fun send(b: ByteArray, to: InetSocketAddress) {
        if (!closed) runCatching { socket.send(DatagramPacket(b, b.size, to)) }
    }

    private fun nonce() = ByteArray(8).also(random::nextBytes)

    /** this phone's address and port as the STUN server sees them, or null */
    fun reflexive(server: InetSocketAddress, tries: Int = 3, tryMs: Long = 700): InetSocketAddress? {
        repeat(tries) {
            val tid = ByteArray(12).also(random::nextBytes)
            val q = LinkedBlockingQueue<InetSocketAddress>()
            stunWait = StunWait(tid, server, q)
            send(UdpWire.stunRequest(tid), server)
            q.poll(tryMs, TimeUnit.MILLISECONDS)?.let { stunWait = null; return it }
        }
        stunWait = null
        return null
    }

    /** the candidates the PC is told: the reflexive address (only a public one) */
    fun candidates(server: InetSocketAddress?): List<InetSocketAddress> =
        listOfNotNull(server?.let { reflexive(it) }?.takeIf { peerAllowed(it.address) })

    /** probes to the PC's candidates until a packet of the PC arrives; the stream, or null after [budgetMs] */
    fun connect(session: ByteArray, key: ByteArray, theirs: List<InetSocketAddress>, budgetMs: Long = 6_000): UdpStream? {
        val targets = theirs.filter { peerAllowed(it.address) }.distinct().take(4)
        if (targets.isEmpty()) return null
        val p = Punch(session.copyOf(), key.copyOf(), UdpWire.sessionKey(key, session), targets)
        punch = p
        val start = System.currentTimeMillis()
        while (!closed && p.peer == null) {
            val elapsed = System.currentTimeMillis() - start
            if (elapsed > budgetMs) return null
            for (c in targets) send(UdpWire.packet(UdpWire.PROBE, p.session, p.key, UdpWire.probeBody(UdpWire.ROLE_PHONE, nonce())), c)
            p.ready.poll(if (elapsed < 1000) 100 else 250, TimeUnit.MILLISECONDS)
        }
        return p.stream?.also { s -> s.onGone = { close() } }
    }

    fun close() {
        closed = true
        punch?.stream?.close()
        socket.close()
    }

    companion object {
        /**
         * The public STUN servers, tried in this order: Cloudflare's (Cloudflare, Inc. already carries the relay's
         * traffic; it sees the public address and port of the request, nothing else). No second one: when it does not
         * answer, the relay is used as before. The same list as DEFAULT_STUN in desktop/udp-direct.js.
         */
        val STUN_SERVERS = listOf("stun.cloudflare.com" to 3478)

        /** the first STUN server whose name has an IPv4 address (system DNS), or null */
        fun stunServer(servers: List<Pair<String, Int>> = STUN_SERVERS): InetSocketAddress? = servers.firstNotNullOfOrNull { (host, port) ->
            runCatching { InetAddress.getAllByName(host).firstOrNull { it is Inet4Address }?.let { InetSocketAddress(it, port) } }.getOrNull()
        }
    }
}

/** The UDP stream as a plain socket for [DirectSocket] (and so for OkHttp's TLS over it) */
class UdpStreamSocket(private val stream: UdpStream, private val endpoint: UdpEndpoint, private val peer: InetSocketAddress) : Socket() {
    private val input = object : InputStream() {
        private var buf = ByteArray(0)
        private var pos = 0
        override fun read(): Int {
            val one = ByteArray(1)
            return if (read(one, 0, 1) <= 0) -1 else one[0].toInt() and 0xff
        }
        override fun read(b: ByteArray, off: Int, len: Int): Int {
            if (len == 0) return 0
            while (pos >= buf.size) {
                buf = stream.read() ?: return -1
                pos = 0
            }
            val n = minOf(len, buf.size - pos)
            buf.copyInto(b, off, pos, pos + n)
            pos += n
            return n
        }
        override fun available(): Int = buf.size - pos
        override fun close() = this@UdpStreamSocket.close()
    }
    private val output = object : OutputStream() {
        override fun write(b: Int) = write(byteArrayOf(b.toByte()), 0, 1)
        override fun write(b: ByteArray, off: Int, len: Int) = stream.write(b, off, len)
        override fun close() = this@UdpStreamSocket.close()
    }
    @Volatile private var done = false

    override fun getInputStream(): InputStream = input
    override fun getOutputStream(): OutputStream = output
    override fun isConnected() = true
    override fun isClosed() = done
    override fun getSoTimeout() = stream.readTimeoutMs
    override fun setSoTimeout(timeout: Int) { stream.readTimeoutMs = timeout }
    override fun getInetAddress(): InetAddress = peer.address
    override fun getPort() = peer.port
    override fun getLocalPort() = endpoint.port
    override fun getRemoteSocketAddress(): SocketAddress = peer
    override fun setTcpNoDelay(on: Boolean) {}
    override fun getTcpNoDelay() = true
    override fun setKeepAlive(on: Boolean) {}
    override fun shutdownOutput() = stream.finish()
    override fun shutdownInput() {}
    override fun close() {
        if (done) return
        done = true
        stream.finish()
        // the FIN goes out with what is queued; the socket follows when the stream is gone (or at the latest after 2 s)
        Thread({ val end = System.currentTimeMillis() + 2_000; while (!stream.closed && System.currentTimeMillis() < end) Thread.sleep(50); stream.close(); endpoint.close() }, "starkllm-udp-close").apply { isDaemon = true }.start()
    }
}
