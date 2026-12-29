package com.starkllm.app.data

import java.nio.ByteBuffer
import java.security.SecureRandom
import java.util.Base64
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec

/**
 * The six-digit code that the phone and the computer both show while the phone is paired: the person at the computer
 * clicks "Allow" when the two match. The phone works it out on its own from the pairing link (its code and the
 * certificate fingerprint) and a nonce it makes for each try, the same way as desktop/pair-confirm.js matchCode.
 * Shared test cases: desktop/test/fixtures/pair-match.json.
 */
object PairMatch {
    private val NONCE = Regex("^[A-Za-z0-9_-]{16,64}$")

    /** a new nonce for each try: 16 random bytes in base64url (22 characters) */
    fun nonce(random: SecureRandom = SecureRandom()): String =
        Base64.getUrlEncoder().withoutPadding().encodeToString(ByteArray(16).also(random::nextBytes))

    fun validNonce(nonce: String): Boolean = NONCE.matches(nonce)

    /** HMAC-SHA256 keyed with the pairing code over a label, the fingerprint and the nonce; the first 8 bytes as a number, its last six digits */
    fun code(pairingCode: String, fingerprint: String, nonce: String): String {
        val mac = Mac.getInstance("HmacSHA256").apply { init(SecretKeySpec(pairingCode.toByteArray(Charsets.UTF_8), "HmacSHA256")) }
        val digest = mac.doFinal("starkllm-match-v1\n$fingerprint\n$nonce".toByteArray(Charsets.UTF_8))
        val n = java.lang.Long.remainderUnsigned(ByteBuffer.wrap(digest, 0, 8).long, 1_000_000L)
        return n.toString().padStart(6, '0')
    }
}
