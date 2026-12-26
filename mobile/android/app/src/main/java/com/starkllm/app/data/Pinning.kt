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

    class PinnedTrustManager(private val pin: String) : X509TrustManager {
        override fun checkClientTrusted(chain: Array<out X509Certificate>?, authType: String?) {
            throw CertificateException("The phone does not accept client connections")
        }

        override fun checkServerTrusted(chain: Array<out X509Certificate>?, authType: String?) {
            if (chain.isNullOrEmpty() || !matches(chain[0], pin)) {
                throw CertificateException("This is not the paired PC (certificate fingerprint differs)")
            }
        }

        override fun getAcceptedIssuers(): Array<X509Certificate> = emptyArray()
    }

    /** [handshakeMs]: the longest silence of the PC during the TLS handshake (the read timeout below would be minutes) */
    fun client(pin: String, base: OkHttpClient = OkHttpClient(), handshakeMs: Long = READ_SILENCE_MS): OkHttpClient {
        val trust = PinnedTrustManager(pin)
        val tls = SSLContext.getInstance("TLS").apply { init(null, arrayOf(trust), SecureRandom()) }
        return base.newBuilder()
            .sslSocketFactory(HandshakeLimit(tls.socketFactory, handshakeMs.toInt()), trust)
            // runs once the connection stands and the pinned certificate was seen: the paired PC is at the other end
            .addNetworkInterceptor { chain ->
                chain.request().tag(Reached::class.java)?.pc = true
                chain.proceed(chain.request())
            }
            // the certificate names no address (the PC's address can change): the pin is the identity check
            .hostnameVerifier { _, session -> matches(session.peerCertificates.firstOrNull() as? X509Certificate, pin) }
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

/** the longest silence of the PC between two pieces of the answer to a read, and during the TLS handshake */
const val READ_SILENCE_MS = 30_000L

/** Tag of a request: whether it got as far as the paired PC (its certificate was seen) */
internal class Reached { @Volatile var pc = false }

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
