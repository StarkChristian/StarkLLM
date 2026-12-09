package com.starkllm.app.data

import okhttp3.Dns
import okhttp3.OkHttpClient
import java.io.IOException
import java.io.InputStream
import java.io.OutputStream
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.Inet6Address
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Proxy
import java.net.Socket
import java.net.SocketAddress
import java.net.SocketTimeoutException
import java.nio.ByteBuffer
import java.security.SecureRandom
import java.util.Base64
import java.util.concurrent.TimeUnit
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import javax.net.SocketFactory

/** The way the last answer came: the home network, directly while away from home, or through the StarkLLM relay */
enum class Route(val wire: String) { HOME("home"), DIRECT("direct"), RELAY("relay") }

internal const val WAY_RELAY = "relay"
internal const val WAY_DIRECT = "direct"

/**
 * The order in which the ways to the PC are tried: the PC's home addresses, then the direct way, then the relay. The way
 * that answered last goes first; after a minute away from home the home addresses go first again (homeAgain); the
 * direct way always comes before the relay when there is one.
 */
internal fun routeOrder(home: List<String>, direct: Boolean, relay: Boolean, current: String?, homeAgain: Boolean): List<String> {
    val ways = home + listOfNotNull(if (direct) WAY_DIRECT else null, if (relay) WAY_RELAY else null)
    if (homeAgain) return ways
    val first = if (current == WAY_RELAY && direct) WAY_DIRECT else current
    return if (first == null || first !in ways) ways else listOf(first) + (ways - first)
}

/**
 * Away from home, directly (docs/phone-away.md, "Direct connection"): the phone and the PC connect without the relay where
 * the networks allow it. The PC names the ways in an offer the phone gets through a connection it already has (the relay,
 * TLS from end to end), together with a key that is valid for this phone and 15 minutes.
 *
 * Before TLS the phone sends 68 bytes: "SLD1", the key id, the time, a random nonce and an HMAC-SHA256 over them (the PC
 * accepts a nonce once, desktop/phone-direct.js). The PC answers one byte; then the same TLS as at home starts, with the
 * PC's certificate pinned at pairing ([Pinning]). Someone on the way sees encrypted bytes only.
 */
object Direct {
    /** the made-up host name of a direct connection (never looked up: [dns] answers it) */
    const val HOST = "starkllm-direct.invalid"
    const val PREAMBLE_SIZE = 68
    const val ACK = 1
    private val MAGIC = "SLD1".toByteArray(Charsets.US_ASCII)
    private val random = SecureRandom()

    val dns = Dns { host -> if (host == HOST) listOf(InetAddress.getByAddress(HOST, byteArrayOf(192.toByte(), 0, 2, 2))) else Dns.SYSTEM.lookup(host) }

    fun preamble(keyId: ByteArray, key: ByteArray, timeMs: Long = System.currentTimeMillis(), nonce: ByteArray = ByteArray(16).also(random::nextBytes)): ByteArray {
        require(keyId.size == 8 && key.size == 32 && nonce.size == 16)
        val head = ByteBuffer.allocate(36).put(MAGIC).put(keyId).putLong(timeMs).put(nonce).array()
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(key, "HmacSHA256")) }.doFinal(head)
        return head + mac
    }

    /** 2000::/3, without documentation, 6to4 and Teredo addresses */
    fun isGlobalIpv6(a: InetAddress?): Boolean {
        if (a !is Inet6Address) return false
        val b = a.address
        if ((b[0].toInt() and 0xe0) != 0x20) return false
        val first = ((b[0].toInt() and 0xff) shl 8) or (b[1].toInt() and 0xff)
        val second = ((b[2].toInt() and 0xff) shl 8) or (b[3].toInt() and 0xff)
        if (first == 0x2002) return false
        if (first == 0x2001 && (second == 0x0db8 || second == 0)) return false
        return true
    }

    /** not a home network, carrier NAT (100.64/10), loopback, link-local or multicast address */
    fun isPublicIpv4(a: InetAddress?): Boolean {
        if (a !is Inet4Address) return false
        val x = a.address[0].toInt() and 0xff
        val y = a.address[1].toInt() and 0xff
        if (x == 0 || x == 10 || x == 127 || x >= 224) return false
        if (x == 100 && y in 64..127) return false
        if (x == 169 && y == 254) return false
        if (x == 172 && y in 16..31) return false
        if (x == 192 && y == 168) return false
        return true
    }

    /** where a direct connection may go: only the internet (an answer cannot send the phone into a home network) */
    fun allowed(a: InetAddress?): Boolean = isPublicIpv4(a) || isGlobalIpv6(a)

    /** an address in an answer of the PC; only a literal, never a name to look up */
    fun literal(s: String?): InetAddress? {
        if (s.isNullOrEmpty() || s.length > 45) return null
        if (!s.all { it.isDigit() || it in 'a'..'f' || it in 'A'..'F' || it == ':' || it == '.' }) return null
        if (!s.contains(':') && s.count { it == '.' } != 3) return null
        return runCatching { InetAddress.getByName(s) }.getOrNull()
    }

    /**
     * The phone's own global IPv6 address on the network it uses now, or null. A UDP socket is "connected" to a global
     * address so that the system picks the address it would send from; nothing is sent.
     */
    fun localIpv6(): InetAddress? = runCatching {
        DatagramSocket().use { s ->
            s.connect(InetAddress.getByName("2000::1"), 9)
            s.localAddress.takeIf { isGlobalIpv6(it) }
        }
    }.getOrNull()

    fun decode(s: String): ByteArray = Base64.getUrlDecoder().decode(s)

    /** the pinned client for one direct way: the same TLS as at home, over [DirectSocket] */
    fun client(pinned: OkHttpClient, plan: DirectPlan): OkHttpClient =
        pinned.newBuilder()
            .dns(dns)
            .proxy(Proxy.NO_PROXY)
            .socketFactory(DirectSocketFactory(plan))
            // a connection through the IPv6 way can take a few tries; then the relay answers
            .connectTimeout(9, TimeUnit.SECONDS)
            .build()
}

