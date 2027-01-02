package com.starkllm.app.data

import okhttp3.ConnectionPool
import okhttp3.OkHttpClient
import java.net.InetAddress
import java.net.Socket
import java.security.MessageDigest
import java.security.SecureRandom
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.Base64
import java.util.concurrent.TimeUnit
import javax.net.ssl.SSLContext
import javax.net.ssl.SSLSocket
import javax.net.ssl.SSLSocketFactory
import javax.net.ssl.X509TrustManager

/**
 * The phone trusts the PC because of the fingerprint in the QR code it scanned, not because of who signed the PC's
 * certificate (it is self-signed): certificate pinning. A device in the same Wi-Fi that pretends to be the PC fails the
 * TLS handshake, before anything (the pairing code, the device token, a question) is sent.
 */
object Pinning {
    /** SHA-256 of the certificate (DER) in base64url without padding, as in the QR code */
    fun fingerprintOf(cert: X509Certificate): String =
        Base64.getUrlEncoder().withoutPadding().encodeToString(MessageDigest.getInstance("SHA-256").digest(cert.encoded))

    fun matches(cert: X509Certificate?, pin: String): Boolean =
        cert != null && MessageDigest.isEqual(fingerprintOf(cert).toByteArray(), pin.toByteArray())

    /** [pins]: read at each handshake, so a nextPin the PC announced counts at once (PinRollover) */
    class PinnedTrustManager(private val pins: () -> Pins) : X509TrustManager {
        constructor(pin: String) : this({ Pins(pin) })

        override fun checkClientTrusted(chain: Array<out X509Certificate>?, authType: String?) {
            throw CertificateException("The phone does not accept client connections")
        }

        override fun checkServerTrusted(chain: Array<out X509Certificate>?, authType: String?) {
            if (chain.isNullOrEmpty() || !pins().accepts(fingerprintOf(chain[0]))) {
                throw CertificateException("This is not the paired PC (certificate fingerprint differs)")
            }
        }

        override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
    }

    /** [handshakeMs]: the longest silence of the PC during the TLS handshake (the read timeout below would be minutes) */
    fun client(pin: String, base: OkHttpClient = OkHttpClient(), handshakeMs: Long = READ_SILENCE_MS): OkHttpClient =
        client({ Pins(pin) }, base, handshakeMs)

    /** [pins]: the current pin and, during a certificate renewal on the PC, the next one (PinRollover) */
    fun client(pins: () -> Pins, base: OkHttpClient = OkHttpClient(), handshakeMs: Long = READ_SILENCE_MS): OkHttpClient {
        val trust = PinnedTrustManager(pins)
        val tls = SSLContext.getInstance("TLS").apply { init(null, arrayOf(trust), SecureRandom()) }
        return base.newBuilder()
            .sslSocketFactory(HandshakeLimit(tls.socketFactory, handshakeMs.toInt()), trust)
            // runs once the connection stands and the pinned certificate was seen: the paired PC is at the other end
            .addNetworkInterceptor { chain ->
                chain.request().tag(Reached::class.java)?.let { reached ->
                    reached.pc = true
                    // the certificate as the PC sent it (Response.handshake lists none: no CA is behind a pinned one)
                    val cert = (chain.connection()?.socket() as? SSLSocket)?.session?.peerCertificates?.firstOrNull() as? X509Certificate
                    reached.certificate = cert?.let { fingerprintOf(it) }
                }
                chain.proceed(chain.request())
            }
            // the certificate names no address (the PC's address can change): the pin is the identity check
            .hostnameVerifier { _, session -> (session.peerCertificates.firstOrNull() as? X509Certificate)?.let { pins().accepts(fingerprintOf(it)) } == true }
            .connectTimeout(4, TimeUnit.SECONDS)
            // a large model can take a while before the first word of an answer
            .readTimeout(5, TimeUnit.MINUTES)
            .writeTimeout(2, TimeUnit.MINUTES)
            .retryOnConnectionFailure(false)
            // the PC's phone link closes idle connections after 30 s: drop them here first, so a request after a pause
            // does not meet a connection the PC already closed (seen on the Flip5 as "not reachable")
            .connectionPool(ConnectionPool(4, 20, TimeUnit.SECONDS))
            .build()
    }
}

/** the relay socket under a TLS socket: which relay id the PC's answers came over (RelayIds.answered) */
internal object RelayUnder {
    private val under = java.util.Collections.synchronizedMap(java.util.WeakHashMap<Socket, RelaySocket>())
    fun keep(tls: Socket, relay: RelaySocket) { under[tls] = relay }
    fun of(tls: Socket?): RelaySocket? = tls?.let { under[it] }
}

/** all home addresses of a PC together may take this long to connect: then the relay still gets its turn in the hello */
internal const val HOME_ALL_MS = 10_000L

/**
 * How long one home address may take to connect. At home the PC answers within a few ms; a firewall that drops the
 * connection silently only times out. One address: 4 s. Several: at most 2.5 s each and [HOME_ALL_MS] for all of them,
 * because the hello is given up after HELLO_WITHIN_MS and the relay comes after them (the same as on iPhone).
 */
internal fun homeConnectMs(addresses: Int): Long =
    minOf(if (addresses > 1) 2_500L else 4_000L, HOME_ALL_MS / maxOf(addresses, 1))

/** the longest silence of the PC between two pieces of the answer to a read, and during the TLS handshake */
const val READ_SILENCE_MS = 30_000L

/** Tag of a request: whether it got as far as the paired PC (its certificate was seen) */
internal class Reached {
    @Volatile var pc = false
    /** the fingerprint of the certificate the connection passed: pin or nextPin (PinRollover) */
    @Volatile var certificate: String? = null
}

/** Limits the silence during the TLS handshake; OkHttp sets its own read timeout on the socket for each request after it */
private class HandshakeLimit(private val to: SSLSocketFactory, private val ms: Int) : SSLSocketFactory() {
    private fun limited(s: Socket) = s.also { it.soTimeout = ms }

    override fun getDefaultCipherSuites(): Array<String> = to.defaultCipherSuites
    override fun getSupportedCipherSuites(): Array<String> = to.supportedCipherSuites
    override fun createSocket(): Socket = limited(to.createSocket())
    override fun createSocket(s: Socket?, host: String?, port: Int, autoClose: Boolean): Socket =
        limited(to.createSocket(s, host, port, autoClose)).also { tls -> if (s is RelaySocket) RelayUnder.keep(tls, s) }
    override fun createSocket(host: String?, port: Int): Socket = limited(to.createSocket(host, port))
    override fun createSocket(host: String?, port: Int, localHost: InetAddress?, localPort: Int): Socket =
        limited(to.createSocket(host, port, localHost, localPort))
    override fun createSocket(host: InetAddress?, port: Int): Socket = limited(to.createSocket(host, port))
    override fun createSocket(address: InetAddress?, port: Int, localAddress: InetAddress?, localPort: Int): Socket =
        limited(to.createSocket(address, port, localAddress, localPort))
}