/** A key from the PC's offer: valid for this phone only, until [expiresAt] */
class DirectKey(val id: ByteArray, val secret: ByteArray, val expiresAt: Long)

/** How to reach the PC directly */
sealed interface DirectWay {
    /** a port on the PC's home router (UPnP / NAT-PMP, turned on by the user on the PC) */
    data class Mapped(val address: InetSocketAddress) : DirectWay

    /** IPv6: the phone and the PC connect to each other at the same moment (TCP simultaneous open) */
    data class Ipv6(val local: InetAddress) : DirectWay

    /** IPv4 through NAT: both send UDP probes at the same moment, then a reliable stream over that path (Udp.kt) */
    data class Udp4(val stun: InetSocketAddress?) : DirectWay
}

/** The PC said no to a direct connection (or could not be asked): no further tries for this connection */
class DirectRefusedException(message: String) : IOException(message)

/**
 * One direct way. [signal] asks the PC (through the relay) to connect to this phone's address and port, and returns the
 * PC's address and port; it is used for the IPv6 way, once per connection. [udpSignal] tells the PC (through the relay)
 * a session id, the key id and this phone's candidates, and returns the PC's candidates; the UDP way, once per connection.
 */
class DirectPlan(
    val way: DirectWay,
    key: DirectKey,
    val udpSignal: (ByteArray, ByteArray, List<InetSocketAddress>) -> List<InetSocketAddress> = { _, _, _ -> throw DirectRefusedException("no UDP way") },
    val signal: (InetAddress, Int) -> InetSocketAddress,
) {
    @Volatile var key: DirectKey = key
}

class DirectSocketFactory(private val plan: DirectPlan) : SocketFactory() {
    override fun createSocket(): Socket = DirectSocket(plan)
    override fun createSocket(host: String?, port: Int): Socket = createSocket().also { it.connect(InetSocketAddress.createUnresolved(host, port)) }
    override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket = createSocket(host, port)
    override fun createSocket(host: InetAddress?, port: Int): Socket = createSocket().also { it.connect(InetSocketAddress(host, port)) }
    override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket = createSocket(address, port)
}

/**
 * The plain connection under the TLS of [Pinning] on the direct way. connect() ignores the made-up address OkHttp asks
 * for, reaches the PC by the [DirectPlan], shows the key and waits for the PC's one byte; then OkHttp does the TLS
 * handshake over it with the pinned certificate, exactly as at home.
 */
class DirectSocket(private val plan: DirectPlan) : Socket() {
    @Volatile private var inner: Socket? = null
    @Volatile private var closed = false
    private var timeout = 0

    override fun connect(endpoint: SocketAddress?) = connect(endpoint, 0)

    override fun connect(endpoint: SocketAddress?, connectTimeout: Int) {
        val budget = if (connectTimeout > 0) connectTimeout else 9_000
        val key = plan.key
        if (key.expiresAt <= System.currentTimeMillis()) throw DirectRefusedException("The key for the direct connection has expired")
        val s = when (val way = plan.way) {
            is DirectWay.Mapped -> Socket().also { it.connect(way.address, minOf(budget, 2_500)) }
            is DirectWay.Ipv6 -> punch(way.local, budget)
            is DirectWay.Udp4 -> udp(way, key, budget)
        }
        try {
            s.tcpNoDelay = true
            s.soTimeout = 4_000
            s.getOutputStream().apply {
                write(Direct.preamble(key.id, key.secret))
                flush()
            }
            if (s.getInputStream().read() != Direct.ACK) throw DirectRefusedException("The PC did not accept the direct connection")
            s.soTimeout = timeout
        } catch (e: IOException) {
            s.close()
            throw e
        }
        inner = s
        if (closed) s.close()
    }

    // from a port of its own, which the PC is told; tried again until the deadline (the first SYNs may be dropped)
    private fun punch(local: InetAddress, budget: Int): Socket {
        val deadline = System.currentTimeMillis() + minOf(budget, 5_000)
        var port = 0
        var target: InetSocketAddress? = null
        var last: IOException? = null
        while (!closed && System.currentTimeMillis() < deadline) {
            val s = Socket()
            try {
                s.reuseAddress = true
                s.bind(InetSocketAddress(local, port))
                port = s.localPort
                val to = target ?: plan.signal(local, port).also { target = it }
                val left = (deadline - System.currentTimeMillis()).toInt()
                if (left <= 0) {
                    s.close()
                    break
                }
                s.connect(to, minOf(1_500, left))
                return s
            } catch (e: DirectRefusedException) {
                s.close()
                throw e
            } catch (e: IOException) {
                s.close()
                last = e
                Thread.sleep(150)
            }
        }
        throw last ?: SocketTimeoutException("No direct connection in time")
    }

    // IPv4 through NAT: this phone's public address from a public STUN server, the session through the relay, then probes
    private fun udp(way: DirectWay.Udp4, key: DirectKey, budget: Int): Socket {
        val deadline = System.currentTimeMillis() + budget
        val ep = UdpEndpoint()
        try {
            val mine = ep.candidates(way.stun)
            if (mine.isEmpty()) throw DirectRefusedException("No public address for the UDP way")
            val session = ByteArray(8).also { SecureRandom().nextBytes(it) }
            val theirs = plan.udpSignal(session, key.id, mine)
            val left = (deadline - System.currentTimeMillis() - 300).coerceIn(500, 6_000)
            val stream = ep.connect(session, key.secret, theirs, left) ?: throw SocketTimeoutException("No direct UDP path in time")
            return UdpStreamSocket(stream, ep, InetSocketAddress(theirs.first().address, theirs.first().port))
        } catch (e: Exception) {
            ep.close()
            throw e as? IOException ?: IOException(e.message)
        }
    }

    private fun connected(): Socket = inner ?: throw IOException("not connected")

    override fun getInputStream(): InputStream = connected().getInputStream()
    override fun getOutputStream(): OutputStream = connected().getOutputStream()
    override fun isConnected() = inner?.isConnected == true
    override fun isClosed() = closed
    override fun isInputShutdown() = inner?.isInputShutdown ?: closed
    override fun isOutputShutdown() = inner?.isOutputShutdown ?: closed
    override fun getSoTimeout() = inner?.soTimeout ?: timeout
    override fun setSoTimeout(timeout: Int) {
        this.timeout = timeout
        inner?.soTimeout = timeout
    }
    override fun getInetAddress(): InetAddress = inner?.inetAddress ?: InetAddress.getByAddress(Direct.HOST, byteArrayOf(192.toByte(), 0, 2, 2))
    override fun getPort() = inner?.port ?: 0
    override fun getLocalPort() = inner?.localPort ?: -1
    override fun getRemoteSocketAddress(): SocketAddress? = inner?.remoteSocketAddress
    override fun getLocalSocketAddress(): SocketAddress? = inner?.localSocketAddress
    override fun shutdownInput() { inner?.shutdownInput() }
    override fun shutdownOutput() { inner?.shutdownOutput() }
    override fun setTcpNoDelay(on: Boolean) { inner?.tcpNoDelay = on }
    override fun getTcpNoDelay() = inner?.tcpNoDelay ?: true
    override fun setKeepAlive(on: Boolean) { inner?.keepAlive = on }

    override fun close() {
        if (closed) return
        closed = true
        inner?.close()
    }
}
